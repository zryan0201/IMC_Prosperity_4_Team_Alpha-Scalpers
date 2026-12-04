from __future__ import annotations

import json
import math
from typing import Dict, List, Optional, Tuple

try:
    from datamodel import Order, OrderDepth, TradingState, UserId  # type: ignore
except ImportError:
    UserId = str

    class Order:
        def __init__(self, symbol: str, price: int, quantity: int) -> None:
            self.symbol = symbol
            self.price = price
            self.quantity = quantity

        def __repr__(self) -> str:
            return f"Order(symbol={self.symbol!r}, price={self.price}, quantity={self.quantity})"

    class OrderDepth:
        def __init__(
            self,
            buy_orders: Optional[Dict[int, int]] = None,
            sell_orders: Optional[Dict[int, int]] = None,
        ) -> None:
            self.buy_orders = buy_orders or {}
            self.sell_orders = sell_orders or {}

    class TradingState:
        def __init__(
            self,
            traderData: str,
            timestamp: int,
            listings: Dict[str, object],
            order_depths: Dict[str, OrderDepth],
            own_trades: Dict[str, List[object]],
            market_trades: Dict[str, List[object]],
            position: Dict[str, int],
            observations: object,
        ) -> None:
            self.traderData = traderData
            self.timestamp = timestamp
            self.listings = listings
            self.order_depths = order_depths
            self.own_trades = own_trades
            self.market_trades = market_trades
            self.position = position
            self.observations = observations


class Trader:
    ASH = "ASH_COATED_OSMIUM"
    PEPPER = "INTARIAN_PEPPER_ROOT"

    POSITION_LIMITS = {ASH: 80, PEPPER: 80}
    TYPICAL_SPREAD = {ASH: 16, PEPPER: 13}

    MARKET_ACCESS_BID = 0

    ASH_ANCHOR = 10_000.0
    ASH_FAIR_ALPHA = 0.20
    ASH_BASE_OFFSET = 5
    ASH_SECOND_OFFSET = 8
    ASH_MIN_PASSIVE_EDGE = 2.0
    ASH_TAKE_EQUAL_BUFFER = 0.0
    ASH_FLATTEN_POS = 48
    ASH_FLATTEN_HARD_POS = 68
    ASH_FLATTEN_SIZE = 8
    ASH_FLATTEN_HARD_SIZE = 16
    ASH_PASSIVE_SIZE_1 = 40
    ASH_PASSIVE_SIZE_2 = 24
    ASH_PASSIVE_SIZE_1_HEAVY = 56
    ASH_PASSIVE_SIZE_2_HEAVY = 24
    ASH_TAIL_OFFSET = 12
    ASH_TAIL_EDGE = 7.0
    ASH_TAIL_SIZE = 16
    ASH_TAIL_HEAVY_SIZE = 24

    def bid(self) -> int:
        return self.MARKET_ACCESS_BID

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)

        result: Dict[str, List[Order]] = {}
        for product in (self.ASH, self.PEPPER):
            order_depth = state.order_depths.get(product)
            if order_depth is None:
                continue

            book = self._build_book(product, order_depth)
            if book["best_bid"] is None and book["best_ask"] is None:
                result[product] = []
                continue

            position = state.position.get(product, 0)
            limit = self.POSITION_LIMITS[product]

            if product == self.PEPPER:
                orders = self._trade_pepper(book, order_depth, position, limit)
            else:
                fair = self._infer_ash_fair(book, float(store.get("ash_fair", self.ASH_ANCHOR)))
                store["ash_fair"] = fair
                orders = self._trade_ash(book, position, limit, fair)

            result[product] = self._compress_orders(orders)

        store["last_timestamp"] = state.timestamp
        return result, 0, json.dumps(store, separators=(",", ":"))

    def _trade_pepper(
        self,
        book: Dict[str, object],
        order_depth: OrderDepth,
        position: int,
        limit: int,
    ) -> List[Order]:
        if position >= limit:
            return []

        orders: List[Order] = []
        remaining = limit - position
        for ask_price, ask_volume in sorted(order_depth.sell_orders.items()):
            size = min(-ask_volume, remaining)
            if size <= 0:
                continue
            orders.append(Order(self.PEPPER, int(ask_price), int(size)))
            remaining -= int(size)
            if remaining <= 0:
                return orders

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        if best_ask is not None:
            quote = int(best_ask)
        elif best_bid is not None:
            quote = int(best_bid) + 2
        else:
            return orders

        if remaining > 0:
            orders.append(Order(self.PEPPER, quote, int(remaining)))
        return orders

    def _trade_ash(
        self,
        book: Dict[str, object],
        position: int,
        limit: int,
        fair: float,
    ) -> List[Order]:
        orders: List[Order] = []
        bought = 0
        sold = 0

        # Take all obviously favorable trades versus the current dynamic fair.
        for ask_price, ask_volume in book["sell_levels"]:
            projected = position + bought - sold
            should_take = float(ask_price) < fair
            should_cover_short = projected < 0 and float(ask_price) <= fair + self.ASH_TAKE_EQUAL_BUFFER
            if not should_take and not should_cover_short:
                break
            size = min(-ask_volume, limit - projected)
            if size <= 0:
                continue
            orders.append(Order(self.ASH, int(ask_price), int(size)))
            bought += int(size)

        for bid_price, bid_volume in book["buy_levels"]:
            projected = position + bought - sold
            should_take = float(bid_price) > fair
            should_cover_long = projected > 0 and float(bid_price) >= fair - self.ASH_TAKE_EQUAL_BUFFER
            if not should_take and not should_cover_long:
                break
            size = min(int(bid_volume), limit + projected)
            if size <= 0:
                continue
            orders.append(Order(self.ASH, int(bid_price), -int(size)))
            sold += int(size)

        projected = position + bought - sold
        passive_bid = math.floor(fair) - self.ASH_BASE_OFFSET
        passive_ask = math.ceil(fair) + self.ASH_BASE_OFFSET

        best_bid_below_fair = self._best_bid_below(book["buy_levels"], fair)
        best_ask_above_fair = self._best_ask_above(book["sell_levels"], fair)

        if best_bid_below_fair is not None:
            improved = best_bid_below_fair + 1
            if fair - improved >= self.ASH_MIN_PASSIVE_EDGE:
                passive_bid = max(passive_bid, improved)

        if best_ask_above_fair is not None:
            improved = best_ask_above_fair - 1
            if improved - fair >= self.ASH_MIN_PASSIVE_EDGE:
                passive_ask = min(passive_ask, improved)

        second_bid = min(passive_bid - 2, math.floor(fair) - self.ASH_SECOND_OFFSET)
        second_ask = max(passive_ask + 2, math.ceil(fair) + self.ASH_SECOND_OFFSET)
        tail_bid = math.floor(fair) - self.ASH_TAIL_OFFSET
        tail_ask = math.ceil(fair) + self.ASH_TAIL_OFFSET

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        flatten_bid = self._clamp_bid_quote(best_bid, best_ask, math.floor(fair))
        flatten_ask = self._clamp_ask_quote(best_bid, best_ask, math.ceil(fair))

        # Release inventory near fair so the next wave can be traded.
        projected = position + bought - sold
        if projected >= self.ASH_FLATTEN_POS and flatten_ask is not None:
            flatten_size = self.ASH_FLATTEN_HARD_SIZE if projected >= self.ASH_FLATTEN_HARD_POS else self.ASH_FLATTEN_SIZE
            size = min(flatten_size, limit + projected)
            if size > 0:
                orders.append(Order(self.ASH, int(flatten_ask), -int(size)))
                sold += int(size)
                projected -= int(size)
        elif projected <= -self.ASH_FLATTEN_POS and flatten_bid is not None:
            flatten_size = self.ASH_FLATTEN_HARD_SIZE if projected <= -self.ASH_FLATTEN_HARD_POS else self.ASH_FLATTEN_SIZE
            size = min(flatten_size, limit - projected)
            if size > 0:
                orders.append(Order(self.ASH, int(flatten_bid), int(size)))
                bought += int(size)
                projected += int(size)

        passive_buy_size_1 = self.ASH_PASSIVE_SIZE_1_HEAVY if projected < -self.ASH_FLATTEN_POS else self.ASH_PASSIVE_SIZE_1
        passive_buy_size_2 = self.ASH_PASSIVE_SIZE_2_HEAVY if projected < -self.ASH_FLATTEN_POS else self.ASH_PASSIVE_SIZE_2
        passive_sell_size_1 = self.ASH_PASSIVE_SIZE_1_HEAVY if projected > self.ASH_FLATTEN_POS else self.ASH_PASSIVE_SIZE_1
        passive_sell_size_2 = self.ASH_PASSIVE_SIZE_2_HEAVY if projected > self.ASH_FLATTEN_POS else self.ASH_PASSIVE_SIZE_2

        bid_quote_1 = self._clamp_bid_quote(best_bid, best_ask, passive_bid)
        bid_quote_2 = self._clamp_bid_quote(best_bid, best_ask, second_bid)
        bid_quote_3 = self._clamp_bid_quote(best_bid, best_ask, tail_bid)
        ask_quote_1 = self._clamp_ask_quote(best_bid, best_ask, passive_ask)
        ask_quote_2 = self._clamp_ask_quote(best_bid, best_ask, second_ask)
        ask_quote_3 = self._clamp_ask_quote(best_bid, best_ask, tail_ask)

        if bid_quote_1 is not None and float(bid_quote_1) < fair:
            size = min(passive_buy_size_1, limit - (position + bought - sold))
            if size > 0:
                orders.append(Order(self.ASH, int(bid_quote_1), int(size)))
                bought += int(size)

        if bid_quote_2 is not None and float(bid_quote_2) < fair:
            size = min(passive_buy_size_2, limit - (position + bought - sold))
            if size > 0:
                orders.append(Order(self.ASH, int(bid_quote_2), int(size)))

        if bid_quote_3 is not None and fair - float(bid_quote_3) >= self.ASH_TAIL_EDGE:
            tail_size = self.ASH_TAIL_HEAVY_SIZE if projected > self.ASH_FLATTEN_POS else self.ASH_TAIL_SIZE
            size = min(tail_size, limit - (position + bought - sold))
            if size > 0:
                orders.append(Order(self.ASH, int(bid_quote_3), int(size)))

        if ask_quote_1 is not None and float(ask_quote_1) > fair:
            size = min(passive_sell_size_1, limit + (position + bought - sold))
            if size > 0:
                orders.append(Order(self.ASH, int(ask_quote_1), -int(size)))
                sold += int(size)

        if ask_quote_2 is not None and float(ask_quote_2) > fair:
            size = min(passive_sell_size_2, limit + (position + bought - sold))
            if size > 0:
                orders.append(Order(self.ASH, int(ask_quote_2), -int(size)))

        if ask_quote_3 is not None and float(ask_quote_3) - fair >= self.ASH_TAIL_EDGE:
            tail_size = self.ASH_TAIL_HEAVY_SIZE if projected < -self.ASH_FLATTEN_POS else self.ASH_TAIL_SIZE
            size = min(tail_size, limit + (position + bought - sold))
            if size > 0:
                orders.append(Order(self.ASH, int(ask_quote_3), -int(size)))

        return orders

    def _best_bid_below(self, buy_levels: List[Tuple[int, int]], fair: float) -> Optional[int]:
        for bid_price, _ in buy_levels:
            if float(bid_price) < fair:
                return int(bid_price)
        return None

    def _best_ask_above(self, sell_levels: List[Tuple[int, int]], fair: float) -> Optional[int]:
        for ask_price, _ in sell_levels:
            if float(ask_price) > fair:
                return int(ask_price)
        return None

    def _infer_ash_fair(self, book: Dict[str, object], previous_fair: float) -> float:
        wall_mid = book.get("wall_mid")
        if wall_mid is not None:
            observed_fair = float(wall_mid)
            return (1.0 - self.ASH_FAIR_ALPHA) * previous_fair + self.ASH_FAIR_ALPHA * observed_fair
        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        if best_bid is not None and best_ask is not None:
            observed_fair = (float(best_bid) + float(best_ask)) / 2.0
            return (1.0 - self.ASH_FAIR_ALPHA) * previous_fair + self.ASH_FAIR_ALPHA * observed_fair
        if best_bid is not None:
            observed_fair = float(best_bid) + self.TYPICAL_SPREAD[self.ASH] / 2.0
            return (1.0 - self.ASH_FAIR_ALPHA) * previous_fair + self.ASH_FAIR_ALPHA * observed_fair
        if best_ask is not None:
            observed_fair = float(best_ask) - self.TYPICAL_SPREAD[self.ASH] / 2.0
            return (1.0 - self.ASH_FAIR_ALPHA) * previous_fair + self.ASH_FAIR_ALPHA * observed_fair
        return previous_fair

    def _build_book(self, product: str, order_depth: OrderDepth) -> Dict[str, object]:
        buy_levels = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_levels = sorted(order_depth.sell_orders.items())
        best_bid = buy_levels[0][0] if buy_levels else None
        best_ask = sell_levels[0][0] if sell_levels else None
        wall_mid = None
        if buy_levels and sell_levels:
            wall_mid = (buy_levels[-1][0] + sell_levels[-1][0]) / 2
        return {
            "buy_levels": buy_levels,
            "sell_levels": sell_levels,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "wall_mid": wall_mid,
            "mid_price": self._mid_price(product, best_bid, best_ask),
        }

    def _load_store(self, raw: str) -> Dict[str, object]:
        default_store: Dict[str, object] = {
            "last_timestamp": -1,
            "ash_fair": self.ASH_ANCHOR,
        }
        if not raw:
            return default_store
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return default_store
        if not isinstance(parsed, dict):
            return default_store
        parsed.setdefault("last_timestamp", -1)
        parsed.setdefault("ash_fair", self.ASH_ANCHOR)
        return parsed

    def _reset_if_new_day(self, store: Dict[str, object], timestamp: int) -> None:
        previous_timestamp = int(store.get("last_timestamp", -1))
        if timestamp == 0 and previous_timestamp > 0:
            store["ash_fair"] = self.ASH_ANCHOR
        elif previous_timestamp >= 0 and timestamp < previous_timestamp:
            store["ash_fair"] = self.ASH_ANCHOR

    def _mid_price(
        self,
        product: str,
        best_bid: Optional[int],
        best_ask: Optional[int],
    ) -> float:
        if best_bid is not None and best_ask is not None:
            return (best_bid + best_ask) / 2
        if best_bid is not None:
            return float(best_bid + self.TYPICAL_SPREAD[product] / 2)
        if best_ask is not None:
            return float(best_ask - self.TYPICAL_SPREAD[product] / 2)
        return self.ASH_ANCHOR if product == self.ASH else 12_000.0

    def _clamp_bid_quote(
        self,
        best_bid: Optional[int],
        best_ask: Optional[int],
        desired_bid: int,
    ) -> Optional[int]:
        if best_ask is not None:
            desired_bid = min(desired_bid, best_ask - 1)
        if best_bid is None:
            return desired_bid
        return min(best_bid + 1, desired_bid) if desired_bid > best_bid else desired_bid

    def _clamp_ask_quote(
        self,
        best_bid: Optional[int],
        best_ask: Optional[int],
        desired_ask: int,
    ) -> Optional[int]:
        if best_bid is not None:
            desired_ask = max(desired_ask, best_bid + 1)
        if best_ask is None:
            return desired_ask
        return max(best_ask - 1, desired_ask) if desired_ask < best_ask else desired_ask

    def _compress_orders(self, orders: List[Order]) -> List[Order]:
        grouped: Dict[Tuple[str, int], int] = {}
        for order in orders:
            key = (order.symbol, order.price)
            grouped[key] = grouped.get(key, 0) + order.quantity
        return [
            Order(symbol, price, quantity)
            for (symbol, price), quantity in sorted(grouped.items(), key=lambda item: item[0][1])
            if quantity != 0
        ]
