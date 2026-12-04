import argparse
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass
class LoadedLog:
    label: str
    path: Path
    activities: pd.DataFrame
    trades: pd.DataFrame
    orders: pd.DataFrame


def load_official_log(path: Path) -> LoadedLog:
    raw = json.load(open(path))
    activities = pd.read_csv(io.StringIO(raw['activitiesLog']), sep=';').rename(columns={'product': 'symbol'})
    trades = pd.DataFrame(raw.get('tradeHistory', []))
    if not trades.empty:
        trades['side'] = trades.apply(
            lambda r: 'buy' if r['buyer'] == 'SUBMISSION' else ('sell' if r['seller'] == 'SUBMISSION' else 'other'), axis=1
        )
        trades['signed_qty'] = trades.apply(
            lambda r: int(r['quantity']) if r['side'] == 'buy' else (-int(r['quantity']) if r['side'] == 'sell' else 0), axis=1
        )
        trades = trades.sort_values(['symbol', 'timestamp', 'price']).reset_index(drop=True)
    orders = parse_orders(raw.get('logs', []), activities)
    return LoadedLog(label=path.stem, path=path, activities=activities, trades=trades, orders=orders)


def parse_orders(raw_logs: list[dict[str, Any]], activities: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    book = activities[['timestamp', 'symbol', 'bid_price_1', 'ask_price_1']].copy()
    for entry in raw_logs:
        lambda_log = entry.get('lambdaLog')
        if not lambda_log:
            continue
        try:
            payload = json.loads(lambda_log)
        except Exception:
            continue
        if not isinstance(payload, list) or len(payload) < 2:
            continue
        state = payload[0]
        orders = payload[1]
        if not isinstance(state, list) or not state:
            continue
        timestamp = int(state[0])
        for order in orders:
            if not isinstance(order, list) or len(order) < 3:
                continue
            symbol, price, quantity = order[:3]
            qty = int(quantity)
            rows.append(
                {
                    'timestamp': timestamp,
                    'symbol': symbol,
                    'price': float(price),
                    'quantity': qty,
                    'order_side': 'buy' if qty > 0 else 'sell',
                }
            )
    if not rows:
        return pd.DataFrame(columns=['timestamp', 'symbol', 'price', 'quantity', 'order_side', 'aggressive'])
    orders = pd.DataFrame(rows)
    orders = orders.merge(book, on=['timestamp', 'symbol'], how='left')
    orders['aggressive'] = False
    orders.loc[(orders['order_side'] == 'buy') & (orders['price'] >= orders['ask_price_1']), 'aggressive'] = True
    orders.loc[(orders['order_side'] == 'sell') & (orders['price'] <= orders['bid_price_1']), 'aggressive'] = True
    return orders


def build_symbol_feature_frame(log: LoadedLog, symbol: str) -> pd.DataFrame:
    book = log.activities[log.activities['symbol'] == symbol].sort_values('timestamp').copy()
    book['book_imbalance'] = (
        book['bid_volume_1'].abs() - book['ask_volume_1'].abs()
    ) / (book['bid_volume_1'].abs() + book['ask_volume_1'].abs()).clip(lower=1)
    book['spread'] = book['ask_price_1'] - book['bid_price_1']
    book['mid_ret_1'] = book['mid_price'].diff().fillna(0.0)
    book['mid_ret_5'] = book['mid_price'].diff(5).fillna(0.0)
    book['d_bid_vol'] = book['bid_volume_1'].abs().diff().fillna(0.0)
    book['d_ask_vol'] = book['ask_volume_1'].abs().diff().fillna(0.0)
    book['queue_pressure'] = book['d_bid_vol'] - book['d_ask_vol']

    orders = log.orders[log.orders['symbol'] == symbol].copy() if not log.orders.empty else pd.DataFrame()
    if not orders.empty:
        order_agg = orders.groupby('timestamp').agg(
            order_net_qty=('quantity', 'sum'),
            order_gross_qty=('quantity', lambda s: int(s.abs().sum())),
            order_count=('quantity', 'size'),
            aggressive_count=('aggressive', 'sum'),
            aggressive_buy_qty=('quantity', lambda s: int(s[s > 0].sum())),
            aggressive_sell_qty=('quantity', lambda s: int((-s[s < 0]).sum())),
        )
        order_agg['aggressive_ratio'] = order_agg['aggressive_count'] / order_agg['order_count'].clip(lower=1)
    else:
        order_agg = pd.DataFrame(index=book['timestamp'].unique())

    trades = log.trades[log.trades['symbol'] == symbol].copy() if not log.trades.empty else pd.DataFrame()
    if not trades.empty:
        trades = trades.sort_values(['timestamp', 'price']).reset_index(drop=True)
        trades['pos_before'] = trades['signed_qty'].cumsum().shift(1).fillna(0).astype(int)
        trades['pos_after'] = trades['signed_qty'].cumsum().astype(int)
        trade_agg = trades.groupby('timestamp').agg(
            trade_net_qty=('signed_qty', 'sum'),
            trade_gross_qty=('quantity', 'sum'),
            trade_count=('quantity', 'size'),
            pos_after=('pos_after', 'last'),
            pos_before=('pos_before', 'first'),
        )
    else:
        trade_agg = pd.DataFrame(index=book['timestamp'].unique())

    feat = book.set_index('timestamp')[['mid_price', 'profit_and_loss', 'book_imbalance', 'spread', 'mid_ret_1', 'mid_ret_5', 'queue_pressure']]
    feat = feat.join(order_agg, how='left').join(trade_agg, how='left')
    feat = feat.sort_index().fillna(
        {
            'order_net_qty': 0,
            'order_gross_qty': 0,
            'order_count': 0,
            'aggressive_count': 0,
            'aggressive_buy_qty': 0,
            'aggressive_sell_qty': 0,
            'aggressive_ratio': 0.0,
            'trade_net_qty': 0,
            'trade_gross_qty': 0,
            'trade_count': 0,
        }
    )
    feat['pos_after'] = feat['pos_after'].ffill().fillna(0).astype(int)
    feat['pos_before'] = feat['pos_before'].fillna(feat['pos_after'].shift(1).fillna(0)).astype(int)
    feat['flow_5'] = feat['trade_net_qty'].rolling(5, min_periods=1).sum()
    feat['flow_15'] = feat['trade_net_qty'].rolling(15, min_periods=1).sum()
    feat['aggr_ratio_5'] = feat['aggressive_ratio'].rolling(5, min_periods=1).mean()
    feat['queue_pressure_5'] = feat['queue_pressure'].rolling(5, min_periods=1).mean()
    feat['book_imbalance_5'] = feat['book_imbalance'].rolling(5, min_periods=1).mean()
    feat['abs_pos'] = feat['pos_after'].abs()
    return feat.reset_index()


def detect_events(log_label: str, symbol: str, feat: pd.DataFrame) -> pd.DataFrame:
    if feat.empty:
        return pd.DataFrame()
    max_abs = int(feat['abs_pos'].max())
    sat_threshold = max(1, int(round(0.8 * max_abs))) if max_abs > 0 else 0
    rows: list[dict[str, Any]] = []
    last_unwind_ts = -10**9
    prev_sign = 0
    prev_flow_5 = 0.0
    prev_aggr = 0.0
    for r in feat.itertuples(index=False):
        ts = int(r.timestamp)
        sign_before = 0 if r.pos_before == 0 else (1 if r.pos_before > 0 else -1)
        sign_after = 0 if r.pos_after == 0 else (1 if r.pos_after > 0 else -1)
        reducing = abs(r.pos_after) < abs(r.pos_before)
        entered_sat = sat_threshold > 0 and abs(r.pos_before) < sat_threshold <= abs(r.pos_after)
        flip = sign_before != 0 and sign_after != 0 and sign_before != sign_after
        unwind = (
            sat_threshold > 0
            and abs(r.pos_before) >= sat_threshold
            and reducing
            and (ts - last_unwind_ts >= 800)
        )
        if entered_sat:
            rows.append(make_event_row(log_label, symbol, 'saturation_enter', r, sat_threshold, prev_flow_5, prev_aggr))
        if unwind:
            rows.append(make_event_row(log_label, symbol, 'unwind_start', r, sat_threshold, prev_flow_5, prev_aggr))
            last_unwind_ts = ts
        if flip:
            rows.append(make_event_row(log_label, symbol, 'flip', r, sat_threshold, prev_flow_5, prev_aggr))
        prev_sign = sign_after if sign_after != 0 else prev_sign
        prev_flow_5 = float(r.flow_5)
        prev_aggr = float(r.aggr_ratio_5)
    return pd.DataFrame(rows)


def make_event_row(log_label: str, symbol: str, event_type: str, r: Any, sat_threshold: int, prev_flow_5: float, prev_aggr: float) -> dict[str, Any]:
    return {
        'log': log_label,
        'symbol': symbol,
        'event_type': event_type,
        'timestamp': int(r.timestamp),
        'pos_before': int(r.pos_before),
        'pos_after': int(r.pos_after),
        'sat_threshold': int(sat_threshold),
        'book_imbalance': float(r.book_imbalance),
        'book_imbalance_5': float(r.book_imbalance_5),
        'queue_pressure': float(r.queue_pressure),
        'queue_pressure_5': float(r.queue_pressure_5),
        'mid_ret_1': float(r.mid_ret_1),
        'mid_ret_5': float(r.mid_ret_5),
        'flow_5': float(r.flow_5),
        'flow_15': float(r.flow_15),
        'flow_5_delta': float(r.flow_5 - prev_flow_5),
        'aggr_ratio_5': float(r.aggr_ratio_5),
        'aggr_ratio_5_delta': float(r.aggr_ratio_5 - prev_aggr),
        'trade_net_qty': float(r.trade_net_qty),
        'trade_count': int(r.trade_count),
        'order_net_qty': float(r.order_net_qty),
        'order_count': int(r.order_count),
        'aggressive_buy_qty': float(r.aggressive_buy_qty),
        'aggressive_sell_qty': float(r.aggressive_sell_qty),
        'spread': float(r.spread),
    }


def aggregate_patterns(events: pd.DataFrame) -> pd.DataFrame:
    if events.empty:
        return events
    grouped = events.groupby(['symbol', 'event_type']).agg(
        n=('timestamp', 'size'),
        mean_book_imbalance=('book_imbalance', 'mean'),
        mean_queue_pressure=('queue_pressure', 'mean'),
        mean_flow_5=('flow_5', 'mean'),
        mean_flow_5_delta=('flow_5_delta', 'mean'),
        mean_aggr_ratio_5=('aggr_ratio_5', 'mean'),
        mean_aggr_ratio_5_delta=('aggr_ratio_5_delta', 'mean'),
        mean_mid_ret_5=('mid_ret_5', 'mean'),
    ).reset_index()
    return grouped


def render_markdown(events: pd.DataFrame, summary: pd.DataFrame, paths: list[Path]) -> str:
    lines = ['# Flip / Unwind Trigger Research', '']
    lines.append('Logs analyzed:')
    for p in paths:
        lines.append(f'- `{p}`')
    lines.append('')
    if events.empty:
        lines.append('No events detected.')
        return '\n'.join(lines)
    for symbol in sorted(events['symbol'].unique()):
        lines.append(f'## {symbol}')
        sym = events[events['symbol'] == symbol]
        sym_sum = summary[summary['symbol'] == symbol]
        for row in sym_sum.itertuples(index=False):
            lines.append(
                f"- {row.event_type}: n={row.n}, book_imb={row.mean_book_imbalance:.3f}, queue={row.mean_queue_pressure:.2f}, "
                f"flow5={row.mean_flow_5:.2f}, d_flow5={row.mean_flow_5_delta:.2f}, aggr5={row.mean_aggr_ratio_5:.2f}, d_aggr5={row.mean_aggr_ratio_5_delta:.2f}"
            )
        lines.append('- Sample events:')
        cols = ['log', 'event_type', 'timestamp', 'pos_before', 'pos_after', 'book_imbalance', 'queue_pressure', 'flow_5', 'flow_5_delta', 'aggr_ratio_5', 'aggr_ratio_5_delta']
        for rec in sym[cols].head(8).to_dict('records'):
            lines.append(
                f"  - {rec['log']} {rec['event_type']} @ {rec['timestamp']}: pos {rec['pos_before']}->{rec['pos_after']}, "
                f"imb={rec['book_imbalance']:.3f}, queue={rec['queue_pressure']:.2f}, flow5={rec['flow_5']:.1f}, "
                f"d_flow5={rec['flow_5_delta']:.1f}, aggr5={rec['aggr_ratio_5']:.2f}, d_aggr5={rec['aggr_ratio_5_delta']:.2f}"
            )
        lines.append('')
    lines.append('## Interpretation')
    lines.append('- Look for event types whose pre-event features are consistent across both logs, not just one log.')
    lines.append('- A useful trigger should show a repeatable shift in flow, aggressiveness, or queue pressure before unwind/flip.')
    lines.append('- If the feature means stay near zero or vary a lot across logs, it is probably too weak to hard-code into trader.py.')
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('logs', nargs='+', type=Path)
    parser.add_argument('--outdir', type=Path, default=(Path(__file__).resolve().parent / 'flip_unwind_research'))
    parser.add_argument('--symbols', nargs='*', default=['HYDROGEL_PACK', 'VELVETFRUIT_EXTRACT'])
    args = parser.parse_args()

    args.outdir.mkdir(parents=True, exist_ok=True)
    loaded = [load_official_log(path) for path in args.logs]

    event_frames = []
    for log in loaded:
        for symbol in args.symbols:
            feat = build_symbol_feature_frame(log, symbol)
            events = detect_events(log.label, symbol, feat)
            if not events.empty:
                event_frames.append(events)
    all_events = pd.concat(event_frames, ignore_index=True) if event_frames else pd.DataFrame()
    summary = aggregate_patterns(all_events) if not all_events.empty else pd.DataFrame()

    if not all_events.empty:
        all_events.to_csv(args.outdir / 'flip_unwind_events.csv', index=False)
    if not summary.empty:
        summary.to_csv(args.outdir / 'flip_unwind_summary.csv', index=False)
    (args.outdir / 'flip_unwind_summary.md').write_text(render_markdown(all_events, summary, args.logs))
    with open(args.outdir / 'flip_unwind_summary.json', 'w') as f:
        json.dump(
            {
                'logs': [str(p) for p in args.logs],
                'events': all_events.to_dict('records') if not all_events.empty else [],
                'summary': summary.to_dict('records') if not summary.empty else [],
            },
            f,
            indent=2,
        )
    print(json.dumps({'outdir': str(args.outdir), 'events': len(all_events), 'summary_rows': len(summary)}, indent=2))


if __name__ == '__main__':
    main()
