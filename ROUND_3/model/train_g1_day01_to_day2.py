import json
import math
from pathlib import Path
from pprint import pformat

import numpy as np
import pandas as pd

ROOT = (Path(__file__).resolve().parent / '..')
DATA = ROOT / 'ROUND_3_Data'
RESULTS = ROOT / 'results'
MODEL = ROOT / 'model'
BASE_MODULE = 'trader_veopt_hydro_model_g1_fill_ve_hydro_long4000'
OUT_TRADER = MODEL / 'trader_veopt_hydro_model_g1_walkforward_day01.py'
OUT_JSON = MODEL / 'g1_walkforward_day01_params_20260425.json'
OUT_MD = MODEL / 'g1_walkforward_day01_train_test_20260425.md'

TRAIN_DAYS = [0, 1]
TEST_DAY = 2
RET_ALPHA = 0.30
FWD_VE = 5
FWD_OPT = 10
RIDGE_LAMBDA = 12.0
ANCHORS = {
    'HYDROGEL_PACK': 10000.0,
    'VELVETFRUIT_EXTRACT': 5250.0,
}
OPTION_STRIP = [5200, 5300, 5400]
DAY_START_TTE = {0: 8.0, 1: 7.0, 2: 6.0}
STATE_ORDER = ['strong_down', 'mixed', 'strong_up']
SPREAD_BUCKETS = ['tight', 'normal', 'wide']
TTE_BUCKETS = ['long(~8d)', 'mid(~7d)', 'short(~6d)']


def load_prices(days=None) -> pd.DataFrame:
    frames = []
    for path in sorted(DATA.glob('prices_round_3_day_*.csv')):
        day = int(path.stem.split('_')[-1])
        if days is not None and day not in days:
            continue
        frames.append(pd.read_csv(path, sep=';'))
    out = pd.concat(frames, ignore_index=True)
    return out.sort_values(['day', 'timestamp', 'product']).reset_index(drop=True)


def load_trades(days=None) -> pd.DataFrame:
    frames = []
    for path in sorted(DATA.glob('trades_round_3_day_*.csv')):
        day = int(path.stem.split('_')[-1])
        if days is not None and day not in days:
            continue
        frame = pd.read_csv(path, sep=';')
        frame['day'] = day
        frames.append(frame)
    if not frames:
        return pd.DataFrame(columns=['timestamp', 'buyer', 'seller', 'symbol', 'currency', 'price', 'quantity', 'day'])
    out = pd.concat(frames, ignore_index=True)
    return out.sort_values(['day', 'timestamp', 'symbol']).reset_index(drop=True)


def safe_float(x, default=np.nan):
    try:
        if pd.isna(x):
            return default
        return float(x)
    except Exception:
        return default


def top_level_imbalance(row: pd.Series) -> float:
    bid_v = abs(safe_float(row['bid_volume_1'], 0.0))
    ask_v = abs(safe_float(row['ask_volume_1'], 0.0))
    denom = bid_v + ask_v
    if denom <= 0.0:
        return 0.0
    return float((bid_v - ask_v) / denom)


def top3_imbalance(row: pd.Series) -> float:
    bid = 0.0
    ask = 0.0
    for level in [1, 2, 3]:
        bid += abs(safe_float(row.get(f'bid_volume_{level}', np.nan), 0.0))
        ask += abs(safe_float(row.get(f'ask_volume_{level}', np.nan), 0.0))
    total = bid + ask
    if total <= 0.0:
        return 0.0
    return float((bid - ask) / total)


def micro_dev(row: pd.Series) -> float:
    bid = safe_float(row['bid_price_1'])
    ask = safe_float(row['ask_price_1'])
    mid = safe_float(row['mid_price'])
    bid_v = abs(safe_float(row['bid_volume_1'], 0.0))
    ask_v = abs(safe_float(row['ask_volume_1'], 0.0))
    denom = bid_v + ask_v
    if np.isnan(bid) or np.isnan(ask) or np.isnan(mid) or denom <= 0.0:
        return 0.0
    micro = (ask * bid_v + bid * ask_v) / denom
    return float(micro - mid)


def t_now(day: int, timestamp: int) -> float:
    days_left = DAY_START_TTE[int(day)] - float(timestamp) / 1_000_000.0
    return max(0.0001, days_left / 365.0)


def tte_bucket(day: int) -> str:
    if int(day) == 0:
        return 'long(~8d)'
    if int(day) == 1:
        return 'mid(~7d)'
    return 'short(~6d)'


def spread_bucket(spread: float) -> str:
    if spread <= 20.0:
        return 'tight'
    if spread <= 21.0:
        return 'normal'
    return 'wide'


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_call(spot: float, strike: int, t: float, sigma: float) -> float:
    intrinsic = max(0.0, spot - float(strike))
    if t <= 0.0 or sigma <= 1e-9:
        return intrinsic
    spot = max(1.0, float(spot))
    sigma = max(1e-6, float(sigma))
    root_t = math.sqrt(t)
    d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
    d2 = d1 - sigma * root_t
    return spot * normal_cdf(d1) - float(strike) * normal_cdf(d2)


def implied_vol(price: float, spot: float, strike: int, t: float, fallback: float = 0.2333) -> float:
    if t <= 0.0:
        return fallback
    intrinsic = max(0.0, float(spot) - float(strike))
    if pd.isna(price) or pd.isna(spot) or float(price) <= intrinsic + 1e-9:
        return fallback
    lo, hi = 1e-4, 2.5
    for _ in range(40):
        mid = (lo + hi) / 2.0
        model = bs_call(float(spot), int(strike), float(t), mid)
        if model < float(price):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def build_trade_imbalance(prices: pd.DataFrame, trades: pd.DataFrame, symbol: str) -> pd.DataFrame:
    cols = ['day', 'timestamp', 'bid_price_1', 'ask_price_1', 'mid_price']
    book = prices.loc[prices['product'] == symbol, cols].copy()
    t = trades.loc[trades['symbol'] == symbol, ['day', 'timestamp', 'price', 'quantity']].copy()
    if t.empty:
        out = book[['day', 'timestamp']].copy()
        out['trade_imbalance'] = 0.0
        out['trade_count'] = 0
        out['trade_volume'] = 0.0
        return out
    merged = t.merge(book, on=['day', 'timestamp'], how='left')
    side = []
    for row in merged.itertuples(index=False):
        price = float(row.price)
        qty = abs(float(row.quantity))
        best_bid = safe_float(row.bid_price_1)
        best_ask = safe_float(row.ask_price_1)
        mid = safe_float(row.mid_price)
        sign = 0.0
        if not np.isnan(best_ask) and not np.isnan(best_bid):
            da = abs(price - best_ask)
            db = abs(price - best_bid)
            if da < db:
                sign = 1.0
            elif db < da:
                sign = -1.0
            elif not np.isnan(mid):
                sign = 1.0 if price >= mid else -1.0
        elif not np.isnan(mid):
            sign = 1.0 if price >= mid else -1.0
        side.append(sign * qty)
    merged['signed_qty'] = side
    agg = merged.groupby(['day', 'timestamp'], as_index=False).agg(
        signed_qty=('signed_qty', 'sum'),
        trade_count=('quantity', 'count'),
        trade_volume=('quantity', lambda s: float(np.abs(s).sum())),
    )
    agg['trade_imbalance'] = np.where(
        agg['trade_volume'] > 0.0,
        agg['signed_qty'] / agg['trade_volume'],
        0.0,
    )
    out = book[['day', 'timestamp']].drop_duplicates().merge(
        agg[['day', 'timestamp', 'trade_imbalance', 'trade_count', 'trade_volume']],
        on=['day', 'timestamp'],
        how='left',
    )
    out[['trade_imbalance', 'trade_count', 'trade_volume']] = out[['trade_imbalance', 'trade_count', 'trade_volume']].fillna(0.0)
    out['trade_count'] = out['trade_count'].astype(int)
    return out


def build_ve_frame(prices: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    ve = prices.loc[prices['product'] == 'VELVETFRUIT_EXTRACT'].copy()
    ve = ve.sort_values(['day', 'timestamp']).reset_index(drop=True)
    ve['imbalance_l1'] = ve.apply(top_level_imbalance, axis=1)
    ve['micro_dev'] = ve.apply(micro_dev, axis=1)
    ve['anchor_dev'] = ve['mid_price'] - ANCHORS['VELVETFRUIT_EXTRACT']
    ve['imbalance_l3'] = ve.apply(top3_imbalance, axis=1)
    ve['ret_raw'] = ve.groupby('day')['mid_price'].diff().fillna(0.0)
    ve['ret_ema'] = ve.groupby('day')['ret_raw'].transform(lambda s: s.ewm(alpha=RET_ALPHA, adjust=False).mean())
    ve_trades = build_trade_imbalance(prices, trades, 'VELVETFRUIT_EXTRACT')
    ve = ve.merge(ve_trades, on=['day', 'timestamp'], how='left')
    ve['trade_imbalance'] = ve['trade_imbalance'].fillna(0.0)
    ve['continuation_flag'] = (
        (np.sign(ve['micro_dev']) == np.sign(ve['imbalance_l1']))
        & (np.sign(ve['imbalance_l1']) == np.sign(ve['ret_ema']))
        & (np.sign(ve['ret_ema']) != 0)
    ).astype(float)
    ve['ret_1'] = ve['ret_ema']
    ve['ret_5'] = ve['ret_ema']
    ve['fwd'] = ve.groupby('day')['mid_price'].shift(-FWD_VE) - ve['mid_price']
    return ve


def build_hydro_frame(prices: pd.DataFrame) -> pd.DataFrame:
    hydro = prices.loc[prices['product'] == 'HYDROGEL_PACK'].copy()
    hydro = hydro.sort_values(['day', 'timestamp']).reset_index(drop=True)
    hydro['imbalance_l1'] = hydro.apply(top_level_imbalance, axis=1)
    hydro['micro_dev'] = hydro.apply(micro_dev, axis=1)
    hydro['anchor_dev'] = hydro['mid_price'] - ANCHORS['HYDROGEL_PACK']
    hydro['imbalance_l3'] = hydro.apply(top3_imbalance, axis=1)
    return hydro


def fit_ve_state_model(ve: pd.DataFrame):
    feature_cols = [
        'imbalance_l1',
        'micro_dev',
        'anchor_dev',
        'imbalance_l3',
        'continuation_flag',
        'ret_1',
        'ret_5',
        'trade_imbalance',
    ]
    train = ve.loc[ve['fwd'].notna(), ['day', 'timestamp', 'fwd'] + feature_cols].copy()
    med = train[feature_cols].median()
    std = train[feature_cols].std(ddof=0).replace(0.0, 1e-6)
    X = ((train[feature_cols] - med) / std).to_numpy(dtype=float)
    y = np.sign(train['fwd'].to_numpy(dtype=float))
    ridge = np.eye(X.shape[1]) * RIDGE_LAMBDA
    w = np.linalg.solve(X.T @ X + ridge, X.T @ y)
    train['score'] = X @ w
    th_down = float(train['score'].quantile(0.33))
    th_up = float(train['score'].quantile(0.67))

    def to_state(score: float) -> str:
        if score >= th_up:
            return 'strong_up'
        if score <= th_down:
            return 'strong_down'
        return 'mixed'

    train['ve_state'] = train['score'].map(to_state)

    weights = {
        'imbalance_l1': float(w[0]),
        'micro_dev': float(w[1]),
        'anchor_dev': float(w[2]),
        'imbalance_l3': float(w[3]),
        'continuation_flag': float(w[4]),
        'ret_1': float(w[5]),
        'ret_5': float(w[6]),
        'trade_imbalance_5': float(w[7]),
    }
    scale = {
        'imbalance_l1': (float(med['imbalance_l1']), float(max(std['imbalance_l1'], 1e-6))),
        'micro_dev': (float(med['micro_dev']), float(max(std['micro_dev'], 1e-6))),
        'anchor_dev': (float(med['anchor_dev']), float(max(std['anchor_dev'], 1e-6))),
        'imbalance_l3': (float(med['imbalance_l3']), float(max(std['imbalance_l3'], 1e-6))),
        'continuation_flag': (float(med['continuation_flag']), float(max(std['continuation_flag'], 1e-6))),
        'ret_1': (float(med['ret_1']), float(max(std['ret_1'], 1e-6))),
        'ret_5': (float(med['ret_5']), float(max(std['ret_5'], 1e-6))),
        'trade_imbalance_5': (float(med['trade_imbalance']), float(max(std['trade_imbalance'], 1e-6))),
    }
    score_frame = train[['day', 'timestamp', 'score', 've_state']].copy()
    return weights, scale, th_up, th_down, score_frame


def fit_strip_sigma(prices: pd.DataFrame):
    ve = prices.loc[prices['product'] == 'VELVETFRUIT_EXTRACT', ['day', 'timestamp', 'mid_price']].rename(columns={'mid_price': 've_mid'})
    wide = prices.loc[prices['product'].isin(['VELVETFRUIT_EXTRACT'] + [f'VEV_{k}' for k in OPTION_STRIP]), ['day', 'timestamp', 'product', 'mid_price']]
    wide = wide.pivot_table(index=['day', 'timestamp'], columns='product', values='mid_price').reset_index()
    offsets = {k: [] for k in OPTION_STRIP}
    base_samples = []
    for row in wide.itertuples(index=False):
        spot = safe_float(getattr(row, 'VELVETFRUIT_EXTRACT'))
        if np.isnan(spot):
            continue
        raw = {}
        tn = t_now(int(row.day), int(row.timestamp))
        for strike in OPTION_STRIP:
            mid = safe_float(getattr(row, f'VEV_{strike}'))
            iv = implied_vol(mid, spot, strike, tn)
            if 0.10 <= iv <= 0.60:
                raw[strike] = iv
        if not raw:
            continue
        base = float(np.median(list(raw.values())))
        base_samples.append(base)
        for strike, iv in raw.items():
            offsets[strike].append(float(iv - base))
    offset_out = {strike: float(np.median(vals)) if vals else 0.0 for strike, vals in offsets.items()}
    static_sigma = float(np.median(base_samples)) if base_samples else 0.2333
    return static_sigma, offset_out


def fit_option_state_edge(prices: pd.DataFrame, score_frame: pd.DataFrame, static_sigma: float, strike_offsets: dict[int, float]):
    price_cols = ['day', 'timestamp', 'product', 'mid_price', 'bid_price_1', 'ask_price_1']
    sub = prices.loc[prices['product'].isin(['VELVETFRUIT_EXTRACT', 'VEV_4000'] + [f'VEV_{k}' for k in OPTION_STRIP]), price_cols].copy()
    mids = sub.pivot_table(index=['day', 'timestamp'], columns='product', values='mid_price').reset_index()
    book_4000 = prices.loc[prices['product'] == 'VEV_4000', ['day', 'timestamp', 'bid_price_1', 'ask_price_1', 'mid_price']].copy()
    book_4000['spread'] = book_4000['ask_price_1'] - book_4000['bid_price_1']
    df = mids.merge(book_4000[['day', 'timestamp', 'spread', 'mid_price']], on=['day', 'timestamp'], how='left', suffixes=('', '_4000'))
    df = df.merge(score_frame, on=['day', 'timestamp'], how='left')
    df = df.sort_values(['day', 'timestamp']).reset_index(drop=True)
    df['future_mid_4000'] = df.groupby('day')['VEV_4000'].shift(-FWD_OPT)

    sigma_bases = []
    fairs = []
    buckets = []
    for row in df.itertuples(index=False):
        spot = safe_float(getattr(row, 'VELVETFRUIT_EXTRACT'))
        tn = t_now(int(row.day), int(row.timestamp))
        obs = []
        if not np.isnan(spot):
            for strike in OPTION_STRIP:
                mid = safe_float(getattr(row, f'VEV_{strike}'))
                raw_iv = implied_vol(mid, spot, strike, tn, fallback=static_sigma + strike_offsets.get(strike, 0.0))
                base_iv = raw_iv - strike_offsets.get(strike, 0.0)
                if 0.10 <= base_iv <= 0.60:
                    obs.append(base_iv)
        sigma_base = float(np.median(obs)) if obs else static_sigma
        sigma_bases.append(sigma_base)
        if not np.isnan(spot):
            fairs.append(bs_call(spot, 4000, tn, sigma_base))
        else:
            fairs.append(np.nan)
        buckets.append(tte_bucket(int(row.day)))
    df['sigma_base'] = sigma_bases
    df['fair_4000'] = fairs
    df['tte_bucket'] = buckets
    df['spread_bucket'] = df['spread'].fillna(999.0).map(spread_bucket)
    df['residual_edge'] = df['future_mid_4000'] - df['fair_4000']
    train = df.loc[df['residual_edge'].notna() & df['ve_state'].notna()].copy()

    def shrink_mean(frame: pd.DataFrame, group_cols):
        grouped = frame.groupby(group_cols)['residual_edge'].agg(['mean', 'count']).reset_index()
        out = {}
        for row in grouped.itertuples(index=False):
            shrink = float(row.count) / float(row.count + 30.0)
            out[tuple(getattr(row, c) for c in group_cols)] = float(np.clip(row.mean * shrink, -1.5, 1.5))
        return out

    by_full = shrink_mean(train, ['tte_bucket', 've_state', 'spread_bucket'])
    by_state_spread = shrink_mean(train, ['ve_state', 'spread_bucket'])
    by_state = shrink_mean(train, ['ve_state'])
    overall = float(np.clip(train['residual_edge'].mean() if not train.empty else 0.0, -1.5, 1.5))

    edge = {}
    for tte in TTE_BUCKETS:
        for state in STATE_ORDER:
            for sb in SPREAD_BUCKETS:
                key = (tte, state, sb)
                value = by_full.get(key)
                if value is None and tte == 'short(~6d)':
                    value = by_full.get(('mid(~7d)', state, sb))
                if value is None:
                    value = by_state_spread.get((state, sb))
                if value is None:
                    value = by_state.get((state,))
                if value is None:
                    value = overall
                edge[key] = float(value)
    return edge, train[['day', 'timestamp', 'tte_bucket', 've_state', 'spread_bucket', 'residual_edge']].copy()


def make_trader_file(params: dict):
    content = f'''import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from {BASE_MODULE} import Trader as BaseTrader


class Trader(BaseTrader):
    """Walk-forward variant: fit on days 0-1, evaluated on day 2."""

    STATIC_SIGMA = {params['STATIC_SIGMA']!r}
    STRIKE_SIGMA_OFFSET = {pformat(params['STRIKE_SIGMA_OFFSET'], width=120)}
    VE_STATE_WEIGHTS = {pformat(params['VE_STATE_WEIGHTS'], width=120)}
    VE_STATE_SCALE = {pformat(params['VE_STATE_SCALE'], width=120)}
    VE_STATE_THRESH_UP = {params['VE_STATE_THRESH_UP']!r}
    VE_STATE_THRESH_DOWN = {params['VE_STATE_THRESH_DOWN']!r}
    OPTION_STATE_EDGE = {pformat(params['OPTION_STATE_EDGE'], width=120)}
    HYDRO_MODEL_SCALE = {pformat(params['HYDRO_MODEL_SCALE'], width=120)}
'''
    OUT_TRADER.write_text(content)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    MODEL.mkdir(parents=True, exist_ok=True)
    prices = load_prices(TRAIN_DAYS)
    trades = load_trades(TRAIN_DAYS)

    ve = build_ve_frame(prices, trades)
    hydro = build_hydro_frame(prices)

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
        'TRAIN_DAYS': TRAIN_DAYS,
        'TEST_DAY': TEST_DAY,
        'STATIC_SIGMA': float(static_sigma),
        'STRIKE_SIGMA_OFFSET': {int(k): float(v) for k, v in strike_offsets.items()},
        'VE_STATE_WEIGHTS': {k: float(v) for k, v in ve_weights.items()},
        'VE_STATE_SCALE': {k: (float(v[0]), float(v[1])) for k, v in ve_scale.items()},
        'VE_STATE_THRESH_UP': float(th_up),
        'VE_STATE_THRESH_DOWN': float(th_down),
        'OPTION_STATE_EDGE': {str(k): float(v) for k, v in option_edge.items()},
        'HYDRO_MODEL_SCALE': {k: float(v) for k, v in hydro_scale.items()},
        'train_rows': {
            've': int(len(ve.loc[ve['fwd'].notna()])),
            'hydro': int(len(hydro)),
            'option_edge': int(len(option_edge_frame)),
        },
        've_state_counts': score_frame['ve_state'].value_counts().to_dict(),
    }

    make_trader_file(
        {
            'STATIC_SIGMA': float(static_sigma),
            'STRIKE_SIGMA_OFFSET': {int(k): float(v) for k, v in strike_offsets.items()},
            'VE_STATE_WEIGHTS': {k: float(v) for k, v in ve_weights.items()},
            'VE_STATE_SCALE': {k: (float(v[0]), float(v[1])) for k, v in ve_scale.items()},
            'VE_STATE_THRESH_UP': float(th_up),
            'VE_STATE_THRESH_DOWN': float(th_down),
            'OPTION_STATE_EDGE': option_edge,
            'HYDRO_MODEL_SCALE': {k: float(v) for k, v in hydro_scale.items()},
        }
    )

    with OUT_JSON.open('w') as f:
        json.dump(params, f, indent=2)

    lines = [
        '# G1 walk-forward day0-1 -> day2 parameter fit (2026-04-25)',
        '',
        f'- Train days: `{TRAIN_DAYS}`',
        f'- Test day: `{TEST_DAY}`',
        f'- Generated trader: `{OUT_TRADER}`',
        '',
        '## Learned parameters',
        f'- STATIC_SIGMA: `{static_sigma:.6f}`',
        f'- STRIKE_SIGMA_OFFSET: `{strike_offsets}`',
        f'- VE_STATE_THRESH_UP / DOWN: `{th_up:.6f}` / `{th_down:.6f}`',
        f'- HYDRO_MODEL_SCALE: `{hydro_scale}`',
        '',
        '## Train sample sizes',
        f'- VE rows with target: `{len(ve.loc[ve["fwd"].notna()])}`',
        f'- Hydro rows: `{len(hydro)}`',
        f'- Option edge rows: `{len(option_edge_frame)}`',
        '',
        '## VE state counts on train',
    ]
    for state, count in score_frame['ve_state'].value_counts().items():
        lines.append(f'- {state}: `{int(count)}`')
    OUT_MD.write_text('\n'.join(lines) + '\n')

    print(json.dumps({'out_trader': str(OUT_TRADER), 'out_json': str(OUT_JSON), 'static_sigma': round(static_sigma, 6)}, indent=2))


if __name__ == '__main__':
    main()
