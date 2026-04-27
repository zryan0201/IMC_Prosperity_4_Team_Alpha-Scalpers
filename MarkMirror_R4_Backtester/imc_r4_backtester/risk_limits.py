from __future__ import annotations

from dataclasses import dataclass

from .datamodel_adapter import Order


@dataclass
class RiskEvent:
    product: str
    price: int
    requested_qty: int
    accepted_qty: int
    reason: str


def reject_all_on_limit_breach(
    orders: list[Order],
    *,
    position: int,
    limit: int,
) -> tuple[list[Order], list[RiskEvent]]:
    total_buys = sum(max(0, int(order.quantity)) for order in orders)
    total_sells = sum(max(0, -int(order.quantity)) for order in orders)
    buy_headroom = max(0, limit - position)
    sell_headroom = max(0, limit + position)
    if total_buys <= buy_headroom and total_sells <= sell_headroom:
        return list(orders), []
    events = [
        RiskEvent(
            product=order.symbol,
            price=int(order.price),
            requested_qty=int(order.quantity),
            accepted_qty=0,
            reason="position_limit_reject_all",
        )
        for order in orders
    ]
    return [], events


def clip_orders_to_limits(
    orders: list[Order],
    *,
    position: int,
    limit: int,
) -> tuple[list[Order], list[RiskEvent]]:
    clipped: list[Order] = []
    events: list[RiskEvent] = []
    buy_headroom = max(0, limit - position)
    sell_headroom = max(0, limit + position)
    for order in orders:
        requested = int(order.quantity)
        accepted = requested
        if requested > 0:
            accepted = min(requested, buy_headroom)
            buy_headroom -= accepted
        elif requested < 0:
            accepted = -min(abs(requested), sell_headroom)
            sell_headroom -= abs(accepted)
        if accepted != requested:
            events.append(
                RiskEvent(
                    product=order.symbol,
                    price=int(order.price),
                    requested_qty=requested,
                    accepted_qty=accepted,
                    reason="position_limit_clip",
                )
            )
        if accepted != 0:
            clipped.append(Order(order.symbol, int(order.price), int(accepted)))
    return clipped, events


def enforce_position_limits(
    orders: list[Order],
    *,
    position: int,
    limit: int,
    breach_behavior: str,
) -> tuple[list[Order], list[RiskEvent]]:
    if breach_behavior == "reject_all":
        return reject_all_on_limit_breach(orders, position=position, limit=limit)
    if breach_behavior == "clip":
        return clip_orders_to_limits(orders, position=position, limit=limit)
    raise ValueError(f"Unsupported limit breach behavior: {breach_behavior}")
