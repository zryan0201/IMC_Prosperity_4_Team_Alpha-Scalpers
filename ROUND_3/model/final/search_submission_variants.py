import itertools
import json
import py_compile
import subprocess
import sys
from pathlib import Path

ROOT = (Path(__file__).resolve().parent / '../..')
FINAL = ROOT / 'model' / 'final'
SEARCH_DIR = FINAL / 'search_submission'
BACKTESTER = ROOT / 'round3_backtester.py'
OUT_JSON = FINAL / 'submission_variant_search_20260425.json'
OUT_MD = FINAL / 'submission_variant_search_20260425.md'

for path in [ROOT, FINAL]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

BASE_IMPORT = 'low_latency_micro_core'
BASE_PATH = FINAL / 'low_latency_micro_core.py'
STABLE_PATH = FINAL / 'stable_no_option_edge.py'
CURRENT_PATH = ROOT / 'trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py'

SOFT_CAPS = [220, 240, 260]
DELTA_LIMITS = [180.0, 190.0]
HEDGE_WEIGHTS = [0.60, 0.70]
LATE_FRACS = [0.30, 0.40]
OPTION_EDGES = [5.5, 5.9]
OPTION_BASE_SIZES = [18, 14]


def variant_name(params):
    return (
        f"sub_sc{params['OPTION4000_SOFT_CAP']}_dl{int(params['DELTA_LIMIT'])}"
        f"_hw{int(round(100*params['VE_FILL_HEDGE_WEIGHT']))}"
        f"_lf{int(round(100*params['OPTION4000_LATE_TARGET_FRAC']))}"
        f"_oe{str(params['OPTION4000_EDGE']).replace('.', 'p')}_bs{params['OPTION4000_BASE_SIZE']}"
    )


def write_variant(path: Path, params: dict):
    text = f'''import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
for path in [HERE.parent, ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from {BASE_IMPORT} import Trader as BaseTrader


class Trader(BaseTrader):
    """Submission inventory-policy variant."""

    OPTION4000_SOFT_CAP = {params['OPTION4000_SOFT_CAP']}
    DELTA_LIMIT = {params['DELTA_LIMIT']!r}
    VE_FILL_HEDGE_WEIGHT = {params['VE_FILL_HEDGE_WEIGHT']!r}
    OPTION4000_LATE_TARGET_FRAC = {params['OPTION4000_LATE_TARGET_FRAC']!r}
    OPTION4000_EDGE = {params['OPTION4000_EDGE']!r}
    OPTION4000_BASE_SIZE = {params['OPTION4000_BASE_SIZE']}
'''
    path.write_text(text)
    py_compile.compile(str(path), doraise=True)


def run_exact(path: Path):
    proc = subprocess.run(
        ['python3', str(BACKTESTER), 'exact', str(path), '--all-days'],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def score_result(result: dict):
    mean = float(result['total']['mean'])
    std = float(result['total']['std'])
    p05 = float(result['total']['p05'])
    min_day = float(result['total']['min'])
    sum_total = float(sum(day['total'] for day in result['perDay']))
    # Favor downside and stability first, then mean.
    composite = p05 + 0.25 * mean - 0.10 * std
    return {
        'sum_total': sum_total,
        'mean': mean,
        'std': std,
        'p05': p05,
        'min_day': min_day,
        'composite': composite,
    }


def main():
    SEARCH_DIR.mkdir(parents=True, exist_ok=True)

    refs = {
        'current_g1': run_exact(CURRENT_PATH),
        'stable_no_option_edge': run_exact(STABLE_PATH),
        'low_latency_micro_core': run_exact(BASE_PATH),
    }

    rows = []
    for soft_cap, delta_limit, hedge_weight, late_frac, option_edge, option_base_size in itertools.product(
        SOFT_CAPS,
        DELTA_LIMITS,
        HEDGE_WEIGHTS,
        LATE_FRACS,
        OPTION_EDGES,
        OPTION_BASE_SIZES,
    ):
        params = {
            'OPTION4000_SOFT_CAP': int(soft_cap),
            'DELTA_LIMIT': float(delta_limit),
            'VE_FILL_HEDGE_WEIGHT': float(hedge_weight),
            'OPTION4000_LATE_TARGET_FRAC': float(late_frac),
            'OPTION4000_EDGE': float(option_edge),
            'OPTION4000_BASE_SIZE': int(option_base_size),
        }
        name = variant_name(params)
        path = SEARCH_DIR / f'{name}.py'
        write_variant(path, params)
        result = run_exact(path)
        stats = score_result(result)
        rows.append(
            {
                'name': name,
                'path': str(path),
                'params': params,
                'result': result,
                **stats,
            }
        )

    rows.sort(key=lambda row: (row['composite'], row['mean']), reverse=True)
    for idx, row in enumerate(rows, start=1):
        row['rank'] = idx
        row['diff_vs_stable_sum'] = row['sum_total'] - sum(day['total'] for day in refs['stable_no_option_edge']['perDay'])
        row['diff_vs_lowlat_sum'] = row['sum_total'] - sum(day['total'] for day in refs['low_latency_micro_core']['perDay'])

    payload = {
        'reference_results': refs,
        'variant_count': len(rows),
        'top10': rows[:10],
        'methodology_note': 'This is an in-sample engineering search around inventory policy on the low-latency core.',
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2))

    lines = [
        '# Submission variant search (inventory policy)',
        '',
        '## Reference sums',
    ]
    for key, result in refs.items():
        sum_total = sum(day['total'] for day in result['perDay'])
        lines.append(f"- `{key}`: sum `{sum_total:.0f}`, mean `{result['total']['mean']:.2f}`, std `{result['total']['std']:.2f}`, p05 `{result['total']['p05']:.2f}`")
    lines.append('')
    lines.append('## Top 10 variants by downside-aware composite score')
    for row in rows[:10]:
        lines.append(
            f"- rank `{row['rank']}` `{row['name']}`: sum `{row['sum_total']:.0f}`, mean `{row['mean']:.2f}`, std `{row['std']:.2f}`, p05 `{row['p05']:.2f}`, min `{row['min_day']:.0f}`, composite `{row['composite']:.2f}`"
        )
        lines.append(f"  - params: `{row['params']}`")
        lines.append(
            f"  - diff vs stable sum `{row['diff_vs_stable_sum']:+.0f}`, diff vs low-lat sum `{row['diff_vs_lowlat_sum']:+.0f}`"
        )
    OUT_MD.write_text('\n'.join(lines) + '\n')

    print(json.dumps({'out_json': str(OUT_JSON), 'out_md': str(OUT_MD), 'variants': len(rows)}, indent=2))


if __name__ == '__main__':
    main()
