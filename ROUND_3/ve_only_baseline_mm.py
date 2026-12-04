import json
import math
from typing import Any, Optional

from datamodel import Order, OrderDepth, ProsperityEncoder, TradingState  # type: ignore


class Logger:
    def __init__(self) -> None:
        self.logs = ""
        self.max_log_length = 3750

    def print(self, *objects: Any, sep: str = " ", end: str = "\n") -> None:
        self.logs += sep.join(map(str, objects)) + end

    def flush(self, state: TradingState, orders: dict[str, list[Order]], conversions: int, trader_data: str) -> None:
        base_length = len(self.to_json([self.compress_state(state, ""), self.compress_orders(orders), conversions, "", ""]))
        max_item_length = max(0, (self.max_log_length - base_length) // 3)
        print(self.to_json([
            self.compress_state(state, self.truncate(state.traderData, max_item_length)),
            self.compress_orders(orders),
            conversions,
            self.truncate(trader_data, max_item_length),
            self.truncate(self.logs, max_item_length),
        ]))
        self.logs = ""

    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        return [
            state.timestamp,
            trader_data,
            [[listing.symbol, listing.product, listing.denomination] for listing in state.listings.values()],
            {symbol: [depth.buy_orders, depth.sell_orders] for symbol, depth in state.order_depths.items()},
            self.compress_trades(state.own_trades),
            self.compress_trades(state.market_trades),
            state.position,
            [state.observations.plainValueObservations, {}],
        ]

    def compress_trades(self, trades: dict[str, list[Any]]) -> list[list[Any]]:
        out: list[list[Any]] = []
        for arr in trades.values():
            for trade in arr:
                out.append([trade.symbol, trade.price, trade.quantity, trade.buyer, trade.seller, trade.timestamp])
        return out

    def compress_orders(self, orders: dict[str, list[Order]]) -> list[list[Any]]:
        out: list[list[Any]] = []
        for arr in orders.values():
            for order in arr:
                out.append([order.symbol, order.price, order.quantity])
        return out

    def to_json(self, value: Any) -> str:
        return json.dumps(value, cls=ProsperityEncoder, separators=(",", ":"))

    def truncate(self, value: str, max_length: int) -> str:
        if len(value) <= max_length:
            return value
        if max_length <= 3:
            return value[:max_length]
        return value[: max_length - 3] + "..."


logger = Logger()


class Trader:
    VE = "VELVETFRUIT_EXTRACT"
    VEV_4000 = "VEV_4000"
    LIMIT = 200
    ANCHOR = 5250.0
    BASE_EDGE = 1.3
    BASE_SIZE = 32
    FAIR_PULL = 0.30
    IMB_COEF = 0.6
    MICRO_COEF = 0.5
    OPT_COEF = 0.0
    MODE = "baseline"

    def _best_bid_ask(self, depth: Optional[OrderDepth]) -> tuple[Optional[int], Optional[int]]:
        if depth is None:
            return None, None
        best_bid = max(depth.buy_orders) if depth.buy_orders else None
        best_ask = min(depth.sell_orders) if depth.sell_orders else None
        return best_bid, best_ask

    def _mid_price(self, depth: Optional[OrderDepth]) -> Optional[float]:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None and best_ask is None:
            return None
        if best_bid is None:
            return float(best_ask)
        if best_ask is None:
            return float(best_bid)
        return (best_bid + best_ask) / 2.0

    def _top_level_imbalance(self, depth: Optional[OrderDepth]) -> float:
        if depth is None:
            return 0.0
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        bid_v = abs(int(depth.buy_orders.get(best_bid, 0)))
        ask_v = abs(int(depth.sell_orders.get(best_ask, 0)))
        denom = bid_v + ask_v
        if denom <= 0:
            return 0.0
        return float((bid_v - ask_v) / denom)

    def _top_level_micro_dev(self, depth: Optional[OrderDepth], mid: Optional[float]) -> float:
        if depth is None or mid is None:
            return 0.0
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        bid_v = abs(int(depth.buy_orders.get(best_bid, 0)))
        ask_v = abs(int(depth.sell_orders.get(best_ask, 0)))
        denom = bid_v + ask_v
        if denom <= 0:
            return 0.0
        micro = (best_ask * bid_v + best_bid * ask_v) / denom
        return float(micro - mid)

    def _allowable_buy(self, position: int) -> int:
        return max(0, self.LIMIT - position)

    def _allowable_sell(self, position: int) -> int:
        return max(0, self.LIMIT + position)

    def _append(self, orders: list[Order], price: int, qty: int) -> None:
        if qty != 0:
            orders.append(Order(self.VE, int(price), int(qty)))

    def _compress(self, orders: list[Order]) -> list[Order]:
        bucket: dict[int, int] = {}
        for o in orders:
            bucket[o.price] = bucket.get(o.price, 0) + int(o.quantity)
        out = [Order(self.VE, p, q) for p, q in bucket.items() if q != 0]
        out.sort(key=lambda x: (x.price, x.quantity))
        return out

    def _cross_toward_zero(self, depth: OrderDepth, position: int, fair: float, max_step: int, cross_edge: float) -> tuple[list[Order], int]:
        orders: list[Order] = []
        best_bid, best_ask = self._best_bid_ask(depth)
        if position > 0 and best_bid is not None and best_bid >= fair - cross_edge:
            qty = min(position, max_step, max(0, int(depth.buy_orders.get(best_bid, 0))))
            self._append(orders, best_bid, -qty)
            position -= qty
        elif position < 0 and best_ask is not None and best_ask <= fair + cross_edge:
            qty = min(-position, max_step, abs(int(depth.sell_orders.get(best_ask, 0))))
            self._append(orders, best_ask, qty)
            position += qty
        return orders, position

    def run(self, state: TradingState):
        result: dict[str, list[Order]] = {self.VE: []}
        ve_depth = state.order_depths.get(self.VE)
        opt_depth = state.order_depths.get(self.VEV_4000)
        if ve_depth is None:
            logger.flush(state, result, 0, "")
            return result, 0, ""

        position = int(state.position.get(self.VE, 0))
        mid = self._mid_price(ve_depth)
        if mid is None:
            logger.flush(state, result, 0, "")
            return result, 0, ""

        opt_mid = self._mid_price(opt_depth)
        best_bid, best_ask = self._best_bid_ask(ve_depth)
        spread = 0 if best_bid is None or best_ask is None else best_ask - best_bid
        imbalance = self._top_level_imbalance(ve_depth)
        micro_dev = self._top_level_micro_dev(ve_depth, mid)
        anchor_dev = mid - self.ANCHOR
        opt_resid = 0.0
        if opt_mid is not None:
            opt_resid = opt_mid - (mid - 4000.0)

        fair = mid + self.FAIR_PULL * (self.ANCHOR - mid) + self.IMB_COEF * imbalance + self.MICRO_COEF * micro_dev + self.OPT_COEF * opt_resid

        score = 0.0
        if self.MODE != 'baseline':
            score += 1.7 * imbalance + 1.0 * micro_dev - 0.08 * anchor_dev
        if self.MODE == 'full':
            score += 0.30 * opt_resid

        buy_mult = 1.0
        sell_mult = 1.0
        buy_edge = self.BASE_EDGE
        sell_edge = self.BASE_EDGE

        if score > 0.35:
            buy_mult, sell_mult = 1.45, 0.70
            buy_edge, sell_edge = self.BASE_EDGE - 0.35, self.BASE_EDGE + 0.35
        elif score < -0.35:
            buy_mult, sell_mult = 0.70, 1.45
            buy_edge, sell_edge = self.BASE_EDGE + 0.35, self.BASE_EDGE - 0.35

        if self.MODE == 'full':
            if score > 0.80:
                buy_mult, sell_mult = 1.70, 0.45
                buy_edge, sell_edge = self.BASE_EDGE - 0.55, self.BASE_EDGE + 0.55
            elif score < -0.80:
                buy_mult, sell_mult = 0.45, 1.70
                buy_edge, sell_edge = self.BASE_EDGE + 0.55, self.BASE_EDGE - 0.55

        if position > 120:
            buy_mult = 0.0
            sell_mult = max(sell_mult, 1.25)
        elif position < -120:
            sell_mult = 0.0
            buy_mult = max(buy_mult, 1.25)

        if state.timestamp >= 92000:
            buy_mult *= 0.85
            sell_mult *= 0.85
        if state.timestamp >= 97000:
            buy_mult *= 0.65
            sell_mult *= 0.65

        buy_size = min(self._allowable_buy(position), int(round(self.BASE_SIZE * buy_mult)))
        sell_size = min(self._allowable_sell(position), int(round(self.BASE_SIZE * sell_mult)))

        orders: list[Order] = []
        if best_bid is not None and best_ask is not None:
            inside_bid = best_bid + 1 if spread > 1 else best_bid
            inside_ask = best_ask - 1 if spread > 1 else best_ask
            bid_px = min(inside_bid, int(math.floor(fair - buy_edge)))
            ask_px = max(inside_ask, int(math.ceil(fair + sell_edge)))
            if bid_px >= best_ask:
                bid_px = best_bid
            if ask_px <= best_bid:
                ask_px = best_ask
            if bid_px >= ask_px:
                bid_px = min(bid_px, ask_px - 1)
            if buy_size > 0:
                self._append(orders, bid_px, buy_size)
            if sell_size > 0 and ask_px > bid_px:
                self._append(orders, ask_px, -sell_size)

        if state.timestamp >= 96000 and abs(position) >= 18:
            crossed, _ = self._cross_toward_zero(ve_depth, position, fair, max_step=22, cross_edge=1.1)
            orders = crossed + orders

        result[self.VE] = self._compress(orders)
        logger.print(f"mode={self.MODE} mid={mid:.1f} fair={fair:.2f} pos={position} score={score:.3f} adev={anchor_dev:.1f} micro={micro_dev:.3f} imb={imbalance:.3f} ores={opt_resid:.3f}")
        logger.flush(state, result, 0, "")
        return result, 0, ""
