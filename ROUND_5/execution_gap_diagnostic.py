#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Optional

from datamodel import Observation, Order, Trade, TradingState
from round5_backtester import (
    FILL_MODELS,
    ROOT,
    BookSnapshot,
    DayData,
    FillModel,
    FillStats,
    StrategyRunner,
    TapeTrade,
    aggregate_interval_flow,
    clean_visible_trades,
    cumulative_flow_for_ask,
    cumulative_flow_for_bid,
    ensure_paths,
    enforce_position_limits,
    fill_trade_dict,
    load_day_data,
    mark_to_market,
    queue_ahead,
    resolve_strategy,
)


RESULTS_DIR = ROOT / "results"
POSITION_LIMIT = 10


def safe_round(value: Optional[float], digits: int = 3) -> Optional[float]:
    if value is None:
        return None
    return round(float(value), digits)


def best_bid_ask(snapshot: BookSnapshot) -> tuple[Optional[int], Optional[int]]:
    return snapshot.best_bid, snapshot.best_ask


def sum_abs_qty(trades: list[Trade] | list[TapeTrade]) -> int:
    return sum(abs(int(trade.quantity)) for trade in trades)


def product_filter(day_data: DayData, selected: Optional[set[str]]) -> list[str]:
    if not selected:
        return list(day_data.products)
    return [product for product in day_data.products if product in selected]


def gate_snapshot(
    trader: Any,
    store: Optional[dict[str, Any]],
    product: str,
    timestamp: int,
    position: int,
) -> dict[str, Any]:
    if store is None:
        return {
            "gate_mode": "unknown",
            "gate_open": None,
            "gate_reason": "no_store_access",
            "active_product": None,
        }

    active_products = getattr(trader, "ACTIVE_PRODUCTS", None)
    disabled_products = getattr(trader, "DISABLED_PRODUCTS", set())
    active_product = None if active_products is None else product in active_products and product not in disabled_products

    if active_products is None:
        return {
            "gate_mode": "unknown",
            "gate_open": None,
            "gate_reason": "strategy_has_no_gate_metadata",
            "active_product": active_product,
        }

    if product not in active_products:
        return {
            "gate_mode": "n/a",
            "gate_open": False,
            "gate_reason": "inactive_product",
            "active_product": False,
        }
    if product in disabled_products:
        return {
            "gate_mode": "n/a",
            "gate_open": False,
            "gate_reason": "disabled_product",
            "active_product": False,
        }
    if position != 0:
        return {
            "gate_mode": "open",
            "gate_open": True,
            "gate_reason": "in_position",
            "active_product": True,
        }

    open_start = int(getattr(trader, "OPEN_START", {}).get(product, 0))
    if timestamp < open_start:
        return {
            "gate_mode": "closed",
            "gate_open": False,
            "gate_reason": "pre_open",
            "active_product": True,
            "open_start": open_start,
        }

    cooldown = int(getattr(trader, "PRODUCT_COOLDOWN", {}).get(product, 0))
    last_open = int(store.get("c", {}).get(product, -10**9))
    if timestamp - last_open < cooldown:
        return {
            "gate_mode": "closed",
            "gate_open": False,
            "gate_reason": "cooldown",
            "active_product": True,
            "cooldown": cooldown,
            "last_open": last_open,
        }

    cadence = getattr(trader, "OPEN_CADENCE", {}).get(product)
    if cadence:
        phase = int(getattr(trader, "OPEN_PHASE", {}).get(product, 0))
        if timestamp % int(cadence) != phase:
            return {
                "gate_mode": "closed",
                "gate_open": False,
                "gate_reason": "cadence",
                "active_product": True,
                "cadence": int(cadence),
                "phase": phase,
            }

    return {
        "gate_mode": "open",
        "gate_open": True,
        "gate_reason": "open",
        "active_product": True,
    }


def quote_bucket_for_buy(order_price: int, best_bid: Optional[int], best_ask: Optional[int]) -> tuple[str, Optional[int]]:
    if best_bid is None:
        return "no_touch", None
    if best_ask is not None and best_bid < order_price < best_ask:
        return "inside_spread", 0
    distance = max(0, best_bid - order_price)
    if distance == 0:
        return "at_touch", 0
    if distance == 1:
        return "one_tick_off", 1
    return "deep", distance


def quote_bucket_for_sell(order_price: int, best_bid: Optional[int], best_ask: Optional[int]) -> tuple[str, Optional[int]]:
    if best_ask is None:
        return "no_touch", None
    if best_bid is not None and best_bid < order_price < best_ask:
        return "inside_spread", 0
    distance = max(0, order_price - best_ask)
    if distance == 0:
        return "at_touch", 0
    if distance == 1:
        return "one_tick_off", 1
    return "deep", distance


def classify_passive_miss(
    side: str,
    quote_bucket: str,
    touch_distance: Optional[int],
    fill_qty: int,
    resting_qty: int,
    exact_touch_flow: int,
    eligible_flow: float,
    used_flow_before: float,
    queue_penalty: float,
    hidden_penalty: float,
) -> str:
    miss_qty = max(0, resting_qty - fill_qty)
    if miss_qty <= 0:
        return "passive_full_fill"
    if fill_qty > 0:
        return "passive_partial_fill"
    if eligible_flow <= used_flow_before + 1e-9:
        if quote_bucket in {"one_tick_off", "deep"} and exact_touch_flow > 0:
            return "quote_too_far"
        return "no_opposing_tape"
    if quote_bucket in {"one_tick_off", "deep"} and exact_touch_flow > 0:
        return "quote_too_far"
    if queue_penalty + hidden_penalty >= max(0.0, eligible_flow - used_flow_before) - 1e-9:
        return "queue_blocked"
    if quote_bucket == "inside_spread" and touch_distance == 0:
        return "inside_spread_no_fill"
    return "insufficient_flow_after_costs"


def execute_product_orders_detailed(
    product: str,
    raw_orders: list[Order],
    validated_orders: list[Order],
    snapshot: BookSnapshot,
    interval_trades: list[TapeTrade],
    fill_model: FillModel,
    step_timestamp: int,
    positions: dict[str, int],
    cash: dict[str, float],
    visible_trades: list[Trade],
    fill_stats: FillStats,
) -> tuple[list[Trade], list[dict[str, Any]]]:
    local_bids = [[price, volume] for price, volume in snapshot.bids]
    local_asks = [[price, volume] for price, volume in snapshot.asks]
    fills: list[Trade] = []
    events: list[dict[str, Any]] = []
    best_bid, best_ask = best_bid_ask(snapshot)
    spread = None if best_bid is None or best_ask is None else best_ask - best_bid
    raw_buy_qty = sum(max(0, int(order.quantity)) for order in raw_orders)
    raw_sell_qty = sum(max(0, -int(order.quantity)) for order in raw_orders)
    validated_buy_qty = sum(max(0, int(order.quantity)) for order in validated_orders)
    validated_sell_qty = sum(max(0, -int(order.quantity)) for order in validated_orders)
    clipped_buy_qty = max(0, raw_buy_qty - validated_buy_qty)
    clipped_sell_qty = max(0, raw_sell_qty - validated_sell_qty)

    buy_orders = [Order(order.symbol, order.price, order.quantity) for order in validated_orders if order.quantity > 0]
    sell_orders = [Order(order.symbol, order.price, order.quantity) for order in validated_orders if order.quantity < 0]
    buy_orders.sort(key=lambda order: (-order.price, -abs(order.quantity)))
    sell_orders.sort(key=lambda order: (order.price, -abs(order.quantity)))

    resting_meta: list[dict[str, Any]] = []

    for order_idx, order in enumerate(buy_orders):
        remaining = int(order.quantity)
        position_before = int(positions[product])
        aggressive_qty = 0
        aggressive_notional = 0.0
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
            aggressive_qty += fill_qty
            aggressive_notional += fill_qty * ask_price
            remaining -= fill_qty
            ask_volume -= fill_qty
            if ask_volume <= 0:
                local_asks.pop(0)
            else:
                local_asks[0][1] = ask_volume

        if aggressive_qty > 0:
            events.append(
                {
                    "day": None,
                    "timestamp": step_timestamp,
                    "product": product,
                    "order_key": f"{product}:{step_timestamp}:B:{order_idx}",
                    "phase": "aggressive",
                    "event_type": "aggressive_fill",
                    "miss_reason": "",
                    "side": "BUY",
                    "order_price": int(order.price),
                    "requested_qty": int(order.quantity),
                    "filled_qty": aggressive_qty,
                    "miss_qty": max(0, int(order.quantity) - aggressive_qty),
                    "avg_fill_price": safe_round(aggressive_notional / max(1, aggressive_qty)),
                    "best_bid": best_bid,
                    "best_ask": best_ask,
                    "mid_price": safe_round(snapshot.mid_price),
                    "spread": spread,
                    "position_before": position_before,
                    "position_after": int(positions[product]),
                    "raw_buy_qty": raw_buy_qty,
                    "raw_sell_qty": raw_sell_qty,
                    "validated_buy_qty": validated_buy_qty,
                    "validated_sell_qty": validated_sell_qty,
                    "clipped_buy_qty": clipped_buy_qty,
                    "clipped_sell_qty": clipped_sell_qty,
                    "visible_trade_qty": sum_abs_qty(visible_trades),
                    "interval_trade_qty": sum_abs_qty(interval_trades),
                    "interval_trade_count": len(interval_trades),
                }
            )

        if remaining > 0:
            resting_meta.append(
                {
                    "order_key": f"{product}:{step_timestamp}:B:{order_idx}",
                    "side": "BUY",
                    "price": int(order.price),
                    "resting_qty": remaining,
                    "position_before": int(positions[product]),
                }
            )

    for order_idx, order in enumerate(sell_orders):
        remaining = abs(int(order.quantity))
        position_before = int(positions[product])
        aggressive_qty = 0
        aggressive_notional = 0.0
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
            aggressive_qty += fill_qty
            aggressive_notional += fill_qty * bid_price
            remaining -= fill_qty
            bid_volume -= fill_qty
            if bid_volume <= 0:
                local_bids.pop(0)
            else:
                local_bids[0][1] = bid_volume

        if aggressive_qty > 0:
            events.append(
                {
                    "day": None,
                    "timestamp": step_timestamp,
                    "product": product,
                    "order_key": f"{product}:{step_timestamp}:S:{order_idx}",
                    "phase": "aggressive",
                    "event_type": "aggressive_fill",
                    "miss_reason": "",
                    "side": "SELL",
                    "order_price": int(order.price),
                    "requested_qty": abs(int(order.quantity)),
                    "filled_qty": aggressive_qty,
                    "miss_qty": max(0, abs(int(order.quantity)) - aggressive_qty),
                    "avg_fill_price": safe_round(aggressive_notional / max(1, aggressive_qty)),
                    "best_bid": best_bid,
                    "best_ask": best_ask,
                    "mid_price": safe_round(snapshot.mid_price),
                    "spread": spread,
                    "position_before": position_before,
                    "position_after": int(positions[product]),
                    "raw_buy_qty": raw_buy_qty,
                    "raw_sell_qty": raw_sell_qty,
                    "validated_buy_qty": validated_buy_qty,
                    "validated_sell_qty": validated_sell_qty,
                    "clipped_buy_qty": clipped_buy_qty,
                    "clipped_sell_qty": clipped_sell_qty,
                    "visible_trade_qty": sum_abs_qty(visible_trades),
                    "interval_trade_qty": sum_abs_qty(interval_trades),
                    "interval_trade_count": len(interval_trades),
                }
            )

        if remaining > 0:
            resting_meta.append(
                {
                    "order_key": f"{product}:{step_timestamp}:S:{order_idx}",
                    "side": "SELL",
                    "price": int(order.price),
                    "resting_qty": remaining,
                    "position_before": int(positions[product]),
                }
            )

    if fill_model.passive_participation <= 0.0 or not resting_meta:
        for meta in resting_meta:
            side = str(meta["side"])
            bucket, touch_distance = (
                quote_bucket_for_buy(int(meta["price"]), best_bid, best_ask)
                if side == "BUY"
                else quote_bucket_for_sell(int(meta["price"]), best_bid, best_ask)
            )
            events.append(
                {
                    "day": None,
                    "timestamp": step_timestamp,
                    "product": product,
                    "order_key": str(meta["order_key"]),
                    "phase": "passive",
                    "event_type": "passive_miss",
                    "miss_reason": "passive_disabled",
                    "side": side,
                    "order_price": int(meta["price"]),
                    "requested_qty": int(meta["resting_qty"]),
                    "filled_qty": 0,
                    "miss_qty": int(meta["resting_qty"]),
                    "avg_fill_price": None,
                    "best_bid": best_bid,
                    "best_ask": best_ask,
                    "mid_price": safe_round(snapshot.mid_price),
                    "spread": spread,
                    "position_before": int(meta["position_before"]),
                    "position_after": int(positions[product]),
                    "visible_trade_qty": sum_abs_qty(visible_trades),
                    "interval_trade_qty": sum_abs_qty(interval_trades),
                    "interval_trade_count": len(interval_trades),
                    "quote_bucket": bucket,
                    "touch_distance": touch_distance,
                    "queue_ahead": None,
                    "queue_penalty": None,
                    "hidden_penalty": None,
                    "eligible_flow": 0.0,
                    "used_flow_before": 0.0,
                    "available_flow": 0.0,
                    "exact_touch_flow": 0,
                }
            )
        return fills, events

    buy_flow, sell_flow = aggregate_interval_flow(interval_trades, fill_model)
    passive_buy_orders = [meta for meta in resting_meta if meta["side"] == "BUY"]
    passive_sell_orders = [meta for meta in resting_meta if meta["side"] == "SELL"]
    passive_buy_orders.sort(key=lambda meta: (-int(meta["price"]), -int(meta["resting_qty"])))
    passive_sell_orders.sort(key=lambda meta: (int(meta["price"]), -int(meta["resting_qty"])))

    used_sell_flow = 0.0
    for meta in passive_buy_orders:
        order = Order(product, int(meta["price"]), int(meta["resting_qty"]))
        base_queue = queue_ahead(order, snapshot)
        queue_penalty = base_queue * fill_model.queue_scale
        hidden_penalty = queue_penalty * fill_model.hidden_queue_ratio
        if best_bid is not None and best_ask is not None and best_bid < order.price < best_ask:
            hidden_penalty /= fill_model.inside_spread_boost
        eligible_flow = cumulative_flow_for_bid(sell_flow, order.price) * fill_model.passive_participation
        available = max(0.0, eligible_flow - used_sell_flow - queue_penalty - hidden_penalty)
        fill_qty = min(int(meta["resting_qty"]), int(math.floor(available + 1e-9)))
        if fill_qty > 0:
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
        quote_bucket, touch_distance = quote_bucket_for_buy(order.price, best_bid, best_ask)
        miss_reason = classify_passive_miss(
            side="BUY",
            quote_bucket=quote_bucket,
            touch_distance=touch_distance,
            fill_qty=fill_qty,
            resting_qty=int(meta["resting_qty"]),
            exact_touch_flow=int(sell_flow.get(best_bid, 0)) if best_bid is not None else 0,
            eligible_flow=eligible_flow,
            used_flow_before=max(0.0, used_sell_flow - fill_qty),
            queue_penalty=queue_penalty,
            hidden_penalty=hidden_penalty,
        )
        events.append(
            {
                "day": None,
                "timestamp": step_timestamp,
                "product": product,
                "order_key": str(meta["order_key"]),
                "phase": "passive",
                "event_type": "passive_fill" if fill_qty > 0 else "passive_miss",
                "miss_reason": miss_reason,
                "side": "BUY",
                "order_price": order.price,
                "requested_qty": int(meta["resting_qty"]),
                "filled_qty": fill_qty,
                "miss_qty": max(0, int(meta["resting_qty"]) - fill_qty),
                "avg_fill_price": float(order.price) if fill_qty > 0 else None,
                "best_bid": best_bid,
                "best_ask": best_ask,
                "mid_price": safe_round(snapshot.mid_price),
                "spread": spread,
                "position_before": int(meta["position_before"]),
                "position_after": int(positions[product]),
                "visible_trade_qty": sum_abs_qty(visible_trades),
                "interval_trade_qty": sum_abs_qty(interval_trades),
                "interval_trade_count": len(interval_trades),
                "quote_bucket": quote_bucket,
                "touch_distance": touch_distance,
                "queue_ahead": base_queue,
                "queue_penalty": safe_round(queue_penalty),
                "hidden_penalty": safe_round(hidden_penalty),
                "eligible_flow": safe_round(eligible_flow),
                "used_flow_before": safe_round(max(0.0, used_sell_flow - fill_qty)),
                "available_flow": safe_round(available),
                "exact_touch_flow": int(sell_flow.get(best_bid, 0)) if best_bid is not None else 0,
            }
        )

    used_buy_flow = 0.0
    for meta in passive_sell_orders:
        order = Order(product, int(meta["price"]), -int(meta["resting_qty"]))
        base_queue = queue_ahead(order, snapshot)
        queue_penalty = base_queue * fill_model.queue_scale
        hidden_penalty = queue_penalty * fill_model.hidden_queue_ratio
        if best_bid is not None and best_ask is not None and best_bid < order.price < best_ask:
            hidden_penalty /= fill_model.inside_spread_boost
        eligible_flow = cumulative_flow_for_ask(buy_flow, order.price) * fill_model.passive_participation
        available = max(0.0, eligible_flow - used_buy_flow - queue_penalty - hidden_penalty)
        fill_qty = min(int(meta["resting_qty"]), int(math.floor(available + 1e-9)))
        if fill_qty > 0:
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
        quote_bucket, touch_distance = quote_bucket_for_sell(order.price, best_bid, best_ask)
        miss_reason = classify_passive_miss(
            side="SELL",
            quote_bucket=quote_bucket,
            touch_distance=touch_distance,
            fill_qty=fill_qty,
            resting_qty=int(meta["resting_qty"]),
            exact_touch_flow=int(buy_flow.get(best_ask, 0)) if best_ask is not None else 0,
            eligible_flow=eligible_flow,
            used_flow_before=max(0.0, used_buy_flow - fill_qty),
            queue_penalty=queue_penalty,
            hidden_penalty=hidden_penalty,
        )
        events.append(
            {
                "day": None,
                "timestamp": step_timestamp,
                "product": product,
                "order_key": str(meta["order_key"]),
                "phase": "passive",
                "event_type": "passive_fill" if fill_qty > 0 else "passive_miss",
                "miss_reason": miss_reason,
                "side": "SELL",
                "order_price": order.price,
                "requested_qty": int(meta["resting_qty"]),
                "filled_qty": fill_qty,
                "miss_qty": max(0, int(meta["resting_qty"]) - fill_qty),
                "avg_fill_price": float(order.price) if fill_qty > 0 else None,
                "best_bid": best_bid,
                "best_ask": best_ask,
                "mid_price": safe_round(snapshot.mid_price),
                "spread": spread,
                "position_before": int(meta["position_before"]),
                "position_after": int(positions[product]),
                "visible_trade_qty": sum_abs_qty(visible_trades),
                "interval_trade_qty": sum_abs_qty(interval_trades),
                "interval_trade_count": len(interval_trades),
                "quote_bucket": quote_bucket,
                "touch_distance": touch_distance,
                "queue_ahead": base_queue,
                "queue_penalty": safe_round(queue_penalty),
                "hidden_penalty": safe_round(hidden_penalty),
                "eligible_flow": safe_round(eligible_flow),
                "used_flow_before": safe_round(max(0.0, used_buy_flow - fill_qty)),
                "available_flow": safe_round(available),
                "exact_touch_flow": int(buy_flow.get(best_ask, 0)) if best_ask is not None else 0,
            }
        )

    return fills, events


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    seen: set[str] = set()
    fieldnames: list[str] = []
    for row in rows:
        for key in row.keys():
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def future_mid_lookup(step_rows: list[dict[str, Any]]) -> dict[tuple[int, str], list[dict[str, Any]]]:
    grouped: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    for row in step_rows:
        grouped[(int(row["day"]), str(row["product"]))].append(row)
    for rows in grouped.values():
        rows.sort(key=lambda row: int(row["step_index"]))
    return grouped


def annotate_step_delays(step_rows: list[dict[str, Any]], lookahead: int) -> list[dict[str, Any]]:
    grouped = future_mid_lookup(step_rows)
    gate_rows: list[dict[str, Any]] = []
    for rows in grouped.values():
        next_order_idx: Optional[int] = None
        next_fill_idx: Optional[int] = None
        for idx in range(len(rows) - 1, -1, -1):
            row = rows[idx]
            row["next_order_delay_steps"] = None if next_order_idx is None else next_order_idx - idx
            row["next_fill_delay_steps"] = None if next_fill_idx is None else next_fill_idx - idx
            row["next_order_delay_time"] = None if row["next_order_delay_steps"] is None else int(row["next_order_delay_steps"]) * 100
            row["next_fill_delay_time"] = None if row["next_fill_delay_steps"] is None else int(row["next_fill_delay_steps"]) * 100
            for horizon in (1, 3, 5):
                future_idx = idx + horizon
                key = f"future_mid_move_{horizon}"
                key_abs = f"future_abs_move_{horizon}"
                if future_idx < len(rows):
                    future_mid = float(rows[future_idx]["mid_price"])
                    current_mid = float(row["mid_price"])
                    row[key] = safe_round(future_mid - current_mid)
                    row[key_abs] = safe_round(abs(future_mid - current_mid))
                else:
                    row[key] = None
                    row[key_abs] = None
            if int(row["validated_order_count"]) > 0:
                next_order_idx = idx
            if int(row["fill_count"]) > 0:
                next_fill_idx = idx

            if (
                row.get("active_product") is True
                and row.get("gate_open") is False
                and int(row["position_before"]) == 0
                and int(row["validated_order_count"]) == 0
                and int(row["activity_score"]) > 0
            ):
                event_type = "gate_closed_with_activity"
                if row["next_order_delay_steps"] is not None and int(row["next_order_delay_steps"]) <= lookahead:
                    event_type = "late_by_steps"
                elif row["future_abs_move_3"] is not None and float(row["future_abs_move_3"]) >= max(2.0, float(row["spread"] or 0.0)):
                    event_type = "gate_closed_during_move"
                gate_rows.append(
                    {
                        "day": row["day"],
                        "timestamp": row["timestamp"],
                        "product": row["product"],
                        "event_type": event_type,
                        "gate_reason": row["gate_reason"],
                        "best_bid": row["best_bid"],
                        "best_ask": row["best_ask"],
                        "mid_price": row["mid_price"],
                        "spread": row["spread"],
                        "position_before": row["position_before"],
                        "visible_trade_qty": row["visible_trade_qty"],
                        "interval_trade_qty": row["interval_trade_qty"],
                        "interval_trade_count": row["interval_trade_count"],
                        "activity_score": row["activity_score"],
                        "next_order_delay_steps": row["next_order_delay_steps"],
                        "next_fill_delay_steps": row["next_fill_delay_steps"],
                        "future_mid_move_1": row["future_mid_move_1"],
                        "future_mid_move_3": row["future_mid_move_3"],
                        "future_mid_move_5": row["future_mid_move_5"],
                    }
                )
    return gate_rows


def annotate_event_context(
    event_rows: list[dict[str, Any]],
    step_rows: list[dict[str, Any]],
) -> None:
    grouped = future_mid_lookup(step_rows)
    by_key: dict[tuple[int, str, int], dict[str, Any]] = {}
    for row in step_rows:
        by_key[(int(row["day"]), str(row["product"]), int(row["timestamp"]))] = row

    for event in event_rows:
        key = (int(event["day"]), str(event["product"]), int(event["timestamp"]))
        step_row = by_key.get(key)
        if step_row is None:
            continue
        side_sign = 1 if event["side"] == "BUY" else -1
        for horizon in (1, 3, 5):
            raw_move = step_row.get(f"future_mid_move_{horizon}")
            event[f"future_mid_move_{horizon}"] = raw_move
            event[f"signed_future_mid_move_{horizon}"] = None if raw_move is None else safe_round(side_sign * float(raw_move))


def build_summary(
    strategy_path: Path,
    days: list[int],
    step_rows: list[dict[str, Any]],
    event_rows: list[dict[str, Any]],
    gate_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    passive_miss_rows = [row for row in event_rows if row["phase"] == "passive" and int(row.get("miss_qty", 0)) > 0]
    miss_reason_counter = Counter(str(row["miss_reason"]) for row in passive_miss_rows)
    miss_by_product: dict[str, Counter[str]] = defaultdict(Counter)
    miss_qty_by_product: dict[str, int] = defaultdict(int)
    signed_move_by_product: dict[str, list[float]] = defaultdict(list)
    for row in passive_miss_rows:
        product = str(row["product"])
        reason = str(row["miss_reason"])
        miss_by_product[product][reason] += 1
        miss_qty_by_product[product] += int(row["miss_qty"])
        signed_move = row.get("signed_future_mid_move_3")
        if signed_move is not None:
            signed_move_by_product[product].append(float(signed_move))

    gate_reason_counter = Counter(str(row["gate_reason"]) for row in gate_rows)
    gate_type_counter = Counter(str(row["event_type"]) for row in gate_rows)
    gate_by_product: dict[str, Counter[str]] = defaultdict(Counter)
    gate_type_by_product: dict[str, Counter[str]] = defaultdict(Counter)
    for row in gate_rows:
        gate_by_product[str(row["product"])][str(row["gate_reason"])] += 1
        gate_type_by_product[str(row["product"])][str(row["event_type"])] += 1

    product_rows = []
    for product in sorted({row["product"] for row in step_rows}):
        gate_events = gate_by_product.get(product, Counter())
        miss_events = miss_by_product.get(product, Counter())
        gate_types = gate_type_by_product.get(product, Counter())
        dominant_miss = miss_events.most_common(1)[0][0] if miss_events else ""
        dominant_gate = gate_events.most_common(1)[0][0] if gate_events else ""
        avg_signed = None
        if signed_move_by_product.get(product):
            avg_signed = safe_round(sum(signed_move_by_product[product]) / len(signed_move_by_product[product]))
        row = {
            "product": product,
            "passive_miss_count": int(sum(miss_events.values())),
            "passive_miss_qty": int(miss_qty_by_product.get(product, 0)),
            "dominant_miss_reason": dominant_miss,
            "avg_signed_future_move_3": avg_signed,
            "gate_event_count": int(sum(gate_events.values())),
            "dominant_gate_reason": dominant_gate,
            "late_by_steps_count": int(gate_types.get("late_by_steps", 0)),
        }
        if row["passive_miss_count"] > 0 or row["gate_event_count"] > 0:
            product_rows.append(row)

    return {
        "strategy": str(strategy_path),
        "days": list(days),
        "stepCount": len(step_rows),
        "eventCount": len(event_rows),
        "gateEventCount": len(gate_rows),
        "missReasonCounts": dict(miss_reason_counter),
        "gateReasonCounts": dict(gate_reason_counter),
        "gateTypeCounts": dict(gate_type_counter),
        "products": product_rows,
    }


def recommendation_for_product(row: dict[str, Any]) -> str:
    miss_reason = str(row.get("dominant_miss_reason") or "")
    gate_count = int(row.get("gate_event_count", 0))
    miss_count = int(row.get("passive_miss_count", 0))
    late_count = int(row.get("late_by_steps_count", 0))
    avg_signed = row.get("avg_signed_future_move_3")
    avg_signed_value = float(avg_signed) if avg_signed is not None else 0.0
    if (gate_count >= max(20, 2 * miss_count) or late_count >= 10) and avg_signed_value > 0.5:
        return "loosen_gate_or_cadence"
    if miss_reason == "no_opposing_tape" and avg_signed_value <= 0.0:
        return "do_not_force_more_fills"
    if miss_reason == "quote_too_far":
        return "narrow_quote_band"
    if miss_reason == "queue_blocked":
        return "inside_spread_or_aggressive_when_strong"
    if miss_reason == "no_opposing_tape":
        return "do_not_force_more_fills"
    if gate_count > miss_count and gate_count > 0 and avg_signed_value > 0.0:
        return "loosen_gate_or_cadence"
    if miss_reason == "passive_partial_fill":
        return "keep_quote_but_scale_reentry"
    return "inspect_manually"


def render_summary_md(summary: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# Execution Gap Diagnostic: {Path(summary['strategy']).name}")
    lines.append("")
    lines.append(f"- Days: {', '.join(map(str, summary['days']))}")
    lines.append(f"- Step rows: {summary['stepCount']}")
    lines.append(f"- Execution events: {summary['eventCount']}")
    lines.append(f"- Gate events: {summary['gateEventCount']}")
    lines.append("")
    lines.append("## Miss Reasons")
    if summary["missReasonCounts"]:
        for reason, count in sorted(summary["missReasonCounts"].items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- `{reason}`: {count}")
    else:
        lines.append("- No passive miss rows recorded.")
    lines.append("")
    lines.append("## Gate Reasons")
    if summary["gateReasonCounts"]:
        for reason, count in sorted(summary["gateReasonCounts"].items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- `{reason}`: {count}")
    else:
        lines.append("- No gate events recorded.")
    lines.append("")
    lines.append("## Gate Event Types")
    if summary["gateTypeCounts"]:
        for reason, count in sorted(summary["gateTypeCounts"].items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- `{reason}`: {count}")
    else:
        lines.append("- No gate event types recorded.")
    lines.append("")
    lines.append("## Product Readout")
    lines.append("")
    lines.append("| Product | Passive Misses | Miss Qty | Dominant Miss | Avg Signed Move (+3) | Gate Events | Late-by-Steps | Dominant Gate | Suggestion |")
    lines.append("|---|---:|---:|---|---:|---:|---:|---|---|")
    for row in sorted(summary["products"], key=lambda item: (-item["passive_miss_qty"], item["product"])):
        avg_signed = "" if row["avg_signed_future_move_3"] is None else f"{row['avg_signed_future_move_3']:.2f}"
        lines.append(
            f"| {row['product']} | {row['passive_miss_count']} | {row['passive_miss_qty']} | "
            f"{row['dominant_miss_reason'] or '-'} | {avg_signed} | {row['gate_event_count']} | {row['late_by_steps_count']} | "
            f"{row['dominant_gate_reason'] or '-'} | {recommendation_for_product(row)} |"
        )
    lines.append("")
    lines.append("## How To Read It")
    lines.append("- `quote_too_far`: our side and timing may be right, but the quote sat one or more ticks away from the touch.")
    lines.append("- `queue_blocked`: we were near the touch, but the official-style fill model says queue/hidden size ate the opportunity first.")
    lines.append("- `late_by_steps`: the product had tape activity while the gate was closed, and we only opened later.")
    lines.append("- `avg signed move (+3)`: positive means missing the order usually hurt us three steps later; negative means the miss may have saved us.")
    lines.append("")
    return "\n".join(lines)


def run_diagnostic(
    strategy_path: Path,
    days: list[int],
    timeline: str,
    fill_model: FillModel,
    selected_products: Optional[set[str]],
    lookahead: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    runner = StrategyRunner(strategy_path)
    all_step_rows: list[dict[str, Any]] = []
    all_event_rows: list[dict[str, Any]] = []

    for day in days:
        day_data = load_day_data(day, timeline)
        tracked_products = product_filter(day_data, selected_products)
        positions = {product: 0 for product in day_data.products}
        cash = {product: 0.0 for product in day_data.products}
        trader_data = ""
        next_own_trades = {product: [] for product in day_data.products}
        fill_stats = FillStats()

        for step_index, step_timestamp in enumerate(day_data.step_timestamps):
            snapshots = day_data.snapshots_by_step[step_timestamp]
            pre_store: Optional[dict[str, Any]] = None
            if hasattr(runner.trader, "_load_store"):
                try:
                    pre_store = runner.trader._load_store(trader_data)
                except Exception:
                    pre_store = None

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

            raw_orders, _conversions, trader_data, _logs = runner.run(state)
            fills_this_step: list[Trade] = []
            current_pnl = mark_to_market(cash, positions, snapshots)

            for product in tracked_products:
                snapshot = snapshots[product]
                visible_trades = state.market_trades.get(product, [])
                interval_trades = day_data.interval_trades.get(step_timestamp, {}).get(product, [])
                raw_product_orders = raw_orders.get(product, [])
                gate_info = gate_snapshot(runner.trader, pre_store, product, step_timestamp, positions[product])

                validated_orders = enforce_position_limits(raw_product_orders, positions[product], POSITION_LIMIT, fill_stats) if raw_product_orders else []
                product_fills, product_events = execute_product_orders_detailed(
                    product=product,
                    raw_orders=raw_product_orders,
                    validated_orders=validated_orders,
                    snapshot=snapshot,
                    interval_trades=interval_trades,
                    fill_model=fill_model,
                    step_timestamp=step_timestamp,
                    positions=positions,
                    cash=cash,
                    visible_trades=visible_trades,
                    fill_stats=fill_stats,
                )
                fills_this_step.extend(product_fills)

                fill_qty = sum(abs(int(trade.quantity)) for trade in product_fills)
                aggressive_fill_qty = sum(abs(int(row["filled_qty"])) for row in product_events if row["phase"] == "aggressive")
                passive_fill_qty = sum(abs(int(row["filled_qty"])) for row in product_events if row["phase"] == "passive")
                best_bid, best_ask = best_bid_ask(snapshot)
                spread = None if best_bid is None or best_ask is None else best_ask - best_bid

                step_row = {
                    "day": day,
                    "step_index": step_index,
                    "timestamp": step_timestamp,
                    "product": product,
                    "best_bid": best_bid,
                    "best_ask": best_ask,
                    "mid_price": safe_round(snapshot.mid_price),
                    "spread": spread,
                    "position_before": int(state.position.get(product, 0)),
                    "position_after": int(positions[product]),
                    "profit_and_loss_before": safe_round(current_pnl[product]),
                    "raw_order_count": len(raw_product_orders),
                    "validated_order_count": len(validated_orders),
                    "raw_buy_qty": sum(max(0, int(order.quantity)) for order in raw_product_orders),
                    "raw_sell_qty": sum(max(0, -int(order.quantity)) for order in raw_product_orders),
                    "validated_buy_qty": sum(max(0, int(order.quantity)) for order in validated_orders),
                    "validated_sell_qty": sum(max(0, -int(order.quantity)) for order in validated_orders),
                    "fill_count": len(product_fills),
                    "fill_qty": fill_qty,
                    "aggressive_fill_qty": aggressive_fill_qty,
                    "passive_fill_qty": passive_fill_qty,
                    "visible_trade_count": len(visible_trades),
                    "visible_trade_qty": sum_abs_qty(visible_trades),
                    "interval_trade_count": len(interval_trades),
                    "interval_trade_qty": sum_abs_qty(interval_trades),
                    "activity_score": len(interval_trades) + sum_abs_qty(interval_trades) + sum_abs_qty(visible_trades),
                    "gate_mode": gate_info.get("gate_mode"),
                    "gate_open": gate_info.get("gate_open"),
                    "gate_reason": gate_info.get("gate_reason"),
                    "active_product": gate_info.get("active_product"),
                    "open_start": gate_info.get("open_start"),
                    "cadence": gate_info.get("cadence"),
                    "phase": gate_info.get("phase"),
                    "cooldown": gate_info.get("cooldown"),
                    "last_open": gate_info.get("last_open"),
                }
                all_step_rows.append(step_row)

                for row in product_events:
                    row["day"] = day
                    all_event_rows.append(row)

            next_own_trades = fill_trade_dict(fills_this_step, day_data.products)

    gate_rows = annotate_step_delays(all_step_rows, lookahead)
    annotate_event_context(all_event_rows, all_step_rows)
    summary = build_summary(strategy_path, days, all_step_rows, all_event_rows, gate_rows)
    return all_step_rows, all_event_rows, gate_rows, summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose missed fills and gate delays for Round 5 strategies.")
    parser.add_argument("strategy", help="Path to strategy file, e.g. round5_v15.py")
    parser.add_argument("--days", nargs="+", type=int, default=[2, 3, 4], help="Replay days")
    parser.add_argument("--timeline", default="official", choices=["official", "raw"], help="Replay timeline")
    parser.add_argument("--fill-model", default="official", choices=sorted(FILL_MODELS), help="Fill model")
    parser.add_argument("--products", nargs="*", help="Optional product filter")
    parser.add_argument("--lookahead", type=int, default=5, help="How many steps to look ahead for late-open diagnostics")
    parser.add_argument("--output-prefix", help="Override output prefix")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ensure_paths()
    strategy_path = resolve_strategy(args.strategy)
    fill_model = FILL_MODELS[args.fill_model]
    selected_products = set(args.products) if args.products else None
    step_rows, event_rows, gate_rows, summary = run_diagnostic(
        strategy_path=strategy_path,
        days=args.days,
        timeline=args.timeline,
        fill_model=fill_model,
        selected_products=selected_products,
        lookahead=max(1, int(args.lookahead)),
    )

    prefix = args.output_prefix
    if prefix:
        output_prefix = Path(prefix).expanduser()
    else:
        day_slug = "_".join(str(day) for day in args.days)
        product_slug = "all" if not selected_products else str(len(selected_products))
        output_prefix = RESULTS_DIR / f"execution_gap_{strategy_path.stem}_{args.timeline}_{fill_model.name}_days_{day_slug}_{product_slug}"

    steps_path = output_prefix.with_name(output_prefix.name + "_steps.csv")
    events_path = output_prefix.with_name(output_prefix.name + "_events.csv")
    gates_path = output_prefix.with_name(output_prefix.name + "_gates.csv")
    summary_json_path = output_prefix.with_name(output_prefix.name + "_summary.json")
    summary_md_path = output_prefix.with_name(output_prefix.name + "_summary.md")

    write_csv(steps_path, step_rows)
    write_csv(events_path, event_rows)
    write_csv(gates_path, gate_rows)
    summary_json_path.parent.mkdir(parents=True, exist_ok=True)
    summary_json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    summary_md_path.write_text(render_summary_md(summary), encoding="utf-8")

    print(f"Saved steps to {steps_path}")
    print(f"Saved events to {events_path}")
    print(f"Saved gates to {gates_path}")
    print(f"Saved summary JSON to {summary_json_path}")
    print(f"Saved summary Markdown to {summary_md_path}")
    print("")
    print("Top miss reasons:")
    for reason, count in sorted(summary["missReasonCounts"].items(), key=lambda item: (-item[1], item[0]))[:10]:
        print(f"  {reason:30s} {count:6d}")
    print("")
    print("Top gate reasons:")
    for reason, count in sorted(summary["gateReasonCounts"].items(), key=lambda item: (-item[1], item[0]))[:10]:
        print(f"  {reason:30s} {count:6d}")


if __name__ == "__main__":
    main()
