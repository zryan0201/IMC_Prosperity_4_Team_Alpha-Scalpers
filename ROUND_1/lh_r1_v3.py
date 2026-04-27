from datamodel import Order, OrderDepth, TradingState
from typing import Dict, List, Optional
import jsonpickle
import math


class Trader:
    POSITION_LIMITS: Dict[str, int] = {
        "ASH_COATED_OSMIUM": 80,
        "INTARIAN_PEPPER_ROOT": 80,
    }

    # Round 1 data shows pepper root drifts upward by roughly 0.1 every step.
    PEPPER_DRIFT_PER_STEP = 0.1
    PEPPER_RESIDUAL_OFFSET = 2.5

    # Osmium is a tighter mean-reversion product around 10000.
    OSMIUM_BASE_FAIR = 10000
    OSMIUM_DAY_BIAS_BLEND = 0.35

    TAKE_WIDTH = {
        "ASH_COATED_OSMIUM": 2.0,
        "INTARIAN_PEPPER_ROOT": 1.5,
    }

    QUOTE_WIDTH = {
        "ASH_COATED_OSMIUM": 3,
        "INTARIAN_PEPPER_ROOT": 2,
    }

    PASSIVE_SIZE = {
        "ASH_COATED_OSMIUM": 12,
        "INTARIAN_PEPPER_ROOT": 16,
    }

    HISTORY_LENGTH = 24
    ENDGAME_START = 980000
    ENDGAME_HARD_START = 995000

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
            orders = self._trade_product(product, order_depth, fair_value, position, state.timestamp)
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
    ) -> List[Order]:
        orders: List[Order] = []
        limit = self.POSITION_LIMITS.get(product, 20)
        buy_capacity = limit - position
        sell_capacity = limit + position

        take_width = self.TAKE_WIDTH.get(product, 1.0)
        rounded_fair = round(fair_value)

        sell_orders = sorted(order_depth.sell_orders.items())
        buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)

        for ask_price, ask_volume in sell_orders:
            available = min(-ask_volume, buy_capacity)
            if available <= 0:
                break

            should_take = ask_price <= fair_value - take_width
            should_rebalance = ask_price <= rounded_fair and position < 0
            should_endgame = timestamp >= self.ENDGAME_START and position < 0 and ask_price <= rounded_fair + 1
            if should_take or should_rebalance or should_endgame:
                orders.append(Order(product, ask_price, available))
                buy_capacity -= available
                position += available

        for bid_price, bid_volume in buy_orders:
            available = min(bid_volume, sell_capacity)
            if available <= 0:
                break

            should_take = bid_price >= fair_value + take_width
            should_rebalance = bid_price >= rounded_fair and position > 0
            should_endgame = timestamp >= self.ENDGAME_START and position > 0 and bid_price >= rounded_fair - 1
            if should_take or should_rebalance or should_endgame:
                orders.append(Order(product, bid_price, -available))
                sell_capacity -= available
                position -= available

        if timestamp >= self.ENDGAME_HARD_START:
            return orders

        bid_quote, ask_quote = self._quote_prices(product, order_depth, fair_value, position, limit)
        passive_size = min(self.PASSIVE_SIZE.get(product, 6), limit)

        if buy_capacity > 0 and bid_quote is not None:
            buy_size = min(buy_capacity, self._inventory_capped_size(passive_size, position, limit))
            if buy_size > 0:
                orders.append(Order(product, bid_quote, buy_size))

        if sell_capacity > 0 and ask_quote is not None:
            sell_size = min(sell_capacity, self._inventory_capped_size(passive_size, -position, limit))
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
    ) -> tuple[Optional[int], Optional[int]]:
        buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_orders = sorted(order_depth.sell_orders.items())

        best_bid = buy_orders[0][0] if buy_orders else math.floor(fair_value) - 2
        best_ask = sell_orders[0][0] if sell_orders else math.ceil(fair_value) + 2

        inventory_shift = round((position / max(limit, 1)) * 4)
        quote_width = self.QUOTE_WIDTH.get(product, 2)

        target_bid = math.floor(fair_value) - quote_width - inventory_shift
        target_ask = math.ceil(fair_value) + quote_width - inventory_shift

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

        if product == "ASH_COATED_OSMIUM":
            anchors = memory.get("anchors", {}).get(product, {})
            start_mid = anchors.get("start_mid", self.OSMIUM_BASE_FAIR)
            fair = (
                (1 - self.OSMIUM_DAY_BIAS_BLEND) * self.OSMIUM_BASE_FAIR
                + self.OSMIUM_DAY_BIAS_BLEND * start_mid
            )

            history = memory.get("mid_history", {}).get(product, [])
            if history:
                fair = 0.7 * fair + 0.3 * (sum(history) / len(history))
            return fair

        if product == "INTARIAN_PEPPER_ROOT":
            anchors = memory.get("anchors", {}).get(product, {})
            start_mid = anchors.get("start_mid", mid if mid is not None else 12000)
            start_timestamp = anchors.get("start_timestamp", timestamp)
            steps = max((timestamp - start_timestamp) // 100, 0)
            fair = float(start_mid + self.PEPPER_DRIFT_PER_STEP * steps + self.PEPPER_RESIDUAL_OFFSET)
            return fair

        if mid is not None:
            return mid
        return 0.0

    def _mid_price(self, order_depth: OrderDepth) -> Optional[float]:
        if not order_depth.buy_orders or not order_depth.sell_orders:
            return None
        best_bid = max(order_depth.buy_orders)
        best_ask = min(order_depth.sell_orders)
        return (best_bid + best_ask) / 2

    def _inventory_capped_size(self, base_size: int, inventory_bias: int, limit: int) -> int:
        magnitude = abs(inventory_bias)
        if magnitude >= int(limit * 0.75):
            return 0
        if magnitude >= int(limit * 0.55):
            return max(1, base_size // 4)
        if magnitude >= int(limit * 0.35):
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
