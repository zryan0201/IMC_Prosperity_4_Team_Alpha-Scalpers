from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

ROOT = (Path(__file__).resolve().parent / '../ROUND_1/ROUND1 Data Set')
PRODUCT = "ASH_COATED_OSMIUM"
DAYS = (-2, -1, 0)


def load_price_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for day in DAYS:
        path = ROOT / f"prices_round_1_day_{day}.csv"
        with path.open() as file:
            for row in csv.DictReader(file, delimiter=";"):
                if row["product"] != PRODUCT:
                    continue
                row = dict(row)
                row["day"] = str(day)
                rows.append(row)
    return rows


def load_trade_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for day in DAYS:
        path = ROOT / f"trades_round_1_day_{day}.csv"
        with path.open() as file:
            for row in csv.DictReader(file, delimiter=";"):
                if row["symbol"] != PRODUCT:
                    continue
                row = dict(row)
                row["day"] = str(day)
                rows.append(row)
    return rows


def row_state(row: dict[str, str]) -> tuple:
    bid_1 = row["bid_price_1"]
    bid_2 = row["bid_price_2"]
    ask_1 = row["ask_price_1"]
    ask_2 = row["ask_price_2"]
    mid = float(row["mid_price"])

    if bid_1 and ask_1:
        return (
            "two",
            round(float(bid_1) - mid, 1),
            round(float(ask_1) - mid, 1),
            round(float(bid_2) - mid, 1) if bid_2 else None,
            round(float(ask_2) - mid, 1) if ask_2 else None,
        )
    if bid_1:
        return (
            "bid_only",
            round(float(bid_1) - mid, 1),
            round(float(bid_2) - mid, 1) if bid_2 else None,
        )
    if ask_1:
        return (
            "ask_only",
            round(float(ask_1) - mid, 1),
            round(float(ask_2) - mid, 1) if ask_2 else None,
        )
    return ("empty",)


def infer_center(row: dict[str, str]) -> float | None:
    bid_1 = row["bid_price_1"]
    ask_1 = row["ask_price_1"]
    if bid_1 and ask_1:
        return (float(bid_1) + float(ask_1)) / 2
    if bid_1:
        return float(bid_1) + 8.0
    if ask_1:
        return float(ask_1) - 8.0
    return None


def top_price_templates(price_rows: list[dict[str, str]]) -> None:
    counter: Counter[tuple] = Counter()
    for row in price_rows:
        counter[row_state(row)] += 1

    print("Top Price Templates")
    for state, count in counter.most_common(12):
        print(f"{count:5d}  {state}")
    print()


def top_volume_templates(price_rows: list[dict[str, str]]) -> None:
    counter: Counter[tuple] = Counter()
    for row in price_rows:
        pattern = tuple(
            None if not row[field] else int(row[field])
            for field in (
                "bid_volume_1",
                "bid_volume_2",
                "bid_volume_3",
                "ask_volume_1",
                "ask_volume_2",
                "ask_volume_3",
            )
        )
        counter[pattern] += 1

    print("Top Volume Templates")
    for pattern, count in counter.most_common(12):
        print(f"{count:5d}  {pattern}")
    print()


def transition_summary(price_rows: list[dict[str, str]]) -> None:
    by_day: dict[int, list[dict[str, str]]] = defaultdict(list)
    for row in price_rows:
        by_day[int(row["day"])].append(row)

    next_counts: dict[tuple, Counter[tuple]] = defaultdict(Counter)
    focus_states = [
        ("bid_only", 0.0, -3.0),
        ("bid_only", 0.0, None),
        ("ask_only", 0.0, 3.0),
        ("ask_only", 0.0, None),
    ]

    for day in DAYS:
        rows = by_day[day]
        for row_0, row_1 in zip(rows, rows[1:]):
            state_0 = row_state(row_0)
            state_1 = row_state(row_1)
            mid_0 = float(row_0["mid_price"])
            mid_1 = float(row_1["mid_price"])
            next_counts[state_0][(state_1, round(mid_1 - mid_0, 1))] += 1

    print("One-Sided State Transitions")
    for state in focus_states:
        transitions = next_counts[state]
        total = sum(transitions.values())
        print(f"{state}  total={total}")
        for item, count in transitions.most_common(8):
            print(f"  {count:4d}  {count / total:5.1%}  {item}")
    print()


def center_summary(price_rows: list[dict[str, str]]) -> None:
    centers: list[float] = []
    by_day: dict[int, list[float]] = defaultdict(list)

    for row in price_rows:
        center = infer_center(row)
        if center is None:
            continue
        centers.append(center)
        by_day[int(row["day"])].append(center)

    center_counter = Counter(round(center, 1) for center in centers)
    move_counter: Counter[float] = Counter()
    for day in DAYS:
        seq = by_day[day]
        for a, b in zip(seq, seq[1:]):
            move_counter[round(b - a, 1)] += 1

    print("Top Inferred Centers")
    for center, count in center_counter.most_common(16):
        print(f"{count:5d}  {center}")
    print()

    print("Center Moves")
    for move, count in move_counter.most_common(20):
        print(f"{count:5d}  {move:+.1f}")
    print()


def trade_price_summary(trade_rows: list[dict[str, str]]) -> None:
    counter: Counter[float] = Counter()
    for row in trade_rows:
        counter[float(row["price"])] += int(row["quantity"])

    print("Trade Price Concentration")
    for price, quantity in counter.most_common(20):
        print(f"{quantity:5d}  {price}")
    print()


def future_edge_summary(price_rows: list[dict[str, str]], trade_rows: list[dict[str, str]]) -> None:
    book_mid: dict[tuple[int, int], float] = {}
    by_day_ts: dict[int, list[int]] = defaultdict(list)
    for row in price_rows:
        day = int(row["day"])
        ts = int(row["timestamp"])
        book_mid[(day, ts)] = float(row["mid_price"])
        by_day_ts[day].append(ts)

    future_mid: dict[tuple[int, int], float] = {}
    for day in DAYS:
        ts_sorted = sorted(set(by_day_ts[day]))
        mids = [book_mid[(day, ts)] for ts in ts_sorted]
        for index, ts in enumerate(ts_sorted):
            future = mids[min(len(mids) - 1, index + 10)]
            future_mid[(day, ts)] = future

    buckets: dict[float, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for row in trade_rows:
        day = int(row["day"])
        ts = int(row["timestamp"])
        future = future_mid[(day, ts)]
        if future <= 0:
            continue
        price = float(row["price"])
        quantity = int(row["quantity"])
        buckets[price][0] += quantity
        buckets[price][1] += (future - price) * quantity

    print("Low Price Reversion (+1000ms future mid)")
    for price in sorted(buckets)[:16]:
        qty, edge = buckets[price]
        print(f"{price:7.1f}  qty={int(qty):4d}  avg_future_minus_price={edge / qty:6.2f}")
    print()

    print("High Price Reversion (+1000ms future mid)")
    for price in sorted(buckets)[-16:]:
        qty, edge = buckets[price]
        print(f"{price:7.1f}  qty={int(qty):4d}  avg_future_minus_price={edge / qty:6.2f}")
    print()


def one_sided_trade_examples(price_rows: list[dict[str, str]], trade_rows: list[dict[str, str]]) -> None:
    trades_by_key: dict[tuple[int, int], list[tuple[float, int]]] = defaultdict(list)
    for row in trade_rows:
        key = (int(row["day"]), int(row["timestamp"]))
        trades_by_key[key].append((float(row["price"]), int(row["quantity"])))

    print("One-Sided Snapshots With Same-Timestamp Trades")
    shown = 0
    for row in price_rows:
        day = int(row["day"])
        ts = int(row["timestamp"])
        if not (bool(row["bid_price_1"]) ^ bool(row["ask_price_1"])):
            continue
        key = (day, ts)
        if key not in trades_by_key:
            continue
        print(
            f"day={day:2d} ts={ts:6d} mid={row['mid_price']:>7} "
            f"bid1={row['bid_price_1'] or '-':>5} ask1={row['ask_price_1'] or '-':>5} "
            f"trades={trades_by_key[key][:4]}"
        )
        shown += 1
        if shown >= 16:
            break
    print()


def main() -> None:
    price_rows = load_price_rows()
    trade_rows = load_trade_rows()

    print(f"Loaded {len(price_rows)} price rows and {len(trade_rows)} trade rows for {PRODUCT}.")
    print()
    top_price_templates(price_rows)
    top_volume_templates(price_rows)
    transition_summary(price_rows)
    center_summary(price_rows)
    trade_price_summary(trade_rows)
    future_edge_summary(price_rows, trade_rows)
    one_sided_trade_examples(price_rows, trade_rows)


if __name__ == "__main__":
    main()
