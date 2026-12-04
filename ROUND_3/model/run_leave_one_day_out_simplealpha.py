import json
import py_compile
import subprocess
import sys
from pathlib import Path
from pprint import pformat

import numpy as np

ROOT = (Path(__file__).resolve().parent / '..')
MODEL_ROOT = ROOT / 'model'
REV_ROOT = MODEL_ROOT / 'reverse_split'
BACKTESTER = ROOT / 'round3_backtester.py'
G1_TRADER = ROOT / 'trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py'
OUT_JSON = MODEL_ROOT / 'leave_one_day_out_simplealpha_20260425.json'
OUT_MD = MODEL_ROOT / 'leave_one_day_out_simplealpha_20260425.md'

for path in [ROOT, MODEL_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from train_g1_day01_to_day2 import (  # noqa: E402
    BASE_MODULE,
    build_hydro_frame,
    build_ve_frame,
    fit_option_state_edge,
    fit_strip_sigma,
    fit_ve_state_model,
    load_prices,
    load_trades,
)

FEATURE_MAP = {
    'imbalance_l1': 'imbalance_l1',
    'micro_dev': 'micro_dev',
    'anchor_dev': 'anchor_dev',
    'imbalance_l3': 'imbalance_l3',
    'continuation_flag': 'continuation_flag',
    'ret_1': 'ret_1',
    'ret_5': 'ret_5',
    'trade_imbalance_5': 'trade_imbalance',
}

VARIANTS = [
    {
        'name': 'simplealpha_pruned_state',
        'description': 'Keep the VEV_4000 fair-residual core, zero option state edge, and prune VE state by removing imbalance_l1 and anchor_dev.',
        'weights_mode': 'pruned_state',
    },
    {
        'name': 'simplealpha_micro_only',
        'description': 'Keep the VEV_4000 fair-residual core, zero option state edge, and use micro_dev as the only VE state factor.',
        'weights_mode': 'micro_only',
    },
    {
        'name': 'simplealpha_optionfair_only',
        'description': 'Keep the VEV_4000 fair-residual core, zero option state edge, and switch off VE state scoring entirely.',
        'weights_mode': 'all_zero',
    },
]

DISPLAY_NAMES = {
    'current_g1': 'Current G1',
    'full_walkforward': 'Full walk-forward',
    'no_option_state_edge': 'No option-state-edge',
    'simplealpha_pruned_state': 'simplealpha_pruned_state',
    'simplealpha_micro_only': 'simplealpha_micro_only',
    'simplealpha_optionfair_only': 'simplealpha_optionfair_only',
}

STRATEGY_ORDER = [
    'current_g1',
    'full_walkforward',
    'no_option_state_edge',
    'simplealpha_pruned_state',
    'simplealpha_micro_only',
    'simplealpha_optionfair_only',
]


def render_value(value):
    return pformat(value, width=120)


def split_label(train_days, test_day):
    return f"train{''.join(str(x) for x in train_days)}_test{test_day}"


def fit_split(train_days, test_day):
    prices = load_prices(train_days)
    trades = load_trades(train_days)

    ve = build_ve_frame(prices, trades)
    hydro = build_hydro_frame(prices)
    train = ve.loc[ve['fwd'].notna()].copy().reset_index(drop=True)

    ve_weights, ve_scale, th_up, th_down, score_frame = fit_ve_state_model(ve)
    static_sigma, strike_offsets = fit_strip_sigma(prices)
    option_edge, option_edge_frame = fit_option_state_edge(prices, score_frame, static_sigma, strike_offsets)

    hydro_scale = {
        'imbalance_l1': float(max(hydro['imbalance_l1'].std(ddof=0), 1e-6)),
        'micro_dev': float(max(hydro['micro_dev'].std(ddof=0), 1e-6)),
        'anchor_dev': float(max(hydro['anchor_dev'].std(ddof=0), 1e-6)),
        'imbalance_l3': float(max(hydro['imbalance_l3'].std(ddof=0), 1e-6)),
    }

    params = {
        'TRAIN_DAYS': list(train_days),
        'TEST_DAY': int(test_day),
        'STATIC_SIGMA': float(static_sigma),
        'STRIKE_SIGMA_OFFSET': {int(k): float(v) for k, v in strike_offsets.items()},
        'VE_STATE_WEIGHTS': {k: float(v) for k, v in ve_weights.items()},
        'VE_STATE_SCALE': {k: (float(v[0]), float(v[1])) for k, v in ve_scale.items()},
        'VE_STATE_THRESH_UP': float(th_up),
        'VE_STATE_THRESH_DOWN': float(th_down),
        'OPTION_STATE_EDGE': {tuple(k): float(v) for k, v in option_edge.items()},
        'HYDRO_MODEL_SCALE': {k: float(v) for k, v in hydro_scale.items()},
        'train_rows': {
            've': int(len(train)),
            'hydro': int(len(hydro)),
            'option_edge': int(len(option_edge_frame)),
        },
        've_state_counts': {k: int(v) for k, v in score_frame['ve_state'].value_counts().to_dict().items()},
    }
    return params, train


def compute_score(frame, weights, scale):
    score = np.zeros(len(frame), dtype=float)
    for feature, weight in weights.items():
        col = FEATURE_MAP[feature]
        median, std = scale[feature]
        score += float(weight) * ((frame[col].to_numpy(dtype=float) - median) / max(1e-6, std))
    return score


def variant_weights(base_weights, mode):
    if mode == 'all_zero':
        return {k: 0.0 for k in base_weights}
    if mode == 'pruned_state':
        out = dict(base_weights)
        out['imbalance_l1'] = 0.0
        out['anchor_dev'] = 0.0
        return out
    if mode == 'micro_only':
        out = {k: 0.0 for k in base_weights}
        out['micro_dev'] = float(base_weights['micro_dev'])
        return out
    raise ValueError(mode)


def scale_weights_to_full_std(train, full_weights, scale, candidate_weights):
    full_score = compute_score(train, full_weights, scale)
    cand_score = compute_score(train, candidate_weights, scale)
    full_std = float(np.std(full_score))
    cand_std = float(np.std(cand_score))
    if cand_std <= 1e-9 or full_std <= 1e-9:
        return candidate_weights, 1.0, cand_score
    factor = full_std / cand_std
    scaled = {k: float(v) * factor for k, v in candidate_weights.items()}
    return scaled, float(factor), compute_score(train, scaled, scale)


def thresholds_from_score(score):
    up = float(np.quantile(score, 0.67))
    down = float(np.quantile(score, 0.33))
    return up, down


def score_state_counts(score, th_up, th_down):
    strong_up_mask = score >= th_up
    strong_down_mask = (~strong_up_mask) & (score <= th_down)
    strong_up = int(strong_up_mask.sum())
    strong_down = int(strong_down_mask.sum())
    mixed = int(len(score) - strong_up - strong_down)
    return {'strong_up': strong_up, 'mixed': mixed, 'strong_down': strong_down}


def make_full_trader_file(path: Path, params: dict, train_days, test_day):
    content = f'''import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ROOT = HERE.parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [HERE, MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from {BASE_MODULE} import Trader as BaseTrader


class Trader(BaseTrader):
    """Walk-forward variant: fit on train days {list(train_days)}, evaluated on day {test_day}."""

    STATIC_SIGMA = {params['STATIC_SIGMA']!r}
    STRIKE_SIGMA_OFFSET = {render_value(params['STRIKE_SIGMA_OFFSET'])}
    VE_STATE_WEIGHTS = {render_value(params['VE_STATE_WEIGHTS'])}
    VE_STATE_SCALE = {render_value(params['VE_STATE_SCALE'])}
    VE_STATE_THRESH_UP = {params['VE_STATE_THRESH_UP']!r}
    VE_STATE_THRESH_DOWN = {params['VE_STATE_THRESH_DOWN']!r}
    OPTION_STATE_EDGE = {render_value(params['OPTION_STATE_EDGE'])}
    HYDRO_MODEL_SCALE = {render_value(params['HYDRO_MODEL_SCALE'])}
'''
    path.write_text(content)
    py_compile.compile(str(path), doraise=True)


def make_zero_option_edge_trader(path: Path, full_module_name: str, option_state_edge: dict):
    zero_edge = {k: 0.0 for k in option_state_edge}
    content = f'''import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ROOT = HERE.parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [HERE, MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from {full_module_name} import Trader as BaseTrader


class Trader(BaseTrader):
    """Split-specific ablation: remove option-state-edge."""

    OPTION_STATE_EDGE = {render_value(zero_edge)}
'''
    path.write_text(content)
    py_compile.compile(str(path), doraise=True)


def make_variant_file(path: Path, full_module_name: str, weights: dict, th_up: float, th_down: float, option_state_edge: dict, description: str):
    zero_edge = {k: 0.0 for k in option_state_edge}
    content = f'''import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ROOT = HERE.parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [HERE, MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from {full_module_name} import Trader as BaseTrader


class Trader(BaseTrader):
    """{description}"""

    VE_STATE_WEIGHTS = {render_value(weights)}
    VE_STATE_THRESH_UP = {th_up!r}
    VE_STATE_THRESH_DOWN = {th_down!r}
    OPTION_STATE_EDGE = {render_value(zero_edge)}
'''
    path.write_text(content)
    py_compile.compile(str(path), doraise=True)


def run_exact(trader_path: Path, test_day: int):
    proc = subprocess.run(
        ['python3', str(BACKTESTER), 'exact', str(trader_path), '--day', f'3-{test_day}'],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def summarize_result(strategy_name: str, result: dict, trader_path: Path | None, description: str | None = None, extra: dict | None = None):
    row = {
        'strategy': strategy_name,
        'display_name': DISPLAY_NAMES[strategy_name],
        'total': float(result['total']),
        'hydro': float(result['products']['HYDROGEL_PACK']),
        've': float(result['products']['VELVETFRUIT_EXTRACT']),
        'v4000': float(result['products']['VEV_4000']),
        'result': result,
        'trader_path': str(trader_path) if trader_path is not None else None,
    }
    if description is not None:
        row['description'] = description
    if extra:
        row.update(extra)
    return row


def aggregate(rows):
    out = {}
    for strategy in STRATEGY_ORDER:
        sub = [row for row in rows if row['strategy'] == strategy]
        totals = [float(row['total']) for row in sub]
        out[strategy] = {
            'display_name': DISPLAY_NAMES[strategy],
            'count': len(sub),
            'sum_total': float(sum(totals)),
            'mean_total': float(np.mean(totals)) if totals else None,
            'min_total': float(min(totals)) if totals else None,
            'max_total': float(max(totals)) if totals else None,
            'wins': int(sum(1 for row in sub if row.get('rank') == 1)),
        }
    return out


def main():
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    split_payloads = []
    all_rows = []

    for test_day in [0, 1, 2]:
        train_days = [day for day in [0, 1, 2] if day != test_day]
        label = split_label(train_days, test_day)
        split_dir = REV_ROOT / label
        split_dir.mkdir(parents=True, exist_ok=True)

        params, train = fit_split(train_days, test_day)
        (split_dir / 'fit_params.json').write_text(
            json.dumps(
                {
                    **params,
                    'OPTION_STATE_EDGE': {str(k): float(v) for k, v in params['OPTION_STATE_EDGE'].items()},
                },
                indent=2,
            )
        )

        full_module_name = f'trader_walkforward_{label}'
        full_path = split_dir / f'{full_module_name}.py'
        no_opt_path = split_dir / f'trader_no_option_state_edge_{label}.py'
        make_full_trader_file(full_path, params, train_days, test_day)
        make_zero_option_edge_trader(no_opt_path, full_module_name, params['OPTION_STATE_EDGE'])

        strategy_rows = [
            summarize_result('current_g1', run_exact(G1_TRADER, test_day), G1_TRADER, 'Original G1 without split-specific refit.'),
            summarize_result('full_walkforward', run_exact(full_path, test_day), full_path, 'Split-specific full walk-forward refit.'),
            summarize_result('no_option_state_edge', run_exact(no_opt_path, test_day), no_opt_path, 'Split-specific full walk-forward with option-state-edge removed.'),
        ]

        for spec in VARIANTS:
            raw_weights = variant_weights(params['VE_STATE_WEIGHTS'], spec['weights_mode'])
            scaled_weights, scale_factor, score = scale_weights_to_full_std(train, params['VE_STATE_WEIGHTS'], params['VE_STATE_SCALE'], raw_weights)
            if spec['weights_mode'] == 'all_zero':
                score = np.zeros(len(train), dtype=float)
                th_up, th_down = 1.0, -1.0
            else:
                th_up, th_down = thresholds_from_score(score)
            variant_path = split_dir / f"{spec['name']}.py"
            make_variant_file(
                variant_path,
                full_module_name,
                scaled_weights,
                th_up,
                th_down,
                params['OPTION_STATE_EDGE'],
                spec['description'],
            )
            strategy_rows.append(
                summarize_result(
                    spec['name'],
                    run_exact(variant_path, test_day),
                    variant_path,
                    spec['description'],
                    extra={
                        'weights_scale_factor': float(scale_factor),
                        've_state_weights': {k: float(v) for k, v in scaled_weights.items()},
                        've_state_thresh_up': float(th_up),
                        've_state_thresh_down': float(th_down),
                        'train_state_counts': score_state_counts(score, th_up, th_down),
                    },
                )
            )

        full_total = next(row['total'] for row in strategy_rows if row['strategy'] == 'full_walkforward')
        no_opt_total = next(row['total'] for row in strategy_rows if row['strategy'] == 'no_option_state_edge')
        g1_total = next(row['total'] for row in strategy_rows if row['strategy'] == 'current_g1')

        strategy_rows.sort(key=lambda row: row['total'], reverse=True)
        for idx, row in enumerate(strategy_rows, start=1):
            row['rank'] = idx
            row['diff_vs_full_walkforward'] = float(row['total'] - full_total)
            row['diff_vs_no_option_state_edge'] = float(row['total'] - no_opt_total)
            row['diff_vs_g1'] = float(row['total'] - g1_total)
            row['train_days'] = list(train_days)
            row['test_day'] = int(test_day)
            row['split_label'] = label
            all_rows.append(row)

        lines = [
            f'# Split {label}',
            '',
            f'- Train days: `{train_days}`',
            f'- Test day: `{test_day}`',
            '',
            '## Results',
        ]
        for row in strategy_rows:
            lines.append(
                f"- `{row['strategy']}`: total `{row['total']}` (vs full `{row['diff_vs_full_walkforward']:+.0f}`, vs no-opt-edge `{row['diff_vs_no_option_state_edge']:+.0f}`, vs G1 `{row['diff_vs_g1']:+.0f}`); "
                f"Hydro `{row['hydro']}`, VE `{row['ve']}`, VEV_4000 `{row['v4000']}`"
            )
            if row.get('description'):
                lines.append(f"  - {row['description']}")
        (split_dir / 'summary.md').write_text('\n'.join(lines) + '\n')

        split_payloads.append(
            {
                'split_label': label,
                'train_days': list(train_days),
                'test_day': int(test_day),
                'fit_params_path': str(split_dir / 'fit_params.json'),
                'summary_path': str(split_dir / 'summary.md'),
                'results': strategy_rows,
            }
        )

    reverse_rows = [row for row in all_rows if row['test_day'] in [0, 1]]
    payload = {
        'splits': split_payloads,
        'aggregate_reverse_only': aggregate(reverse_rows),
        'aggregate_all_three_splits': aggregate(all_rows),
        'methodology_note': (
            'The simplealpha variants were motivated by day-2 ablation work. '
            'Reverse splits on test day 0 and test day 1 are cleaner robustness checks; '
            'the combined three-split aggregate includes the already-inspected day 2.'
        ),
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2))

    lines = [
        '# Leave-one-day-out simplealpha validation (2026-04-25)',
        '',
        '## Method note',
        '- The simplified candidates were proposed after inspecting day-2 ablations.',
        '- So the cleaner robustness check is reverse split only: train 1+2 -> test 0 and train 0+2 -> test 1.',
        '- The full three-split view is still useful, but day 2 is no longer pristine OOS.',
        '',
        '## Split-by-split results',
    ]
    for split in split_payloads:
        lines.append(f"### {split['split_label']}")
        lines.append(f"- Train days: `{split['train_days']}`")
        lines.append(f"- Test day: `{split['test_day']}`")
        for row in split['results']:
            lines.append(
                f"- `{row['strategy']}`: total `{row['total']}` (rank `{row['rank']}`, vs full `{row['diff_vs_full_walkforward']:+.0f}`, vs no-opt-edge `{row['diff_vs_no_option_state_edge']:+.0f}`, vs G1 `{row['diff_vs_g1']:+.0f}`); "
                f"Hydro `{row['hydro']}`, VE `{row['ve']}`, VEV_4000 `{row['v4000']}`"
            )
        lines.append('')

    def render_aggregate(title, agg):
        lines.append(f'## {title}')
        rows = sorted(agg.items(), key=lambda kv: kv[1]['mean_total'], reverse=True)
        for strategy, stats in rows:
            lines.append(
                f"- `{strategy}`: mean `{stats['mean_total']:.2f}`, sum `{stats['sum_total']:.0f}`, min `{stats['min_total']:.0f}`, max `{stats['max_total']:.0f}`, wins `{stats['wins']}`/{stats['count']}"
            )
        lines.append('')

    render_aggregate('Aggregate ranking — reverse split only (test 0 & 1)', payload['aggregate_reverse_only'])
    render_aggregate('Aggregate ranking — all three held-out days', payload['aggregate_all_three_splits'])
    OUT_MD.write_text('\n'.join(lines) + '\n')

    print(json.dumps({'out_json': str(OUT_JSON), 'out_md': str(OUT_MD), 'splits': len(split_payloads)}, indent=2))


if __name__ == '__main__':
    main()
