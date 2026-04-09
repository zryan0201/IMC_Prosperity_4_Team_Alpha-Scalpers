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
    # Step 1: Round-specific configuration.
    POSITION_LIMITS = {"EMERALDS": 80, "TOMATOES": 80}
    EMERALDS_ANCHOR = 10_000
    TOMATOES_EMA_ALPHA = 0.12

    # These knobs are intentionally simple so future tuning stays manageable.
    TAKE_EDGE = {"EMERALDS": 1.0, "TOMATOES": 2.0}
    QUOTE_EDGE = {"EMERALDS": 1.0, "TOMATOES": 2.0}
    INVENTORY_SKEW = {"EMERALDS": 0.08, "TOMATOES": 0.12}
    PASSIVE_SIZE = {"EMERALDS": 16, "TOMATOES": 12}
    SOFT_POSITION_FRACTION = 0.60

    def run(self, state: TradingState):
        # Step 2: Restore persistent state.
        store = self._load_store(state.traderData)
        result: Dict[str, List[Order]] = {}

        for product, order_depth in state.order_depths.items():
            if product not in self.POSITION_LIMITS:
                continue

            position = state.position.get(product, 0)
            limit = self.POSITION_LIMITS[product]

            # Step 3: Estimate a robust fair value for the current book.
            fair_value = self._estimate_fair_value(product, order_depth, store)

            # Step 4: Take clearly favorable quotes already resting in the book.
            orders, bought, sold = self._take_aggressive_orders(
                product=product,
                order_depth=order_depth,
                fair_value=fair_value,
                position=position,
                limit=limit,
            )

            # Step 5: Reduce inventory if we drift too far away from neutral.
            hedge_orders, hedge_bought, hedge_sold = self._inventory_cleanup(
                product=product,
                order_depth=order_depth,
                fair_value=fair_value,
                position=position + bought - sold,
                limit=limit,
            )
            orders.extend(hedge_orders)
            bought += hedge_bought
            sold += hedge_sold

            # Step 6: Add passive market-making quotes around the reservation price.
            passive_orders = self._post_passive_quotes(
                product=product,
                order_depth=order_depth,
                fair_value=fair_value,
                position=position,
                bought=bought,
                sold=sold,
                limit=limit,
            )
            orders.extend(passive_orders)

            result[product] = orders

        # Step 7: Persist state for the next iteration.
        trader_data = json.dumps(store, separators=(",", ":"))
        conversions = 0
        return result, conversions, trader_data

    def _load_store(self, raw: str) -> Dict[str, Dict[str, float]]:
        if not raw:
            return {"ema": {}}
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {"ema": {}}
        if not isinstance(parsed, dict):
            return {"ema": {}}
        parsed.setdefault("ema", {})
        return parsed

    def _estimate_fair_value(
        self,
        product: str,
        order_depth: OrderDepth,
        store: Dict[str, Dict[str, float]],
    ) -> float:
        best_bid, bid_volume, best_ask, ask_volume = self._best_prices(order_depth)
        mid_price = self._mid_price(best_bid, best_ask)
        micro_shift = self._microprice_shift(best_bid, bid_volume, best_ask, ask_volume)

        if product == "EMERALDS":
            return self.EMERALDS_ANCHOR + 1.0 * micro_shift

        ema_store = store["ema"]
        previous_ema = ema_store.get(product, mid_price)
        updated_ema = previous_ema + self.TOMATOES_EMA_ALPHA * (mid_price - previous_ema)
        ema_store[product] = updated_ema

        # Keep the estimate responsive, but let the EMA absorb day-to-day drift.
        return 0.75 * updated_ema + 0.25 * mid_price + 1.0 * micro_shift

    def _take_aggressive_orders(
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
        take_edge = self.TAKE_EDGE[product]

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
        soft_limit = int(limit * self.SOFT_POSITION_FRACTION)

        best_bid, _, best_ask, _ = self._best_prices(order_depth)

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
        position: int,
        bought: int,
        sold: int,
        limit: int,
    ) -> List[Order]:
        orders: List[Order] = []
        best_bid, _, best_ask, _ = self._best_prices(order_depth)
        if best_bid is None or best_ask is None:
            return orders

        projected_position = position + bought - sold
        reservation_price = fair_value - self.INVENTORY_SKEW[product] * projected_position
        quote_edge = self.QUOTE_EDGE[product]

        bid_quote = self._clamp_bid_quote(best_bid, best_ask, math.floor(reservation_price - quote_edge))
        ask_quote = self._clamp_ask_quote(best_bid, best_ask, math.ceil(reservation_price + quote_edge))

        buy_room = limit - (position + bought)
        sell_room = limit + (position - sold)

        bid_size = min(self.PASSIVE_SIZE[product], max(0, buy_room))
        ask_size = min(self.PASSIVE_SIZE[product], max(0, sell_room))

        soft_limit = int(limit * self.SOFT_POSITION_FRACTION)
        if projected_position >= soft_limit:
            bid_size = 0
            ask_size = min(
                sell_room,
                self.PASSIVE_SIZE[product] + max(0, projected_position - soft_limit),
            )
        elif projected_position <= -soft_limit:
            ask_size = 0
            bid_size = min(
                buy_room,
                self.PASSIVE_SIZE[product] + max(0, (-soft_limit) - projected_position),
            )

        if bid_size > 0 and bid_quote < fair_value:
            orders.append(Order(product, bid_quote, bid_size))
        if ask_size > 0 and ask_quote > fair_value:
            orders.append(Order(product, ask_quote, -ask_size))

        return orders

    def _best_prices(
        self, order_depth: OrderDepth
    ) -> Tuple[Optional[int], int, Optional[int], int]:
        best_bid = max(order_depth.buy_orders) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders) if order_depth.sell_orders else None
        bid_volume = order_depth.buy_orders.get(best_bid, 0) if best_bid is not None else 0
        ask_volume = -order_depth.sell_orders.get(best_ask, 0) if best_ask is not None else 0
        return best_bid, bid_volume, best_ask, ask_volume

    def _mid_price(self, best_bid: Optional[int], best_ask: Optional[int]) -> float:
        if best_bid is not None and best_ask is not None:
            return (best_bid + best_ask) / 2
        if best_bid is not None:
            return float(best_bid)
        if best_ask is not None:
            return float(best_ask)
        return float(self.EMERALDS_ANCHOR)

    def _microprice_shift(
        self,
        best_bid: Optional[int],
        bid_volume: int,
        best_ask: Optional[int],
        ask_volume: int,
    ) -> float:
        if best_bid is None or best_ask is None:
            return 0.0
        total_volume = bid_volume + ask_volume
        if total_volume <= 0:
            return 0.0
        microprice = (best_ask * bid_volume + best_bid * ask_volume) / total_volume
        return microprice - ((best_bid + best_ask) / 2)

    def _clamp_bid_quote(self, best_bid: int, best_ask: int, desired_bid: int) -> int:
        inside_bid = best_bid + 1 if best_bid + 1 < best_ask else best_bid
        upper_bound = best_ask - 1 if best_bid < best_ask else best_bid
        return max(inside_bid, min(desired_bid, upper_bound))

    def _clamp_ask_quote(self, best_bid: int, best_ask: int, desired_ask: int) -> int:
        inside_ask = best_ask - 1 if best_bid < best_ask - 1 else best_ask
        lower_bound = best_bid + 1 if best_bid < best_ask else best_ask
        return min(inside_ask, max(desired_ask, lower_bound))
    

