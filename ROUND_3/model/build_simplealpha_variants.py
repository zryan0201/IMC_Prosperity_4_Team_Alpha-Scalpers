import ast
import json
import py_compile
import subprocess
import sys
from pathlib import Path
from pprint import pformat

import numpy as np

MODEL_ROOT = (Path(__file__).resolve().parent / '.')
ROUND_ROOT = MODEL_ROOT.parent
SIMPLE_DIR = MODEL_ROOT / 'simplealpha'
OUT_JSON = MODEL_ROOT / 'simplealpha_day2_results_20260425.json'
OUT_MD = MODEL_ROOT / 'simplealpha_day2_results_20260425.md'
PARAMS_JSON = MODEL_ROOT / 'g1_walkforward_day01_params_20260425.json'
BACKTESTER = ROUND_ROOT / 'round3_backtester.py'
FULL_TRADER = MODEL_ROOT / 'trader_veopt_hydro_model_g1_walkforward_day01.py'
G1_TRADER = ROUND_ROOT / 'trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py'
NO_OPTION_EDGE_TRADER = MODEL_ROOT / 'ablations' / 'no_option_state_edge.py'
DAY_ARG = '3-2'

for path in [MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from train_g1_day01_to_day2 import TRAIN_DAYS, build_ve_frame, load_prices, load_trades  # noqa: E402

PARAMS = json.loads(PARAMS_JSON.read_text())
BASE_WEIGHTS = {k: float(v) for k, v in PARAMS['VE_STATE_WEIGHTS'].items()}
BASE_SCALE = {k: (float(v[0]), float(v[1])) for k, v in PARAMS['VE_STATE_SCALE'].items()}
BASE_OPTION_EDGE = {ast.literal_eval(k): float(v) for k, v in PARAMS['OPTION_STATE_EDGE'].items()}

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
        'name': 'simplealpha_optionfair_only',
        'description': 'Keep the VEV_4000 fair-residual core, zero option state edge, and switch off VE state scoring entirely.',
        'weights_mode': 'all_zero',
    },
    {
        'name': 'simplealpha_pruned_state',
        'description': 'Keep option fair residual, zero option state edge, and prune VE state by removing imbalance_l1 and anchor_dev.',
        'weights_mode': 'pruned_state',
    },
    {
        'name': 'simplealpha_micro_only',
        'description': 'Keep option fair residual, zero option state edge, and use micro_dev as the only VE state factor.',
        'weights_mode': 'micro_only',
    },
]


def zero_option_edge_table():
    return {key: 0.0 for key in BASE_OPTION_EDGE}


def compute_score(frame, weights):
    score = np.zeros(len(frame), dtype=float)
    for feature, weight in weights.items():
        col = FEATURE_MAP[feature]
        median, std = BASE_SCALE[feature]
        score += float(weight) * ((frame[col].to_numpy(dtype=float) - median) / max(1e-6, std))
    return score


def variant_weights(mode):
    if mode == 'all_zero':
        return {k: 0.0 for k in BASE_WEIGHTS}
    if mode == 'pruned_state':
        out = dict(BASE_WEIGHTS)
        out['imbalance_l1'] = 0.0
        out['anchor_dev'] = 0.0
        return out
    if mode == 'micro_only':
        out = {k: 0.0 for k in BASE_WEIGHTS}
        out['micro_dev'] = BASE_WEIGHTS['micro_dev']
        return out
    raise ValueError(mode)


def scale_weights_to_full_std(train, weights):
    full_score = compute_score(train, BASE_WEIGHTS)
    cand_score = compute_score(train, weights)
    full_std = float(np.std(full_score))
    cand_std = float(np.std(cand_score))
    if cand_std <= 1e-9 or full_std <= 1e-9:
        return weights, 1.0, cand_score
    factor = full_std / cand_std
    scaled = {k: float(v) * factor for k, v in weights.items()}
    return scaled, factor, compute_score(train, scaled)


def thresholds_from_score(score):
    up = float(np.quantile(score, 0.67))
    down = float(np.quantile(score, 0.33))
    return up, down


def render_value(value):
    return pformat(value, width=120)


def make_variant_file(name, weights, th_up, th_down):
    SIMPLE_DIR.mkdir(parents=True, exist_ok=True)
    path = SIMPLE_DIR / f'{name}.py'
    text = f'''import sys
from pathlib import Path

MODEL_ROOT = Path(__file__).resolve().parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from trader_veopt_hydro_model_g1_walkforward_day01 import Trader as BaseTrader


class Trader(BaseTrader):
    """Simplified alpha variant generated from the walk-forward model."""

    VE_STATE_WEIGHTS = {render_value(weights)}
    VE_STATE_THRESH_UP = {th_up!r}
    VE_STATE_THRESH_DOWN = {th_down!r}
    OPTION_STATE_EDGE = {render_value(zero_option_edge_table())}
'''
    path.write_text(text)
    py_compile.compile(str(path), doraise=True)
    return path


def run_exact(trader_path: Path):
    proc = subprocess.run(
        ['python3', str(BACKTESTER), 'exact', str(trader_path), '--day', DAY_ARG],
        cwd=str(ROUND_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def score_state_counts(score, th_up, th_down):
    strong_up_mask = score >= th_up
    strong_down_mask = (~strong_up_mask) & (score <= th_down)
    strong_up = int(strong_up_mask.sum())
    strong_down = int(strong_down_mask.sum())
    mixed = int(len(score) - strong_up - strong_down)
    return {'strong_up': strong_up, 'mixed': mixed, 'strong_down': strong_down}


def main():
    prices = load_prices(TRAIN_DAYS)
    trades = load_trades(TRAIN_DAYS)
    ve = build_ve_frame(prices, trades)
    train = ve.loc[ve['fwd'].notna()].copy().reset_index(drop=True)

    full = run_exact(FULL_TRADER)
    g1 = run_exact(G1_TRADER)
    no_opt_edge = run_exact(NO_OPTION_EDGE_TRADER)

    rows = []
    for spec in VARIANTS:
        raw_weights = variant_weights(spec['weights_mode'])
        scaled_weights, scale_factor, score = scale_weights_to_full_std(train, raw_weights)
        if spec['weights_mode'] == 'all_zero':
            score = np.zeros(len(train), dtype=float)
            th_up, th_down = 1.0, -1.0
        else:
            th_up, th_down = thresholds_from_score(score)
        trader_path = make_variant_file(spec['name'], scaled_weights, th_up, th_down)
        result = run_exact(trader_path)
        rows.append(
            {
                'name': spec['name'],
                'description': spec['description'],
                'trader_path': str(trader_path),
                'weights_mode': spec['weights_mode'],
                'weights_scale_factor': scale_factor,
                've_state_weights': scaled_weights,
                've_state_thresh_up': th_up,
                've_state_thresh_down': th_down,
                'train_state_counts': score_state_counts(score, th_up, th_down),
                'total': float(result['total']),
                'hydro': float(result['products']['HYDROGEL_PACK']),
                've': float(result['products']['VELVETFRUIT_EXTRACT']),
                'v4000': float(result['products']['VEV_4000']),
                'diff_vs_full_walkforward': float(result['total']) - float(full['total']),
                'diff_vs_no_option_edge': float(result['total']) - float(no_opt_edge['total']),
                'diff_vs_g1': float(result['total']) - float(g1['total']),
            }
        )

    rows.sort(key=lambda x: x['total'], reverse=True)

    payload = {
        'day': 2,
        'baseline_full_walkforward': full,
        'baseline_no_option_edge': no_opt_edge,
        'baseline_current_g1': g1,
        'variants': rows,
        'methodology_note': 'These variants are inspired by day-2 ablation findings, so day 2 is no longer a perfectly clean unseen hold-out for model selection.',
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2))

    lines = [
        '# Simplified alpha variants on day 2 (2026-04-25)',
        '',
        '## Baselines',
        f"- Full walk-forward: total `{full['total']}`, Hydro `{full['products']['HYDROGEL_PACK']}`, VE `{full['products']['VELVETFRUIT_EXTRACT']}`, VEV_4000 `{full['products']['VEV_4000']}`",
        f"- No option-state-edge ablation: total `{no_opt_edge['total']}`, Hydro `{no_opt_edge['products']['HYDROGEL_PACK']}`, VE `{no_opt_edge['products']['VELVETFRUIT_EXTRACT']}`, VEV_4000 `{no_opt_edge['products']['VEV_4000']}`",
        f"- Current G1: total `{g1['total']}`, Hydro `{g1['products']['HYDROGEL_PACK']}`, VE `{g1['products']['VELVETFRUIT_EXTRACT']}`, VEV_4000 `{g1['products']['VEV_4000']}`",
        '',
        '## Simplified variants (sorted by total pnl)',
    ]
    for row in rows:
        lines.append(
            f"- `{row['name']}`: total `{row['total']}` (vs full `{row['diff_vs_full_walkforward']:+.0f}`, vs no-opt-edge `{row['diff_vs_no_option_edge']:+.0f}`, vs G1 `{row['diff_vs_g1']:+.0f}`); "
            f"Hydro `{row['hydro']}`, VE `{row['ve']}`, VEV_4000 `{row['v4000']}`"
        )
        lines.append(f"  - {row['description']}")
        lines.append(f"  - train state counts: `{row['train_state_counts']}`")
    lines.append('')
    lines.append('## Caveat')
    lines.append('- These variants were chosen after looking at day-2 ablations, so treat day-2 comparisons here as research guidance, not pristine OOS proof.')
    OUT_MD.write_text('\n'.join(lines) + '\n')

    print(json.dumps({'out_json': str(OUT_JSON), 'out_md': str(OUT_MD), 'variants': len(rows)}, indent=2))


if __name__ == '__main__':
    main()
