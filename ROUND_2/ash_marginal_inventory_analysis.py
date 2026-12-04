from __future__ import annotations

import csv
import json
import math
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = (Path(__file__).resolve().parent / '../ROUND_1/ROUND1 Data Set')
ROUND2_ROOT = (Path(__file__).resolve().parent / '.')

DAYS = (-2, -1, 0)
PRODUCT = "ASH_COATED_OSMIUM"
MAX_POSITION = 80

ASH_ANCHOR = 10_000.0
ASH_DAY_BIAS_BLEND = 0.35
ASH_HISTORY_LENGTH = 36
ASH_HISTORY_FAIR_BLEND = 0.40

SIDE_BUY = "buy"
SIDE_SELL = "sell"

POSITION_BUCKETS = (0, 20, 40, 60, 70)
TARGET_POSITION_BUCKETS = (48, 60, 68, 76)
EDGE_BUCKETS = (
    (0.0, 4.0, "0-4"),
    (4.0, 8.0, "4-8"),
    (8.0, 100.0, "8+"),
)
TARGET_EDGE_BUCKETS = (
    (2.0, 4.0, "2-4"),
    (4.0, 6.0, "4-6"),
    (6.0, 8.0, "6-8"),
    (8.0, 100.0, "8+"),
)

LOGS = {
    "272808": Path('private_official_logs/272808.log'),
    "287373": Path('private_official_logs/287373.log'),
    "288650": Path('private_official_logs/288650.log'),
}


@dataclass
class BookState:
    timestamp: int
    best_bid: Optional[int]
    best_ask: Optional[int]
    buy_levels: List[Tuple[int, int]]
    sell_levels: List[Tuple[int, int]]
    mid: float
    center: float
    fair: float


@dataclass
class EventRecord:
    day: int
    timestamp: int
    side: str
    price: float
    quantity: int
    fair: float
    edge: float
    rail_depth: float
    rail_bucket: str
    intensity_score: float
    intensity_bucket: str
    base_value: float
    better_qty: int
    avg_better_improvement: float
    crowd_value: float


def infer_mid_and_center(row: dict[str, str]) -> Tuple[float, float]:
    bid_1 = float(row["bid_price_1"]) if row["bid_price_1"] else None
    ask_1 = float(row["ask_price_1"]) if row["ask_price_1"] else None
    if bid_1 is not None and ask_1 is not None:
        mid = (bid_1 + ask_1) / 2.0
        center = mid
    elif bid_1 is not None:
        mid = bid_1 + 8.0
        center = bid_1 + 8.0
    elif ask_1 is not None:
        mid = ask_1 - 8.0
        center = ask_1 - 8.0
    else:
        mid = float(row["mid_price"])
        center = mid
    return mid, center


def build_round1_books() -> Dict[int, List[BookState]]:
    books_by_day: Dict[int, List[BookState]] = {}
    for day in DAYS:
        history: List[float] = []
        open_mid: Optional[float] = None
        rows: List[BookState] = []
        with (ROOT / f"prices_round_1_day_{day}.csv").open() as file:
            reader = csv.DictReader(file, delimiter=";")
            for row in reader:
                if row["product"] != PRODUCT:
                    continue
                buy_levels: List[Tuple[int, int]] = []
                sell_levels: List[Tuple[int, int]] = []
                for level in (1, 2, 3):
                    bid_price = row[f"bid_price_{level}"].strip()
                    bid_volume = row[f"bid_volume_{level}"].strip()
                    ask_price = row[f"ask_price_{level}"].strip()
                    ask_volume = row[f"ask_volume_{level}"].strip()
                    if bid_price:
                        buy_levels.append((int(float(bid_price)), int(float(bid_volume))))
                    if ask_price:
                        sell_levels.append((int(float(ask_price)), int(float(ask_volume))))
                if not buy_levels and not sell_levels:
                    continue
                mid, center = infer_mid_and_center(row)
                if open_mid is None:
                    open_mid = mid
                history.append(mid)
                if len(history) > ASH_HISTORY_LENGTH:
                    history = history[-ASH_HISTORY_LENGTH:]
                history_avg = sum(history) / len(history)
                base_fair = (1.0 - ASH_DAY_BIAS_BLEND) * ASH_ANCHOR + ASH_DAY_BIAS_BLEND * open_mid
                fair = (1.0 - ASH_HISTORY_FAIR_BLEND) * base_fair + ASH_HISTORY_FAIR_BLEND * history_avg
                rows.append(
                    BookState(
                        timestamp=int(row["timestamp"]),
                        best_bid=buy_levels[0][0] if buy_levels else None,
                        best_ask=sell_levels[0][0] if sell_levels else None,
                        buy_levels=buy_levels,
                        sell_levels=sell_levels,
                        mid=mid,
                        center=center,
                        fair=fair,
                    )
                )
        books_by_day[day] = rows
    return books_by_day


def build_round1_trades() -> Dict[int, List[Tuple[int, float, int]]]:
    trades_by_day: Dict[int, List[Tuple[int, float, int]]] = {}
    for day in DAYS:
        rows: List[Tuple[int, float, int]] = []
        with (ROOT / f"trades_round_1_day_{day}.csv").open() as file:
            reader = csv.DictReader(file, delimiter=";")
            for row in reader:
                if row["symbol"] != PRODUCT:
                    continue
                rows.append((int(row["timestamp"]), float(row["price"]), int(row["quantity"])))
        trades_by_day[day] = rows
    return trades_by_day


def make_ts_index(books: Dict[int, List[BookState]]) -> Dict[int, List[int]]:
    return {day: [row.timestamp for row in rows] for day, rows in books.items()}


def snapshot_at(day: int, ts: int, books: Dict[int, List[BookState]], ts_index: Dict[int, List[int]]) -> Tuple[BookState, int]:
    index = bisect_right(ts_index[day], ts) - 1
    if index < 0:
        index = 0
    return books[day][index], index


def edge_bucket(edge: float) -> str:
    for lower, upper, label in EDGE_BUCKETS:
        if lower <= edge < upper:
            return label
    return "8+"


def rail_depth_and_bucket(side: str, price: float, book: BookState) -> Tuple[float, str]:
    if side == SIDE_BUY:
        if book.best_bid is None:
            return 0.0, "no_bid"
        depth = max(0.0, float(book.best_bid) - price)
    else:
        if book.best_ask is None:
            return 0.0, "no_ask"
        depth = max(0.0, price - float(book.best_ask))
    if depth < 1.0:
        return depth, "touch"
    return depth, "deep"


def build_tail_history(
    books: Dict[int, List[BookState]],
    ts_index: Dict[int, List[int]],
    trades: Dict[int, List[Tuple[int, float, int]]],
) -> Dict[int, List[Tuple[int, str, float, int]]]:
    by_day: Dict[int, List[Tuple[int, str, float, int]]] = {}
    for day in DAYS:
        events: List[Tuple[int, str, float, int]] = []
        for ts, price, qty in trades[day]:
            book, _ = snapshot_at(day, ts, books, ts_index)
            buy_edge = book.fair - price
            sell_edge = price - book.fair
            if buy_edge >= 4.0:
                events.append((ts, SIDE_BUY, buy_edge, qty))
            if sell_edge >= 4.0:
                events.append((ts, SIDE_SELL, sell_edge, qty))
        by_day[day] = events
    return by_day


def intensity_score(day: int, ts: int, side: str, tail_events: Dict[int, List[Tuple[int, str, float, int]]]) -> float:
    score = 0.0
    for event_ts, event_side, event_edge, qty in tail_events[day]:
        if event_ts >= ts or event_side != side:
            continue
        dt = ts - event_ts
        if dt > 2000:
            continue
        weight = 1.0 if dt <= 1000 else 0.5
        deep_bonus = 1.0 if event_edge >= 8.0 else 0.0
        score += qty * weight * (1.0 + deep_bonus)
    return score


def quantile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(math.ceil(q * len(ordered))) - 1))
    return ordered[index]


def intensity_bucket(score: float, low_cut: float, high_cut: float) -> str:
    if score <= 0.0:
        return "none"
    if score <= low_cut:
        return "low"
    if score <= high_cut:
        return "med"
    return "high"


def exit_index_for_reversion(side: str, fair: float, entry_index: int, books: List[BookState]) -> int:
    max_ts = books[entry_index].timestamp + 2000
    last_index = entry_index
    for idx in range(entry_index + 1, len(books)):
        if books[idx].timestamp > max_ts:
            break
        last_index = idx
        if side == SIDE_BUY and books[idx].mid >= fair:
            return idx
        if side == SIDE_SELL and books[idx].mid <= fair:
            return idx
    return last_index


def future_better_stats(
    side: str,
    price: float,
    entry_ts: int,
    exit_ts: int,
    trades: List[Tuple[int, float, int]],
    start_index: int,
) -> Tuple[int, float]:
    better_qty = 0
    better_value = 0.0
    for idx in range(start_index + 1, len(trades)):
        trade_ts, future_price, qty = trades[idx]
        if trade_ts > exit_ts:
            break
        if side == SIDE_BUY and future_price <= price - 1.0:
            better_qty += qty
            better_value += (price - future_price) * qty
        if side == SIDE_SELL and future_price >= price + 1.0:
            better_qty += qty
            better_value += (future_price - price) * qty
    if better_qty <= 0:
        return 0, 0.0
    return better_qty, better_value / better_qty


def marginal_value_for_position(record: EventRecord, used_inventory: int) -> float:
    remaining_after = max(0, MAX_POSITION - (used_inventory + 1))
    if record.better_qty <= 0:
        return record.base_value
    crowded_qty = max(0, record.better_qty - remaining_after)
    crowded_share = crowded_qty / record.better_qty
    penalty = crowded_share * record.avg_better_improvement
    return record.base_value - penalty


def build_round1_records() -> Tuple[List[EventRecord], float, float]:
    books = build_round1_books()
    ts_index = make_ts_index(books)
    trades = build_round1_trades()
    tail_events = build_tail_history(books, ts_index, trades)

    raw_rows: List[dict[str, object]] = []
    intensity_scores: List[float] = []

    for day in DAYS:
        day_trades = trades[day]
        trade_ts_index = [ts for ts, _, _ in day_trades]
        for trade_index, (ts, price, qty) in enumerate(day_trades):
            book, book_index = snapshot_at(day, ts, books, ts_index)
            buy_edge = book.fair - price
            sell_edge = price - book.fair
            if buy_edge < 2.0 and sell_edge < 2.0:
                continue
            side = SIDE_BUY if buy_edge >= sell_edge else SIDE_SELL
            edge = max(buy_edge, sell_edge)
            rail_depth, rail_bucket = rail_depth_and_bucket(side, price, book)
            score = intensity_score(day, ts, side, tail_events)
            intensity_scores.append(score)
            exit_index = exit_index_for_reversion(side, book.fair, book_index, books[day])
            exit_mid = books[day][exit_index].mid
            exit_ts = books[day][exit_index].timestamp
            base_value = exit_mid - price if side == SIDE_BUY else price - exit_mid
            better_qty, avg_better = future_better_stats(side, price, ts, exit_ts, day_trades, trade_index)
            raw_rows.append(
                {
                    "day": day,
                    "timestamp": ts,
                    "side": side,
                    "price": price,
                    "quantity": qty,
                    "fair": book.fair,
                    "edge": edge,
                    "rail_depth": rail_depth,
                    "rail_bucket": rail_bucket,
                    "intensity_score": score,
                    "base_value": base_value,
                    "better_qty": better_qty,
                    "avg_better": avg_better,
                }
            )

    positive_scores = [score for score in intensity_scores if score > 0.0]
    low_cut = quantile(positive_scores, 0.5)
    high_cut = quantile(positive_scores, 0.8)

    records: List[EventRecord] = []
    for row in raw_rows:
        intensity = intensity_bucket(float(row["intensity_score"]), low_cut, high_cut)
        records.append(
            EventRecord(
                day=int(row["day"]),
                timestamp=int(row["timestamp"]),
                side=str(row["side"]),
                price=float(row["price"]),
                quantity=int(row["quantity"]),
                fair=float(row["fair"]),
                edge=float(row["edge"]),
                rail_depth=float(row["rail_depth"]),
                rail_bucket=str(row["rail_bucket"]),
                intensity_score=float(row["intensity_score"]),
                intensity_bucket=intensity,
                base_value=float(row["base_value"]),
                better_qty=int(row["better_qty"]),
                avg_better_improvement=float(row["avg_better"]),
                crowd_value=float(row["avg_better"]) * int(row["better_qty"]),
            )
        )
    return records, low_cut, high_cut


def fmt(value: float) -> str:
    return f"{value:6.2f}"


def summarize_allocator_surface(records: List[EventRecord]) -> None:
    print("Allocator Surface from Round1 ASH")
    print("Columns are estimated marginal value of taking one more unit at that state.")
    print()

    buy_records = [row for row in records if row.side == SIDE_BUY]
    sell_records = [row for row in records if row.side == SIDE_SELL]

    for side_name, side_records in (("BUY", buy_records), ("SELL", sell_records)):
        print(f"{side_name} side")
        for rail_bucket in ("touch", "deep"):
            print(f"  rail={rail_bucket}")
            for intensity in ("none", "low", "med", "high"):
                bucket = [row for row in side_records if row.rail_bucket == rail_bucket and row.intensity_bucket == intensity]
                if not bucket:
                    continue
                print(f"    intensity={intensity}")
                for lower, upper, label in EDGE_BUCKETS:
                    edge_rows = [row for row in bucket if lower <= row.edge < upper]
                    if len(edge_rows) < 10:
                        continue
                    values = [mean(marginal_value_for_position(row, pos) for row in edge_rows) for pos in POSITION_BUCKETS]
                    counts = len(edge_rows)
                    base = mean(row.base_value for row in edge_rows)
                    better = mean(row.avg_better_improvement for row in edge_rows if row.better_qty > 0) if any(row.better_qty > 0 for row in edge_rows) else 0.0
                    print(
                        f"      edge={label:>3} n={counts:4d} base={fmt(base)} better={fmt(better)} "
                        + " ".join(f"pos{pos:02d}={fmt(val)}" for pos, val in zip(POSITION_BUCKETS, values))
                    )
        print()


def summarize_targeted_buy_surface(records: List[EventRecord]) -> None:
    print("Targeted Buy Diagnostics")
    print("These buckets are meant to answer whether the next long unit is still worth taking when we are already heavy.")
    print()
    buy_records = [row for row in records if row.side == SIDE_BUY and row.rail_bucket == "touch"]
    for intensity in ("none", "low", "med", "high"):
        bucket = [row for row in buy_records if row.intensity_bucket == intensity]
        if not bucket:
            continue
        print(f"  intensity={intensity}")
        for lower, upper, label in TARGET_EDGE_BUCKETS:
            edge_rows = [row for row in bucket if lower <= row.edge < upper]
            if len(edge_rows) < 12:
                continue
            avg_better_qty = mean(row.better_qty for row in edge_rows)
            prob_better_8 = sum(1 for row in edge_rows if row.better_qty >= 8) / len(edge_rows)
            values = [mean(marginal_value_for_position(row, pos) for row in edge_rows) for pos in TARGET_POSITION_BUCKETS]
            print(
                f"    edge={label:>3} n={len(edge_rows):4d} base={fmt(mean(row.base_value for row in edge_rows))} "
                f"better_qty={avg_better_qty:5.2f} p(better>=8)={prob_better_8:5.1%} "
                + " ".join(f"pos{pos:02d}={fmt(val)}" for pos, val in zip(TARGET_POSITION_BUCKETS, values))
            )
        print()


def build_surface_lookup(records: List[EventRecord]) -> Dict[Tuple[str, str, str, str], List[EventRecord]]:
    lookup: Dict[Tuple[str, str, str, str], List[EventRecord]] = defaultdict(list)
    for row in records:
        lookup[(row.side, edge_bucket(row.edge), row.rail_bucket, row.intensity_bucket)].append(row)
    return lookup


def estimate_from_surface(
    lookup: Dict[Tuple[str, str, str, str], List[EventRecord]],
    side: str,
    edge: float,
    rail_bucket: str,
    intensity_bucket_name: str,
    used_inventory: int,
) -> Optional[float]:
    candidates: List[List[EventRecord]] = []
    keys = [
        (side, edge_bucket(edge), rail_bucket, intensity_bucket_name),
        (side, edge_bucket(edge), rail_bucket, "med"),
        (side, edge_bucket(edge), rail_bucket, "low"),
        (side, edge_bucket(edge), "touch", intensity_bucket_name),
        (side, edge_bucket(edge), "deep", intensity_bucket_name),
    ]
    seen = set()
    merged: List[EventRecord] = []
    for key in keys:
        if key in seen:
            continue
        seen.add(key)
        rows = lookup.get(key)
        if rows:
            merged.extend(rows)
        if len(merged) >= 20:
            break
    if len(merged) < 8:
        return None
    return mean(marginal_value_for_position(row, used_inventory) for row in merged)


def parse_log_books(path: Path) -> Tuple[List[BookState], List[dict[str, object]]]:
    payload = json.loads(path.read_text())
    activity_lines = payload["activitiesLog"].splitlines()
    header = activity_lines[0].split(";")
    history: List[float] = []
    open_mid: Optional[float] = None
    books: List[BookState] = []

    for line in activity_lines[1:]:
        parts = line.split(";")
        if len(parts) < len(header):
            parts += [""] * (len(header) - len(parts))
        row = dict(zip(header, parts))
        if row["product"] != PRODUCT:
            continue
        buy_levels: List[Tuple[int, int]] = []
        sell_levels: List[Tuple[int, int]] = []
        for level in (1, 2, 3):
            bid_price = row.get(f"bid_price_{level}", "")
            bid_volume = row.get(f"bid_volume_{level}", "")
            ask_price = row.get(f"ask_price_{level}", "")
            ask_volume = row.get(f"ask_volume_{level}", "")
            if bid_price:
                buy_levels.append((int(float(bid_price)), int(float(bid_volume))))
            if ask_price:
                sell_levels.append((int(float(ask_price)), int(float(ask_volume))))
        mid = float(row["mid_price"])
        if buy_levels and sell_levels:
            center = (buy_levels[0][0] + sell_levels[0][0]) / 2.0
        elif buy_levels:
            center = buy_levels[0][0] + 8.0
        elif sell_levels:
            center = sell_levels[0][0] - 8.0
        else:
            center = mid
        if open_mid is None:
            open_mid = mid
        history.append(mid)
        if len(history) > ASH_HISTORY_LENGTH:
            history = history[-ASH_HISTORY_LENGTH:]
        history_avg = sum(history) / len(history)
        base_fair = (1.0 - ASH_DAY_BIAS_BLEND) * ASH_ANCHOR + ASH_DAY_BIAS_BLEND * open_mid
        fair = (1.0 - ASH_HISTORY_FAIR_BLEND) * base_fair + ASH_HISTORY_FAIR_BLEND * history_avg
        books.append(
            BookState(
                timestamp=int(row["timestamp"]),
                best_bid=buy_levels[0][0] if buy_levels else None,
                best_ask=sell_levels[0][0] if sell_levels else None,
                buy_levels=buy_levels,
                sell_levels=sell_levels,
                mid=mid,
                center=center,
                fair=fair,
            )
        )
    trades = [trade for trade in payload["tradeHistory"] if trade["symbol"] == PRODUCT]
    return books, trades


def summarize_logs(
    lookup: Dict[Tuple[str, str, str, str], List[EventRecord]],
    low_cut: float,
    high_cut: float,
) -> None:
    print("Log Validation")
    print()

    for name, path in LOGS.items():
        books, trades = parse_log_books(path)
        ts_index = [row.timestamp for row in books]
        tail_stream: List[Tuple[int, str, float, int]] = []
        position = 0
        missed_buy_values: List[float] = []
        taken_buy_values: List[float] = []
        missed_count = 0
        deep_missed_count = 0
        deep_missed_values: List[float] = []
        shallow_taken_values: List[float] = []
        shallow_taken_count = 0

        for trade in sorted(trades, key=lambda row: (int(row["timestamp"]), 0 if row.get("buyer") == "SUBMISSION" else 1)):
            ts = int(trade["timestamp"])
            idx = bisect_right(ts_index, ts) - 1
            if idx < 0:
                idx = 0
            book = books[idx]
            price = float(trade["price"])
            qty = int(trade["quantity"])
            buy_edge = book.fair - price
            sell_edge = price - book.fair
            if buy_edge >= 4.0:
                tail_stream.append((ts, SIDE_BUY, buy_edge, qty))
            if sell_edge >= 4.0:
                tail_stream.append((ts, SIDE_SELL, sell_edge, qty))

            if buy_edge >= 2.0:
                side = SIDE_BUY
                edge = buy_edge
                rail_depth, rail_bucket = rail_depth_and_bucket(side, price, book)
                score = 0.0
                for event_ts, event_side, event_edge, event_qty in tail_stream:
                    if event_ts >= ts or event_side != side:
                        continue
                    dt = ts - event_ts
                    if dt > 2000:
                        continue
                    weight = 1.0 if dt <= 1000 else 0.5
                    deep_bonus = 1.0 if event_edge >= 8.0 else 0.0
                    score += event_qty * weight * (1.0 + deep_bonus)
                intensity_name = intensity_bucket(score, low_cut, high_cut)
                value = estimate_from_surface(lookup, side, edge, rail_bucket, intensity_name, max(0, position))
                if trade.get("buyer") == "SUBMISSION":
                    if value is not None:
                        taken_buy_values.append(value)
                        if edge < 5.0 and position >= 48:
                            shallow_taken_values.append(value)
                            shallow_taken_count += 1
                    position += qty
                elif trade.get("seller") == "SUBMISSION":
                    position -= qty
                else:
                    if value is not None:
                        missed_buy_values.append(value)
                        if price <= 9994 and position >= 48:
                            deep_missed_values.append(value)
                    missed_count += 1
                    if price <= 9994:
                        deep_missed_count += 1
                continue

            if trade.get("buyer") == "SUBMISSION":
                position += qty
            elif trade.get("seller") == "SUBMISSION":
                position -= qty

        print(
            f"{name}: missed_buy_n={missed_count}, deep_missed_n={deep_missed_count}, "
            f"missed_mean_value={(mean(missed_buy_values) if missed_buy_values else 0.0):.2f}, "
            f"taken_mean_value={(mean(taken_buy_values) if taken_buy_values else 0.0):.2f}, "
            f"deep_missed_heavy_mean={(mean(deep_missed_values) if deep_missed_values else 0.0):.2f}, "
            f"shallow_taken_heavy_n={shallow_taken_count}, shallow_taken_heavy_mean={(mean(shallow_taken_values) if shallow_taken_values else 0.0):.2f}"
        )


def main() -> None:
    records, low_cut, high_cut = build_round1_records()
    lookup = build_surface_lookup(records)

    print("Intensity score buckets")
    print(f"  low_cut={low_cut:.2f}")
    print(f"  high_cut={high_cut:.2f}")
    print()

    summarize_allocator_surface(records)
    summarize_targeted_buy_surface(records)
    summarize_logs(lookup, low_cut, high_cut)


if __name__ == "__main__":
    main()
