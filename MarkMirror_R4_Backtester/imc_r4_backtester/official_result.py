from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any

from .datamodel_adapter import Trade
from .market_replay import BookSnapshot, DayData


@dataclass
class OfficialSummary:
    round_num: int
    day: int
    profit: float
    positions: dict[str, int]
    graph_points: list[dict[str, float]]


def _parse_levels(row: dict[str, str], side: str) -> tuple[tuple[int, int], ...]:
    price_keys = [f"{side}_price_1", f"{side}_price_2", f"{side}_price_3"]
    volume_keys = [f"{side}_volume_1", f"{side}_volume_2", f"{side}_volume_3"]
    levels: list[tuple[int, int]] = []
    for p_key, v_key in zip(price_keys, volume_keys):
        raw_price = row.get(p_key, "")
        raw_volume = row.get(v_key, "")
        if raw_price == "" or raw_volume == "":
            continue
        levels.append((int(float(raw_price)), abs(int(float(raw_volume)))))
    return tuple(levels)


def load_official_summary(json_path: Path) -> OfficialSummary:
    obj = json.loads(json_path.read_text())
    graph_reader = csv.DictReader(StringIO(obj["graphLog"]), delimiter=";")
    graph_points = [{"timestamp": float(row["timestamp"]), "value": float(row["value"])} for row in graph_reader]
    positions = {entry["symbol"]: int(entry["quantity"]) for entry in obj.get("positions", [])}
    activity_lines = obj["activitiesLog"].splitlines()
    first_row = activity_lines[1].split(";")
    return OfficialSummary(
        round_num=int(obj["round"]),
        day=int(first_row[0]),
        profit=float(obj["profit"]),
        positions=positions,
        graph_points=graph_points,
    )


def load_hidden_day_from_official_log(log_path: Path, *, round_num: int) -> DayData:
    obj = json.loads(log_path.read_text())
    activity_reader = csv.DictReader(StringIO(obj["activitiesLog"]), delimiter=";")
    snapshots: list[BookSnapshot] = []
    for row in activity_reader:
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
    if not snapshots:
        raise ValueError(f"No activities found in {log_path}")
    day = snapshots[0].day
    books: dict[int, dict[str, BookSnapshot]] = defaultdict(dict)
    for snapshot in snapshots:
        books[snapshot.timestamp][snapshot.product] = snapshot
    products = sorted({snapshot.product for snapshot in snapshots})
    timestamps = sorted(books)

    trades_by_ts: dict[int, dict[str, list[Trade]]] = defaultdict(lambda: defaultdict(list))
    for row in obj.get("tradeHistory", []):
        trade = Trade(
            symbol=row["symbol"],
            price=int(float(row["price"])),
            quantity=int(row["quantity"]),
            buyer=row.get("buyer") or None,
            seller=row.get("seller") or None,
            timestamp=int(row["timestamp"]),
        )
        trades_by_ts[trade.timestamp][trade.symbol].append(trade)
    return DayData(
        day=day,
        products=products,
        timestamps=timestamps,
        books=books,
        trades=trades_by_ts,
        observations={},
    )


def compare_to_official(
    *,
    local_total_pnl: float,
    local_positions: dict[str, Any],
    local_curve: list[dict[str, float]],
    official: OfficialSummary,
) -> dict[str, Any]:
    local_final_positions = {product: int(row["position"]) for product, row in local_positions.items()}
    comparable_products = sorted(
        product for product in (set(local_final_positions) | set(official.positions)) if product != "XIRECS"
    )
    position_diff = {
        product: local_final_positions.get(product, 0) - official.positions.get(product, 0)
        for product in comparable_products
    }
    local_points = {int(point["timestamp"]): float(point["total_pnl"]) for point in local_curve}
    official_points = {int(point["timestamp"]): float(point["value"]) for point in official.graph_points}
    timestamps = sorted(set(local_points) | set(official_points))
    local_last = 0.0
    official_last = 0.0
    max_abs_gap = {"timestamp": None, "local": 0.0, "official": 0.0, "gap": 0.0}
    curve_rows = []
    for timestamp in timestamps:
        if timestamp in local_points:
            local_last = local_points[timestamp]
        if timestamp in official_points:
            official_last = official_points[timestamp]
        gap = local_last - official_last
        curve_rows.append({"timestamp": timestamp, "local": round(local_last, 6), "official": round(official_last, 6), "gap": round(gap, 6)})
        if abs(gap) > abs(float(max_abs_gap["gap"])):
            max_abs_gap = {"timestamp": timestamp, "local": local_last, "official": official_last, "gap": gap}
    return {
        "official_profit": round(official.profit, 6),
        "local_profit": round(local_total_pnl, 6),
        "profit_gap": round(local_total_pnl - official.profit, 6),
        "official_positions": {product: qty for product, qty in official.positions.items() if product != "XIRECS"},
        "local_positions": local_final_positions,
        "position_diff": position_diff,
        "max_abs_curve_gap": {
            "timestamp": max_abs_gap["timestamp"],
            "local": round(float(max_abs_gap["local"]), 6),
            "official": round(float(max_abs_gap["official"]), 6),
            "gap": round(float(max_abs_gap["gap"]), 6),
        },
        "curve": curve_rows,
    }
