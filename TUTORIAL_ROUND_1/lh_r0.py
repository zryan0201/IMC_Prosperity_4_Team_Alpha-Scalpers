from datamodel import Order, OrderDepth, TradingState
from typing import Dict, List
import jsonpickle
import math


class Trader:
    POSITION_LIMITS: Dict[str, int] = {
        "EMERALDS": 20,
        "TOMATOES": 20,
    }

    HISTORY_LENGTH = 20
    FAIR_VALUE = {
        "EMERALDS": 10000,
    }
    TAKE_WIDTH = {
        "EMERALDS": 0,
        "TOMATOES": 1,
    }

    def bid(self):
        return 15

    def run(self, state: TradingState):
        history = self._load_history(state.traderData)
        result: Dict[str, List[Order]] = {}

        for product, order_depth in state.order_depths.items():
            position = state.position.get(product, 0)
            fair_value = self._fair_value(product, order_depth, history)
            orders = self._trade_product(product, order_depth, fair_value, position)
            result[product] = orders

            mid_price = self._mid_price(order_depth)
            if mid_price is not None:
                product_history = history.setdefault(product, [])
                product_history.append(mid_price)
                if len(product_history) > self.HISTORY_LENGTH:
                    history[product] = product_history[-self.HISTORY_LENGTH :]

        trader_data = jsonpickle.encode(history)
        conversions = 0
        return result, conversions, trader_data

    def _trade_product(
        self,
        product: str,
        order_depth: OrderDepth,
        fair_value: int,
        position: int,
    ) -> List[Order]:
        orders: List[Order] = []
        limit = self.POSITION_LIMITS.get(product, 20)
        buy_capacity = limit - position
        sell_capacity = limit + position

        sell_orders = sorted(order_depth.sell_orders.items())
        buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)
        take_width = self.TAKE_WIDTH.get(product, 1)
        rounded_fair = round(fair_value)

        for ask_price, ask_volume in sell_orders:
            available = min(-ask_volume, buy_capacity)
            if available <= 0:
                break
            should_take = ask_price < fair_value - take_width
            should_rebalance = ask_price == rounded_fair and position < 0
            if should_take or should_rebalance:
                orders.append(Order(product, ask_price, available))
                buy_capacity -= available
                position += available

        for bid_price, bid_volume in buy_orders:
            available = min(bid_volume, sell_capacity)
            if available <= 0:
                break
            should_take = bid_price > fair_value + take_width
            should_rebalance = bid_price == rounded_fair and position > 0
            if should_take or should_rebalance:
                orders.append(Order(product, bid_price, -available))
                sell_capacity -= available
                position -= available

        best_bid = buy_orders[0][0] if buy_orders else math.floor(fair_value) - 1
        best_ask = sell_orders[0][0] if sell_orders else math.ceil(fair_value) + 1
        inventory_shift = round(position / max(limit / 5, 1))
        bid_anchor = math.floor(fair_value) - 1 - inventory_shift
        ask_anchor = math.ceil(fair_value) + 1 - inventory_shift

        if buy_capacity > 0:
            quote_bid = min(best_bid + 1, bid_anchor)
            if quote_bid > 0:
                passive_size = min(buy_capacity, self._passive_size(position))
                if passive_size > 0:
                    orders.append(Order(product, quote_bid, passive_size))

        if sell_capacity > 0:
            quote_ask = max(best_ask - 1, ask_anchor)
            passive_size = min(sell_capacity, self._passive_size(-position))
            if passive_size > 0:
                orders.append(Order(product, quote_ask, -passive_size))

        return orders

    def _fair_value(
        self,
        product: str,
        order_depth: OrderDepth,
        history: Dict[str, List[float]],
    ) -> int:
        if product in self.FAIR_VALUE:
            return self.FAIR_VALUE[product]

        if product == "TOMATOES":
            current_mid = self._mid_price(order_depth)
            prices = history.get(product, [])
            if current_mid is not None:
                return round(current_mid)
            if prices:
                return round(prices[-1])
            if current_mid is None:
                return 5000
            return round(current_mid)

        mid = self._mid_price(order_depth)
        return round(mid) if mid is not None else 0

    def _mid_price(self, order_depth: OrderDepth):
        if not order_depth.buy_orders or not order_depth.sell_orders:
            return None
        best_bid = max(order_depth.buy_orders)
        best_ask = min(order_depth.sell_orders)
        return (best_bid + best_ask) / 2

    def _passive_size(self, inventory_bias: int) -> int:
        if inventory_bias >= 15:
            return 2
        if inventory_bias >= 8:
            return 4
        return 6

    def _load_history(self, trader_data: str) -> Dict[str, List[float]]:
        if not trader_data:
            return {}
        try:
            loaded = jsonpickle.decode(trader_data)
        except Exception:
            return {}
        return loaded if isinstance(loaded, dict) else {}
