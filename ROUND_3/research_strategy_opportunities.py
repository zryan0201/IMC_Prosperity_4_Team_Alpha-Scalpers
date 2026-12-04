import json
from pathlib import Path
import math

import numpy as np
import pandas as pd


ROOT = (Path(__file__).resolve().parent / '.')
DATA = ROOT / 'ROUND_3_Data'
OUT = ROOT / 'strategy_opportunity_research'
OUT.mkdir(parents=True, exist_ok=True)

DAYS_LEFT = {0: 8, 1: 7, 2: 6}
CORE = ['HYDROGEL_PACK', 'VELVETFRUIT_EXTRACT']
ANCHORS = {'HYDROGEL_PACK': 10000, 'VELVETFRUIT_EXTRACT': 5250}
ACTIVE_STRIKES = [5000, 5100, 5200, 5300, 5400, 5500]
ALL_STRIKES = [4000, 4500, 5000, 5100, 5200, 5300, 5400, 5500, 6000, 6500]


def load_prices() -> pd.DataFrame:
    frames = [pd.read_csv(path, sep=';') for path in sorted(DATA.glob('prices_round_3_day_*.csv'))]
    prices = pd.concat(frames, ignore_index=True)
    prices['spread'] = prices['ask_price_1'] - prices['bid_price_1']
    prices['top_depth'] = prices['bid_volume_1'].abs() + prices['ask_volume_1'].abs()
    return prices.sort_values(['day', 'product', 'timestamp']).reset_index(drop=True)


def load_trades() -> pd.DataFrame:
    frames = []
    for path in sorted(DATA.glob('trades_round_3_day_*.csv')):
        day = int(path.stem.split('_')[-1])
        frame = pd.read_csv(path, sep=';')
        frame['day'] = day
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_call(spot: float, strike: int, t: float, sigma: float) -> float:
    intrinsic = max(0.0, spot - float(strike))
    if t <= 0.0 or sigma <= 1e-12:
        return intrinsic
    spot = max(spot, 1e-9)
    root_t = math.sqrt(t)
    d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
    d2 = d1 - sigma * root_t
    return spot * norm_cdf(d1) - float(strike) * norm_cdf(d2)


def implied_vol(price: float, spot: float, strike: int, t: float) -> float:
    intrinsic = max(0.0, spot - float(strike))
    if pd.isna(price) or pd.isna(spot) or price <= intrinsic + 1e-9:
        return np.nan
    lo, hi = 1e-4, 3.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if bs_call(spot, strike, t, mid) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def regression_slope(x: pd.Series, y: pd.Series) -> float:
    mask = x.notna() & y.notna()
    if mask.sum() < 2:
        return float('nan')
    return float(np.polyfit(x[mask], y[mask], 1)[0])


def cash_signal_summary(prices: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for product in CORE:
        sub = prices.loc[prices['product'] == product].copy()
        sub['deviation'] = sub['mid_price'] - ANCHORS[product]
        for horizon in [5, 10, 20]:
            sub[f'future_{horizon}'] = sub.groupby('day')['mid_price'].shift(-horizon) - sub['mid_price']
            sample = sub[['deviation', f'future_{horizon}', 'spread']].dropna()
            gross_edge = float((-(np.sign(sample['deviation']) * sample[f'future_{horizon}'])).mean())
            half_spread = float(sample['spread'].mean() / 2.0)
            rows.append(
                {
                    'product': product,
                    'horizon': horizon,
                    'beta_future_vs_dev': regression_slope(sample['deviation'], sample[f'future_{horizon}']),
                    'gross_mean_reversion_edge': gross_edge,
                    'half_spread_cost': half_spread,
                    'gross_minus_half_spread': gross_edge - half_spread,
                }
            )
    return pd.DataFrame(rows)


def estimate_base_iv(prices: pd.DataFrame) -> float:
    wide = prices.pivot_table(index=['day', 'timestamp'], columns='product', values='mid_price').sort_index()
    ivs = []
    for (day, _timestamp), row in wide.iterrows():
        spot = row['VELVETFRUIT_EXTRACT']
        t = DAYS_LEFT[day] / 365.0
        for strike in ACTIVE_STRIKES:
            iv = implied_vol(row[f'VEV_{strike}'], spot, strike, t)
            if pd.notna(iv):
                ivs.append(iv)
    return float(pd.Series(ivs).median())


def option_residual_summary(prices: pd.DataFrame, base_iv: float) -> pd.DataFrame:
    wide = prices.pivot_table(index=['day', 'timestamp'], columns='product', values='mid_price').sort_index()
    spread_wide = prices.pivot_table(index=['day', 'timestamp'], columns='product', values='spread').sort_index()
    spot = wide['VELVETFRUIT_EXTRACT']
    rows = []
    for strike in ALL_STRIKES:
        frame_rows = []
        for (day, timestamp), spot_now in spot.items():
            t = DAYS_LEFT[day] / 365.0
            option_symbol = f'VEV_{strike}'
            option_mid = wide.loc[(day, timestamp), option_symbol]
            option_spread = spread_wide.loc[(day, timestamp), option_symbol]
            fair = bs_call(spot_now, strike, t, base_iv)
            frame_rows.append(
                {
                    'day': day,
                    'timestamp': timestamp,
                    'option_mid': option_mid,
                    'spread': option_spread,
                    'residual': option_mid - fair,
                }
            )
        frame = pd.DataFrame(frame_rows)
        rows.append(
            {
                'symbol': f'VEV_{strike}',
                'strike': strike,
                'spread_mean': frame['spread'].mean(),
                'residual_std': frame['residual'].std(),
                'residual_mean': frame['residual'].mean(),
            }
        )
    return pd.DataFrame(rows)


def passive_markout_summary(prices: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    book = prices[['day', 'product', 'timestamp', 'bid_price_1', 'ask_price_1', 'mid_price', 'spread']].rename(
        columns={'product': 'symbol', 'mid_price': 'mid'}
    )
    for horizon in [1, 5, 10, 20]:
        book[f'future_mid_{horizon}'] = book.groupby(['day', 'symbol'])['mid'].shift(-horizon)

    merged = trades.merge(book, on=['day', 'symbol', 'timestamp'], how='left')
    merged['passive_side'] = np.where(
        np.isclose(merged['price'], merged['ask_price_1']),
        'sell',
        np.where(np.isclose(merged['price'], merged['bid_price_1']), 'buy', 'unknown'),
    )
    for horizon in [1, 5, 10, 20]:
        merged[f'markout_{horizon}'] = np.where(
            merged['passive_side'] == 'buy',
            merged[f'future_mid_{horizon}'] - merged['price'],
            np.where(merged['passive_side'] == 'sell', merged['price'] - merged[f'future_mid_{horizon}'], np.nan),
        )

    rows = []
    for symbol, frame in merged.groupby('symbol'):
        known = frame.loc[frame['passive_side'] != 'unknown'].copy()
        row = {
            'symbol': symbol,
            'trade_count': int(len(frame)),
            'known_side_fraction': float(len(known) / len(frame)) if len(frame) else np.nan,
            'avg_spread_at_trade': float(known['spread'].mean()) if len(known) else np.nan,
        }
        for horizon in [1, 5, 10, 20]:
            row[f'markout_{horizon}'] = float(known[f'markout_{horizon}'].mean()) if len(known) else np.nan
            row[f'win_rate_{horizon}'] = float((known[f'markout_{horizon}'] > 0).mean()) if len(known) else np.nan
        rows.append(row)
    return pd.DataFrame(rows).sort_values('markout_10', ascending=False)


def render_markdown(base_iv: float, cash_summary: pd.DataFrame, option_summary: pd.DataFrame, passive_summary: pd.DataFrame) -> str:
    lines = ['# Strategy Opportunity Research', '']
    lines.append(f'- Estimated base IV from active option strip: **{base_iv:.4f}**')
    lines.append('')
    lines.append('## Cash directional edge vs spread')
    for row in cash_summary.itertuples(index=False):
        lines.append(
            f'- {row.product} h={row.horizon}: beta={row.beta_future_vs_dev:.4f}, gross={row.gross_mean_reversion_edge:.3f}, '
            f'half-spread={row.half_spread_cost:.3f}, net={row.gross_minus_half_spread:.3f}'
        )
    lines.append('')
    lines.append('## Passive liquidity pool by product (best-quote trade markout)')
    for row in passive_summary.itertuples(index=False):
        lines.append(
            f'- {row.symbol}: trades={row.trade_count}, spread={row.avg_spread_at_trade:.2f}, '
            f'markout10={row.markout_10:.2f}, win10={row.win_rate_10:.3f}'
        )
    lines.append('')
    lines.append('## Option cross-section snapshot')
    for row in option_summary.sort_values('spread_mean', ascending=False).itertuples(index=False):
        lines.append(
            f'- {row.symbol}: spread={row.spread_mean:.2f}, resid_std={row.residual_std:.2f}, resid_mean={row.residual_mean:.2f}'
        )
    lines.append('')
    lines.append('## Interpretation')
    lines.append('- Pure cash mean reversion exists, but it is far too small to pay crossing costs.')
    lines.append('- The biggest monetizable pool appears to be passive spread capture, not more directional prediction.')
    lines.append('- The standout underexploited products are VEV_4000 and the pinned VEV_6000/VEV_6500 strikes.')
    lines.append('- This suggests the next strategy upgrade should focus on extra-strike market making / inventory recycling, ideally delta-aware for VEV_4000.')
    return '\n'.join(lines)


def main() -> None:
    prices = load_prices()
    trades = load_trades()
    cash_summary = cash_signal_summary(prices)
    base_iv = estimate_base_iv(prices)
    option_summary = option_residual_summary(prices, base_iv)
    passive_summary = passive_markout_summary(prices, trades)

    cash_summary.to_csv(OUT / 'cash_signal_summary.csv', index=False)
    option_summary.to_csv(OUT / 'option_residual_summary.csv', index=False)
    passive_summary.to_csv(OUT / 'passive_markout_summary.csv', index=False)

    markdown = render_markdown(base_iv, cash_summary, option_summary, passive_summary)
    (OUT / 'strategy_opportunity_summary.md').write_text(markdown)

    with open(OUT / 'strategy_opportunity_summary.json', 'w') as f:
        json.dump(
            {
                'base_iv': base_iv,
                'cash_signal_summary': cash_summary.to_dict('records'),
                'option_residual_summary': option_summary.to_dict('records'),
                'passive_markout_summary': passive_summary.to_dict('records'),
            },
            f,
            indent=2,
        )

    print(json.dumps({'outdir': str(OUT), 'base_iv': round(base_iv, 6)}, indent=2))


if __name__ == '__main__':
    main()
