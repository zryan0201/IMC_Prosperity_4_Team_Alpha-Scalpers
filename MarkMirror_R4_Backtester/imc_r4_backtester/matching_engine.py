from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .datamodel_adapter import Order, Trade
from .fill_models import FillModel, decide_passive_fill
from .market_replay import BookSnapshot
from .pnl_accounting import PortfolioLedger


@dataclass
class FillRecord:
    timestamp: int
    product: str
    side: str
    price: int
    quantity: int
    liquidity: str
    model: str
    buyer: str | None
    seller: str | None
    markout_next_mid: float | None
    spread_capture: float | None
    rationale: str


def _best_bid(book: BookSnapshot) -> int | None:
    return book.bids[0][0] if book.bids else None


def _best_ask(book: BookSnapshot) -> int | None:
    return book.asks[0][0] if book.asks else None


def execute_orders(
    *,
    timestamp: int,
    product: str,
    orders: list[Order],
    book: BookSnapshot,
    interval_trades: list[Trade],
    next_mid: float | None,
    fill_model: FillModel,
    ledger: PortfolioLedger,
) -> list[FillRecord]:
    fills: list[FillRecord] = []
    for order in orders:
        remaining = abs(int(order.quantity))
        if remaining == 0:
            continue
        side = "BUY" if order.quantity > 0 else "SELL"
        if order.quantity > 0:
            for ask_price, ask_qty in book.asks:
                if remaining <= 0 or ask_price > order.price:
                    break
                qty = min(remaining, ask_qty)
                remaining -= qty
                ledger.record_fill(product, qty, ask_price)
                fills.append(
                    FillRecord(
                        timestamp=timestamp,
                        product=product,
                        side=side,
                        price=ask_price,
                        quantity=qty,
                        liquidity="aggressive",
                        model=fill_model.value,
                        buyer="SUBMISSION",
                        seller="BOOK",
                        markout_next_mid=None if next_mid is None else float(next_mid - ask_price),
                        spread_capture=None if next_mid is None else float(book.mid_price - ask_price),
                        rationale="crossed_displayed_ask",
                    )
                )
        else:
            for bid_price, bid_qty in book.bids:
                if remaining <= 0 or bid_price < order.price:
                    break
                qty = min(remaining, bid_qty)
                remaining -= qty
                ledger.record_fill(product, -qty, bid_price)
                fills.append(
                    FillRecord(
                        timestamp=timestamp,
                        product=product,
                        side=side,
                        price=bid_price,
                        quantity=qty,
                        liquidity="aggressive",
                        model=fill_model.value,
                        buyer="BOOK",
                        seller="SUBMISSION",
                        markout_next_mid=None if next_mid is None else float(bid_price - next_mid),
                        spread_capture=None if next_mid is None else float(bid_price - book.mid_price),
                        rationale="crossed_displayed_bid",
                    )
                )
        if remaining <= 0:
            continue
        passive_order = Order(order.symbol, order.price, remaining if order.quantity > 0 else -remaining)
        decision = decide_passive_fill(fill_model, order=passive_order, book=book, interval_trades=interval_trades)
        passive_qty = min(remaining, max(0, int(decision.fill_qty)))
        if passive_qty <= 0:
            continue
        fill_price = int(order.price)
        signed_qty = passive_qty if order.quantity > 0 else -passive_qty
        ledger.record_fill(product, signed_qty, fill_price)
        fills.append(
            FillRecord(
                timestamp=timestamp,
                product=product,
                side=side,
                price=fill_price,
                quantity=passive_qty,
                liquidity="passive",
                model=fill_model.value,
                buyer="SUBMISSION" if side == "BUY" else "MARKET",
                seller="MARKET" if side == "BUY" else "SUBMISSION",
                markout_next_mid=None if next_mid is None else float(next_mid - fill_price if side == "BUY" else fill_price - next_mid),
                spread_capture=float(book.mid_price - fill_price if side == "BUY" else fill_price - book.mid_price),
                rationale=decision.rationale,
            )
        )
    return fills


def fills_to_own_trades(fills: list[FillRecord]) -> dict[str, list[Trade]]:
    own: dict[str, list[Trade]] = defaultdict(list)
    for fill in fills:
        own[fill.product].append(
            Trade(
                symbol=fill.product,
                price=int(fill.price),
                quantity=int(fill.quantity),
                buyer=fill.buyer,
                seller=fill.seller,
                timestamp=int(fill.timestamp),
            )
        )
    return dict(own)

