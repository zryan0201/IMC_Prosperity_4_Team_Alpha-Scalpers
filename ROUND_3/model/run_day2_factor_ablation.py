import ast
import json
import py_compile
import subprocess
from pathlib import Path
from pprint import pformat

MODEL_ROOT = (Path(__file__).resolve().parent / '.')
ROUND_ROOT = MODEL_ROOT.parent
ABL_DIR = MODEL_ROOT / 'ablations'
OUT_JSON = MODEL_ROOT / 'factor_ablation_day2_20260425.json'
OUT_MD = MODEL_ROOT / 'factor_ablation_day2_20260425.md'
PARAMS_JSON = MODEL_ROOT / 'g1_walkforward_day01_params_20260425.json'

FULL_TRADER = MODEL_ROOT / 'trader_veopt_hydro_model_g1_walkforward_day01.py'
G1_TRADER = ROUND_ROOT / 'trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py'
BACKTESTER = ROUND_ROOT / 'round3_backtester.py'
DAY_ARG = '3-2'

PARAMS = json.loads(PARAMS_JSON.read_text())
BASE_VE_WEIGHTS = PARAMS['VE_STATE_WEIGHTS']
BASE_OPTION_EDGE = {ast.literal_eval(k): float(v) for k, v in PARAMS['OPTION_STATE_EDGE'].items()}


def make_zero_edge_table():
    return {key: 0.0 for key in BASE_OPTION_EDGE}


VARIANTS = [
    {
        'name': 've_state_off',
        'description': 'Zero all VE state weights so the model stays effectively mixed / scoreless.',
        'overrides': {
            'VE_STATE_WEIGHTS': {k: 0.0 for k in BASE_VE_WEIGHTS},
        },
    },
    {
        'name': 'no_ve_imbalance_l1',
        'description': 'Remove top-of-book imbalance from the VE state score.',
        'overrides': {
            'VE_STATE_WEIGHTS': {**BASE_VE_WEIGHTS, 'imbalance_l1': 0.0},
        },
    },
    {
        'name': 'no_ve_micro_dev',
        'description': 'Remove VE microprice deviation from the VE state score.',
        'overrides': {
            'VE_STATE_WEIGHTS': {**BASE_VE_WEIGHTS, 'micro_dev': 0.0},
        },
    },
    {
        'name': 'no_ve_anchor_dev',
        'description': 'Remove VE anchor deviation from the VE state score.',
        'overrides': {
            'VE_STATE_WEIGHTS': {**BASE_VE_WEIGHTS, 'anchor_dev': 0.0},
        },
    },
    {
        'name': 'no_option_state_edge',
        'description': 'Zero the VE-state / spread / TTE option edge lookup table.',
        'overrides': {
            'OPTION_STATE_EDGE': make_zero_edge_table(),
        },
    },
    {
        'name': 'no_iv_strip',
        'description': 'Disable dynamic strip-implied vol sensing; fall back to static sigma only.',
        'overrides': {
            'OPTION_STRIP': [],
        },
    },
    {
        'name': 'no_bias_memory',
        'description': 'Disable adaptive VEV_4000 bias memory and use raw Black-Scholes fair only.',
        'overrides': {
            'BIAS_ALPHA': 0.0,
        },
    },
]


def render_value(value):
    return pformat(value, width=120)


TEMPLATE_HEAD = '''import sys\nfrom pathlib import Path\n\nMODEL_ROOT = Path(__file__).resolve().parent.parent\nROUND_ROOT = MODEL_ROOT.parent\nfor path in [MODEL_ROOT, ROUND_ROOT]:\n    if str(path) not in sys.path:\n        sys.path.insert(0, str(path))\n\nfrom trader_veopt_hydro_model_g1_walkforward_day01 import Trader as BaseTrader\n\n\nclass Trader(BaseTrader):\n    \"\"\"Ablation variant generated from the walk-forward day0-1 trained model.\"\"\"\n'''


def write_variant(spec):
    ABL_DIR.mkdir(parents=True, exist_ok=True)
    path = ABL_DIR / f"{spec['name']}.py"
    parts = [TEMPLATE_HEAD]
    for key, value in spec['overrides'].items():
        parts.append(f'    {key} = {render_value(value)}\n')
    path.write_text(''.join(parts))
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


def main():
    ABL_DIR.mkdir(parents=True, exist_ok=True)

    baseline = run_exact(FULL_TRADER)
    g1 = run_exact(G1_TRADER)

    rows = []
    for spec in VARIANTS:
        trader_path = write_variant(spec)
        result = run_exact(trader_path)
        diff_total = float(result['total']) - float(baseline['total'])
        diff_hydro = float(result['products']['HYDROGEL_PACK']) - float(baseline['products']['HYDROGEL_PACK'])
        diff_ve = float(result['products']['VELVETFRUIT_EXTRACT']) - float(baseline['products']['VELVETFRUIT_EXTRACT'])
        diff_v4000 = float(result['products']['VEV_4000']) - float(baseline['products']['VEV_4000'])
        rows.append(
            {
                'name': spec['name'],
                'description': spec['description'],
                'trader_path': str(trader_path),
                'total': float(result['total']),
                'hydro': float(result['products']['HYDROGEL_PACK']),
                've': float(result['products']['VELVETFRUIT_EXTRACT']),
                'v4000': float(result['products']['VEV_4000']),
                'diff_vs_full_total': diff_total,
                'diff_vs_full_hydro': diff_hydro,
                'diff_vs_full_ve': diff_ve,
                'diff_vs_full_v4000': diff_v4000,
            }
        )

    rows.sort(key=lambda x: x['diff_vs_full_total'])

    payload = {
        'day': 2,
        'baseline_full_walkforward': baseline,
        'baseline_current_g1': g1,
        'ablations': rows,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2))

    lines = [
        '# Day-2 factor ablation on the walk-forward model (2026-04-25)',
        '',
        '## Baselines',
        f"- Full walk-forward model: total `{baseline['total']}`, Hydro `{baseline['products']['HYDROGEL_PACK']}`, VE `{baseline['products']['VELVETFRUIT_EXTRACT']}`, VEV_4000 `{baseline['products']['VEV_4000']}`",
        f"- Current G1: total `{g1['total']}`, Hydro `{g1['products']['HYDROGEL_PACK']}`, VE `{g1['products']['VELVETFRUIT_EXTRACT']}`, VEV_4000 `{g1['products']['VEV_4000']}`",
        '',
        '## Ablation results (sorted by damage vs full walk-forward)',
    ]
    for row in rows:
        lines.append(
            f"- `{row['name']}`: total `{row['total']}` (vs full `{row['diff_vs_full_total']:+.0f}`), "
            f"Hydro `{row['hydro']}` ({row['diff_vs_full_hydro']:+.0f}), "
            f"VE `{row['ve']}` ({row['diff_vs_full_ve']:+.0f}), "
            f"VEV_4000 `{row['v4000']}` ({row['diff_vs_full_v4000']:+.0f})"
        )
        lines.append(f"  - {row['description']}")
    lines.append('')
    lines.append('## Reading rule')
    lines.append('- If removing a piece hurts held-out day-2 pnl materially, that piece is probably carrying real signal.')
    lines.append('- If removing a piece barely changes pnl, it is probably calibration / execution plumbing rather than core alpha.')
    OUT_MD.write_text('\n'.join(lines) + '\n')

    print(json.dumps({'out_json': str(OUT_JSON), 'out_md': str(OUT_MD), 'variants': len(rows)}, indent=2))


if __name__ == '__main__':
    main()
