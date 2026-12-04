from __future__ import annotations

import csv
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path

ROOT = (Path(__file__).resolve().parent / '../ROUND_1/ROUND1 Data Set')
DAYS = (-2, -1, 0)
PRODUCT = "ASH_COATED_OSMIUM"

HIGH_TRADE_THRESHOLDS = (10012, 10014, 10016)
DEEP_THRESHOLDS = (9996, 9994, 9992)
HIGH_CENTER_BUCKETS = ((10000, 10003), (10003, 10005), (10005, 10007), (10007, 10020))
EDGE_BUCKETS = ((8, 9), (9, 10), (10, 11))
HORIZONS = (500, 1000, 2000, 5000)


def infer_center(row: dict[str, str]) -> float:
    bid_1 = float(row["bid_price_1"]) if row["bid_price_1"] else None
    ask_1 = float(row["ask_price_1"]) if row["ask_price_1"] else None
    if bid_1 is not None and ask_1 is not None:
        return (bid_1 + ask_1) / 2
    if bid_1 is not None:
        return bid_1 + 8.0
    if ask_1 is not None:
        return ask_1 - 8.0
    return float(row["mid_price"])


def load_books() -> tuple[dict[int, list[dict[str, float | int | str]]], dict[int, list[int]]]:
    by_day: dict[int, list[dict[str, float | int | str]]] = defaultdict(list)
    ts_index: dict[int, list[int]] = {}

    for day in DAYS:
        with (ROOT / f"prices_round_1_day_{day}.csv").open() as file:
            for row in csv.DictReader(file, delimiter=";"):
                if row["product"] != PRODUCT:
                    continue
                bid_1 = float(row["bid_price_1"]) if row["bid_price_1"] else None
                ask_1 = float(row["ask_price_1"]) if row["ask_price_1"] else None
                state = "two" if (bid_1 is not None and ask_1 is not None) else "bid_only" if bid_1 is not None else "ask_only" if ask_1 is not None else "empty"
                by_day[day].append(
                    {
                        "ts": int(row["timestamp"]),
                        "center": infer_center(row),
                        "mid": float(row["mid_price"]),
                        "state": state,
                    }
                )
        ts_index[day] = [int(row["ts"]) for row in by_day[day]]
    return by_day, ts_index


def load_trades() -> dict[int, list[tuple[int, float, int]]]:
    by_day: dict[int, list[tuple[int, float, int]]] = defaultdict(list)
    for day in DAYS:
        with (ROOT / f"trades_round_1_day_{day}.csv").open() as file:
            for row in csv.DictReader(file, delimiter=";"):
                if row["symbol"] != PRODUCT:
                    continue
                by_day[day].append((int(row["timestamp"]), float(row["price"]), int(row["quantity"])))
    return by_day


def snapshot_at(day: int, ts: int, books: dict[int, list[dict[str, float | int | str]]], ts_index: dict[int, list[int]]) -> tuple[dict[str, float | int | str], int]:
    i = bisect_right(ts_index[day], ts) - 1
    if i < 0:
        i = 0
    return books[day][i], i


def future_deep_trade(day: int, start_ts: int, horizon: int, threshold: float, trades: dict[int, list[tuple[int, float, int]]]) -> bool:
    ts_list = [row[0] for row in trades[day]]
    i = bisect_right(ts_list, start_ts)
    end_ts = start_ts + horizon
    while i < len(trades[day]) and trades[day][i][0] <= end_ts:
        if trades[day][i][1] <= threshold:
            return True
        i += 1
    return False


def next_tail_outcome(day: int, trade_index: int, high_threshold: float, low_threshold: float, trades: dict[int, list[tuple[int, float, int]]]) -> tuple[str, int | None]:
    rows = trades[day]
    ts, _, _ = rows[trade_index]
    for next_ts, next_price, _ in rows[trade_index + 1 :]:
        if next_price >= high_threshold:
            return "next_high", next_ts - ts
        if next_price <= low_threshold:
            return "next_low", next_ts - ts
    return "none", None


def pct(num: int, den: int) -> str:
    return "n/a" if den == 0 else f"{num / den:.2%}"


def median(values: list[int]) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def main() -> None:
    books, ts_index = load_books()
    trades = load_trades()

    print("BASELINE probability of future deep trade after arbitrary ASH snapshot")
    for deep_threshold in DEEP_THRESHOLDS:
        items = []
        for horizon in HORIZONS:
            total = 0
            hit = 0
            for day in DAYS:
                for row in books[day]:
                    total += 1
                    if future_deep_trade(day, int(row["ts"]), horizon, deep_threshold, trades):
                        hit += 1
            items.append(f"<={deep_threshold} in {horizon}: {pct(hit, total)}")
        print("  " + " | ".join(items))
    print()

    print("NEXT tail after a high trade")
    for high_threshold in HIGH_TRADE_THRESHOLDS:
        for low_threshold in DEEP_THRESHOLDS:
            total = next_low = next_high = 0
            waits: list[int] = []
            for day in DAYS:
                for i, (_, price, _) in enumerate(trades[day]):
                    if price < high_threshold:
                        continue
                    total += 1
                    outcome, wait = next_tail_outcome(day, i, high_threshold, low_threshold, trades)
                    if outcome == "next_low":
                        next_low += 1
                        if wait is not None:
                            waits.append(wait)
                    elif outcome == "next_high":
                        next_high += 1
            print(
                f"  high>={high_threshold}, low<={low_threshold}: total={total}, "
                f"next_low={pct(next_low, total)}, next_high={pct(next_high, total)}, median_wait_to_low={median(waits)}"
            )
        print()

    print("High-trade buckets that matter for inventory management")
    records: list[dict[str, float | int | str | bool | None]] = []
    for day in DAYS:
        rows = trades[day]
        for i, (ts, price, qty) in enumerate(rows):
            if price < HIGH_TRADE_THRESHOLDS[0]:
                continue
            snap, snap_idx = snapshot_at(day, ts, books, ts_index)
            prev_idx = max(0, snap_idx - 10)
            prev_center = float(books[day][prev_idx]["center"])
            outcome, wait = next_tail_outcome(day, i, HIGH_TRADE_THRESHOLDS[0], 9994, trades)
            records.append(
                {
                    "day": day,
                    "ts": ts,
                    "price": price,
                    "qty": qty,
                    "center": float(snap["center"]),
                    "edge": price - float(snap["center"]),
                    "move_1s": float(snap["center"]) - prev_center,
                    "state": str(snap["state"]),
                    "next_low": outcome == "next_low",
                    "wait": wait,
                }
            )

    print("  By center bucket at time of high trade")
    for lo, hi in HIGH_CENTER_BUCKETS:
        vals = [row for row in records if lo <= float(row["center"]) < hi]
        next_low = sum(1 for row in vals if row["next_low"])
        print(f"    center[{lo},{hi}) n={len(vals):3d} next_low={pct(next_low, len(vals))}")
    print()

    print("  By trade edge above center")
    for lo, hi in EDGE_BUCKETS:
        vals = [row for row in records if lo <= float(row["edge"]) < hi]
        next_low = sum(1 for row in vals if row["next_low"])
        print(f"    edge[{lo},{hi}) n={len(vals):3d} next_low={pct(next_low, len(vals))}")
    print()

    print("  Per-day center bucket robustness")
    for day in DAYS:
        vals = [row for row in records if int(row["day"]) == day]
        print(f"    day {day}")
        for lo, hi in HIGH_CENTER_BUCKETS:
            bucket = [row for row in vals if lo <= float(row["center"]) < hi]
            next_low = sum(1 for row in bucket if row["next_low"])
            if bucket:
                print(f"      center[{lo},{hi}) n={len(bucket):2d} next_low={pct(next_low, len(bucket))}")
    print()

    print("  Median wait in the actionable bucket")
    actionable = [row for row in records if float(row["center"]) <= 10005 and row["price"] >= 10012 and row["next_low"] and row["wait"] is not None]
    waits = [int(row["wait"]) for row in actionable]
    print(f"    center<=10005 & trade>=10012: n={len(actionable):3d} median_wait={median(waits)}")


if __name__ == "__main__":
    main()
