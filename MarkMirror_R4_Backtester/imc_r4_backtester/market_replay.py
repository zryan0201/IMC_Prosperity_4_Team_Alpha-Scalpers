from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .datamodel_adapter import ConversionObservation, Listing, Observation, OrderDepth, Trade, TradingState


@dataclass(frozen=True)
class BookSnapshot:
    day: int
    timestamp: int
    product: str
    bids: tuple[tuple[int, int], ...]
    asks: tuple[tuple[int, int], ...]
    mid_price: float
    reference_pnl: float


@dataclass(frozen=True)
class ObservationSnapshot:
    timestamp: int
    plain_values: dict[str, int]
    conversion_values: dict[str, ConversionObservation]


@dataclass
class DayData:
    day: int
    products: list[str]
    timestamps: list[int]
    books: dict[int, dict[str, BookSnapshot]]
    trades: dict[int, dict[str, list[Trade]]]
    observations: dict[int, ObservationSnapshot]


@dataclass
class TickWindow:
    current_timestamp: int
    next_timestamp: int | None
    visible_market_trades: dict[str, list[Trade]]
    forward_interval_trades: dict[str, list[Trade]]


def _parse_levels(row: dict[str, str], side: str) -> tuple[tuple[int, int], ...]:
    price_keys = [f"{side}_price_1", f"{side}_price_2", f"{side}_price_3"]
    volume_keys = [f"{side}_volume_1", f"{side}_volume_2", f"{side}_volume_3"]
    levels: list[tuple[int, int]] = []
    for p_key, v_key in zip(price_keys, volume_keys):
        raw_price = row.get(p_key, "")
        raw_volume = row.get(v_key, "")
        if raw_price == "" or raw_volume == "":
            continue
        price = int(float(raw_price))
        volume = abs(int(float(raw_volume)))
        levels.append((price, volume))
    return tuple(levels)


def _load_prices(path: Path) -> list[BookSnapshot]:
    snapshots: list[BookSnapshot] = []
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        for row in reader:
            snapshots.append(
                BookSnapshot(
                    day=int(row["day"]),
                    timestamp=int(row["timestamp"]),
                    product=row["product"],
                    bids=_parse_levels(row, "bid"),
                    asks=_parse_levels(row, "ask"),
                    mid_price=float(row["mid_price"]),
                    reference_pnl=float(row["profit_and_loss"]),
                )
            )
    return snapshots


def _load_trades(path: Path) -> list[Trade]:
    trades: list[Trade] = []
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        for row in reader:
            trades.append(
                Trade(
                    symbol=row["symbol"],
                    price=int(float(row["price"])),
                    quantity=int(row["quantity"]),
                    buyer=row["buyer"] or None,
                    seller=row["seller"] or None,
                    timestamp=int(row["timestamp"]),
                )
            )
    return trades


def _load_observations(path: Path) -> dict[int, ObservationSnapshot]:
    if not path.exists():
        return {}
    snapshots: dict[int, ObservationSnapshot] = {}
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            ts = int(row["timestamp"])
            snapshots[ts] = ObservationSnapshot(
                timestamp=ts,
                plain_values={},
                conversion_values={
                    "MAGNIFICENT_MACARONS": ConversionObservation(
                        bidPrice=float(row["bidPrice"]),
                        askPrice=float(row["askPrice"]),
                        transportFees=float(row["transportFees"]),
                        exportTariff=float(row["exportTariff"]),
                        importTariff=float(row["importTariff"]),
                        sugarPrice=float(row["sugarPrice"]),
                        sunlightIndex=float(row["sunlightIndex"]),
                    )
                },
            )
    return snapshots


def load_day_data(data_dir: Path, round_num: int, day: int) -> DayData:
    prices = _load_prices(data_dir / f"prices_round_{round_num}_day_{day}.csv")
    trades = _load_trades(data_dir / f"trades_round_{round_num}_day_{day}.csv")
    observations = _load_observations(data_dir / f"observations_round_{round_num}_day_{day}.csv")

    books: dict[int, dict[str, BookSnapshot]] = defaultdict(dict)
    for snapshot in prices:
        books[snapshot.timestamp][snapshot.product] = snapshot
    products = sorted({snapshot.product for snapshot in prices})
    timestamps = sorted(books)

    trades_by_ts: dict[int, dict[str, list[Trade]]] = defaultdict(lambda: defaultdict(list))
    for trade in trades:
        trades_by_ts[trade.timestamp][trade.symbol].append(trade)

    return DayData(
        day=day,
        products=products,
        timestamps=timestamps,
        books=books,
        trades=trades_by_ts,
        observations=observations,
    )


def slice_day_data(day_data: DayData, *, max_timestamp: int | None) -> DayData:
    if max_timestamp is None:
        return day_data
    timestamps = [timestamp for timestamp in day_data.timestamps if timestamp <= max_timestamp]
    books = {timestamp: day_data.books[timestamp] for timestamp in timestamps}
    trades = {
        timestamp: symbols
        for timestamp, symbols in day_data.trades.items()
        if timestamp <= max_timestamp
    }
    observations = {
        timestamp: snapshot
        for timestamp, snapshot in day_data.observations.items()
        if timestamp <= max_timestamp
    }
    return DayData(
        day=day_data.day,
        products=list(day_data.products),
        timestamps=timestamps,
        books=books,
        trades=trades,
        observations=observations,
    )


def make_order_depth(snapshot: BookSnapshot) -> OrderDepth:
    depth = OrderDepth()
    for price, quantity in snapshot.bids:
        depth.buy_orders[int(price)] = int(quantity)
    for price, quantity in snapshot.asks:
        depth.sell_orders[int(price)] = -int(quantity)
    return depth


def build_state(
    *,
    timestamp: int,
    books: dict[str, BookSnapshot],
    products: Iterable[str],
    visible_market_trades: dict[str, list[Trade]],
    own_trades: dict[str, list[Trade]],
    positions: dict[str, int],
    trader_data: str,
    observations: ObservationSnapshot | None,
) -> TradingState:
    listings = {product: Listing(product, product, 1) for product in products}
    order_depths = {product: make_order_depth(snapshot) for product, snapshot in books.items()}
    observation = Observation(
        plainValueObservations={} if observations is None else observations.plain_values,
        conversionObservations={} if observations is None else observations.conversion_values,
    )
    return TradingState(
        traderData=trader_data,
        timestamp=timestamp,
        listings=listings,
        order_depths=order_depths,
        own_trades={product: list(own_trades.get(product, [])) for product in products},
        market_trades={product: list(visible_market_trades.get(product, [])) for product in products},
        position={product: int(positions.get(product, 0)) for product in products if positions.get(product, 0) != 0},
        observations=observation,
    )


def make_tick_windows(day_data: DayData) -> list[TickWindow]:
    windows: list[TickWindow] = []
    timestamps = day_data.timestamps
    prev_ts = None
    for idx, current_ts in enumerate(timestamps):
        next_ts = timestamps[idx + 1] if idx + 1 < len(timestamps) else None
        visible: dict[str, list[Trade]] = defaultdict(list)
        if prev_ts is not None:
            for trade_ts in sorted(ts for ts in day_data.trades if prev_ts < ts <= current_ts):
                for symbol, trades in day_data.trades[trade_ts].items():
                    visible[symbol].extend(trades)
        forward: dict[str, list[Trade]] = defaultdict(list)
        if next_ts is not None:
            for trade_ts in sorted(ts for ts in day_data.trades if current_ts < ts <= next_ts):
                for symbol, trades in day_data.trades[trade_ts].items():
                    forward[symbol].extend(trades)
        windows.append(
            TickWindow(
                current_timestamp=current_ts,
                next_timestamp=next_ts,
                visible_market_trades=dict(visible),
                forward_interval_trades=dict(forward),
            )
        )
        prev_ts = current_ts
    return windows
