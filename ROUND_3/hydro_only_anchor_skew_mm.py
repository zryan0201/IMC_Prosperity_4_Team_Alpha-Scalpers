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
    HYDRO = "HYDROGEL_PACK"
    LIMIT = 200
    ANCHOR = 10000.0
    BASE_EDGE = 4.0
    BASE_SIZE = 22
    FAIR_PULL = 0.12
    MICRO_COEF = 0.20
    SKEW_THRESHOLD = 8.0
    EXTREME_THRESHOLD = 16.0
    MODE = "anchor_skew"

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

    def _micro_dev(self, depth: Optional[OrderDepth], mid: Optional[float]) -> float:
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

    def _imbalance(self, depth: Optional[OrderDepth]) -> float:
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

    def _allowable_buy(self, position: int) -> int:
        return max(0, self.LIMIT - position)

    def _allowable_sell(self, position: int) -> int:
        return max(0, self.LIMIT + position)

    def _append(self, orders: list[Order], price: int, qty: int) -> None:
        if qty != 0:
            orders.append(Order(self.HYDRO, int(price), int(qty)))

    def _compress(self, orders: list[Order]) -> list[Order]:
        bucket: dict[int, int] = {}
        for o in orders:
            bucket[o.price] = bucket.get(o.price, 0) + int(o.quantity)
        out = [Order(self.HYDRO, p, q) for p, q in bucket.items() if q != 0]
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
        result: dict[str, list[Order]] = {self.HYDRO: []}
        depth = state.order_depths.get(self.HYDRO)
        if depth is None:
            logger.flush(state, result, 0, "")
            return result, 0, ""

        position = int(state.position.get(self.HYDRO, 0))
        mid = self._mid_price(depth)
        if mid is None:
            logger.flush(state, result, 0, "")
            return result, 0, ""

        best_bid, best_ask = self._best_bid_ask(depth)
        spread = 0 if best_bid is None or best_ask is None else best_ask - best_bid
        micro_dev = self._micro_dev(depth, mid)
        imbalance = self._imbalance(depth)
        anchor_dev = mid - self.ANCHOR
        fair = mid + self.FAIR_PULL * (self.ANCHOR - mid) + self.MICRO_COEF * micro_dev + 0.15 * imbalance

        buy_mult = 1.0
        sell_mult = 1.0
        buy_edge = self.BASE_EDGE
        sell_edge = self.BASE_EDGE
        suppress_buy = False
        suppress_sell = False

        if self.MODE != 'baseline':
            if anchor_dev <= -self.SKEW_THRESHOLD:
                buy_mult, sell_mult = 1.35, 0.70
                buy_edge, sell_edge = self.BASE_EDGE - 0.5, self.BASE_EDGE + 0.5
                if micro_dev > 0:
                    buy_mult, sell_mult = 1.55, 0.55
                    buy_edge, sell_edge = self.BASE_EDGE - 0.8, self.BASE_EDGE + 0.8
            elif anchor_dev >= self.SKEW_THRESHOLD:
                buy_mult, sell_mult = 0.70, 1.35
                buy_edge, sell_edge = self.BASE_EDGE + 0.5, self.BASE_EDGE - 0.5
                if micro_dev < 0:
                    buy_mult, sell_mult = 0.55, 1.55
                    buy_edge, sell_edge = self.BASE_EDGE + 0.8, self.BASE_EDGE - 0.8

        if self.MODE == 'selective':
            if anchor_dev <= -self.EXTREME_THRESHOLD and micro_dev > 0:
                suppress_sell = True
                buy_mult = max(buy_mult, 1.75)
                buy_edge = min(buy_edge, self.BASE_EDGE - 1.0)
            elif anchor_dev >= self.EXTREME_THRESHOLD and micro_dev < 0:
                suppress_buy = True
                sell_mult = max(sell_mult, 1.75)
                sell_edge = min(sell_edge, self.BASE_EDGE - 1.0)

        buy_size = min(self._allowable_buy(position), int(round(self.BASE_SIZE * buy_mult)))
        sell_size = min(self._allowable_sell(position), int(round(self.BASE_SIZE * sell_mult)))

        residual_band = 130
        if position > residual_band:
            buy_size = 0
            sell_size = min(self._allowable_sell(position), max(sell_size, self.BASE_SIZE + 6))
        elif position < -residual_band:
            sell_size = 0
            buy_size = min(self._allowable_buy(position), max(buy_size, self.BASE_SIZE + 6))

        if state.timestamp >= 93000:
            buy_size = int(round(buy_size * 0.85))
            sell_size = int(round(sell_size * 0.85))
        if state.timestamp >= 97000:
            buy_size = int(round(buy_size * 0.60))
            sell_size = int(round(sell_size * 0.60))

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
            if buy_size > 0 and not suppress_buy:
                self._append(orders, bid_px, buy_size)
            if sell_size > 0 and not suppress_sell and ask_px > bid_px:
                self._append(orders, ask_px, -sell_size)

        if state.timestamp >= 96000 and abs(position) >= 20:
            crossed, _ = self._cross_toward_zero(depth, position, fair, max_step=18, cross_edge=2.5)
            orders = crossed + orders

        result[self.HYDRO] = self._compress(orders)
        logger.print(f"mode={self.MODE} mid={mid:.1f} fair={fair:.2f} pos={position} adev={anchor_dev:.1f} micro={micro_dev:.3f} imb={imbalance:.3f}")
        logger.flush(state, result, 0, "")
        return result, 0, ""
