import json
import py_compile
import subprocess
import sys
import time
from pathlib import Path
from pprint import pformat
from statistics import median

import numpy as np

ROOT = (Path(__file__).resolve().parent / '..')
MODEL_ROOT = ROOT / 'model'
FINAL_ROOT = MODEL_ROOT / 'final'
BACKTESTER = ROOT / 'round3_backtester.py'
BASE_TRADER = ROOT / 'trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py'
OUT_JSON = FINAL_ROOT / 'final_candidate_build_20260425.json'
OUT_MD = FINAL_ROOT / 'README.md'
ALL_DAYS = [0, 1, 2]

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


def render(value):
    return pformat(value, width=120)


def fit_all_days():
    prices = load_prices(ALL_DAYS)
    trades = load_trades(ALL_DAYS)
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
    return {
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
    }, train


def compute_score(frame, weights, scale):
    score = np.zeros(len(frame), dtype=float)
    for feature, weight in weights.items():
        col = FEATURE_MAP[feature]
        median_, std_ = scale[feature]
        score += float(weight) * ((frame[col].to_numpy(dtype=float) - median_) / max(1e-6, std_))
    return score


def micro_only_variant(params, train):
    raw = {k: 0.0 for k in params['VE_STATE_WEIGHTS']}
    raw['micro_dev'] = float(params['VE_STATE_WEIGHTS']['micro_dev'])
    full_score = compute_score(train, params['VE_STATE_WEIGHTS'], params['VE_STATE_SCALE'])
    cand_score = compute_score(train, raw, params['VE_STATE_SCALE'])
    full_std = float(np.std(full_score))
    cand_std = float(np.std(cand_score))
    factor = 1.0 if cand_std <= 1e-9 or full_std <= 1e-9 else float(full_std / cand_std)
    scaled = {k: float(v) * factor for k, v in raw.items()}
    score = compute_score(train, scaled, params['VE_STATE_SCALE'])
    th_up = float(np.quantile(score, 0.67))
    th_down = float(np.quantile(score, 0.33))
    return {
        'weights': scaled,
        'scale_factor': factor,
        'th_up': th_up,
        'th_down': th_down,
        'train_state_counts': state_counts(score, th_up, th_down),
    }


def state_counts(score, th_up, th_down):
    strong_up_mask = score >= th_up
    strong_down_mask = (~strong_up_mask) & (score <= th_down)
    strong_up = int(strong_up_mask.sum())
    strong_down = int(strong_down_mask.sum())
    mixed = int(len(score) - strong_up - strong_down)
    return {'strong_up': strong_up, 'mixed': mixed, 'strong_down': strong_down}


def write_file(path: Path, content: str):
    path.write_text(content)
    py_compile.compile(str(path), doraise=True)


def make_reference_full(path: Path, params: dict):
    content = f'''import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from {BASE_MODULE} import Trader as BaseTrader


class Trader(BaseTrader):
    """All-public-days fitted reference model (in-sample reference only)."""

    STATIC_SIGMA = {params['STATIC_SIGMA']!r}
    STRIKE_SIGMA_OFFSET = {render(params['STRIKE_SIGMA_OFFSET'])}
    VE_STATE_WEIGHTS = {render(params['VE_STATE_WEIGHTS'])}
    VE_STATE_SCALE = {render(params['VE_STATE_SCALE'])}
    VE_STATE_THRESH_UP = {params['VE_STATE_THRESH_UP']!r}
    VE_STATE_THRESH_DOWN = {params['VE_STATE_THRESH_DOWN']!r}
    OPTION_STATE_EDGE = {render(params['OPTION_STATE_EDGE'])}
    HYDRO_MODEL_SCALE = {render(params['HYDRO_MODEL_SCALE'])}
'''
    write_file(path, content)


def make_stable_candidate(path: Path, params: dict):
    content = f'''import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from {BASE_MODULE} import Trader as BaseTrader


class Trader(BaseTrader):
    """Stable candidate from reverse-split work: keep the full model but remove option-state-edge."""

    STATIC_SIGMA = {params['STATIC_SIGMA']!r}
    STRIKE_SIGMA_OFFSET = {render(params['STRIKE_SIGMA_OFFSET'])}
    VE_STATE_WEIGHTS = {render(params['VE_STATE_WEIGHTS'])}
    VE_STATE_SCALE = {render(params['VE_STATE_SCALE'])}
    VE_STATE_THRESH_UP = {params['VE_STATE_THRESH_UP']!r}
    VE_STATE_THRESH_DOWN = {params['VE_STATE_THRESH_DOWN']!r}
    OPTION_STATE_EDGE = {{}}
    HYDRO_MODEL_SCALE = {render(params['HYDRO_MODEL_SCALE'])}
'''
    write_file(path, content)


def make_research_micro(path: Path, params: dict, micro: dict):
    content = f'''import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from {BASE_MODULE} import Trader as BaseTrader


class Trader(BaseTrader):
    """Research candidate: no option-state-edge, micro-only VE state, full option sigma strip kept."""

    STATIC_SIGMA = {params['STATIC_SIGMA']!r}
    STRIKE_SIGMA_OFFSET = {render(params['STRIKE_SIGMA_OFFSET'])}
    VE_STATE_WEIGHTS = {render(micro['weights'])}
    VE_STATE_SCALE = {render(params['VE_STATE_SCALE'])}
    VE_STATE_THRESH_UP = {micro['th_up']!r}
    VE_STATE_THRESH_DOWN = {micro['th_down']!r}
    OPTION_STATE_EDGE = {{}}
    HYDRO_MODEL_SCALE = {render(params['HYDRO_MODEL_SCALE'])}
'''
    write_file(path, content)


def make_low_latency_micro(path: Path, params: dict, micro: dict):
    micro_weight = float(micro['weights']['micro_dev'])
    micro_median, micro_std = params['VE_STATE_SCALE']['micro_dev']
    content = f'''import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from {BASE_MODULE} import Trader as BaseTrader


class Trader(BaseTrader):
    """Low-latency tradable candidate: robust core only (no option-state-edge, no strip IV solve, micro-only VE state)."""

    ALL_PRODUCTS = [BaseTrader.HYDRO, BaseTrader.VE, BaseTrader.VEV_4000]
    STATIC_SIGMA = {params['STATIC_SIGMA']!r}
    OPTION_STRIP = []
    STRIKE_SIGMA_OFFSET = {{}}
    SIGMA_ALPHA = 0.0
    OPTION_STATE_EDGE = {{}}
    VE_STATE_WEIGHTS = {{'micro_dev': {micro_weight!r}}}
    VE_STATE_SCALE = {{'micro_dev': ({micro_median!r}, {micro_std!r})}}
    VE_STATE_THRESH_UP = {micro['th_up']!r}
    VE_STATE_THRESH_DOWN = {micro['th_down']!r}
    HYDRO_MODEL_SCALE = {render(params['HYDRO_MODEL_SCALE'])}

    def _trade_imbalance_now(self, trades: list[Any], depth: Optional[Any]) -> tuple[float, int, float]:
        return 0.0, 0, 0.0

    def _ve_state_score(self, ve_mid, ve_micro, ve_imb_l1, ve_imb_l3, ve_ret, ve_trade_imb):
        median, std = self.VE_STATE_SCALE['micro_dev']
        score = self.VE_STATE_WEIGHTS['micro_dev'] * ((ve_micro - median) / max(1e-6, std))
        if score >= self.VE_STATE_THRESH_UP:
            return score, 'strong_up'
        if score <= self.VE_STATE_THRESH_DOWN:
            return score, 'strong_down'
        return score, 'mixed'
'''
    write_file(path, content)


def run_exact(path: Path):
    proc = subprocess.run(
        ['python3', str(BACKTESTER), 'exact', str(path), '--all-days'],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def benchmark(path: Path, runs: int = 2):
    timings = []
    last = None
    for _ in range(runs):
        t0 = time.perf_counter()
        last = run_exact(path)
        timings.append(time.perf_counter() - t0)
    return {
        'seconds': timings,
        'median_seconds': float(median(timings)),
        'result': last,
    }


def summarize(perf: dict):
    result = perf['result']
    return {
        'median_seconds': perf['median_seconds'],
        'per_day': result['perDay'],
        'total': result['total'],
    }


def main():
    FINAL_ROOT.mkdir(parents=True, exist_ok=True)
    params, train = fit_all_days()
    micro = micro_only_variant(params, train)

    paths = {
        'reference_full_alltrain': FINAL_ROOT / 'reference_full_alltrain.py',
        'stable_no_option_edge': FINAL_ROOT / 'stable_no_option_edge.py',
        'research_micro_only': FINAL_ROOT / 'research_micro_only.py',
        'low_latency_micro_core': FINAL_ROOT / 'low_latency_micro_core.py',
    }

    make_reference_full(paths['reference_full_alltrain'], params)
    make_stable_candidate(paths['stable_no_option_edge'], params)
    make_research_micro(paths['research_micro_only'], params, micro)
    make_low_latency_micro(paths['low_latency_micro_core'], params, micro)

    benchmarks = {
        'current_g1': benchmark(BASE_TRADER),
        'stable_no_option_edge': benchmark(paths['stable_no_option_edge']),
        'research_micro_only': benchmark(paths['research_micro_only']),
        'low_latency_micro_core': benchmark(paths['low_latency_micro_core']),
    }

    payload = {
        'fit_days': ALL_DAYS,
        'fit_params': {
            **params,
            'OPTION_STATE_EDGE': {str(k): float(v) for k, v in params['OPTION_STATE_EDGE'].items()},
        },
        'micro_variant': micro,
        'files': {k: str(v) for k, v in paths.items()},
        'benchmarks': {k: summarize(v) for k, v in benchmarks.items()},
        'methodology_note': (
            'These final candidates are fitted on all three public days. '
            'Use them as deployable/in-sample engineering candidates, not as out-of-sample proof.'
        ),
        'latency_note': (
            'low_latency_micro_core removes the strip implied-vol solve, removes option-state-edge lookup, '
            'drops unused products, and reduces VE state to a single micro_dev score.'
        ),
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2))

    stable_med = payload['benchmarks']['stable_no_option_edge']['median_seconds']
    low_med = payload['benchmarks']['low_latency_micro_core']['median_seconds']
    speedup = stable_med / low_med if low_med > 0 else None

    lines = [
        '# Final candidates (cleaned + low latency)',
        '',
        '## What is in this folder',
        '- `stable_no_option_edge.py`: safest promotion candidate from reverse-split work.',
        '- `research_micro_only.py`: simpler research candidate that keeps sigma-strip calibration.',
        '- `low_latency_micro_core.py`: tradable low-latency candidate with the robust core only.',
        '- `reference_full_alltrain.py`: all-public-days fitted reference model for comparison only.',
        '- `final_candidate_build_20260425.json`: machine-readable summary + sanity results.',
        '',
        '## Fit scope',
        '- Fitted on all public days: `[0, 1, 2]`.',
        '- This is for deployment engineering / pattern extraction, not OOS validation.',
        '',
        '## Low-latency design choices',
        '- remove `OPTION_STATE_EDGE` entirely',
        '- remove strip implied-vol solve by setting `OPTION_STRIP = []` and using fixed `STATIC_SIGMA`',
        '- keep only `HYDROGEL_PACK`, `VELVETFRUIT_EXTRACT`, `VEV_4000` in the active product list',
        '- reduce VE state scoring to one normalized `micro_dev` feature',
        '- skip VE trade-imbalance scanning in the hot path',
        '',
        '## Sanity backtest (all public days, in-sample)',
    ]
    for key in ['current_g1', 'stable_no_option_edge', 'research_micro_only', 'low_latency_micro_core']:
        bench = payload['benchmarks'][key]
        sum_total = float(sum(day['total'] for day in bench['per_day']))
        mean = bench['total']['mean']
        std = bench['total']['std']
        lines.append(f"- `{key}`: sum `{sum_total:.0f}`, mean `{mean:.2f}`, std `{std:.2f}`, median runtime `{bench['median_seconds']:.4f}s`")
    if speedup is not None:
        lines.append('')
        lines.append(f"## Rough runtime effect")
        lines.append(f"- `low_latency_micro_core` vs `stable_no_option_edge`: about `{speedup:.2f}x` faster on local exact-all-days runs.")
    lines.extend([
        '',
        '## Recommendation',
        '- Promote now: `stable_no_option_edge.py`',
        '- Keep as low-latency tradable candidate: `low_latency_micro_core.py`',
        '- Keep as research comparison: `research_micro_only.py`',
        '',
        '## Caveat',
        '- Public-day results here are in-sample because the files were fitted on all available public data.',
    ])
    OUT_MD.write_text('\n'.join(lines) + '\n')

    print(json.dumps({'out_json': str(OUT_JSON), 'out_md': str(OUT_MD), 'files': len(paths)}, indent=2))


if __name__ == '__main__':
    main()
