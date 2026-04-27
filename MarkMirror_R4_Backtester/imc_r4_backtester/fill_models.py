from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .datamodel_adapter import Order, Trade
from .market_replay import BookSnapshot


class FillModel(str, Enum):
    OPTIMISTIC = "optimistic"
    CONSERVATIVE = "conservative"
    MIDPOINT = "midpoint"
    QUEUE_RISK = "queue_risk"


@dataclass
class PassiveFillDecision:
    fill_qty: int
    queue_ahead: float
    consumed_volume: float
    rationale: str


def classify_trade_direction(trade: Trade, book: BookSnapshot) -> str:
    best_bid = book.bids[0][0] if book.bids else None
    best_ask = book.asks[0][0] if book.asks else None
    if best_bid is None and best_ask is None:
        return "unknown"
    if best_bid is None:
        return "buy"
    if best_ask is None:
        return "sell"
    if trade.price >= best_ask:
        return "buy"
    if trade.price <= best_bid:
        return "sell"
    mid = (best_bid + best_ask) / 2.0
    return "buy" if trade.price >= mid else "sell"


def _queue_ahead(order: Order, book: BookSnapshot) -> float:
    if order.quantity > 0:
        best_bid = book.bids[0][0] if book.bids else None
        if best_bid is None:
            return 0.0
        if order.price > best_bid:
            return 0.0
        if order.price == best_bid:
            return float(book.bids[0][1])
        return 1e9
    best_ask = book.asks[0][0] if book.asks else None
    if best_ask is None:
        return 0.0
    if order.price < best_ask:
        return 0.0
    if order.price == best_ask:
        return float(book.asks[0][1])
    return 1e9


def decide_passive_fill(
    model: FillModel,
    *,
    order: Order,
    book: BookSnapshot,
    interval_trades: list[Trade],
) -> PassiveFillDecision:
    if model == FillModel.MIDPOINT:
        return PassiveFillDecision(fill_qty=0, queue_ahead=0.0, consumed_volume=0.0, rationale="no_passive_fills")
    queue_ahead = _queue_ahead(order, book)
    consumed = 0.0
    touched = False
    for trade in interval_trades:
        direction = classify_trade_direction(trade, book)
        if order.quantity > 0:
            if direction != "sell" or trade.price > order.price:
                continue
        else:
            if direction != "buy" or trade.price < order.price:
                continue
        touched = True
        consumed += abs(int(trade.quantity))
    if not touched:
        return PassiveFillDecision(fill_qty=0, queue_ahead=queue_ahead, consumed_volume=consumed, rationale="not_touched")
    order_qty = abs(int(order.quantity))
    if model == FillModel.OPTIMISTIC:
        fill_qty = min(order_qty, int(consumed if consumed > 0 else order_qty))
        return PassiveFillDecision(fill_qty=fill_qty, queue_ahead=queue_ahead, consumed_volume=consumed, rationale="trade_touch")
    if model == FillModel.CONSERVATIVE:
        effective = max(0.0, consumed - 0.35 * max(queue_ahead, 0.0))
        fill_qty = min(order_qty, int(effective))
        if fill_qty == 0 and consumed > 0 and queue_ahead < 1e8:
            fill_qty = min(order_qty, 1)
        return PassiveFillDecision(fill_qty=fill_qty, queue_ahead=queue_ahead, consumed_volume=consumed, rationale="queue_after_displayed")
    if model == FillModel.QUEUE_RISK:
        queue_penalty = queue_ahead * 0.45
        effective = max(0.0, consumed - queue_penalty)
        fill_qty = min(order_qty, int(effective))
        if fill_qty == 0 and consumed > 0 and queue_ahead < 1e8:
            fill_qty = min(order_qty, 1)
        return PassiveFillDecision(fill_qty=fill_qty, queue_ahead=queue_ahead, consumed_volume=consumed, rationale="queue_risk_adjusted")
    raise ValueError(f"Unsupported fill model: {model}")
