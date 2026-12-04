import json
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

ROOT = (Path(__file__).resolve().parent / '.')
DATA = ROOT / 'ROUND_3_Data'
OUT = ROOT / 'factor_research_public'
OUT.mkdir(parents=True, exist_ok=True)

ANCHORS = {
    'HYDROGEL_PACK': 10000.0,
    'VELVETFRUIT_EXTRACT': 5250.0,
}
PRODUCTS = ['HYDROGEL_PACK', 'VELVETFRUIT_EXTRACT', 'VEV_4000']
HORIZONS = [1, 5, 10, 20]


def load_prices() -> pd.DataFrame:
    frames = [pd.read_csv(path, sep=';') for path in sorted(DATA.glob('prices_round_3_day_*.csv'))]
    prices = pd.concat(frames, ignore_index=True)
    prices = prices.sort_values(['day', 'timestamp', 'product']).reset_index(drop=True)
    prices['spread'] = prices['ask_price_1'] - prices['bid_price_1']
    prices['depth1'] = prices['bid_volume_1'].abs() + prices['ask_volume_1'].abs()
    denom = (prices['bid_volume_1'].abs() + prices['ask_volume_1'].abs()).replace(0, np.nan)
    prices['imbalance'] = (prices['bid_volume_1'].abs() - prices['ask_volume_1'].abs()) / denom
    prices['microprice'] = (
        prices['ask_price_1'] * prices['bid_volume_1'].abs() + prices['bid_price_1'] * prices['ask_volume_1'].abs()
    ) / denom
    prices['micro_dev'] = prices['microprice'] - prices['mid_price']
    return prices


def build_base_features(prices: pd.DataFrame, product: str) -> pd.DataFrame:
    sub = prices.loc[prices['product'] == product].sort_values(['day', 'timestamp']).copy()
    sub['ret_1'] = sub.groupby('day')['mid_price'].diff()
    sub['ret_5'] = sub.groupby('day')['mid_price'].diff(5)
    sub['queue_pressure'] = sub.groupby('day')['bid_volume_1'].diff().fillna(0).abs() - sub.groupby('day')['ask_volume_1'].diff().fillna(0).abs()
    sub['queue_pressure_norm'] = sub['queue_pressure'] / sub['depth1'].replace(0, np.nan)
    sub['spread_z'] = sub.groupby('day')['spread'].transform(lambda x: (x - x.mean()) / (x.std() if x.std() > 0 else 1.0))
    sub['depth_z'] = sub.groupby('day')['depth1'].transform(lambda x: (x - x.mean()) / (x.std() if x.std() > 0 else 1.0))
    if product in ANCHORS:
        sub['value_dev'] = sub['mid_price'] - ANCHORS[product]
    else:
        ve = prices.loc[prices['product'] == 'VELVETFRUIT_EXTRACT'].sort_values(['day', 'timestamp']).copy()
        ve['ret_1'] = ve.groupby('day')['mid_price'].diff()
        ve['ret_5'] = ve.groupby('day')['mid_price'].diff(5)
        ve = ve[['day', 'timestamp', 'mid_price', 'imbalance', 'micro_dev', 'ret_1', 'ret_5']].rename(
            columns={
                'mid_price': 've_mid',
                'imbalance': 've_imbalance',
                'micro_dev': 've_micro_dev',
                'ret_1': 've_ret_1',
                'ret_5': 've_ret_5',
            }
        )
        sub = sub.merge(ve, on=['day', 'timestamp'], how='left')
        sub['value_dev'] = sub['mid_price'] - (sub['ve_mid'] - 4000.0)
    for horizon in HORIZONS:
        sub[f'fwd_{horizon}'] = sub.groupby('day')['mid_price'].shift(-horizon) - sub['mid_price']
    return sub


def candidate_factor_columns(product: str) -> list[str]:
    base = ['value_dev', 'imbalance', 'micro_dev', 'ret_1', 'ret_5', 'queue_pressure_norm', 'spread_z', 'depth_z']
    if product == 'VEV_4000':
        base += ['ve_imbalance', 've_micro_dev', 've_ret_1', 've_ret_5']
    return base


def spearman_ic(x: pd.Series, y: pd.Series) -> float:
    aligned = pd.concat([x, y], axis=1).dropna()
    if len(aligned) < 20:
        return np.nan
    return float(aligned.iloc[:, 0].corr(aligned.iloc[:, 1], method='spearman'))


def directional_edge(signal: pd.Series, forward_move: pd.Series) -> float:
    aligned = pd.concat([signal, forward_move], axis=1).dropna()
    if len(aligned) < 20:
        return np.nan
    return float((np.sign(aligned.iloc[:, 0]) * aligned.iloc[:, 1]).mean())


def loo_sign_consistency(frame: pd.DataFrame, factor: str, horizon: int) -> dict:
    fwd = f'fwd_{horizon}'
    rows = []
    for test_day in sorted(frame['day'].unique()):
        train = frame.loc[frame['day'] != test_day, [factor, fwd]].dropna()
        test = frame.loc[frame['day'] == test_day, [factor, fwd, 'spread']].dropna()
        if len(train) < 20 or len(test) < 20:
            continue
        train_ic = spearman_ic(train[factor], train[fwd])
        sign = 1.0 if train_ic >= 0 else -1.0
        gross = float((sign * np.sign(test[factor]) * test[fwd]).mean())
        net = gross - float(test['spread'].mean() / 2.0)
        test_ic = spearman_ic(test[factor], test[fwd])
        rows.append({'test_day': int(test_day), 'train_ic': train_ic, 'test_ic': test_ic, 'gross': gross, 'net': net})
    if not rows:
        return {'folds': 0, 'oos_ic_mean': np.nan, 'oos_net_mean': np.nan, 'same_sign_folds': 0}
    out = pd.DataFrame(rows)
    same_sign = int(((np.sign(out['train_ic']) == np.sign(out['test_ic'])) | (out['test_ic'] == 0)).sum())
    return {
        'folds': int(len(out)),
        'oos_ic_mean': float(out['test_ic'].mean()),
        'oos_net_mean': float(out['net'].mean()),
        'same_sign_folds': same_sign,
    }


def analyze_product(frame: pd.DataFrame, product: str) -> pd.DataFrame:
    rows = []
    for factor in candidate_factor_columns(product):
        for horizon in HORIZONS:
            fwd = f'fwd_{horizon}'
            sample = frame[[factor, fwd, 'spread', 'day']].dropna()
            if len(sample) < 50:
                continue
            day_ics = []
            for day, day_frame in sample.groupby('day'):
                ic = spearman_ic(day_frame[factor], day_frame[fwd])
                if pd.notna(ic):
                    day_ics.append(ic)
            if len(day_ics) < 2:
                continue
            ic_mean = float(np.mean(day_ics))
            ic_std = float(np.std(day_ics, ddof=1)) if len(day_ics) > 1 else np.nan
            t_stat = float(ic_mean / (ic_std / np.sqrt(len(day_ics)))) if ic_std and ic_std > 1e-9 else np.nan
            gross = directional_edge(sample[factor], sample[fwd])
            net = gross - float(sample['spread'].mean() / 2.0)
            loo = loo_sign_consistency(frame[['day', factor, fwd, 'spread']].copy(), factor, horizon)
            rows.append(
                {
                    'product': product,
                    'factor': factor,
                    'horizon': horizon,
                    'n_obs': int(len(sample)),
                    'ic_mean': ic_mean,
                    'ic_std': ic_std,
                    't_stat_days': t_stat,
                    'gross_edge': gross,
                    'net_after_halfspread': net,
                    'oos_ic_mean': loo['oos_ic_mean'],
                    'oos_net_mean': loo['oos_net_mean'],
                    'same_sign_folds': loo['same_sign_folds'],
                    'folds': loo['folds'],
                }
            )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out['robust_flag'] = (
        (out['folds'] >= 3)
        & (out['same_sign_folds'] == out['folds'])
        & (out['ic_mean'].abs() >= 0.03)
        & (out['oos_ic_mean'].abs() >= 0.02)
    )
    return out.sort_values(['robust_flag', 'oos_ic_mean', 'ic_mean'], ascending=[False, False, False])


def passive_markout_factor_research(prices: pd.DataFrame) -> pd.DataFrame:
    trade_frames = []
    for path in sorted(DATA.glob('trades_round_3_day_*.csv')):
        day = int(path.stem.split('_')[-1])
        frame = pd.read_csv(path, sep=';')
        frame['day'] = day
        trade_frames.append(frame)
    trades = pd.concat(trade_frames, ignore_index=True)

    ve = prices.loc[prices['product'] == 'VELVETFRUIT_EXTRACT', ['day', 'timestamp', 'mid_price']].rename(columns={'mid_price': 've_mid'})
    p4000 = prices.loc[prices['product'] == 'VEV_4000'].merge(ve, on=['day', 'timestamp'], how='left')
    p4000['value_dev'] = p4000['mid_price'] - (p4000['ve_mid'] - 4000.0)

    book = prices[['day', 'timestamp', 'product', 'bid_price_1', 'ask_price_1', 'mid_price', 'imbalance', 'micro_dev', 'spread']].rename(columns={'product': 'symbol'})
    book['ret_1'] = book.groupby(['day', 'symbol'])['mid_price'].diff()
    book['fmid_10'] = book.groupby(['day', 'symbol'])['mid_price'].shift(-10)
    book = book.merge(p4000[['day', 'timestamp', 'value_dev']], on=['day', 'timestamp'], how='left')

    merged = trades.merge(book, on=['day', 'symbol', 'timestamp'], how='left')
    merged['maker_side'] = np.where(
        np.isclose(merged['price'], merged['bid_price_1']),
        1.0,
        np.where(np.isclose(merged['price'], merged['ask_price_1']), -1.0, np.nan),
    )
    merged['markout_10'] = np.where(
        merged['maker_side'] == 1.0,
        merged['fmid_10'] - merged['price'],
        np.where(merged['maker_side'] == -1.0, merged['price'] - merged['fmid_10'], np.nan),
    )

    rows = []
    for symbol in PRODUCTS:
        frame = merged.loc[(merged['symbol'] == symbol) & merged['maker_side'].notna()].copy()
        if symbol in ANCHORS:
            frame['value_dev'] = frame['mid_price'] - ANCHORS[symbol]
        for factor in ['imbalance', 'micro_dev', 'value_dev', 'ret_1']:
            frame[f'side_{factor}'] = frame['maker_side'] * frame[factor]
            sample = frame[[f'side_{factor}', 'markout_10']].dropna()
            if len(sample) < 30:
                continue
            q75 = sample[f'side_{factor}'].quantile(0.75)
            q25 = sample[f'side_{factor}'].quantile(0.25)
            top = sample.loc[sample[f'side_{factor}'] >= q75, 'markout_10']
            bot = sample.loc[sample[f'side_{factor}'] <= q25, 'markout_10']
            rows.append(
                {
                    'product': symbol,
                    'factor': f'side_{factor}',
                    'n_obs': int(len(sample)),
                    'spearman_ic': float(sample[f'side_{factor}'].corr(sample['markout_10'], method='spearman')),
                    'top_quartile_markout10': float(top.mean()),
                    'bottom_quartile_markout10': float(bot.mean()),
                    'quartile_delta': float(top.mean() - bot.mean()),
                }
            )
    return pd.DataFrame(rows).sort_values(['product', 'spearman_ic'], ascending=[True, False])


def render_markdown(results: pd.DataFrame, passive_results: pd.DataFrame) -> str:
    lines = ['# Public-Data Predictive Factor Research', '']
    lines.append('Method:')
    lines.append('- only Round 3 public prices')
    lines.append('- per-day IC, not single pooled correlation only')
    lines.append('- leave-one-day-out sign check')
    lines.append('- half-spread sanity check for crossing')
    lines.append('')
    for product in PRODUCTS:
        lines.append(f'## {product}')
        sub = results.loc[results['product'] == product].copy()
        if sub.empty:
            lines.append('- no usable results')
            lines.append('')
            continue
        top = sub.sort_values(['robust_flag', 'oos_ic_mean', 'ic_mean'], ascending=[False, False, False]).head(8)
        for row in top.itertuples(index=False):
            lines.append(
                f"- {row.factor} h={row.horizon}: IC={row.ic_mean:.4f}, t_day={row.t_stat_days:.2f}, "
                f"OOS_IC={row.oos_ic_mean:.4f}, sign_folds={row.same_sign_folds}/{row.folds}, "
                f"gross={row.gross_edge:.3f}, net={row.net_after_halfspread:.3f}, robust={bool(row.robust_flag)}"
            )
        robust = sub.loc[sub['robust_flag']].head(5)
        if robust.empty:
            lines.append('- Robust verdict: no directional factor clearly survives the robustness bar yet.')
        else:
            lines.append('- Robust candidates:')
            for row in robust.itertuples(index=False):
                lines.append(f"  - {row.factor} h={row.horizon} (IC={row.ic_mean:.4f}, OOS_IC={row.oos_ic_mean:.4f})")
        psub = passive_results.loc[passive_results['product'] == product].head(4)
        if not psub.empty:
            lines.append('- Passive markout factors (for quote skew / quote suppression):')
            for row in psub.itertuples(index=False):
                lines.append(
                    f"  - {row.factor}: IC={row.spearman_ic:.4f}, topQ={row.top_quartile_markout10:.3f}, "
                    f"botQ={row.bottom_quartile_markout10:.3f}, delta={row.quartile_delta:.3f}"
                )
        lines.append('')
    lines.append('## Reading guide')
    lines.append('- IC tells you rank predictiveness, not tradability.')
    lines.append('- net<0 after half-spread means the factor may still help quote skew, but should not be crossed aggressively.')
    lines.append('- Passive markout factors are more actionable for market making than directional crossing factors.')
    lines.append('- With only 3 public days, anything not stable across all day folds should be treated as suspect.')
    return '\n'.join(lines)


def main() -> None:
    prices = load_prices()
    frames = {product: build_base_features(prices, product) for product in PRODUCTS}
    all_results = pd.concat([analyze_product(frame, product) for product, frame in frames.items()], ignore_index=True)
    passive_results = passive_markout_factor_research(prices)
    all_results.to_csv(OUT / 'predictive_factor_results.csv', index=False)
    passive_results.to_csv(OUT / 'passive_markout_factor_results.csv', index=False)
    markdown = render_markdown(all_results, passive_results)
    (OUT / 'predictive_factor_summary.md').write_text(markdown)
    with open(OUT / 'predictive_factor_summary.json', 'w') as f:
        json.dump(
            {
                'directional_factors': all_results.to_dict('records'),
                'passive_markout_factors': passive_results.to_dict('records'),
            },
            f,
            indent=2,
        )
    print(json.dumps({'outdir': str(OUT), 'rows': int(len(all_results)), 'passive_rows': int(len(passive_results))}, indent=2))


if __name__ == '__main__':
    main()
