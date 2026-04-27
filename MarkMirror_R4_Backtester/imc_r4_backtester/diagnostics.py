from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .datamodel_adapter import Trade
from .matching_engine import FillRecord
from .pnl_accounting import PortfolioLedger
from .risk_limits import RiskEvent


ACTIVITY_HEADER = [
    "day",
    "timestamp",
    "product",
    "position",
    "cash",
    "realized_pnl",
    "unrealized_pnl",
    "mark_price",
    "total_pnl",
]


def write_trade_log(path: Path, fills: list[FillRecord]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "timestamp",
                "product",
                "side",
                "price",
                "quantity",
                "liquidity",
                "model",
                "buyer",
                "seller",
                "markout_next_mid",
                "spread_capture",
                "rationale",
            ]
        )
        for fill in fills:
            writer.writerow(
                [
                    fill.timestamp,
                    fill.product,
                    fill.side,
                    fill.price,
                    fill.quantity,
                    fill.liquidity,
                    fill.model,
                    fill.buyer,
                    fill.seller,
                    fill.markout_next_mid,
                    fill.spread_capture,
                    fill.rationale,
                ]
            )


def write_position_timeseries(
    path: Path,
    *,
    day: int,
    ledger: PortfolioLedger,
    marks_by_timestamp: list[tuple[int, dict[str, float]]],
) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(ACTIVITY_HEADER)
        for timestamp, marks in marks_by_timestamp:
            for product, product_ledger in sorted(ledger.ledgers.items()):
                mark = float(marks.get(product, product_ledger.avg_cost))
                writer.writerow(
                    [
                        day,
                        timestamp,
                        product,
                        product_ledger.position,
                        round(product_ledger.cash, 6),
                        round(product_ledger.realized_pnl, 6),
                        round(product_ledger.unrealized_pnl(mark), 6),
                        round(mark, 6),
                        round(product_ledger.mark_to_market(mark), 6),
                    ]
                )


def portfolio_summary(ledger: PortfolioLedger, marks: dict[str, float]) -> dict[str, Any]:
    product_rows = {}
    for product, product_ledger in sorted(ledger.ledgers.items()):
        mark = float(marks.get(product, product_ledger.avg_cost))
        product_rows[product] = {
            "cash": round(product_ledger.cash, 6),
            "position": int(product_ledger.position),
            "avg_cost": round(product_ledger.avg_cost, 6),
            "realized_pnl": round(product_ledger.realized_pnl, 6),
            "unrealized_pnl": round(product_ledger.unrealized_pnl(mark), 6),
            "total_pnl": round(product_ledger.mark_to_market(mark), 6),
            "turnover": round(product_ledger.turnover, 6),
            "trade_count": int(product_ledger.trade_count),
        }
    totals = ledger.equity_curve[-1] if ledger.equity_curve else {}
    return {
        "products": product_rows,
        "portfolio": totals,
    }


def aggregate_fill_metrics(fills: list[FillRecord], submitted_orders: int, risk_events: int) -> dict[str, Any]:
    passive = [fill for fill in fills if fill.liquidity == "passive"]
    markouts = [fill.markout_next_mid for fill in fills if fill.markout_next_mid is not None]
    spread_capture = [fill.spread_capture for fill in passive if fill.spread_capture is not None]
    by_product = defaultdict(int)
    for fill in fills:
        by_product[fill.product] += fill.quantity
    return {
        "submitted_order_count": submitted_orders,
        "executed_fill_count": len(fills),
        "fill_rate": 0.0 if submitted_orders == 0 else len(fills) / float(submitted_orders),
        "risk_event_count": risk_events,
        "avg_spread_capture": 0.0 if not spread_capture else sum(spread_capture) / len(spread_capture),
        "avg_markout_next_mid": 0.0 if not markouts else sum(markouts) / len(markouts),
        "executed_quantity_by_product": dict(sorted(by_product.items())),
    }


def summarize_risk_events(events: list[RiskEvent]) -> dict[str, Any]:
    by_reason = defaultdict(int)
    by_product = defaultdict(int)
    rejected_qty = defaultdict(int)
    for event in events:
        by_reason[event.reason] += 1
        by_product[event.product] += 1
        rejected_qty[event.product] += abs(int(event.requested_qty) - int(event.accepted_qty))
    return {
        "event_count_by_reason": dict(sorted(by_reason.items())),
        "event_count_by_product": dict(sorted(by_product.items())),
        "rejected_quantity_by_product": dict(sorted(rejected_qty.items())),
    }


def summarize_counterparties(trades_by_ts: dict[int, dict[str, list[Trade]]]) -> dict[str, Any]:
    buyer_counts = defaultdict(int)
    seller_counts = defaultdict(int)
    product_buyer_qty = defaultdict(lambda: defaultdict(int))
    product_seller_qty = defaultdict(lambda: defaultdict(int))
    for symbol_map in trades_by_ts.values():
        for symbol, trades in symbol_map.items():
            for trade in trades:
                qty = abs(int(trade.quantity))
                if trade.buyer:
                    buyer_counts[trade.buyer] += qty
                    product_buyer_qty[symbol][trade.buyer] += qty
                if trade.seller:
                    seller_counts[trade.seller] += qty
                    product_seller_qty[symbol][trade.seller] += qty
    def top_n(mapping: dict[str, int], n: int = 10) -> list[dict[str, Any]]:
        return [{"name": name, "quantity": qty} for name, qty in sorted(mapping.items(), key=lambda item: (-item[1], item[0]))[:n]]
    product_summary = {}
    for symbol in sorted(set(product_buyer_qty) | set(product_seller_qty)):
        product_summary[symbol] = {
            "top_buyers": top_n(product_buyer_qty[symbol]),
            "top_sellers": top_n(product_seller_qty[symbol]),
        }
    return {
        "top_buyers_overall": top_n(buyer_counts),
        "top_sellers_overall": top_n(seller_counts),
        "by_product": product_summary,
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
