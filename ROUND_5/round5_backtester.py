#!/usr/bin/env python3
from __future__ import annotations

import argparse
import bisect
import contextlib
import csv
import importlib.util
import io
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from datamodel import Listing, Observation, Order, OrderDepth, Trade, TradingState


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "Data"
RESULTS_DIR = ROOT / "results"
DEFAULT_CURRENCY = "XIRECS"
POSITION_LIMIT = 10
OFFICIAL_RAW_STRIDE = 1000
OFFICIAL_TIME_SCALE = 10
OFFICIAL_MAX_RAW_TIMESTAMP = 999_000


@dataclass(frozen=True)
class TimelineSpec:
    name: str
    raw_stride: int
    time_scale: int
    max_raw_timestamp: Optional[int]


TIMELINES = {
    "official": TimelineSpec(
        name="official",
        raw_stride=OFFICIAL_RAW_STRIDE,
        time_scale=OFFICIAL_TIME_SCALE,
        max_raw_timestamp=OFFICIAL_MAX_RAW_TIMESTAMP,
    ),
    "raw": TimelineSpec(
        name="raw",
        raw_stride=100,
        time_scale=1,
        max_raw_timestamp=None,
    ),
}


@dataclass(frozen=True)
class BookSnapshot:
    product: str
    raw_timestamp: int
    step_timestamp: int
    bids: tuple[tuple[int, int], ...]
    asks: tuple[tuple[int, int], ...]
    mid_price: float

    def to_order_depth(self) -> OrderDepth:
        depth = OrderDepth()
        depth.buy_orders = {price: volume for price, volume in self.bids}
        depth.sell_orders = {price: -volume for price, volume in self.asks}
        return depth

    @property
    def best_bid(self) -> Optional[int]:
        return self.bids[0][0] if self.bids else None

    @property
    def best_ask(self) -> Optional[int]:
        return self.asks[0][0] if self.asks else None

    def bid_volume_at(self, price: int) -> int:
        for level_price, volume in self.bids:
            if level_price == price:
                return volume
        return 0

    def ask_volume_at(self, price: int) -> int:
        for level_price, volume in self.asks:
            if level_price == price:
                return volume
        return 0


@dataclass(frozen=True)
class TapeTrade:
    symbol: str
    raw_timestamp: int
    visible_step: int
    interval_step: Optional[int]
    price: int
    quantity: int
    aggressor_side: str


@dataclass
class FillModel:
    name: str
    passive_participation: float
    hidden_queue_ratio: float
    queue_scale: float
    interval_volume_scale: float
    inside_spread_boost: float

    def sampled(self, rng: random.Random) -> "FillModel":
        if self.name != "mc":
            return self
        return FillModel(
            name="mc_sample",
            passive_participation=clamp(rng.normalvariate(0.72, 0.12), 0.15, 1.15),
            hidden_queue_ratio=max(0.0, rng.normalvariate(0.45, 0.20)),
            queue_scale=max(0.25, rng.normalvariate(1.0, 0.20)),
            interval_volume_scale=max(0.25, rng.lognormvariate(0.0, 0.22)),
            inside_spread_boost=clamp(rng.normalvariate(1.10, 0.10), 0.80, 1.40),
        )


FILL_MODELS = {
    "strict": FillModel(
        name="strict",
        passive_participation=0.0,
        hidden_queue_ratio=0.0,
        queue_scale=1.0,
        interval_volume_scale=1.0,
        inside_spread_boost=1.0,
    ),
    "tape": FillModel(
        name="tape",
        passive_participation=1.0,
        hidden_queue_ratio=0.0,
        queue_scale=1.0,
        interval_volume_scale=1.0,
        inside_spread_boost=1.0,
    ),
    "official": FillModel(
        name="official",
        passive_participation=0.72,
        hidden_queue_ratio=0.45,
        queue_scale=1.0,
        interval_volume_scale=1.0,
        inside_spread_boost=1.10,
    ),
    "mc": FillModel(
        name="mc",
        passive_participation=0.72,
        hidden_queue_ratio=0.45,
        queue_scale=1.0,
        interval_volume_scale=1.0,
        inside_spread_boost=1.10,
    ),
}


@dataclass
class DayData:
    day: int
    timeline: str
    products: list[str]
    listings: dict[str, Listing]
    step_timestamps: list[int]
    raw_step_timestamps: list[int]
    snapshots_by_step: dict[int, dict[str, BookSnapshot]]
    visible_market_trades: dict[int, dict[str, list[Trade]]]
    interval_trades: dict[int, dict[str, list[TapeTrade]]]
    interval_trade_counts: dict[int, int]
    trade_side_unknown: int


@dataclass
class FillStats:
    aggressive_trades: int = 0
    passive_trades: int = 0
    aggressive_qty: int = 0
    passive_qty: int = 0
    clipped_orders: int = 0
    clipped_qty: int = 0

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


@dataclass
class DayReplay:
    day: int
    timeline: str
    final_total_pnl: float
    final_product_pnl: dict[str, float]
    activity_rows: list[dict[str, Any]]
    trade_history: list[dict[str, Any]]
    fill_stats: FillStats
    logs_captured: int


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def timestamp_slug() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(ordered[lo])
    w = pos - lo
    return float(ordered[lo] * (1.0 - w) + ordered[hi] * w)


def summarize(values: list[float]) -> dict[str, float]:
    if not values:
        return {
            "count": 0.0,
            "mean": 0.0,
            "std": 0.0,
            "min": 0.0,
            "p05": 0.0,
            "p50": 0.0,
            "p95": 0.0,
            "max": 0.0,
        }
    return {
        "count": float(len(values)),
        "mean": float(statistics.mean(values)),
        "std": float(statistics.pstdev(values)) if len(values) > 1 else 0.0,
        "min": float(min(values)),
        "p05": float(percentile(values, 0.05)),
        "p50": float(percentile(values, 0.50)),
        "p95": float(percentile(values, 0.95)),
        "max": float(max(values)),
    }


def ensure_paths() -> None:
    if not DATA_DIR.is_dir():
        raise SystemExit(f"Round 5 data directory not found: {DATA_DIR}")
    for name in (
        "prices_round_5_day_2.csv",
        "prices_round_5_day_3.csv",
        "prices_round_5_day_4.csv",
        "trades_round_5_day_2.csv",
        "trades_round_5_day_3.csv",
        "trades_round_5_day_4.csv",
    ):
        path = DATA_DIR / name
        if not path.is_file():
            raise SystemExit(f"Missing required data file: {path}")


def resolve_strategy(path_str: str) -> Path:
    path = Path(path_str).expanduser()
    if not path.is_absolute():
        local_path = path.resolve()
        path = local_path if local_path.is_file() else (ROOT / path).resolve()
    if not path.is_file():
        raise SystemExit(f"Strategy file not found: {path}")
    return path


def parse_int(value: str | None) -> Optional[int]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.lower() == "nan":
        return None
    return int(float(text))


def price_path(day: int) -> Path:
    return DATA_DIR / f"prices_round_5_day_{day}.csv"


def trade_path(day: int) -> Path:
    return DATA_DIR / f"trades_round_5_day_{day}.csv"


def build_snapshot(row: dict[str, str], spec: TimelineSpec) -> BookSnapshot:
    raw_timestamp = int(float(row["timestamp"]))
    step_timestamp = raw_timestamp // spec.time_scale
    bids: list[tuple[int, int]] = []
    asks: list[tuple[int, int]] = []
    for idx in (1, 2, 3):
        bid_price = parse_int(row.get(f"bid_price_{idx}"))
        bid_volume = parse_int(row.get(f"bid_volume_{idx}"))
        if bid_price is not None and bid_volume is not None:
            bids.append((bid_price, int(abs(bid_volume))))
        ask_price = parse_int(row.get(f"ask_price_{idx}"))
        ask_volume = parse_int(row.get(f"ask_volume_{idx}"))
        if ask_price is not None and ask_volume is not None:
            asks.append((ask_price, int(abs(ask_volume))))
    mid_price = float(row["mid_price"])
    return BookSnapshot(
        product=row["product"],
        raw_timestamp=raw_timestamp,
        step_timestamp=step_timestamp,
        bids=tuple(bids),
        asks=tuple(asks),
        mid_price=mid_price,
    )


def infer_trade_side(price: int, bid: Optional[int], ask: Optional[int]) -> str:
    if ask is not None and price == ask:
        return "BUY"
    if bid is not None and price == bid:
        return "SELL"
    if bid is not None and ask is not None:
        return "BUY" if abs(price - ask) <= abs(price - bid) else "SELL"
    return "BUY"


def load_day_data(day: int, timeline: str) -> DayData:
    spec = TIMELINES[timeline]
    trade_rows: list[dict[str, Any]] = []
    trade_touch_keys: set[tuple[int, str]] = set()
    with trade_path(day).open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            raw_timestamp = int(float(row["timestamp"]))
            if spec.max_raw_timestamp is not None and raw_timestamp > spec.max_raw_timestamp:
                continue
            symbol = row["symbol"]
            trade_rows.append(
                {
                    "raw_timestamp": raw_timestamp,
                    "symbol": symbol,
                    "price": int(float(row["price"])),
                    "quantity": int(float(row["quantity"])),
                    "buyer": row.get("buyer") or None,
                    "seller": row.get("seller") or None,
                    "currency": row.get("currency") or DEFAULT_CURRENCY,
                }
            )
            trade_touch_keys.add((raw_timestamp, symbol))

    snapshots_by_step: dict[int, dict[str, BookSnapshot]] = defaultdict(dict)
    touch_map: dict[tuple[int, str], tuple[Optional[int], Optional[int]]] = {}
    products: set[str] = set()
    with price_path(day).open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            raw_timestamp = int(float(row["timestamp"]))
            product = row["product"]
            products.add(product)
            key = (raw_timestamp, product)
            if key in trade_touch_keys:
                touch_map[key] = (parse_int(row["bid_price_1"]), parse_int(row["ask_price_1"]))
            if raw_timestamp % spec.raw_stride != 0:
                continue
            if spec.max_raw_timestamp is not None and raw_timestamp > spec.max_raw_timestamp:
                continue
            snapshot = build_snapshot(row, spec)
            snapshots_by_step[snapshot.step_timestamp][product] = snapshot

    step_timestamps = sorted(snapshots_by_step)
    raw_step_timestamps = [step * spec.time_scale for step in step_timestamps]
    listings = {product: Listing(product, product, DEFAULT_CURRENCY) for product in sorted(products)}
    visible_market_trades: dict[int, dict[str, list[Trade]]] = defaultdict(lambda: defaultdict(list))
    interval_trades: dict[int, dict[str, list[TapeTrade]]] = defaultdict(lambda: defaultdict(list))
    interval_trade_counts: dict[int, int] = defaultdict(int)
    trade_side_unknown = 0

    for trade_row in trade_rows:
        raw_timestamp = trade_row["raw_timestamp"]
        symbol = trade_row["symbol"]
        price = trade_row["price"]
        quantity = trade_row["quantity"]
        bid, ask = touch_map.get((raw_timestamp, symbol), (None, None))
        if bid is None and ask is None:
            trade_side_unknown += 1
        aggressor_side = infer_trade_side(price, bid, ask)
        visible_idx = bisect.bisect_left(raw_step_timestamps, raw_timestamp)
        visible_step = step_timestamps[visible_idx] if visible_idx < len(step_timestamps) else None
        interval_step = step_timestamps[visible_idx - 1] if visible_idx > 0 else None
        if visible_step is not None:
            visible_market_trades[visible_step][symbol].append(
                Trade(
                    symbol=symbol,
                    price=price,
                    quantity=quantity,
                    buyer=trade_row["buyer"],
                    seller=trade_row["seller"],
                    timestamp=raw_timestamp // spec.time_scale,
                )
            )
        if interval_step is not None:
            interval_trades[interval_step][symbol].append(
                TapeTrade(
                    symbol=symbol,
                    raw_timestamp=raw_timestamp,
                    visible_step=visible_step if visible_step is not None else interval_step,
                    interval_step=interval_step,
                    price=price,
                    quantity=quantity,
                    aggressor_side=aggressor_side,
                )
            )
            interval_trade_counts[interval_step] += 1

    for step in step_timestamps:
        for symbol in visible_market_trades[step]:
            visible_market_trades[step][symbol].sort(key=lambda item: item.timestamp)
        for symbol in interval_trades[step]:
            interval_trades[step][symbol].sort(key=lambda item: item.raw_timestamp)

    return DayData(
        day=day,
        timeline=timeline,
        products=sorted(products),
        listings=listings,
        step_timestamps=step_timestamps,
        raw_step_timestamps=raw_step_timestamps,
        snapshots_by_step=dict(snapshots_by_step),
        visible_market_trades=dict(visible_market_trades),
        interval_trades=dict(interval_trades),
        interval_trade_counts=dict(interval_trade_counts),
        trade_side_unknown=trade_side_unknown,
    )


class StrategyRunner:
    def __init__(self, strategy_path: Path) -> None:
        self.strategy_path = strategy_path.resolve()
        self.module_name = f"round5_strategy_{self.strategy_path.stem}_{abs(hash((str(self.strategy_path), timestamp_slug())))}"
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        spec = importlib.util.spec_from_file_location(self.module_name, self.strategy_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not import strategy: {self.strategy_path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[self.module_name] = module
        spec.loader.exec_module(module)
        if not hasattr(module, "Trader"):
            raise RuntimeError(f"Strategy does not define Trader: {self.strategy_path}")
        self.trader = module.Trader()

    def run(self, state: TradingState) -> tuple[dict[str, list[Order]], int, str, str]:
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            result = self.trader.run(state)
        logs = captured.getvalue()
        if isinstance(result, tuple):
            if len(result) != 3:
                raise RuntimeError(f"Unexpected trader return tuple length {len(result)} from {self.strategy_path}")
            raw_orders, conversions, trader_data = result
        elif isinstance(result, dict):
            raw_orders, conversions, trader_data = result, 0, state.traderData
        else:
            raise RuntimeError(f"Unexpected trader return type: {type(result).__name__}")
        normalized: dict[str, list[Order]] = {}
        for product, orders in raw_orders.items():
            if orders is None:
                continue
            normalized[product] = []
            for order in orders:
                symbol = getattr(order, "symbol", product)
                price = int(getattr(order, "price"))
                quantity = int(getattr(order, "quantity"))
                if quantity == 0:
                    continue
                normalized[product].append(Order(symbol, price, quantity))
        return normalized, int(conversions), str(trader_data), logs


def clean_visible_trades(products: list[str], raw_map: dict[str, list[Trade]]) -> dict[str, list[Trade]]:
    return {product: list(raw_map.get(product, [])) for product in products}


def queue_ahead(order: Order, snapshot: BookSnapshot) -> int:
    best_bid = snapshot.best_bid
    best_ask = snapshot.best_ask
    if order.quantity > 0:
        if best_bid is None:
            return 0
        if best_ask is not None and best_bid < order.price < best_ask:
            return 0
        return snapshot.bid_volume_at(order.price)
    if best_ask is None:
        return 0
    if best_bid is not None and best_bid < order.price < best_ask:
        return 0
    return snapshot.ask_volume_at(order.price)


def enforce_position_limits(
    orders: list[Order],
    position: int,
    limit: int,
    fill_stats: FillStats,
) -> list[Order]:
    buys = [Order(order.symbol, order.price, order.quantity) for order in orders if order.quantity > 0]
    sells = [Order(order.symbol, order.price, order.quantity) for order in orders if order.quantity < 0]
    buys.sort(key=lambda order: (-order.price, -abs(order.quantity)))
    sells.sort(key=lambda order: (order.price, -abs(order.quantity)))
    validated: list[Order] = []

    buy_headroom = max(0, limit - position)
    for order in buys:
        qty = min(order.quantity, buy_headroom)
        if qty < order.quantity:
            fill_stats.clipped_orders += 1
            fill_stats.clipped_qty += order.quantity - qty
        if qty > 0:
            validated.append(Order(order.symbol, order.price, qty))
            buy_headroom -= qty

    sell_headroom = max(0, limit + position)
    for order in sells:
        sell_qty = min(abs(order.quantity), sell_headroom)
        if sell_qty < abs(order.quantity):
            fill_stats.clipped_orders += 1
            fill_stats.clipped_qty += abs(order.quantity) - sell_qty
        if sell_qty > 0:
            validated.append(Order(order.symbol, order.price, -sell_qty))
            sell_headroom -= sell_qty

    return validated


def aggregate_interval_flow(
    interval_trades: list[TapeTrade],
    fill_model: FillModel,
) -> tuple[dict[int, int], dict[int, int]]:
    buy_flow: dict[int, int] = defaultdict(int)
    sell_flow: dict[int, int] = defaultdict(int)
    for trade in interval_trades:
        scaled_qty = max(0, int(math.floor(trade.quantity * fill_model.interval_volume_scale + 1e-9)))
        if scaled_qty <= 0:
            continue
        if trade.aggressor_side == "BUY":
            buy_flow[trade.price] += scaled_qty
        else:
            sell_flow[trade.price] += scaled_qty
    return dict(buy_flow), dict(sell_flow)


def cumulative_flow_for_bid(flow_by_price: dict[int, int], price: int) -> int:
    return sum(quantity for level_price, quantity in flow_by_price.items() if level_price <= price)


def cumulative_flow_for_ask(flow_by_price: dict[int, int], price: int) -> int:
    return sum(quantity for level_price, quantity in flow_by_price.items() if level_price >= price)


def fill_trade_dict(trades: list[Trade], products: list[str]) -> dict[str, list[Trade]]:
    grouped: dict[str, list[Trade]] = {product: [] for product in products}
    for trade in trades:
        grouped[trade.symbol].append(trade)
    return grouped


def mark_to_market(cash: dict[str, float], positions: dict[str, int], snapshots: dict[str, BookSnapshot]) -> dict[str, float]:
    product_pnl: dict[str, float] = {}
    for product, snapshot in snapshots.items():
        product_pnl[product] = cash.get(product, 0.0) + positions.get(product, 0) * snapshot.mid_price
    return product_pnl


def execute_product_orders(
    product: str,
    orders: list[Order],
    snapshot: BookSnapshot,
    interval_trades: list[TapeTrade],
    fill_model: FillModel,
    step_timestamp: int,
    positions: dict[str, int],
    cash: dict[str, float],
    fill_stats: FillStats,
) -> list[Trade]:
    local_bids = [[price, volume] for price, volume in snapshot.bids]
    local_asks = [[price, volume] for price, volume in snapshot.asks]
    fills: list[Trade] = []
    resting: list[Order] = []

    buy_orders = [order for order in orders if order.quantity > 0]
    sell_orders = [order for order in orders if order.quantity < 0]
    buy_orders.sort(key=lambda order: (-order.price, -abs(order.quantity)))
    sell_orders.sort(key=lambda order: (order.price, -abs(order.quantity)))

    for order in buy_orders:
        remaining = order.quantity
        while remaining > 0 and local_asks and local_asks[0][0] <= order.price:
            ask_price, ask_volume = local_asks[0]
            fill_qty = min(remaining, ask_volume)
            fills.append(
                Trade(
                    symbol=product,
                    price=ask_price,
                    quantity=fill_qty,
                    buyer="SUBMISSION",
                    seller="MARKET",
                    timestamp=step_timestamp,
                )
            )
            positions[product] += fill_qty
            cash[product] -= fill_qty * ask_price
            fill_stats.aggressive_trades += 1
            fill_stats.aggressive_qty += fill_qty
            remaining -= fill_qty
            ask_volume -= fill_qty
            if ask_volume <= 0:
                local_asks.pop(0)
            else:
                local_asks[0][1] = ask_volume
        if remaining > 0:
            resting.append(Order(product, order.price, remaining))

    for order in sell_orders:
        remaining = abs(order.quantity)
        while remaining > 0 and local_bids and local_bids[0][0] >= order.price:
            bid_price, bid_volume = local_bids[0]
            fill_qty = min(remaining, bid_volume)
            fills.append(
                Trade(
                    symbol=product,
                    price=bid_price,
                    quantity=fill_qty,
                    buyer="MARKET",
                    seller="SUBMISSION",
                    timestamp=step_timestamp,
                )
            )
            positions[product] -= fill_qty
            cash[product] += fill_qty * bid_price
            fill_stats.aggressive_trades += 1
            fill_stats.aggressive_qty += fill_qty
            remaining -= fill_qty
            bid_volume -= fill_qty
            if bid_volume <= 0:
                local_bids.pop(0)
            else:
                local_bids[0][1] = bid_volume
        if remaining > 0:
            resting.append(Order(product, order.price, -remaining))

    if fill_model.passive_participation <= 0.0 or not resting or not interval_trades:
        return fills

    buy_flow, sell_flow = aggregate_interval_flow(interval_trades, fill_model)
    passive_buy_orders = [order for order in resting if order.quantity > 0]
    passive_sell_orders = [order for order in resting if order.quantity < 0]
    passive_buy_orders.sort(key=lambda order: (-order.price, -order.quantity))
    passive_sell_orders.sort(key=lambda order: (order.price, -abs(order.quantity)))

    used_sell_flow = 0.0
    for order in passive_buy_orders:
        base_queue = queue_ahead(order, snapshot)
        queue_penalty = base_queue * fill_model.queue_scale
        hidden_penalty = queue_penalty * fill_model.hidden_queue_ratio
        if snapshot.best_bid is not None and snapshot.best_ask is not None and snapshot.best_bid < order.price < snapshot.best_ask:
            hidden_penalty /= fill_model.inside_spread_boost
        eligible_flow = cumulative_flow_for_bid(sell_flow, order.price) * fill_model.passive_participation
        available = max(0.0, eligible_flow - used_sell_flow - queue_penalty - hidden_penalty)
        fill_qty = min(order.quantity, int(math.floor(available + 1e-9)))
        if fill_qty <= 0:
            continue
        fills.append(
            Trade(
                symbol=product,
                price=order.price,
                quantity=fill_qty,
                buyer="SUBMISSION",
                seller="MARKET",
                timestamp=step_timestamp,
            )
        )
        positions[product] += fill_qty
        cash[product] -= fill_qty * order.price
        fill_stats.passive_trades += 1
        fill_stats.passive_qty += fill_qty
        used_sell_flow += fill_qty

    used_buy_flow = 0.0
    for order in passive_sell_orders:
        base_queue = queue_ahead(order, snapshot)
        queue_penalty = base_queue * fill_model.queue_scale
        hidden_penalty = queue_penalty * fill_model.hidden_queue_ratio
        if snapshot.best_bid is not None and snapshot.best_ask is not None and snapshot.best_bid < order.price < snapshot.best_ask:
            hidden_penalty /= fill_model.inside_spread_boost
        eligible_flow = cumulative_flow_for_ask(buy_flow, order.price) * fill_model.passive_participation
        available = max(0.0, eligible_flow - used_buy_flow - queue_penalty - hidden_penalty)
        fill_qty = min(abs(order.quantity), int(math.floor(available + 1e-9)))
        if fill_qty <= 0:
            continue
        fills.append(
            Trade(
                symbol=product,
                price=order.price,
                quantity=fill_qty,
                buyer="MARKET",
                seller="SUBMISSION",
                timestamp=step_timestamp,
            )
        )
        positions[product] -= fill_qty
        cash[product] += fill_qty * order.price
        fill_stats.passive_trades += 1
        fill_stats.passive_qty += fill_qty
        used_buy_flow += fill_qty

    return fills


def run_day_replay(
    strategy_path: Path,
    day_data: DayData,
    fill_model: FillModel,
) -> DayReplay:
    runner = StrategyRunner(strategy_path)
    positions = {product: 0 for product in day_data.products}
    cash = {product: 0.0 for product in day_data.products}
    trader_data = ""
    next_own_trades = {product: [] for product in day_data.products}
    activity_rows: list[dict[str, Any]] = []
    trade_history: list[dict[str, Any]] = []
    fill_stats = FillStats()
    logs_captured = 0

    for step_timestamp in day_data.step_timestamps:
        snapshots = day_data.snapshots_by_step[step_timestamp]
        current_pnl = mark_to_market(cash, positions, snapshots)
        for product in day_data.products:
            snapshot = snapshots[product]
            row = {
                "day": day_data.day,
                "timestamp": step_timestamp,
                "product": product,
                "mid_price": snapshot.mid_price,
                "profit_and_loss": current_pnl[product],
            }
            for idx in range(3):
                if idx < len(snapshot.bids):
                    row[f"bid_price_{idx + 1}"] = snapshot.bids[idx][0]
                    row[f"bid_volume_{idx + 1}"] = snapshot.bids[idx][1]
                else:
                    row[f"bid_price_{idx + 1}"] = None
                    row[f"bid_volume_{idx + 1}"] = None
                if idx < len(snapshot.asks):
                    row[f"ask_price_{idx + 1}"] = snapshot.asks[idx][0]
                    row[f"ask_volume_{idx + 1}"] = snapshot.asks[idx][1]
                else:
                    row[f"ask_price_{idx + 1}"] = None
                    row[f"ask_volume_{idx + 1}"] = None
            activity_rows.append(row)

        state = TradingState(
            traderData=trader_data,
            timestamp=step_timestamp,
            listings=day_data.listings,
            order_depths={product: snapshots[product].to_order_depth() for product in day_data.products},
            own_trades=next_own_trades,
            market_trades=clean_visible_trades(day_data.products, day_data.visible_market_trades.get(step_timestamp, {})),
            position=dict(positions),
            observations=Observation({}, {}),
        )

        raw_orders, _conversions, trader_data, logs = runner.run(state)
        if logs.strip():
            logs_captured += 1
        fills_this_step: list[Trade] = []
        for product in day_data.products:
            product_orders = raw_orders.get(product, [])
            if not product_orders:
                continue
            validated = enforce_position_limits(product_orders, positions[product], POSITION_LIMIT, fill_stats)
            if not validated:
                continue
            fills = execute_product_orders(
                product=product,
                orders=validated,
                snapshot=snapshots[product],
                interval_trades=day_data.interval_trades.get(step_timestamp, {}).get(product, []),
                fill_model=fill_model,
                step_timestamp=step_timestamp,
                positions=positions,
                cash=cash,
                fill_stats=fill_stats,
            )
            fills_this_step.extend(fills)

        next_own_trades = fill_trade_dict(fills_this_step, day_data.products)
        for trade in fills_this_step:
            trade_history.append(
                {
                    "timestamp": trade.timestamp,
                    "symbol": trade.symbol,
                    "price": trade.price,
                    "quantity": trade.quantity,
                    "buyer": trade.buyer,
                    "seller": trade.seller,
                }
            )

    final_pnl = mark_to_market(cash, positions, day_data.snapshots_by_step[day_data.step_timestamps[-1]])
    return DayReplay(
        day=day_data.day,
        timeline=day_data.timeline,
        final_total_pnl=float(sum(final_pnl.values())),
        final_product_pnl={product: float(value) for product, value in final_pnl.items()},
        activity_rows=activity_rows,
        trade_history=trade_history,
        fill_stats=fill_stats,
        logs_captured=logs_captured,
    )


def run_replay_suite(
    strategy_path: Path,
    days: list[int],
    timeline: str,
    fill_model: FillModel,
) -> dict[str, Any]:
    results: list[DayReplay] = []
    loaded_days: list[DayData] = [load_day_data(day, timeline) for day in days]
    for day_data in loaded_days:
        results.append(run_day_replay(strategy_path, day_data, fill_model))
    total = sum(result.final_total_pnl for result in results)
    product_totals: dict[str, float] = defaultdict(float)
    fill_totals = FillStats()
    for result in results:
        for product, value in result.final_product_pnl.items():
            product_totals[product] += value
        fill_totals.aggressive_trades += result.fill_stats.aggressive_trades
        fill_totals.passive_trades += result.fill_stats.passive_trades
        fill_totals.aggressive_qty += result.fill_stats.aggressive_qty
        fill_totals.passive_qty += result.fill_stats.passive_qty
        fill_totals.clipped_orders += result.fill_stats.clipped_orders
        fill_totals.clipped_qty += result.fill_stats.clipped_qty
    return {
        "strategy": str(strategy_path),
        "timeline": timeline,
        "fillModel": fill_model.name,
        "days": [
            {
                "day": result.day,
                "finalTotalPnl": result.final_total_pnl,
                "topProducts": sorted(
                    result.final_product_pnl.items(),
                    key=lambda item: abs(item[1]),
                    reverse=True,
                )[:10],
                "fillStats": result.fill_stats.to_dict(),
                "tradeCount": len(result.trade_history),
                "logsCaptured": result.logs_captured,
            }
            for result in results
        ],
        "overall": {
            "totalPnl": float(total),
            "productPnl": dict(sorted(product_totals.items())),
            "fillStats": fill_totals.to_dict(),
            "tradeCount": int(sum(len(result.trade_history) for result in results)),
        },
        "rawResults": results,
    }


def print_replay_summary(summary: dict[str, Any]) -> None:
    print(f"Strategy: {summary['strategy']}")
    print(f"Timeline: {summary['timeline']}")
    print(f"Fill model: {summary['fillModel']}")
    print("")
    for day_result in summary["days"]:
        print(f"Day {day_result['day']}: {day_result['finalTotalPnl']:,.2f}")
    print("")
    print(f"Total PnL: {summary['overall']['totalPnl']:,.2f}")
    fills = summary["overall"]["fillStats"]
    print(
        "Fills:"
        f" aggressive_trades={fills['aggressive_trades']}"
        f" passive_trades={fills['passive_trades']}"
        f" aggressive_qty={fills['aggressive_qty']}"
        f" passive_qty={fills['passive_qty']}"
        f" clipped_orders={fills['clipped_orders']}"
        f" clipped_qty={fills['clipped_qty']}"
    )
    print("")
    product_pnl = summary["overall"]["productPnl"]
    strongest = sorted(product_pnl.items(), key=lambda item: item[1], reverse=True)[:10]
    weakest = sorted(product_pnl.items(), key=lambda item: item[1])[:10]
    print("Top products:")
    for product, value in strongest:
        print(f"  {product:30s} {value:12,.2f}")
    print("Bottom products:")
    for product, value in weakest:
        print(f"  {product:30s} {value:12,.2f}")


def strip_raw_results(summary: dict[str, Any]) -> dict[str, Any]:
    clean = dict(summary)
    clean.pop("rawResults", None)
    return clean


def write_activity_csv(results: list[DayReplay], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "day",
        "timestamp",
        "product",
        "bid_price_1",
        "bid_volume_1",
        "bid_price_2",
        "bid_volume_2",
        "bid_price_3",
        "bid_volume_3",
        "ask_price_1",
        "ask_volume_1",
        "ask_price_2",
        "ask_volume_2",
        "ask_price_3",
        "ask_volume_3",
        "mid_price",
        "profit_and_loss",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        for result in results:
            for row in result.activity_rows:
                writer.writerow(row)


def mc_summary(
    sessions: list[dict[str, Any]],
    days: list[int],
) -> dict[str, Any]:
    total_values = [session["totalPnl"] for session in sessions]
    day_stats: dict[int, list[float]] = {day: [] for day in days}
    product_stats: dict[str, list[float]] = defaultdict(list)
    for session in sessions:
        for day_result in session["days"]:
            day_stats[day_result["day"]].append(day_result["finalTotalPnl"])
        for product, value in session["productPnl"].items():
            product_stats[product].append(value)
    return {
        "overall": summarize(total_values),
        "days": {str(day): summarize(values) for day, values in day_stats.items()},
        "products": {product: summarize(values) for product, values in product_stats.items()},
        "bestSessions": sorted(sessions, key=lambda item: item["totalPnl"], reverse=True)[:5],
        "worstSessions": sorted(sessions, key=lambda item: item["totalPnl"])[:5],
    }


def run_mc_suite(
    strategy_path: Path,
    days: list[int],
    timeline: str,
    sessions: int,
    seed: int,
) -> dict[str, Any]:
    rng = random.Random(seed)
    loaded_days = [load_day_data(day, timeline) for day in days]
    session_rows: list[dict[str, Any]] = []
    for session_idx in range(sessions):
        sampled_fill = FILL_MODELS["mc"].sampled(rng)
        day_results: list[DayReplay] = []
        for day_data in loaded_days:
            day_results.append(run_day_replay(strategy_path, day_data, sampled_fill))
        total_pnl = float(sum(result.final_total_pnl for result in day_results))
        product_pnl: dict[str, float] = defaultdict(float)
        for result in day_results:
            for product, value in result.final_product_pnl.items():
                product_pnl[product] += value
        session_rows.append(
            {
                "session": session_idx,
                "seed": seed,
                "fillModel": asdict(sampled_fill),
                "totalPnl": total_pnl,
                "days": [
                    {
                        "day": result.day,
                        "finalTotalPnl": result.final_total_pnl,
                        "tradeCount": len(result.trade_history),
                    }
                    for result in day_results
                ],
                "productPnl": dict(product_pnl),
            }
        )
    return {
        "strategy": str(strategy_path),
        "timeline": timeline,
        "sessions": sessions,
        "seed": seed,
        "summary": mc_summary(session_rows, days),
        "sessionRows": session_rows,
    }


def print_mc_summary(result: dict[str, Any]) -> None:
    overall = result["summary"]["overall"]
    print(f"Strategy: {result['strategy']}")
    print(f"Timeline: {result['timeline']}")
    print(f"Sessions: {result['sessions']} seed={result['seed']}")
    print("")
    print(
        "Total PnL distribution:"
        f" mean={overall['mean']:,.2f}"
        f" std={overall['std']:,.2f}"
        f" p05={overall['p05']:,.2f}"
        f" p50={overall['p50']:,.2f}"
        f" p95={overall['p95']:,.2f}"
        f" min={overall['min']:,.2f}"
        f" max={overall['max']:,.2f}"
    )
    print("")
    print("Per-day distribution:")
    for day, stats in sorted(result["summary"]["days"].items(), key=lambda item: int(item[0])):
        print(
            f"  day {day}:"
            f" mean={stats['mean']:,.2f}"
            f" p05={stats['p05']:,.2f}"
            f" p50={stats['p50']:,.2f}"
            f" p95={stats['p95']:,.2f}"
        )


def parse_official_log(path: Path) -> dict[str, Any]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    activity_rows = list(csv.DictReader(obj["activitiesLog"].splitlines(), delimiter=";"))
    submission_trades = [
        trade
        for trade in obj.get("tradeHistory", [])
        if trade.get("buyer") == "SUBMISSION" or trade.get("seller") == "SUBMISSION"
    ]
    return {
        "submissionId": obj.get("submissionId"),
        "activityRows": activity_rows,
        "submissionTrades": submission_trades,
    }


def summarize_official_log(parsed: dict[str, Any]) -> dict[str, Any]:
    activity_rows = parsed["activityRows"]
    if not activity_rows:
        raise RuntimeError("Official log has no activity rows")
    day = int(activity_rows[0]["day"])
    final_by_product: dict[str, float] = {}
    for row in activity_rows:
        final_by_product[row["product"]] = float(row["profit_and_loss"])
    return {
        "day": day,
        "finalProductPnl": final_by_product,
        "finalTotalPnl": float(sum(final_by_product.values())),
        "tradeCount": len(parsed["submissionTrades"]),
    }


def compare_against_official(
    strategy_path: Path,
    official_log_path: Path,
    fill_model: FillModel,
) -> dict[str, Any]:
    parsed = parse_official_log(official_log_path)
    official = summarize_official_log(parsed)
    replay = run_replay_suite(strategy_path, [official["day"]], "official", fill_model)
    replay_day = replay["days"][0]
    replay_products = replay["overall"]["productPnl"]
    diffs = []
    for product, official_value in official["finalProductPnl"].items():
        replay_value = replay_products.get(product, 0.0)
        diffs.append((abs(replay_value - official_value), product, official_value, replay_value))
    diffs.sort(reverse=True)
    return {
        "strategy": str(strategy_path),
        "officialLog": str(official_log_path),
        "fillModel": fill_model.name,
        "day": official["day"],
        "officialTotalPnl": official["finalTotalPnl"],
        "replayTotalPnl": replay_day["finalTotalPnl"],
        "totalGap": replay_day["finalTotalPnl"] - official["finalTotalPnl"],
        "officialTradeCount": official["tradeCount"],
        "replayTradeCount": replay["overall"]["tradeCount"],
        "largestProductDiffs": [
            {
                "product": product,
                "officialPnl": official_value,
                "replayPnl": replay_value,
                "gap": replay_value - official_value,
            }
            for _, product, official_value, replay_value in diffs[:15]
        ],
    }


def print_official_comparison(result: dict[str, Any]) -> None:
    print(f"Strategy: {result['strategy']}")
    print(f"Official log: {result['officialLog']}")
    print(f"Day: {result['day']} fill_model={result['fillModel']}")
    print("")
    print(f"Official total: {result['officialTotalPnl']:,.2f}")
    print(f"Replay total:   {result['replayTotalPnl']:,.2f}")
    print(f"Gap:            {result['totalGap']:,.2f}")
    print("")
    print(f"Official trade count: {result['officialTradeCount']}")
    print(f"Replay trade count:   {result['replayTradeCount']}")
    print("")
    print("Largest product gaps:")
    for row in result["largestProductDiffs"]:
        print(
            f"  {row['product']:30s}"
            f" official={row['officialPnl']:10,.2f}"
            f" replay={row['replayPnl']:10,.2f}"
            f" gap={row['gap']:10,.2f}"
        )


def command_replay(args: argparse.Namespace) -> None:
    strategy = resolve_strategy(args.strategy)
    fill_model = FILL_MODELS[args.fill_model]
    summary = run_replay_suite(strategy, args.days, args.timeline, fill_model)
    print_replay_summary(summary)
    if args.activity_out:
        write_activity_csv(summary["rawResults"], Path(args.activity_out).expanduser())
        print(f"\nSaved activity CSV to {Path(args.activity_out).expanduser()}")
    if args.json_out:
        path = Path(args.json_out).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(strip_raw_results(summary), indent=2), encoding="utf-8")
        print(f"Saved JSON summary to {path}")


def command_mc(args: argparse.Namespace) -> None:
    strategy = resolve_strategy(args.strategy)
    result = run_mc_suite(strategy, args.days, args.timeline, args.sessions, args.seed)
    print_mc_summary(result)
    if args.json_out:
        path = Path(args.json_out).expanduser()
    else:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        path = RESULTS_DIR / f"{timestamp_slug()}_{strategy.stem}_round5_mc.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"\nSaved MC summary to {path}")


def command_compare_official(args: argparse.Namespace) -> None:
    strategy = resolve_strategy(args.strategy)
    official_path = Path(args.official_log).expanduser()
    if not official_path.is_file():
        raise SystemExit(f"Official log not found: {official_path}")
    fill_model = FILL_MODELS[args.fill_model]
    result = compare_against_official(strategy, official_path, fill_model)
    print_official_comparison(result)
    if args.json_out:
        path = Path(args.json_out).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"\nSaved comparison JSON to {path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Round 5 research backtester built directly on the raw public prices/trades, "
            "using the official-style 1000-step timeline by default."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    replay = subparsers.add_parser("replay", help="Run deterministic replay on one or more days")
    replay.add_argument("strategy", help="Trader file path")
    replay.add_argument("--days", nargs="+", type=int, default=[2, 3, 4], help="Round 5 days to replay")
    replay.add_argument("--timeline", choices=sorted(TIMELINES), default="official")
    replay.add_argument("--fill-model", choices=sorted(FILL_MODELS), default="official")
    replay.add_argument("--activity-out", help="Optional activity CSV output path")
    replay.add_argument("--json-out", help="Optional JSON summary path")
    replay.set_defaults(func=command_replay)

    mc = subparsers.add_parser("mc", help="Run fill / queue Monte Carlo on one or more days")
    mc.add_argument("strategy", help="Trader file path")
    mc.add_argument("--days", nargs="+", type=int, default=[2, 3, 4], help="Round 5 days to replay")
    mc.add_argument("--timeline", choices=sorted(TIMELINES), default="official")
    mc.add_argument("--sessions", type=int, default=40, help="Number of Monte Carlo sessions")
    mc.add_argument("--seed", type=int, default=20260428, help="RNG seed")
    mc.add_argument("--json-out", help="Optional JSON output path")
    mc.set_defaults(func=command_mc)

    compare = subparsers.add_parser("compare-official", help="Compare replay against an official submission log")
    compare.add_argument("strategy", help="Trader file path")
    compare.add_argument("official_log", help="Official log JSON path")
    compare.add_argument("--fill-model", choices=sorted(FILL_MODELS), default="official")
    compare.add_argument("--json-out", help="Optional JSON output path")
    compare.set_defaults(func=command_compare_official)

    return parser


def main() -> None:
    ensure_paths()
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
