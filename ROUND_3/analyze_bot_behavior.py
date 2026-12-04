import argparse
import io
import json
from pathlib import Path
from typing import Any

import pandas as pd


def load_official_log(path: Path) -> dict[str, Any]:
    with path.open() as f:
        return json.load(f)


def parse_activities(raw: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(raw), sep=';')
    df = df.rename(columns={'product': 'symbol'})
    return df


def parse_trades(trade_history: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(trade_history).copy()
    if df.empty:
        return df
    df['side'] = df.apply(
        lambda r: 'buy' if r['buyer'] == 'SUBMISSION' else ('sell' if r['seller'] == 'SUBMISSION' else 'other'),
        axis=1,
    )
    df['signed_qty'] = df.apply(
        lambda r: int(r['quantity']) if r['side'] == 'buy' else (-int(r['quantity']) if r['side'] == 'sell' else 0),
        axis=1,
    )
    return df.sort_values(['symbol', 'timestamp', 'price']).reset_index(drop=True)


def parse_lambda_logs(raw_logs: list[dict[str, Any]]) -> tuple[pd.DataFrame, pd.DataFrame]:
    order_rows: list[dict[str, Any]] = []
    state_rows: list[dict[str, Any]] = []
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
        trader_log = payload[4] if len(payload) > 4 else ''
        timestamp = int(state[0])
        positions = state[6] if len(state) > 6 and isinstance(state[6], dict) else {}
        state_rows.append({
            'timestamp': timestamp,
            'positions': positions,
            'trader_log': trader_log,
        })
        for order in orders:
            if not isinstance(order, list) or len(order) < 3:
                continue
            symbol, price, quantity = order[:3]
            order_rows.append(
                {
                    'timestamp': timestamp,
                    'symbol': symbol,
                    'price': float(price),
                    'quantity': int(quantity),
                    'order_side': 'buy' if int(quantity) > 0 else 'sell',
                }
            )
    return pd.DataFrame(order_rows), pd.DataFrame(state_rows)


def build_book_snapshot(activities: pd.DataFrame) -> pd.DataFrame:
    cols = ['timestamp', 'symbol', 'bid_price_1', 'ask_price_1', 'mid_price', 'profit_and_loss']
    snap = activities[cols].copy()
    snap['spread'] = snap['ask_price_1'] - snap['bid_price_1']
    return snap


def classify_orders(orders: pd.DataFrame, book: pd.DataFrame) -> pd.DataFrame:
    if orders.empty:
        return orders
    merged = orders.merge(book, on=['timestamp', 'symbol'], how='left')
    merged['aggressive'] = False
    merged.loc[(merged['order_side'] == 'buy') & (merged['price'] >= merged['ask_price_1']), 'aggressive'] = True
    merged.loc[(merged['order_side'] == 'sell') & (merged['price'] <= merged['bid_price_1']), 'aggressive'] = True
    merged['passive'] = ~merged['aggressive']
    return merged


def compute_position_path(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return trades
    out = trades.copy()
    out['position_after'] = out.groupby('symbol')['signed_qty'].cumsum()
    return out


def product_summary(symbol: str, trades: pd.DataFrame, orders: pd.DataFrame, activities: pd.DataFrame) -> dict[str, Any]:
    product_trades = trades[trades['symbol'] == symbol].copy()
    product_orders = orders[orders['symbol'] == symbol].copy()
    product_acts = activities[activities['symbol'] == symbol].copy().sort_values('timestamp')

    summary: dict[str, Any] = {
        'symbol': symbol,
        'trade_count': int(len(product_trades)),
        'order_count': int(len(product_orders)),
        'final_pnl': float(product_acts['profit_and_loss'].iloc[-1]) if not product_acts.empty else 0.0,
    }

    if product_trades.empty:
        summary['note'] = 'no submission trades'
        return summary

    product_trades = product_trades.sort_values(['timestamp', 'price']).reset_index(drop=True)
    product_trades['position_after'] = product_trades['signed_qty'].cumsum()
    product_trades['abs_position'] = product_trades['position_after'].abs()
    max_abs_pos = int(product_trades['abs_position'].max())
    summary.update(
        {
            'buy_trades': int((product_trades['side'] == 'buy').sum()),
            'sell_trades': int((product_trades['side'] == 'sell').sum()),
            'buy_qty': int(product_trades.loc[product_trades['side'] == 'buy', 'quantity'].sum()),
            'sell_qty': int(product_trades.loc[product_trades['side'] == 'sell', 'quantity'].sum()),
            'final_position_from_trades': int(product_trades['position_after'].iloc[-1]),
            'max_abs_position_from_trades': max_abs_pos,
        }
    )

    if max_abs_pos > 0:
        sat_cut = 0.85 * max_abs_pos
        sat_rows = product_trades[product_trades['abs_position'] >= sat_cut]
        summary['saturation_events'] = int(len(sat_rows))
        summary['first_saturation_timestamp'] = int(sat_rows['timestamp'].iloc[0]) if not sat_rows.empty else None
    else:
        summary['saturation_events'] = 0
        summary['first_saturation_timestamp'] = None

    sign_turns = product_trades.loc[
        product_trades['position_after'].apply(lambda x: 0 if x == 0 else (1 if x > 0 else -1)).ne(
            product_trades['position_after'].shift(1).fillna(0).apply(lambda x: 0 if x == 0 else (1 if x > 0 else -1))
        ),
        ['timestamp', 'position_after'],
    ]
    summary['position_sign_turns'] = [
        {'timestamp': int(r.timestamp), 'position_after': int(r.position_after)} for r in sign_turns.itertuples(index=False)
    ]

    buckets = pd.IntervalIndex.from_breaks(list(range(0, 100001, 10000)), closed='left')
    bucketed = product_trades.groupby(pd.cut(product_trades['timestamp'], buckets), observed=False).agg(
        net_signed_qty=('signed_qty', 'sum'),
        gross_qty=('quantity', 'sum'),
        trade_count=('quantity', 'size'),
    )
    phases = []
    for bucket, row in bucketed.iterrows():
        if int(row.trade_count) == 0:
            continue
        phase = 'neutral'
        if row.net_signed_qty > 0:
            phase = 'accumulate_long'
        elif row.net_signed_qty < 0:
            phase = 'accumulate_short'
        phases.append(
            {
                'window': f'{int(bucket.left)}-{int(bucket.right)}',
                'phase': phase,
                'net_signed_qty': int(row.net_signed_qty),
                'gross_qty': int(row.gross_qty),
                'trade_count': int(row.trade_count),
            }
        )
    summary['flow_windows'] = phases

    if not product_orders.empty:
        summary['aggressive_order_ratio'] = float(product_orders['aggressive'].mean())
        summary['aggressive_buy_count'] = int(((product_orders['order_side'] == 'buy') & product_orders['aggressive']).sum())
        summary['aggressive_sell_count'] = int(((product_orders['order_side'] == 'sell') & product_orders['aggressive']).sum())
        summary['passive_buy_count'] = int(((product_orders['order_side'] == 'buy') & product_orders['passive']).sum())
        summary['passive_sell_count'] = int(((product_orders['order_side'] == 'sell') & product_orders['passive']).sum())

        order_windows = product_orders.groupby(pd.cut(product_orders['timestamp'], buckets), observed=False).agg(
            aggressive_ratio=('aggressive', 'mean'),
            buy_orders=('quantity', lambda s: int((s > 0).sum())),
            sell_orders=('quantity', lambda s: int((s < 0).sum())),
        )
        summary['order_windows'] = [
            {
                'window': f'{int(bucket.left)}-{int(bucket.right)}',
                'aggressive_ratio': float(row.aggressive_ratio) if pd.notna(row.aggressive_ratio) else 0.0,
                'buy_orders': int(row.buy_orders),
                'sell_orders': int(row.sell_orders),
            }
            for bucket, row in order_windows.iterrows()
            if int(row.buy_orders) + int(row.sell_orders) > 0
        ]

    return summary


def infer_patterns(summary: dict[str, Any]) -> list[str]:
    notes: list[str] = []
    if summary.get('trade_count', 0) == 0:
        return notes
    if summary.get('saturation_events', 0) > 0:
        notes.append('frequently trades near its own observed inventory extreme')
    turns = summary.get('position_sign_turns', [])
    if len(turns) <= 2:
        notes.append('holds directional inventory for long stretches before flipping')
    if summary.get('aggressive_order_ratio', 0.0) < 0.2:
        notes.append('mostly uses passive quotes rather than constant crossing')
    elif summary.get('aggressive_order_ratio', 0.0) > 0.5:
        notes.append('leans heavily on aggressive orders when repositioning')
    flow_windows = summary.get('flow_windows', [])
    if flow_windows:
        dominant = max(flow_windows, key=lambda x: abs(x['net_signed_qty']))
        notes.append(f"largest inventory build happens in window {dominant['window']} with phase {dominant['phase']}")
    return notes


def render_markdown(all_summaries: list[dict[str, Any]], out_json: Path) -> str:
    lines = ['# 393621 Behavior Analysis', '', f'Source summary: `{out_json.name}`', '']
    for summary in all_summaries:
        lines.append(f"## {summary['symbol']}")
        lines.append(f"- Trades: {summary.get('trade_count', 0)} | Orders: {summary.get('order_count', 0)} | Final PnL: {summary.get('final_pnl', 0.0):.2f}")
        if 'note' in summary:
            lines.append(f"- Note: {summary['note']}")
            lines.append('')
            continue
        lines.append(
            f"- Position: final {summary.get('final_position_from_trades')} | max abs {summary.get('max_abs_position_from_trades')} | saturation events {summary.get('saturation_events')}"
        )
        lines.append(
            f"- Trade mix: buys {summary.get('buy_qty')} / sells {summary.get('sell_qty')} | aggressive order ratio {summary.get('aggressive_order_ratio', 0.0):.2f}"
        )
        patterns = infer_patterns(summary)
        if patterns:
            lines.append('- Patterns:')
            for pattern in patterns:
                lines.append(f'  - {pattern}')
        turns = summary.get('position_sign_turns', [])
        if turns:
            lines.append('- Position sign turns:')
            for turn in turns[:8]:
                lines.append(f"  - t={turn['timestamp']}: pos->{turn['position_after']}")
        windows = summary.get('flow_windows', [])
        if windows:
            lines.append('- Flow windows:')
            for window in windows[:8]:
                lines.append(
                    f"  - {window['window']}: {window['phase']} net={window['net_signed_qty']} gross={window['gross_qty']} trades={window['trade_count']}"
                )
        lines.append('')
    lines.append('## Strategy implications')
    lines.append('- Treat HYDRO and VE as stateful directional opponents, not pure market makers.')
    lines.append('- Detect saturation + flow slowdown to anticipate flips/unwinds.')
    lines.append('- On strong one-sided windows, stop offering the adverse side and wait for reversal evidence.')
    lines.append('- Option chain activity is sparse enough that a separate surface-RV layer may still be underexploited.')
    lines.append('')
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('official_log', type=Path)
    parser.add_argument('--outdir', type=Path, default=None)
    args = parser.parse_args()

    raw = load_official_log(args.official_log)
    outdir = args.outdir or args.official_log.parent / 'behavior_analysis_393621'
    outdir.mkdir(parents=True, exist_ok=True)

    activities = parse_activities(raw['activitiesLog'])
    trades = compute_position_path(parse_trades(raw['tradeHistory']))
    orders, states = parse_lambda_logs(raw.get('logs', []))
    book = build_book_snapshot(activities)
    orders = classify_orders(orders, book) if not orders.empty else orders

    symbols = sorted(set(activities['symbol']).union(set(trades['symbol']) if not trades.empty else set()))
    summaries = [product_summary(symbol, trades, orders, activities) for symbol in symbols]

    out_json = outdir / 'behavior_summary.json'
    out_md = outdir / 'behavior_summary.md'
    out_orders = outdir / 'orders_classified.csv'
    out_trades = outdir / 'trades_enriched.csv'

    with out_json.open('w') as f:
        json.dump({'source': str(args.official_log), 'products': summaries}, f, indent=2)
    out_md.write_text(render_markdown(summaries, out_json))
    if not orders.empty:
        orders.to_csv(out_orders, index=False)
    if not trades.empty:
        trades.to_csv(out_trades, index=False)

    print(json.dumps({'outdir': str(outdir), 'products': summaries}, indent=2))


if __name__ == '__main__':
    main()
