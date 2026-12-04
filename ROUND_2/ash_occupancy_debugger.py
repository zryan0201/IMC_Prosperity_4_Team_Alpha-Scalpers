from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import statistics
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Deque, Dict, Iterable, List, Optional, Tuple


PRODUCT = "ASH_COATED_OSMIUM"
DAY_TOKENS = (-2, -1, 0)
ROOT = (Path(__file__).resolve().parent / '..')
ROUND1_DATA = ROOT / "ROUND_1" / "ROUND1 Data Set"


@dataclass
class QuoteSnapshot:
    timestamp: int
    fair_value: float
    best_bid: Optional[int]
    best_ask: Optional[int]
    our_best_bid: Optional[int]
    our_best_ask: Optional[int]
    our_buy_orders: List[Tuple[int, int]]
    our_sell_orders: List[Tuple[int, int]]


def load_trader_module(strategy_path: Path):
    spec = importlib.util.spec_from_file_location(strategy_path.stem, strategy_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {strategy_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_trade_objects(trades: Iterable[dict]) -> Dict[str, List[object]]:
    grouped: Dict[str, List[object]] = defaultdict(list)
    for trade in trades:
        grouped[trade["symbol"]].append(
            SimpleNamespace(
                symbol=trade["symbol"],
                price=int(float(trade["price"])),
                quantity=int(float(trade["quantity"])),
                buyer=trade["buyer"],
                seller=trade["seller"],
                timestamp=int(trade["timestamp"]),
            )
        )
    return grouped


def build_order_depth(order_depth_cls, rows_by_ts: Dict[int, Dict[str, dict]]) -> Dict[int, Dict[str, object]]:
    result: Dict[int, Dict[str, object]] = {}
    for ts, product_rows in rows_by_ts.items():
        order_depths: Dict[str, object] = {}
        for product, row in product_rows.items():
            buy_orders: Dict[int, int] = {}
            sell_orders: Dict[int, int] = {}
            for level in (1, 2, 3):
                bid_price = row.get(f"bid_price_{level}", "").strip()
                bid_volume = row.get(f"bid_volume_{level}", "").strip()
                ask_price = row.get(f"ask_price_{level}", "").strip()
                ask_volume = row.get(f"ask_volume_{level}", "").strip()
                if bid_price:
                    buy_orders[int(float(bid_price))] = int(float(bid_volume))
                if ask_price:
                    sell_orders[int(float(ask_price))] = -int(float(ask_volume))
            order_depths[product] = order_depth_cls(buy_orders, sell_orders)
        result[ts] = order_depths
    return result


def group_rows_by_timestamp(rows: Iterable[dict[str, str]]) -> Dict[int, Dict[str, dict[str, str]]]:
    grouped: Dict[int, Dict[str, dict[str, str]]] = defaultdict(dict)
    for row in rows:
        grouped[int(row["timestamp"])][row["product"]] = row
    return grouped


def group_trades_by_timestamp(trades: Iterable[dict]) -> Dict[int, List[dict]]:
    grouped: Dict[int, List[dict]] = defaultdict(list)
    for trade in trades:
        grouped[int(trade["timestamp"])].append(trade)
    return grouped


def load_day_rows(day: int) -> Tuple[List[dict[str, str]], List[dict]]:
    prices_path = ROUND1_DATA / f"prices_round_1_day_{day}.csv"
    trades_path = ROUND1_DATA / f"trades_round_1_day_{day}.csv"
    with prices_path.open() as file:
        rows = list(csv.DictReader(file, delimiter=";"))
    with trades_path.open() as file:
        trades = list(csv.DictReader(file, delimiter=";"))
    normalized_trades: List[dict] = []
    for trade in trades:
        normalized_trades.append(
            {
                "timestamp": int(trade["timestamp"]),
                "buyer": trade.get("buyer", ""),
                "seller": trade.get("seller", ""),
                "symbol": trade["symbol"],
                "price": int(float(trade["price"])),
                "quantity": int(float(trade["quantity"])),
            }
        )
    return rows, normalized_trades


def replay_day(strategy_path: Path, day: int) -> Tuple[List[QuoteSnapshot], List[dict]]:
    module = load_trader_module(strategy_path)
    Trader = module.Trader
    TradingState = module.TradingState

    rows, trades = load_day_rows(day)
    rows_by_ts = group_rows_by_timestamp(rows)
    trades_by_ts = group_trades_by_timestamp(trades)
    order_depths_by_ts = build_order_depth(module.OrderDepth, rows_by_ts)

    trader = Trader()
    trader_data = ""
    positions: Dict[str, int] = defaultdict(int)
    timestamps = sorted(rows_by_ts)
    trades_sorted = sorted(trades, key=lambda row: (int(row["timestamp"]), 0 if row["buyer"] == "SUBMISSION" else 1))
    trade_pointer = 0
    snapshots: List[QuoteSnapshot] = []

    for ts in timestamps:
        while trade_pointer < len(trades_sorted) and int(trades_sorted[trade_pointer]["timestamp"]) < ts:
            trade = trades_sorted[trade_pointer]
            qty = int(trade["quantity"])
            if trade["buyer"] == "SUBMISSION":
                positions[trade["symbol"]] += qty
            if trade["seller"] == "SUBMISSION":
                positions[trade["symbol"]] -= qty
            trade_pointer += 1

        current_trades = trades_by_ts.get(ts, [])
        state = TradingState(
            traderData=trader_data,
            timestamp=ts,
            listings={},
            order_depths=order_depths_by_ts[ts],
            own_trades=make_trade_objects([trade for trade in current_trades if trade["buyer"] == "SUBMISSION" or trade["seller"] == "SUBMISSION"]),
            market_trades=make_trade_objects(current_trades),
            position=dict(positions),
            observations={},
        )
        response = trader.run(state)
        if isinstance(response, tuple) and len(response) == 3:
            result, _, trader_data = response
        else:
            result = response
            trader_data = state.traderData

        ash_orders = result.get(PRODUCT, [])
        our_buy_orders = sorted([(int(order.price), int(order.quantity)) for order in ash_orders if int(order.quantity) > 0], reverse=True)
        our_sell_orders = sorted([(int(order.price), -int(order.quantity)) for order in ash_orders if int(order.quantity) < 0])
        product_state = json.loads(trader_data).get("product_state", {}).get(PRODUCT, {}) if trader_data else {}
        fair_value = float(product_state.get("ash_fair_value", 10_000.0))
        row = rows_by_ts[ts][PRODUCT]
        best_bid = int(float(row["bid_price_1"])) if row.get("bid_price_1", "").strip() else None
        best_ask = int(float(row["ask_price_1"])) if row.get("ask_price_1", "").strip() else None
        snapshots.append(
            QuoteSnapshot(
                timestamp=ts,
                fair_value=fair_value,
                best_bid=best_bid,
                best_ask=best_ask,
                our_best_bid=our_buy_orders[0][0] if our_buy_orders else None,
                our_best_ask=our_sell_orders[0][0] if our_sell_orders else None,
                our_buy_orders=our_buy_orders,
                our_sell_orders=our_sell_orders,
            )
        )

    return snapshots, trades


def percentile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q
    lo = int(pos)
    hi = min(len(ordered) - 1, lo + 1)
    if lo == hi:
        return ordered[lo]
    w = pos - lo
    return ordered[lo] * (1.0 - w) + ordered[hi] * w


def compute_turnover_metrics(snapshots: List[QuoteSnapshot], trades: List[dict]) -> dict:
    snap_by_ts = {snap.timestamp: snap for snap in snapshots}
    profitable_buy_ticks = 0
    profitable_sell_ticks = 0
    top_buy_occupied = 0
    top_sell_occupied = 0
    near_buy_occupied = 0
    near_sell_occupied = 0

    for snap in snapshots:
        if snap.best_bid is not None and snap.fair_value - float(snap.best_bid) >= 5.0:
            profitable_buy_ticks += 1
            if snap.our_best_bid is not None and snap.our_best_bid == snap.best_bid:
                top_buy_occupied += 1
            if snap.our_best_bid is not None and snap.our_best_bid >= snap.best_bid - 1:
                near_buy_occupied += 1
        if snap.best_ask is not None and float(snap.best_ask) - snap.fair_value >= 5.0:
            profitable_sell_ticks += 1
            if snap.our_best_ask is not None and snap.our_best_ask == snap.best_ask:
                top_sell_occupied += 1
            if snap.our_best_ask is not None and snap.our_best_ask <= snap.best_ask + 1:
                near_sell_occupied += 1

    own_trades = [
        trade for trade in sorted(trades, key=lambda row: row["timestamp"])
        if trade["symbol"] == PRODUCT and (trade["buyer"] == "SUBMISSION" or trade["seller"] == "SUBMISSION")
    ]

    buy_reload_lags: List[int] = []
    sell_reload_lags: List[int] = []
    for trade in own_trades:
        ts = int(trade["timestamp"])
        if trade["buyer"] == "SUBMISSION":
            for snap in snapshots:
                if snap.timestamp <= ts:
                    continue
                if snap.best_ask is not None and snap.our_best_ask is not None and snap.our_best_ask <= snap.best_ask + 1 and float(snap.our_best_ask) - snap.fair_value >= 5.0:
                    sell_reload_lags.append(snap.timestamp - ts)
                    break
        elif trade["seller"] == "SUBMISSION":
            for snap in snapshots:
                if snap.timestamp <= ts:
                    continue
                if snap.best_bid is not None and snap.our_best_bid is not None and snap.our_best_bid >= snap.best_bid - 1 and snap.fair_value - float(snap.our_best_bid) >= 5.0:
                    buy_reload_lags.append(snap.timestamp - ts)
                    break

    buy_queue: Deque[Tuple[int, int]] = deque()
    cycle_spreads: List[float] = []
    cycle_holds: List[int] = []
    for trade in own_trades:
        price = float(trade["price"])
        qty = int(trade["quantity"])
        ts = int(trade["timestamp"])
        if trade["buyer"] == "SUBMISSION":
            buy_queue.append((qty, price, ts))
        elif trade["seller"] == "SUBMISSION":
            remaining = qty
            while remaining > 0 and buy_queue:
                buy_qty, buy_price, buy_ts = buy_queue[0]
                matched = min(remaining, buy_qty)
                cycle_spreads.extend([price - buy_price] * matched)
                cycle_holds.extend([ts - buy_ts] * matched)
                remaining -= matched
                buy_qty -= matched
                if buy_qty == 0:
                    buy_queue.popleft()
                else:
                    buy_queue[0] = (buy_qty, buy_price, buy_ts)

    return {
        "profitable_buy_ticks": profitable_buy_ticks,
        "profitable_sell_ticks": profitable_sell_ticks,
        "top_buy_occupancy": (top_buy_occupied / profitable_buy_ticks) if profitable_buy_ticks else 0.0,
        "top_sell_occupancy": (top_sell_occupied / profitable_sell_ticks) if profitable_sell_ticks else 0.0,
        "near_buy_occupancy": (near_buy_occupied / profitable_buy_ticks) if profitable_buy_ticks else 0.0,
        "near_sell_occupancy": (near_sell_occupied / profitable_sell_ticks) if profitable_sell_ticks else 0.0,
        "reload_buy_median": statistics.median(buy_reload_lags) if buy_reload_lags else 0.0,
        "reload_sell_median": statistics.median(sell_reload_lags) if sell_reload_lags else 0.0,
        "reload_buy_p75": percentile(buy_reload_lags, 0.75) if buy_reload_lags else 0.0,
        "reload_sell_p75": percentile(sell_reload_lags, 0.75) if sell_reload_lags else 0.0,
        "cycle_spread_mean": statistics.mean(cycle_spreads) if cycle_spreads else 0.0,
        "cycle_spread_median": statistics.median(cycle_spreads) if cycle_spreads else 0.0,
        "cycle_hold_median": statistics.median(cycle_holds) if cycle_holds else 0.0,
        "cycles": len(cycle_spreads),
    }


def summarize_strategy(strategy: Path) -> dict:
    per_day: Dict[int, dict] = {}
    for day in DAY_TOKENS:
        snapshots, trades = replay_day(strategy, day)
        per_day[day] = compute_turnover_metrics(snapshots, trades)

    keys = list(next(iter(per_day.values())).keys())
    aggregate: dict = {}
    for key in keys:
        values = [float(per_day[day][key]) for day in DAY_TOKENS]
        aggregate[key] = statistics.mean(values)
    return {"per_day": per_day, "aggregate": aggregate}


def print_report(strategy: Path, report: dict) -> None:
    print(strategy.name)
    print("  aggregate")
    agg = report["aggregate"]
    print(
        "    "
        f"top_occ buy/sell={agg['top_buy_occupancy']:.3f}/{agg['top_sell_occupancy']:.3f} "
        f"near_occ buy/sell={agg['near_buy_occupancy']:.3f}/{agg['near_sell_occupancy']:.3f}"
    )
    print(
        "    "
        f"reload_median buy/sell={agg['reload_buy_median']:.0f}/{agg['reload_sell_median']:.0f} "
        f"reload_p75 buy/sell={agg['reload_buy_p75']:.0f}/{agg['reload_sell_p75']:.0f}"
    )
    print(
        "    "
        f"cycle_spread mean/median={agg['cycle_spread_mean']:.2f}/{agg['cycle_spread_median']:.2f} "
        f"cycle_hold_median={agg['cycle_hold_median']:.0f} cycles={agg['cycles']:.0f}"
    )
    for day in DAY_TOKENS:
        day_metrics = report["per_day"][day]
        print(
            f"  day {day}: "
            f"top_occ {day_metrics['top_buy_occupancy']:.3f}/{day_metrics['top_sell_occupancy']:.3f}, "
            f"near_occ {day_metrics['near_buy_occupancy']:.3f}/{day_metrics['near_sell_occupancy']:.3f}, "
            f"reload {day_metrics['reload_buy_median']:.0f}/{day_metrics['reload_sell_median']:.0f}, "
            f"spread {day_metrics['cycle_spread_mean']:.2f}/{day_metrics['cycle_spread_median']:.2f}"
        )
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure ASH profitable-rail occupancy, reload lag, and cycle spread.")
    parser.add_argument("strategies", nargs="+", type=Path)
    args = parser.parse_args()

    for strategy in args.strategies:
        report = summarize_strategy(strategy.expanduser().resolve())
        print_report(strategy, report)


if __name__ == "__main__":
    main()
