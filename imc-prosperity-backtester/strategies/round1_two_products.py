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

    ASH_ANCHOR = 10_000.0
    PEPPER_SLOPE_PER_MS = 0.001
    PEPPER_OPEN_MID_OFFSET = 1.5

    TAKE_EDGE = {ASH: 1.0, PEPPER: 1.0}
    QUOTE_EDGE = {ASH: 1.0, PEPPER: 1.0}
    INVENTORY_SKEW = {ASH: 0.11, PEPPER: 0.18}

    # Size up meaningfully, but keep headroom for one-sided fills, cleanup, and
    # aggressive taking when the best edge appears.
    PASSIVE_SIZE = {ASH: 26, PEPPER: 20}
    SOFT_POSITION_FRACTION = {ASH: 0.78, PEPPER: 0.75}

    ASH_SIGNAL_CAP = 6.0
    PEPPER_SIGNAL_CAP = 3.0
    QUOTE_SIGNAL_CAP = {ASH: 6.0, PEPPER: 3.0}
    TAKE_BIAS_WEIGHT = {ASH: 1.0, PEPPER: 0.45}
    QUOTE_BIAS_WEIGHT = {ASH: 1.0, PEPPER: 0.35}

    ASH_IMB_COEF = 4.8
    ASH_GAP_COEF = 0.55
    ASH_QUEUE_COEF = 0.06
    ASH_REPRICE_COEF = -0.85

    PEPPER_IMB_COEF = 2.2
    PEPPER_REPRICE_COEF = -0.25
    PEPPER_TAKE_SIGNAL_THRESHOLD = 1.0
    PEPPER_WIDE_SPREAD = 14
    PEPPER_TIGHT_SPREAD = 12
    PEPPER_WIDE_SPREAD_TAKE_PENALTY = 1.0
    PEPPER_CAUTIOUS_QUOTE_WIDENING = 1.0
    PEPPER_WITHHOLD_THRESHOLD = 1.25
    PEPPER_AGREE_SIZE_BONUS = 8
    PEPPER_DISAGREE_SIZE_CUT = 4

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)

        result: Dict[str, List[Order]] = {}

        for product in (self.ASH, self.PEPPER):
            order_depth = state.order_depths.get(product)
            if order_depth is None:
                continue

            position = state.position.get(product, 0)
            limit = self.POSITION_LIMITS[product]
            book = self._build_book(product, order_depth)
            if book["best_bid"] is None and book["best_ask"] is None:
                result[product] = []
                continue

            two_sided = book["best_bid"] is not None and book["best_ask"] is not None
            if not two_sided:
                fair_value = self._fallback_fair_value(product, state.timestamp, store)
                if fair_value is None:
                    result[product] = []
                    continue

                cleanup_orders, _, _ = self._inventory_cleanup(
                    product=product,
                    order_depth=order_depth,
                    fair_value=fair_value,
                    position=position,
                    limit=limit,
                )
                result[product] = self._compress_orders(cleanup_orders)
                continue

            signal = self._estimate_signal(product, state.timestamp, book, store)
            take_reference = (
                float(signal["fair_value"])
                + self.TAKE_BIAS_WEIGHT[product] * float(signal["directional_bias"])
            )

            orders, bought, sold = self._take_aggressive_orders(
                product=product,
                order_depth=order_depth,
                fair_value=take_reference,
                position=position,
                limit=limit,
                directional_bias=float(signal["directional_bias"]),
                spread=float(book["spread"]),
                agreement=bool(signal["agreement"]),
                caution=bool(signal["caution"]),
            )

            cleanup_orders, cleanup_bought, cleanup_sold = self._inventory_cleanup(
                product=product,
                order_depth=order_depth,
                fair_value=float(signal["fair_value"]),
                position=position + bought - sold,
                limit=limit,
            )
            orders.extend(cleanup_orders)
            bought += cleanup_bought
            sold += cleanup_sold

            passive_orders = self._post_passive_quotes(
                product=product,
                order_depth=order_depth,
                fair_value=float(signal["fair_value"]),
                directional_bias=float(signal["directional_bias"]),
                spread=float(book["spread"]),
                position=position,
                bought=bought,
                sold=sold,
                limit=limit,
                agreement=bool(signal["agreement"]),
                caution=bool(signal["caution"]),
            )
            orders.extend(passive_orders)

            result[product] = self._compress_orders(orders)
            self._update_book_cache(product, book, store)

        store["last_timestamp"] = state.timestamp
        trader_data = json.dumps(store, separators=(",", ":"))
        return result, 0, trader_data

    def _load_store(self, raw: str) -> Dict[str, object]:
        default_store: Dict[str, object] = {
            "last_timestamp": -1,
            "product_state": {
                self.ASH: {},
                self.PEPPER: {},
            },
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
        parsed.setdefault("product_state", {})
        product_state = parsed["product_state"]
        if not isinstance(product_state, dict):
            parsed["product_state"] = {self.ASH: {}, self.PEPPER: {}}
            return parsed
        product_state.setdefault(self.ASH, {})
        product_state.setdefault(self.PEPPER, {})
        return parsed

    def _reset_if_new_day(self, store: Dict[str, object], timestamp: int) -> None:
        previous_timestamp = int(store.get("last_timestamp", -1))
        if timestamp == 0 and previous_timestamp > 0:
            store["product_state"] = {self.ASH: {}, self.PEPPER: {}}
        elif previous_timestamp >= 0 and timestamp < previous_timestamp:
            store["product_state"] = {self.ASH: {}, self.PEPPER: {}}

    def _build_book(self, product: str, order_depth: OrderDepth) -> Dict[str, object]:
        buy_levels = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_levels = sorted(order_depth.sell_orders.items())

        def level(levels: List[Tuple[int, int]], index: int, side: str) -> Tuple[Optional[int], int]:
            if index >= len(levels):
                return None, 0
            price, quantity = levels[index]
            if side == "sell":
                return price, -quantity
            return price, quantity

        best_bid, bid_vol_1 = level(buy_levels, 0, "buy")
        second_bid, bid_vol_2 = level(buy_levels, 1, "buy")
        third_bid, bid_vol_3 = level(buy_levels, 2, "buy")
        best_ask, ask_vol_1 = level(sell_levels, 0, "sell")
        second_ask, ask_vol_2 = level(sell_levels, 1, "sell")
        third_ask, ask_vol_3 = level(sell_levels, 2, "sell")

        return {
            "best_bid": best_bid,
            "best_ask": best_ask,
            "bid_vol_1": bid_vol_1,
            "ask_vol_1": ask_vol_1,
            "bid_vol_2": bid_vol_2,
            "ask_vol_2": ask_vol_2,
            "bid_vol_3": bid_vol_3,
            "ask_vol_3": ask_vol_3,
            "second_bid": second_bid,
            "second_ask": second_ask,
            "third_bid": third_bid,
            "third_ask": third_ask,
            "mid_price": self._mid_price(product, best_bid, best_ask),
            "spread": self._spread(product, best_bid, best_ask),
            "imbalance": self._imbalance(bid_vol_1, ask_vol_1),
            "gap_asym": self._gap_asymmetry(best_bid, second_bid, best_ask, second_ask),
        }

    def _estimate_signal(
        self,
        product: str,
        timestamp: int,
        book: Dict[str, object],
        store: Dict[str, object],
    ) -> Dict[str, float | bool]:
        product_state = self._product_state(store, product)
        mid_price = float(book["mid_price"])
        imbalance = float(book["imbalance"])
        gap_asym = float(book["gap_asym"])

        previous_bid = product_state.get("best_bid")
        previous_ask = product_state.get("best_ask")
        previous_bid_volume = product_state.get("bid_vol_1")
        previous_ask_volume = product_state.get("ask_vol_1")

        d_queue_pressure = 0.0
        if previous_bid_volume is not None and previous_ask_volume is not None:
            d_queue_pressure = float(book["bid_vol_1"]) - float(previous_bid_volume)
            d_queue_pressure -= float(book["ask_vol_1"]) - float(previous_ask_volume)

        quote_reprice_dir = 0.0
        if (
            previous_bid is not None
            and previous_ask is not None
            and book["best_bid"] is not None
            and book["best_ask"] is not None
        ):
            repr_move = (
                int(book["best_bid"]) - int(previous_bid)
                + int(book["best_ask"]) - int(previous_ask)
            )
            if repr_move != 0:
                quote_reprice_dir = math.copysign(1.0, repr_move)

        if product == self.ASH:
            structural_shift = (
                self.ASH_IMB_COEF * imbalance
                + self.ASH_GAP_COEF * gap_asym
                + self.ASH_QUEUE_COEF * d_queue_pressure
                + self.ASH_REPRICE_COEF * quote_reprice_dir
            )
            return {
                "fair_value": self.ASH_ANCHOR,
                "directional_bias": self._cap(structural_shift, self.ASH_SIGNAL_CAP),
                "agreement": False,
                "caution": False,
            }

        open_mid = product_state.get("open_mid")
        if open_mid is None:
            open_mid = mid_price
            product_state["open_mid"] = open_mid

        trend_fair = float(open_mid) + self.PEPPER_OPEN_MID_OFFSET + self.PEPPER_SLOPE_PER_MS * timestamp
        trend_signal = trend_fair - mid_price
        directional_bias = (
            trend_signal
            + self.PEPPER_IMB_COEF * imbalance
            + self.PEPPER_REPRICE_COEF * quote_reprice_dir
        )
        directional_bias = self._cap(directional_bias, self.PEPPER_SIGNAL_CAP)
        agreement = (
            imbalance != 0.0
            and trend_signal != 0.0
            and math.copysign(1.0, imbalance) == math.copysign(1.0, trend_signal)
        )
        caution = (
            imbalance != 0.0
            and trend_signal != 0.0
            and math.copysign(1.0, imbalance) != math.copysign(1.0, trend_signal)
        )
        return {
            "fair_value": trend_fair,
            "directional_bias": directional_bias,
            "agreement": agreement,
            "caution": caution,
        }

    def _take_aggressive_orders(
        self,
        product: str,
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        limit: int,
        directional_bias: float,
        spread: float,
        agreement: bool,
        caution: bool,
    ) -> Tuple[List[Order], int, int]:
        orders: List[Order] = []
        bought = 0
        sold = 0

        if product == self.ASH:
            return orders, bought, sold

        if caution or abs(directional_bias) < self.PEPPER_TAKE_SIGNAL_THRESHOLD:
            return orders, bought, sold

        take_edge = self.TAKE_EDGE[product]
        if spread >= self.PEPPER_WIDE_SPREAD:
            take_edge += self.PEPPER_WIDE_SPREAD_TAKE_PENALTY
        elif spread <= self.PEPPER_TIGHT_SPREAD and agreement:
            take_edge = max(0.5, take_edge - 0.5)

        for ask_price, ask_volume in sorted(order_depth.sell_orders.items()):
            if ask_price > fair_value - take_edge:
                break
            available = -ask_volume
            buy_capacity = limit - (position + bought)
            quantity = min(available, buy_capacity)
            if quantity > 0:
                orders.append(Order(product, ask_price, quantity))
                bought += quantity

        for bid_price, bid_volume in sorted(order_depth.buy_orders.items(), reverse=True):
            if bid_price < fair_value + take_edge:
                break
            sell_capacity = limit + (position - sold)
            quantity = min(bid_volume, sell_capacity)
            if quantity > 0:
                orders.append(Order(product, bid_price, -quantity))
                sold += quantity

        return orders, bought, sold

    def _inventory_cleanup(
        self,
        product: str,
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        limit: int,
    ) -> Tuple[List[Order], int, int]:
        orders: List[Order] = []
        bought = 0
        sold = 0

        best_bid = max(order_depth.buy_orders) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders) if order_depth.sell_orders else None
        soft_limit = int(limit * self.SOFT_POSITION_FRACTION[product])

        if position > soft_limit and best_bid is not None and best_bid >= fair_value - 1:
            quantity = min(position - soft_limit, limit + position)
            if quantity > 0:
                orders.append(Order(product, best_bid, -quantity))
                sold += quantity

        if position < -soft_limit and best_ask is not None and best_ask <= fair_value + 1:
            quantity = min((-soft_limit) - position, limit - position)
            if quantity > 0:
                orders.append(Order(product, best_ask, quantity))
                bought += quantity

        return orders, bought, sold

    def _post_passive_quotes(
        self,
        product: str,
        order_depth: OrderDepth,
        fair_value: float,
        directional_bias: float,
        spread: float,
        position: int,
        bought: int,
        sold: int,
        limit: int,
        agreement: bool,
        caution: bool,
    ) -> List[Order]:
        best_bid = max(order_depth.buy_orders) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders) if order_depth.sell_orders else None
        if best_bid is None and best_ask is None:
            return []

        if best_bid is None:
            best_bid = int(math.floor(fair_value - self.TYPICAL_SPREAD[product] / 2))
        if best_ask is None:
            best_ask = int(math.ceil(fair_value + self.TYPICAL_SPREAD[product] / 2))

        if best_bid >= best_ask:
            best_bid = min(best_bid, best_ask - 1)
            best_ask = max(best_ask, best_bid + 1)

        projected_position = position + bought - sold
        reservation_price = (
            fair_value
            + self.QUOTE_BIAS_WEIGHT[product] * directional_bias
            - self.INVENTORY_SKEW[product] * projected_position
        )

        quote_edge = self.QUOTE_EDGE[product]
        if product == self.PEPPER and caution:
            quote_edge += self.PEPPER_CAUTIOUS_QUOTE_WIDENING

        desired_bid = math.floor(reservation_price - quote_edge)
        desired_ask = math.ceil(reservation_price + quote_edge)

        if product == self.ASH:
            bid_quote = self._clamp_bid_quote(best_bid, best_ask, desired_bid, improve=True)
            ask_quote = self._clamp_ask_quote(best_bid, best_ask, desired_ask, improve=True)
        else:
            improve_bid = directional_bias > 0 and spread <= self.PEPPER_WIDE_SPREAD
            improve_ask = directional_bias < 0 and spread <= self.PEPPER_WIDE_SPREAD
            bid_quote = self._clamp_bid_quote(best_bid, best_ask, desired_bid, improve=improve_bid)
            ask_quote = self._clamp_ask_quote(best_bid, best_ask, desired_ask, improve=improve_ask)

        buy_room = max(0, limit - (position + bought))
        sell_room = max(0, limit + (position - sold))
        bid_size = min(self.PASSIVE_SIZE[product], buy_room)
        ask_size = min(self.PASSIVE_SIZE[product], sell_room)

        strength_units = min(
            2,
            int(abs(self._cap(directional_bias, self.QUOTE_SIGNAL_CAP[product])) // 1.5),
        )
        if directional_bias > 0:
            bid_size = min(buy_room, bid_size + 4 * strength_units)
            ask_size = max(0, ask_size - 4 * strength_units)
        elif directional_bias < 0:
            ask_size = min(sell_room, ask_size + 4 * strength_units)
            bid_size = max(0, bid_size - 4 * strength_units)

        soft_limit = int(limit * self.SOFT_POSITION_FRACTION[product])
        if projected_position >= soft_limit:
            bid_size = 0
            ask_size = min(sell_room, ask_size + max(0, projected_position - soft_limit))
        elif projected_position <= -soft_limit:
            ask_size = 0
            bid_size = min(buy_room, bid_size + max(0, (-soft_limit) - projected_position))

        if product == self.PEPPER and agreement:
            if directional_bias > 0:
                bid_size = min(buy_room, bid_size + self.PEPPER_AGREE_SIZE_BONUS)
            elif directional_bias < 0:
                ask_size = min(sell_room, ask_size + self.PEPPER_AGREE_SIZE_BONUS)

        if product == self.PEPPER:
            if caution:
                bid_size = max(0, bid_size - self.PEPPER_DISAGREE_SIZE_CUT)
                ask_size = max(0, ask_size - self.PEPPER_DISAGREE_SIZE_CUT)
            if directional_bias > self.PEPPER_WITHHOLD_THRESHOLD:
                ask_size = 0
            elif directional_bias < -self.PEPPER_WITHHOLD_THRESHOLD:
                bid_size = 0

        orders: List[Order] = []
        if bid_size > 0 and bid_quote < fair_value:
            orders.append(Order(product, bid_quote, bid_size))
        if ask_size > 0 and ask_quote > fair_value:
            orders.append(Order(product, ask_quote, -ask_size))
        return orders

    def _product_state(self, store: Dict[str, object], product: str) -> Dict[str, object]:
        product_state = store["product_state"]
        assert isinstance(product_state, dict)
        entry = product_state.get(product)
        if not isinstance(entry, dict):
            entry = {}
            product_state[product] = entry
        return entry

    def _update_book_cache(
        self,
        product: str,
        book: Dict[str, object],
        store: Dict[str, object],
    ) -> None:
        product_state = self._product_state(store, product)
        product_state["best_bid"] = book["best_bid"]
        product_state["best_ask"] = book["best_ask"]
        product_state["bid_vol_1"] = book["bid_vol_1"]
        product_state["ask_vol_1"] = book["ask_vol_1"]

    def _fallback_fair_value(
        self,
        product: str,
        timestamp: int,
        store: Dict[str, object],
    ) -> Optional[float]:
        if product == self.ASH:
            return self.ASH_ANCHOR

        product_state = self._product_state(store, product)
        open_mid = product_state.get("open_mid")
        if open_mid is None:
            return None
        return float(open_mid) + self.PEPPER_OPEN_MID_OFFSET + self.PEPPER_SLOPE_PER_MS * timestamp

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

    def _spread(
        self,
        product: str,
        best_bid: Optional[int],
        best_ask: Optional[int],
    ) -> float:
        if best_bid is None or best_ask is None:
            return float(self.TYPICAL_SPREAD[product])
        return float(best_ask - best_bid)

    def _imbalance(self, bid_volume: int, ask_volume: int) -> float:
        total = bid_volume + ask_volume
        if total <= 0:
            return 0.0
        return (bid_volume - ask_volume) / total

    def _gap_asymmetry(
        self,
        best_bid: Optional[int],
        second_bid: Optional[int],
        best_ask: Optional[int],
        second_ask: Optional[int],
    ) -> float:
        if best_bid is None or second_bid is None or best_ask is None or second_ask is None:
            return 0.0
        return float((second_ask - best_ask) - (best_bid - second_bid))

    def _clamp_bid_quote(self, best_bid: int, best_ask: int, desired_bid: int, improve: bool) -> int:
        if best_bid >= best_ask:
            return best_bid
        inside_bid = best_bid + 1 if improve else best_bid
        return max(inside_bid, min(desired_bid, best_ask - 1))

    def _clamp_ask_quote(self, best_bid: int, best_ask: int, desired_ask: int, improve: bool) -> int:
        if best_bid >= best_ask:
            return best_ask
        inside_ask = best_ask - 1 if improve else best_ask
        return min(inside_ask, max(desired_ask, best_bid + 1))

    def _cap(self, value: float, bound: float) -> float:
        return max(-bound, min(bound, value))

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
