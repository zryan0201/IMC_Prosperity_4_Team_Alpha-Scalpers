from datamodel import Order, OrderDepth, TradingState
from typing import Dict, List, Optional
import jsonpickle
import math


class Trader:
    POSITION_LIMITS: Dict[str, int] = {
        "ASH_COATED_OSMIUM": 80,
        "INTARIAN_PEPPER_ROOT": 80,
    }

    PEPPER_DRIFT_PER_STEP = 0.1
    PEPPER_BASE_OFFSET = 2.5
    PEPPER_MOMENTUM_BOOST = 1.4
    PEPPER_TREND_THRESHOLD = 0.35
    PEPPER_TREND_INVENTORY = 22

    OSMIUM_BASE_FAIR = 10000
    OSMIUM_DAY_BIAS_BLEND = 0.35

    TAKE_WIDTH = {
        "ASH_COATED_OSMIUM": 1.5,
        "INTARIAN_PEPPER_ROOT": 1.0,
    }

    QUOTE_WIDTH = {
        "ASH_COATED_OSMIUM": 2,
        "INTARIAN_PEPPER_ROOT": 1,
    }

    PASSIVE_SIZE = {
        "ASH_COATED_OSMIUM": 18,
        "INTARIAN_PEPPER_ROOT": 24,
    }

    HISTORY_LENGTH = 36
    ENDGAME_START = 985000
    ENDGAME_HARD_START = 997000

    def bid(self):
        return 15

    def run(self, state: TradingState):
        memory = self._load_memory(state.traderData)
        result: Dict[str, List[Order]] = {}

        for product, order_depth in state.order_depths.items():
            mid = self._mid_price(order_depth)
            if mid is not None:
                history = memory.setdefault("mid_history", {}).setdefault(product, [])
                history.append(mid)
                if len(history) > self.HISTORY_LENGTH:
                    memory["mid_history"][product] = history[-self.HISTORY_LENGTH :]

                anchors = memory.setdefault("anchors", {})
                if product not in anchors:
                    anchors[product] = {
                        "start_mid": mid,
                        "start_timestamp": state.timestamp,
                    }

            position = state.position.get(product, 0)
            fair_value = self._fair_value(product, order_depth, state.timestamp, memory)
            orders = self._trade_product(product, order_depth, fair_value, position, state.timestamp, memory)
            result[product] = orders

        trader_data = jsonpickle.encode(memory)
        conversions = 0
        return result, conversions, trader_data

    def _trade_product(
        self,
        product: str,
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        timestamp: int,
        memory: Dict,
    ) -> List[Order]:
        orders: List[Order] = []
        limit = self.POSITION_LIMITS.get(product, 20)
        buy_capacity = limit - position
        sell_capacity = limit + position

        take_width = self.TAKE_WIDTH.get(product, 1.0)
        rounded_fair = round(fair_value)
        trend_bias = self._trend_bias(product, memory)
        inventory_target = self._inventory_target(product, timestamp, trend_bias)

        sell_orders = sorted(order_depth.sell_orders.items())
        buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)

        for ask_price, ask_volume in sell_orders:
            available = min(-ask_volume, buy_capacity)
            if available <= 0:
                break

            should_take = ask_price <= fair_value - take_width
            should_rebalance = ask_price <= rounded_fair and position < inventory_target
            should_trend_add = (
                product == "INTARIAN_PEPPER_ROOT"
                and trend_bias > self.PEPPER_TREND_THRESHOLD
                and ask_price <= rounded_fair + 1
                and position < inventory_target
            )
            should_endgame = timestamp >= self.ENDGAME_START and position < 0 and ask_price <= rounded_fair + 1

            if should_take or should_rebalance or should_trend_add or should_endgame:
                size = available
                if should_trend_add and not should_take:
                    size = min(available, max(1, inventory_target - position))
                orders.append(Order(product, ask_price, size))
                buy_capacity -= size
                position += size

        for bid_price, bid_volume in buy_orders:
            available = min(bid_volume, sell_capacity)
            if available <= 0:
                break

            should_take = bid_price >= fair_value + take_width
            should_rebalance = bid_price >= rounded_fair and position > inventory_target
            should_trend_reduce = (
                product == "INTARIAN_PEPPER_ROOT"
                and trend_bias > self.PEPPER_TREND_THRESHOLD
                and position <= inventory_target
                and bid_price < rounded_fair + 1
            )
            should_endgame = timestamp >= self.ENDGAME_START and position > 0 and bid_price >= rounded_fair - 1

            if should_take or should_rebalance or should_endgame:
                size = available
                if should_trend_reduce:
                    size = min(size, max(0, position - inventory_target))
                if size > 0:
                    orders.append(Order(product, bid_price, -size))
                    sell_capacity -= size
                    position -= size

        if timestamp >= self.ENDGAME_HARD_START:
            return orders

        bid_quote, ask_quote = self._quote_prices(
            product, order_depth, fair_value, position, limit, trend_bias, inventory_target
        )
        passive_size = min(self.PASSIVE_SIZE.get(product, 6), limit)

        if buy_capacity > 0 and bid_quote is not None:
            buy_size = min(
                buy_capacity,
                self._inventory_capped_size(passive_size, position - inventory_target, limit),
            )
            if buy_size > 0:
                orders.append(Order(product, bid_quote, buy_size))

        if sell_capacity > 0 and ask_quote is not None:
            sell_size = min(
                sell_capacity,
                self._inventory_capped_size(passive_size, inventory_target - position, limit),
            )
            if sell_size > 0:
                orders.append(Order(product, ask_quote, -sell_size))

        return orders

    def _quote_prices(
        self,
        product: str,
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        limit: int,
        trend_bias: float,
        inventory_target: int,
    ) -> tuple[Optional[int], Optional[int]]:
        buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_orders = sorted(order_depth.sell_orders.items())

        best_bid = buy_orders[0][0] if buy_orders else math.floor(fair_value) - 2
        best_ask = sell_orders[0][0] if sell_orders else math.ceil(fair_value) + 2

        inventory_shift = round(((position - inventory_target) / max(limit, 1)) * 4)
        quote_width = self.QUOTE_WIDTH.get(product, 2)

        target_bid = math.floor(fair_value) - quote_width - inventory_shift
        target_ask = math.ceil(fair_value) + quote_width - inventory_shift

        if product == "INTARIAN_PEPPER_ROOT" and trend_bias > self.PEPPER_TREND_THRESHOLD:
            target_bid = max(target_bid, best_bid)
            target_ask = max(target_ask, math.ceil(fair_value) + 2)

        bid_quote = min(best_bid + 1, target_bid)
        ask_quote = max(best_ask - 1, target_ask)

        if bid_quote >= ask_quote:
            bid_quote = min(bid_quote, math.floor(fair_value))
            ask_quote = max(ask_quote, math.ceil(fair_value))
            if bid_quote >= ask_quote:
                bid_quote = math.floor(fair_value) - quote_width
                ask_quote = math.ceil(fair_value) + quote_width

        if bid_quote <= 0:
            bid_quote = None

        return bid_quote, ask_quote

    def _fair_value(
        self,
        product: str,
        order_depth: OrderDepth,
        timestamp: int,
        memory: Dict,
    ) -> float:
        mid = self._mid_price(order_depth)
        history = memory.get("mid_history", {}).get(product, [])

        if product == "ASH_COATED_OSMIUM":
            anchors = memory.get("anchors", {}).get(product, {})
            start_mid = anchors.get("start_mid", self.OSMIUM_BASE_FAIR)
            fair = (
                (1 - self.OSMIUM_DAY_BIAS_BLEND) * self.OSMIUM_BASE_FAIR
                + self.OSMIUM_DAY_BIAS_BLEND * start_mid
            )

            if history:
                fair = 0.6 * fair + 0.4 * (sum(history) / len(history))
            return fair

        if product == "INTARIAN_PEPPER_ROOT":
            anchors = memory.get("anchors", {}).get(product, {})
            start_mid = anchors.get("start_mid", mid if mid is not None else 12000)
            start_timestamp = anchors.get("start_timestamp", timestamp)
            steps = max((timestamp - start_timestamp) // 100, 0)
            fair = start_mid + self.PEPPER_DRIFT_PER_STEP * steps + self.PEPPER_BASE_OFFSET

            if len(history) >= 8:
                short_slope = (history[-1] - history[-8]) / 7
                fair += max(0.0, short_slope - self.PEPPER_DRIFT_PER_STEP) * self.PEPPER_MOMENTUM_BOOST

            return float(fair)

        if mid is not None:
            return mid
        return 0.0

    def _trend_bias(self, product: str, memory: Dict) -> float:
        history = memory.get("mid_history", {}).get(product, [])
        if len(history) < 8:
            return 0.0
        return (history[-1] - history[-8]) / 7

    def _inventory_target(self, product: str, timestamp: int, trend_bias: float) -> int:
        if product != "INTARIAN_PEPPER_ROOT":
            return 0
        if timestamp >= self.ENDGAME_START:
            return 0
        if trend_bias > self.PEPPER_TREND_THRESHOLD:
            return self.PEPPER_TREND_INVENTORY
        return 0

    def _mid_price(self, order_depth: OrderDepth) -> Optional[float]:
        if not order_depth.buy_orders or not order_depth.sell_orders:
            return None
        best_bid = max(order_depth.buy_orders)
        best_ask = min(order_depth.sell_orders)
        return (best_bid + best_ask) / 2

    def _inventory_capped_size(self, base_size: int, inventory_bias: int, limit: int) -> int:
        magnitude = abs(inventory_bias)
        if magnitude >= int(limit * 0.80):
            return 0
        if magnitude >= int(limit * 0.60):
            return max(1, base_size // 4)
        if magnitude >= int(limit * 0.40):
            return max(1, base_size // 2)
        return base_size

    def _load_memory(self, trader_data: str) -> Dict:
        if not trader_data:
            return {}
        try:
            loaded = jsonpickle.decode(trader_data)
        except Exception:
            return {}
        return loaded if isinstance(loaded, dict) else {}
