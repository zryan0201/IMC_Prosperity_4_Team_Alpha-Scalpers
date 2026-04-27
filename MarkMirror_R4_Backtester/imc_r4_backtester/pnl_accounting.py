from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ProductLedger:
    product: str
    cash: float = 0.0
    position: int = 0
    avg_cost: float = 0.0
    realized_pnl: float = 0.0
    turnover: float = 0.0
    trade_count: int = 0

    def record_fill(self, signed_qty: int, price: int) -> None:
        if signed_qty == 0:
            return
        self.turnover += abs(signed_qty) * float(price)
        self.trade_count += 1
        self.cash -= signed_qty * float(price)
        old_pos = self.position
        old_avg = self.avg_cost
        if old_pos == 0 or old_pos * signed_qty > 0:
            new_pos = old_pos + signed_qty
            total_cost = old_avg * abs(old_pos) + float(price) * abs(signed_qty)
            self.position = new_pos
            self.avg_cost = total_cost / abs(new_pos) if new_pos != 0 else 0.0
            return
        closing_qty = min(abs(old_pos), abs(signed_qty))
        if old_pos > 0:
            self.realized_pnl += (float(price) - old_avg) * closing_qty
        else:
            self.realized_pnl += (old_avg - float(price)) * closing_qty
        new_pos = old_pos + signed_qty
        self.position = new_pos
        if new_pos == 0:
            self.avg_cost = 0.0
        elif old_pos * new_pos > 0:
            self.avg_cost = old_avg
        else:
            self.avg_cost = float(price)

    def mark_to_market(self, mark_price: float) -> float:
        return self.cash + self.position * float(mark_price)

    def unrealized_pnl(self, mark_price: float) -> float:
        if self.position > 0:
            return (float(mark_price) - self.avg_cost) * self.position
        if self.position < 0:
            return (self.avg_cost - float(mark_price)) * abs(self.position)
        return 0.0


@dataclass
class PortfolioLedger:
    ledgers: dict[str, ProductLedger] = field(default_factory=dict)
    equity_curve: list[dict[str, float]] = field(default_factory=list)
    peak_equity: float = 0.0
    max_drawdown: float = 0.0

    def ensure(self, product: str) -> ProductLedger:
        if product not in self.ledgers:
            self.ledgers[product] = ProductLedger(product=product)
        return self.ledgers[product]

    def record_fill(self, product: str, signed_qty: int, price: int) -> None:
        self.ensure(product).record_fill(signed_qty, price)

    def snapshot(self, timestamp: int, marks: dict[str, float]) -> dict[str, float]:
        total_cash = 0.0
        total_realized = 0.0
        total_unrealized = 0.0
        total_mtm = 0.0
        gross_exposure = 0.0
        for product, ledger in self.ledgers.items():
            mark = marks.get(product, ledger.avg_cost)
            total_cash += ledger.cash
            total_realized += ledger.realized_pnl
            total_unrealized += ledger.unrealized_pnl(mark)
            total_mtm += ledger.mark_to_market(mark)
            gross_exposure += abs(ledger.position * float(mark))
        self.peak_equity = max(self.peak_equity, total_mtm)
        self.max_drawdown = min(self.max_drawdown, total_mtm - self.peak_equity)
        row = {
            "timestamp": float(timestamp),
            "cash": total_cash,
            "realized_pnl": total_realized,
            "unrealized_pnl": total_unrealized,
            "total_pnl": total_mtm,
            "gross_exposure": gross_exposure,
            "drawdown": self.max_drawdown,
        }
        self.equity_curve.append(row)
        return row

