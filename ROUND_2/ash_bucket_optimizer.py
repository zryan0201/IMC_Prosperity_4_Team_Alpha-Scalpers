from __future__ import annotations

import csv
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = (Path(__file__).resolve().parent / '../ROUND_1/ROUND1 Data Set')
DAYS = (-2, -1, 0)
PRODUCT = "ASH_COATED_OSMIUM"

ASH_ANCHOR = 10_000.0
ASH_DAY_BIAS_BLEND = 0.35
ASH_HISTORY_LENGTH = 36
ASH_HISTORY_FAIR_BLEND = 0.40
FUTURE_STEPS = 10

EDGE_BINS = [
    (0.0, 2.0),
    (2.0, 4.0),
    (4.0, 6.0),
    (6.0, 8.0),
    (8.0, 10.0),
    (10.0, 100.0),
]
ALLOCATION_BANDS = [
    ("mid", (2.0, 4.0)),
    ("strong", (4.0, 8.0)),
    ("tail", (8.0, 100.0)),
]

CANDIDATE_THRESHOLDS = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0]
CAPACITY_STEP = 4
TOTAL_CAPACITY = 80


@dataclass
class TradeEvent:
    day: int
    timestamp: int
    price: float
    quantity: int
    fair_value: float
    future_mid: float


@dataclass
class SimulationResult:
    total_pnl: float
    day_pnls: Dict[int, float]
    core_capacity: int
    medium_capacity: int
    tail_capacity: int
    medium_threshold: float
    tail_threshold: float


def load_price_rows(day: int) -> List[dict[str, str]]:
    path = ROOT / f"prices_round_1_day_{day}.csv"
    rows: List[dict[str, str]] = []
    with path.open() as file:
        for row in csv.DictReader(file, delimiter=";"):
            if row["product"] != PRODUCT:
                continue
            rows.append(row)
    return rows


def load_trade_rows(day: int) -> List[dict[str, str]]:
    path = ROOT / f"trades_round_1_day_{day}.csv"
    rows: List[dict[str, str]] = []
    with path.open() as file:
        for row in csv.DictReader(file, delimiter=";"):
            if row["symbol"] != PRODUCT:
                continue
            rows.append(row)
    return rows


def build_fair_series(price_rows: List[dict[str, str]]) -> Tuple[List[int], Dict[int, float], Dict[int, float]]:
    timestamps: List[int] = []
    fair_by_ts: Dict[int, float] = {}
    future_mid_by_ts: Dict[int, float] = {}

    history: List[float] = []
    open_mid: float | None = None
    mids: List[float] = []

    for row in price_rows:
        ts = int(row["timestamp"])
        bid_1 = row["bid_price_1"].strip()
        ask_1 = row["ask_price_1"].strip()
        if bid_1 and ask_1:
            mid = (float(bid_1) + float(ask_1)) / 2.0
        elif bid_1:
            mid = float(bid_1) + 8.0
        elif ask_1:
            mid = float(ask_1) - 8.0
        else:
            # Empty snapshots with mid_price=0 are placeholders, not real market states.
            continue
        if open_mid is None:
            open_mid = mid
        history.append(mid)
        if len(history) > ASH_HISTORY_LENGTH:
            history = history[-ASH_HISTORY_LENGTH:]
        history_avg = sum(history) / len(history)
        base_fair = (1.0 - ASH_DAY_BIAS_BLEND) * ASH_ANCHOR + ASH_DAY_BIAS_BLEND * open_mid
        fair = (1.0 - ASH_HISTORY_FAIR_BLEND) * base_fair + ASH_HISTORY_FAIR_BLEND * history_avg
        timestamps.append(ts)
        mids.append(mid)
        fair_by_ts[ts] = fair

    for index, ts in enumerate(timestamps):
        future_index = min(len(timestamps) - 1, index + FUTURE_STEPS)
        future_mid_by_ts[ts] = mids[future_index]
    return timestamps, fair_by_ts, future_mid_by_ts


def match_trade_events(day: int) -> List[TradeEvent]:
    price_rows = load_price_rows(day)
    trade_rows = load_trade_rows(day)
    timestamps, fair_by_ts, future_mid_by_ts = build_fair_series(price_rows)
    final_mid = float(price_rows[-1]["mid_price"])

    events: List[TradeEvent] = []
    for row in trade_rows:
        ts = int(row["timestamp"])
        idx = bisect_right(timestamps, ts) - 1
        if idx < 0:
            continue
        matched_ts = timestamps[idx]
        events.append(
            TradeEvent(
                day=day,
                timestamp=ts,
                price=float(row["price"]),
                quantity=int(row["quantity"]),
                fair_value=fair_by_ts[matched_ts],
                future_mid=future_mid_by_ts.get(matched_ts, final_mid),
            )
        )
    return events


def bucket_label(lower: float, upper: float) -> str:
    upper_text = f"{int(upper)}+" if upper >= 100 else f"{int(upper)}"
    return f"[{lower:.0f},{upper_text})"


def summarize_edge_curve(events: List[TradeEvent]) -> None:
    print("Edge Curve by |price - fair|")
    for lower, upper in EDGE_BINS:
        buy_qty = 0
        buy_edge = 0.0
        sell_qty = 0
        sell_edge = 0.0
        for event in events:
            buy_gap = event.fair_value - event.price
            sell_gap = event.price - event.fair_value
            if lower <= buy_gap < upper:
                buy_qty += event.quantity
                buy_edge += (event.future_mid - event.price) * event.quantity
            if lower <= sell_gap < upper:
                sell_qty += event.quantity
                sell_edge += (event.price - event.future_mid) * event.quantity
        print(
            f"{bucket_label(lower, upper):>8}  "
            f"buy_qty={buy_qty:4d}  buy_avg_edge={(buy_edge / buy_qty) if buy_qty else 0.0:6.2f}  "
            f"sell_qty={sell_qty:4d}  sell_avg_edge={(sell_edge / sell_qty) if sell_qty else 0.0:6.2f}"
        )
    print()


def allowed_capacity(
    edge: float,
    core_capacity: int,
    medium_capacity: int,
    tail_capacity: int,
    medium_threshold: float,
    tail_threshold: float,
) -> int:
    if edge < 0.0:
        return 0
    capacity = core_capacity
    if edge >= medium_threshold:
        capacity += medium_capacity
    if edge >= tail_threshold:
        capacity += tail_capacity
    return capacity


def simulate_bucket_policy(
    events: List[TradeEvent],
    final_mid_by_day: Dict[int, float],
    core_capacity: int,
    medium_capacity: int,
    tail_capacity: int,
    medium_threshold: float,
    tail_threshold: float,
) -> SimulationResult:
    position_by_day: Dict[int, int] = {day: 0 for day in DAYS}
    cash_by_day: Dict[int, float] = {day: 0.0 for day in DAYS}

    for event in events:
        day = event.day
        position = position_by_day[day]

        buy_edge = event.fair_value - event.price
        long_cap = allowed_capacity(
            buy_edge,
            core_capacity,
            medium_capacity,
            tail_capacity,
            medium_threshold,
            tail_threshold,
        )
        if long_cap > position:
            buy_qty = min(event.quantity, long_cap - position)
            if buy_qty > 0:
                position += buy_qty
                cash_by_day[day] -= buy_qty * event.price

        sell_edge = event.price - event.fair_value
        short_cap = allowed_capacity(
            sell_edge,
            core_capacity,
            medium_capacity,
            tail_capacity,
            medium_threshold,
            tail_threshold,
        )
        if short_cap > -position:
            sell_qty = min(event.quantity, short_cap + position)
            if sell_qty > 0:
                position -= sell_qty
                cash_by_day[day] += sell_qty * event.price

        position_by_day[day] = position

    day_pnls = {
        day: cash_by_day[day] + position_by_day[day] * final_mid_by_day[day]
        for day in DAYS
    }
    total_pnl = sum(day_pnls.values())
    return SimulationResult(
        total_pnl=total_pnl,
        day_pnls=day_pnls,
        core_capacity=core_capacity,
        medium_capacity=medium_capacity,
        tail_capacity=tail_capacity,
        medium_threshold=medium_threshold,
        tail_threshold=tail_threshold,
    )


def simulate_band_only(
    events: List[TradeEvent],
    final_mid_by_day: Dict[int, float],
    lower: float,
    upper: float,
    capacity: int,
) -> SimulationResult:
    position_by_day: Dict[int, int] = {day: 0 for day in DAYS}
    cash_by_day: Dict[int, float] = {day: 0.0 for day in DAYS}

    for event in events:
        day = event.day
        position = position_by_day[day]
        buy_edge = event.fair_value - event.price
        sell_edge = event.price - event.fair_value

        if lower <= buy_edge < upper:
            buy_qty = min(event.quantity, capacity - position)
            if buy_qty > 0:
                position += buy_qty
                cash_by_day[day] -= buy_qty * event.price
        elif lower <= sell_edge < upper:
            sell_qty = min(event.quantity, capacity + position)
            if sell_qty > 0:
                position -= sell_qty
                cash_by_day[day] += sell_qty * event.price

        position_by_day[day] = position

    day_pnls = {
        day: cash_by_day[day] + position_by_day[day] * final_mid_by_day[day]
        for day in DAYS
    }
    total_pnl = sum(day_pnls.values())
    return SimulationResult(
        total_pnl=total_pnl,
        day_pnls=day_pnls,
        core_capacity=capacity,
        medium_capacity=0,
        tail_capacity=0,
        medium_threshold=lower,
        tail_threshold=upper,
    )


def optimize_buckets(events: List[TradeEvent], final_mid_by_day: Dict[int, float]) -> List[SimulationResult]:
    results: List[SimulationResult] = []
    for medium_threshold in CANDIDATE_THRESHOLDS:
        for tail_threshold in CANDIDATE_THRESHOLDS:
            if tail_threshold <= medium_threshold:
                continue
            for core_capacity in range(0, TOTAL_CAPACITY + CAPACITY_STEP, CAPACITY_STEP):
                for medium_capacity in range(0, TOTAL_CAPACITY - core_capacity + CAPACITY_STEP, CAPACITY_STEP):
                    tail_capacity = TOTAL_CAPACITY - core_capacity - medium_capacity
                    result = simulate_bucket_policy(
                        events=events,
                        final_mid_by_day=final_mid_by_day,
                        core_capacity=core_capacity,
                        medium_capacity=medium_capacity,
                        tail_capacity=tail_capacity,
                        medium_threshold=medium_threshold,
                        tail_threshold=tail_threshold,
                    )
                    results.append(result)
    return sorted(results, key=lambda item: item.total_pnl, reverse=True)


def greedy_band_allocation(events: List[TradeEvent], final_mid_by_day: Dict[int, float]) -> None:
    print("\nBand Marginal Allocation")
    increments: List[Tuple[float, str, int]] = []
    for band_name, (lower, upper) in ALLOCATION_BANDS:
        prev_total = 0.0
        print(f"{band_name} band [{lower:.0f},{'+' if upper >= 100 else f'{upper:.0f}'})")
        for capacity in range(CAPACITY_STEP, TOTAL_CAPACITY + CAPACITY_STEP, CAPACITY_STEP):
            result = simulate_band_only(
                events=events,
                final_mid_by_day=final_mid_by_day,
                lower=lower,
                upper=upper,
                capacity=capacity,
            )
            delta = result.total_pnl - prev_total
            print(f"  cap={capacity:2d} total={result.total_pnl:8.1f} delta={delta:7.1f}")
            increments.append((delta, band_name, capacity))
            prev_total = result.total_pnl
        print()

    increments.sort(reverse=True)
    allocation = {band_name: 0 for band_name, _ in ALLOCATION_BANDS}
    chosen = increments[: TOTAL_CAPACITY // CAPACITY_STEP]
    for _, band_name, _ in chosen:
        allocation[band_name] += CAPACITY_STEP

    print("Greedy 80-Lot Allocation from Marginal Blocks")
    for delta, band_name, capacity in chosen:
        print(f"  {band_name:6s}  to_cap={capacity:2d}  marginal_pnl={delta:7.1f}")
    print(f"Recommended reserved capacity: {allocation}")


def main() -> None:
    all_events: List[TradeEvent] = []
    final_mid_by_day: Dict[int, float] = {}
    for day in DAYS:
        price_rows = load_price_rows(day)
        final_mid_by_day[day] = float(price_rows[-1]["mid_price"])
        all_events.extend(match_trade_events(day))

    summarize_edge_curve(all_events)

    ranked = optimize_buckets(all_events, final_mid_by_day)
    print("Top Bucket Allocations")
    for result in ranked[:10]:
        print(
            f"core={result.core_capacity:2d}  "
            f"medium={result.medium_capacity:2d}  "
            f"tail={result.tail_capacity:2d}  "
            f"medium_thr={result.medium_threshold:>4.1f}  "
            f"tail_thr={result.tail_threshold:>4.1f}  "
            f"total={result.total_pnl:8.1f}  "
            f"days={result.day_pnls}"
        )
    greedy_band_allocation(all_events, final_mid_by_day)


if __name__ == "__main__":
    main()
