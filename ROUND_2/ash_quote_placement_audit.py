from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, Iterable, List, Optional, Tuple

PRODUCT = "ASH_COATED_OSMIUM"
FAVORABLE_EDGE = 4.0
WINDOW = 100_000


@dataclass
class IntervalAudit:
    timestamp: int
    next_timestamp: int
    fair_value: float
    buy_orders: List[Tuple[int, int]]
    sell_orders: List[Tuple[int, int]]
    ext_buy_qty: int = 0
    ext_sell_qty: int = 0
    actual_buy_qty: int = 0
    actual_sell_qty: int = 0
    buy_potential_qty: int = 0
    sell_potential_qty: int = 0
    buy_price_miss_qty: int = 0
    sell_price_miss_qty: int = 0
    buy_no_quote_qty: int = 0
    sell_no_quote_qty: int = 0
    buy_size_shortfall_qty: int = 0
    sell_size_shortfall_qty: int = 0
    buy_gap_ticks_weighted: float = 0.0
    sell_gap_ticks_weighted: float = 0.0
    notable_buy_misses: List[str] = None  # type: ignore[assignment]
    notable_sell_misses: List[str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.notable_buy_misses is None:
            self.notable_buy_misses = []
        if self.notable_sell_misses is None:
            self.notable_sell_misses = []

    @property
    def buy_unfilled_reachable_qty(self) -> int:
        return max(0, self.buy_potential_qty - self.actual_buy_qty)

    @property
    def sell_unfilled_reachable_qty(self) -> int:
        return max(0, self.sell_potential_qty - self.actual_sell_qty)


def load_trader_module(strategy_path: Path):
    spec = importlib.util.spec_from_file_location(strategy_path.stem, strategy_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {strategy_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse_submission_log(log_path: Path) -> Dict[str, str]:
    text = log_path.read_text()
    stripped = text.lstrip()
    if stripped.startswith("{"):
        raw_obj = json.loads(text)
        return {
            "Activities log": str(raw_obj["activitiesLog"]),
            "Trade History": json.dumps(raw_obj["tradeHistory"]),
        }
    markers = ["Sandbox logs:", "Activities log:", "Trade History:"]
    sections: Dict[str, str] = {}
    for index, marker in enumerate(markers):
        start = text.find(marker)
        if start < 0:
            continue
        content_start = start + len(marker)
        end = len(text)
        for next_marker in markers[index + 1 :]:
            next_idx = text.find(next_marker, content_start)
            if next_idx >= 0:
                end = min(end, next_idx)
        sections[marker[:-1]] = text[content_start:end].strip()
    return sections


def parse_trade_history(raw: str) -> List[dict]:
    cleaned = re.sub(r",(\s*[}\]])", r"\1", raw)
    return json.loads(cleaned)


def parse_activity_rows(raw: str) -> List[dict[str, str]]:
    rows: List[dict[str, str]] = []
    reader = csv.DictReader(raw.splitlines(), delimiter=";")
    for row in reader:
        rows.append(row)
    return rows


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


def make_trade_objects(trades: Iterable[dict]) -> Dict[str, List[object]]:
    grouped: Dict[str, List[object]] = defaultdict(list)
    for trade in trades:
        grouped[trade["symbol"]].append(
            SimpleNamespace(
                symbol=trade["symbol"],
                price=int(trade["price"]),
                quantity=int(trade["quantity"]),
                buyer=trade["buyer"],
                seller=trade["seller"],
                timestamp=int(trade["timestamp"]),
            )
        )
    return grouped


def replay_quotes(strategy_path: Path, log_path: Path) -> Tuple[List[Tuple[int, float, List[Tuple[int, int]], List[Tuple[int, int]]]], List[dict]]:
    module = load_trader_module(strategy_path)
    Trader = module.Trader
    TradingState = module.TradingState

    trader = Trader()
    sections = parse_submission_log(log_path)
    activity_rows = parse_activity_rows(sections["Activities log"])
    trades = parse_trade_history(sections["Trade History"])
    rows_by_ts = group_rows_by_timestamp(activity_rows)
    trades_by_ts = group_trades_by_timestamp(trades)
    order_depths_by_ts = build_order_depth(module.OrderDepth, rows_by_ts)

    timestamps = sorted(rows_by_ts.keys())
    trader_data = ""
    positions: Dict[str, int] = defaultdict(int)
    quotes: List[Tuple[int, float, List[Tuple[int, int]], List[Tuple[int, int]]]] = []

    trades_sorted = sorted(trades, key=lambda row: (int(row["timestamp"]), 0 if row["buyer"] == "SUBMISSION" else 1))
    trade_pointer = 0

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
        buy_orders = sorted([(int(order.price), int(order.quantity)) for order in ash_orders if int(order.quantity) > 0], reverse=True)
        sell_orders = sorted([(int(order.price), -int(order.quantity)) for order in ash_orders if int(order.quantity) < 0])

        fair_value = float(json.loads(trader_data).get("product_state", {}).get(PRODUCT, {}).get("ash_fair_value", 10_000.0)) if trader_data else 10_000.0
        quotes.append((ts, fair_value, buy_orders, sell_orders))
    return quotes, trades


def classify_side(price: float, fair_value: float) -> Optional[str]:
    if price <= fair_value - FAVORABLE_EDGE:
        return "buy"
    if price >= fair_value + FAVORABLE_EDGE:
        return "sell"
    return None


def apply_trade_to_ladder(side: str, price: float, quantity: int, ladder: List[List[int]]) -> Tuple[int, int, float, bool]:
    qualifying_indexes: List[int] = []
    if side == "buy":
        for index, (quote_price, quote_qty) in enumerate(ladder):
            if quote_price >= price and quote_qty > 0:
                qualifying_indexes.append(index)
    else:
        for index, (quote_price, quote_qty) in enumerate(ladder):
            if quote_price <= price and quote_qty > 0:
                qualifying_indexes.append(index)

    if not qualifying_indexes:
        if side == "buy":
            best = max((quote_price for quote_price, quote_qty in ladder if quote_qty > 0), default=None)
            gap = 0.0 if best is None else max(0.0, price - best)
        else:
            best = min((quote_price for quote_price, quote_qty in ladder if quote_qty > 0), default=None)
            gap = 0.0 if best is None else max(0.0, best - price)
        return 0, quantity, gap, best is None

    remaining = quantity
    matched = 0
    for index in qualifying_indexes:
        if remaining <= 0:
            break
        quote_price, quote_qty = ladder[index]
        take = min(remaining, quote_qty)
        if take <= 0:
            continue
        ladder[index][1] -= take
        matched += take
        remaining -= take
    return matched, remaining, 0.0, False


def audit_quotes(quotes: List[Tuple[int, float, List[Tuple[int, int]], List[Tuple[int, int]]]], trades: List[dict]) -> List[IntervalAudit]:
    trades_by_ts = group_trades_by_timestamp(trades)
    timestamps = [ts for ts, _, _, _ in quotes]
    interval_audits: List[IntervalAudit] = []

    for index, (ts, fair_value, buy_orders, sell_orders) in enumerate(quotes):
        next_ts = timestamps[index + 1] if index + 1 < len(timestamps) else ts + 100
        interval = IntervalAudit(ts, next_ts, fair_value, buy_orders, sell_orders)

        buy_ladder = [[price, qty] for price, qty in buy_orders]
        sell_ladder = [[price, qty] for price, qty in sell_orders]

        interval_trades = [trade for trade in trades if ts < int(trade["timestamp"]) <= next_ts and trade["symbol"] == PRODUCT]
        for trade in interval_trades:
            price = float(trade["price"])
            quantity = int(trade["quantity"])
            side = classify_side(price, fair_value)
            if trade["buyer"] == "SUBMISSION" and side == "buy":
                interval.actual_buy_qty += quantity
            elif trade["seller"] == "SUBMISSION" and side == "sell":
                interval.actual_sell_qty += quantity

            if trade["buyer"] == "SUBMISSION" or trade["seller"] == "SUBMISSION":
                continue
            if side == "buy":
                interval.ext_buy_qty += quantity
                matched, remaining, gap, no_quote = apply_trade_to_ladder("buy", price, quantity, buy_ladder)
                interval.buy_potential_qty += matched
                interval.buy_price_miss_qty += quantity if matched == 0 else 0
                interval.buy_no_quote_qty += quantity if matched == 0 and no_quote else 0
                interval.buy_size_shortfall_qty += remaining if matched > 0 else 0
                interval.buy_gap_ticks_weighted += gap * quantity
                if matched == 0 and len(interval.notable_buy_misses) < 5:
                    interval.notable_buy_misses.append(f"{int(trade['timestamp'])}@{int(price)}x{quantity}")
            elif side == "sell":
                interval.ext_sell_qty += quantity
                matched, remaining, gap, no_quote = apply_trade_to_ladder("sell", price, quantity, sell_ladder)
                interval.sell_potential_qty += matched
                interval.sell_price_miss_qty += quantity if matched == 0 else 0
                interval.sell_no_quote_qty += quantity if matched == 0 and no_quote else 0
                interval.sell_size_shortfall_qty += remaining if matched > 0 else 0
                interval.sell_gap_ticks_weighted += gap * quantity
                if matched == 0 and len(interval.notable_sell_misses) < 5:
                    interval.notable_sell_misses.append(f"{int(trade['timestamp'])}@{int(price)}x{quantity}")

        interval_audits.append(interval)

    return interval_audits


def summarize_by_window(audits: List[IntervalAudit]) -> Tuple[Dict[int, dict], Dict[int, dict]]:
    buy_windows: Dict[int, dict] = defaultdict(lambda: defaultdict(int))
    sell_windows: Dict[int, dict] = defaultdict(lambda: defaultdict(int))

    for audit in audits:
        window = (audit.timestamp // WINDOW) * WINDOW
        buy = buy_windows[window]
        sell = sell_windows[window]

        buy["ext_qty"] += audit.ext_buy_qty
        buy["actual_qty"] += audit.actual_buy_qty
        buy["potential_qty"] += audit.buy_potential_qty
        buy["price_miss_qty"] += audit.buy_price_miss_qty
        buy["no_quote_qty"] += audit.buy_no_quote_qty
        buy["size_shortfall_qty"] += audit.buy_size_shortfall_qty
        buy["unfilled_reachable_qty"] += audit.buy_unfilled_reachable_qty
        buy["gap_ticks_weighted"] += audit.buy_gap_ticks_weighted
        if audit.notable_buy_misses and len(buy.get("examples", [])) < 5:
            buy.setdefault("examples", []).extend(audit.notable_buy_misses[: max(0, 5 - len(buy.get("examples", [])))])

        sell["ext_qty"] += audit.ext_sell_qty
        sell["actual_qty"] += audit.actual_sell_qty
        sell["potential_qty"] += audit.sell_potential_qty
        sell["price_miss_qty"] += audit.sell_price_miss_qty
        sell["no_quote_qty"] += audit.sell_no_quote_qty
        sell["size_shortfall_qty"] += audit.sell_size_shortfall_qty
        sell["unfilled_reachable_qty"] += audit.sell_unfilled_reachable_qty
        sell["gap_ticks_weighted"] += audit.sell_gap_ticks_weighted
        if audit.notable_sell_misses and len(sell.get("examples", [])) < 5:
            sell.setdefault("examples", []).extend(audit.notable_sell_misses[: max(0, 5 - len(sell.get("examples", [])))])

    return buy_windows, sell_windows


def print_summary(label: str, audits: List[IntervalAudit]) -> None:
    total_ext_buy = sum(a.ext_buy_qty for a in audits)
    total_ext_sell = sum(a.ext_sell_qty for a in audits)
    total_actual_buy = sum(a.actual_buy_qty for a in audits)
    total_actual_sell = sum(a.actual_sell_qty for a in audits)
    total_potential_buy = sum(a.buy_potential_qty for a in audits)
    total_potential_sell = sum(a.sell_potential_qty for a in audits)
    total_price_miss_buy = sum(a.buy_price_miss_qty for a in audits)
    total_price_miss_sell = sum(a.sell_price_miss_qty for a in audits)
    total_no_quote_buy = sum(a.buy_no_quote_qty for a in audits)
    total_no_quote_sell = sum(a.sell_no_quote_qty for a in audits)
    total_size_miss_buy = sum(a.buy_size_shortfall_qty for a in audits)
    total_size_miss_sell = sum(a.sell_size_shortfall_qty for a in audits)
    total_unfilled_buy = sum(a.buy_unfilled_reachable_qty for a in audits)
    total_unfilled_sell = sum(a.sell_unfilled_reachable_qty for a in audits)
    total_buy_gap_ticks = sum(a.buy_gap_ticks_weighted for a in audits)
    total_sell_gap_ticks = sum(a.sell_gap_ticks_weighted for a in audits)

    print(label)
    print(
        f"  BUY favorable ext={total_ext_buy} actual={total_actual_buy} potential={total_potential_buy} "
        f"price_miss={total_price_miss_buy} no_quote={total_no_quote_buy} size_shortfall={total_size_miss_buy} unfilled_reachable={total_unfilled_buy} "
        f"avg_price_gap={(total_buy_gap_ticks / total_price_miss_buy) if total_price_miss_buy else 0.0:.2f}"
    )
    print(
        f"  SELL favorable ext={total_ext_sell} actual={total_actual_sell} potential={total_potential_sell} "
        f"price_miss={total_price_miss_sell} no_quote={total_no_quote_sell} size_shortfall={total_size_miss_sell} unfilled_reachable={total_unfilled_sell} "
        f"avg_price_gap={(total_sell_gap_ticks / total_price_miss_sell) if total_price_miss_sell else 0.0:.2f}"
    )

    buy_windows, sell_windows = summarize_by_window(audits)

    def print_top(side: str, windows: Dict[int, dict]) -> None:
        ranked = sorted(
            windows.items(),
            key=lambda item: (item[1]["price_miss_qty"] + item[1]["unfilled_reachable_qty"], item[1]["ext_qty"]),
            reverse=True,
        )
        print(f"  Top {side} miss windows")
        for window, stats in ranked[:5]:
            print(
                f"    {window:>6}-{window + WINDOW:>6}: ext={stats['ext_qty']:>4} actual={stats['actual_qty']:>4} "
                f"potential={stats['potential_qty']:>4} price_miss={stats['price_miss_qty']:>4} no_quote={stats['no_quote_qty']:>4} "
                f"size_shortfall={stats['size_shortfall_qty']:>4} unfilled_reachable={stats['unfilled_reachable_qty']:>4} "
                f"examples={stats.get('examples', [])[:3]}"
            )

    print_top("BUY", buy_windows)
    print_top("SELL", sell_windows)
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit ASH quote placement against replay logs.")
    parser.add_argument("strategy", type=Path)
    parser.add_argument("logs", nargs="+", type=Path)
    args = parser.parse_args()

    for log_path in args.logs:
        quotes, trades = replay_quotes(args.strategy.expanduser().resolve(), log_path.expanduser().resolve())
        audits = audit_quotes(quotes, trades)
        print_summary(log_path.name, audits)


if __name__ == "__main__":
    main()
