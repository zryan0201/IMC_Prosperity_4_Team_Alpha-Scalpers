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
    ASH_SIMPLE_BASE_SIZE = 20
    ASH_SIMPLE_EXTRA_SIZE = 12
    ASH_SIMPLE_FLATTEN_THRESHOLD = 24
    ASH_SIMPLE_FLATTEN_THRESHOLD_HARD = 48
    ASH_SIMPLE_FLATTEN_PRICE = 10_000
    ASH_SIMPLE_BID_PRICE = 9_999
    ASH_SIMPLE_ASK_PRICE = 10_001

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
                orders = self._trade_pepper(
                    timestamp=state.timestamp,
                    order_depth=order_depth,
                    book=book,
                    position=position,
                    limit=limit,
                )
            else:
                orders = self._trade_ash(
                    book=book,
                    position=position,
                    limit=limit,
                )

            result[product] = self._compress_orders(orders)

        store["last_timestamp"] = state.timestamp
        trader_data = json.dumps(store, separators=(",", ":"))
        return result, 0, trader_data

    def _trade_pepper(
        self,
        timestamp: int,
        order_depth: OrderDepth,
        book: Dict[str, object],
        position: int,
        limit: int,
    ) -> List[Order]:
        _ = timestamp
        if position >= limit:
            return []

        orders: List[Order] = []
        remaining = limit - position

        for ask_price, ask_volume in sorted(order_depth.sell_orders.items()):
            available = min(-ask_volume, remaining)
            if available <= 0:
                continue
            orders.append(Order(self.PEPPER, ask_price, available))
            remaining -= available
            if remaining <= 0:
                return orders

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        if best_bid is None and best_ask is None:
            return orders

        if best_ask is not None and best_bid is None:
            bid_quote = int(best_ask)
        elif best_bid is not None and best_ask is None:
            bid_quote = int(best_bid) + 2
        else:
            assert best_bid is not None and best_ask is not None
            bid_quote = int(best_ask)

        if remaining > 0:
            orders.append(Order(self.PEPPER, bid_quote, remaining))
        return orders

    def _trade_ash(
        self,
        book: Dict[str, object],
        position: int,
        limit: int,
    ) -> List[Order]:
        orders: List[Order] = []
        fair_value = self.ASH_ANCHOR
        bought = 0
        sold = 0

        buy_levels = book["sell_levels"]
        sell_levels = book["buy_levels"]

        for ask_price, ask_volume in buy_levels:
            if ask_price >= fair_value:
                break
            available = min(-ask_volume, limit - (position + bought))
            if available <= 0:
                continue
            orders.append(Order(self.ASH, int(ask_price), int(available)))
            bought += int(available)

        for bid_price, bid_volume in sell_levels:
            if bid_price <= fair_value:
                break
            available = min(bid_volume, limit + (position - sold))
            if available <= 0:
                continue
            orders.append(Order(self.ASH, int(bid_price), -int(available)))
            sold += int(available)

        projected_position = position + bought - sold
        flatten_bias = 0
        if projected_position >= self.ASH_SIMPLE_FLATTEN_THRESHOLD_HARD:
            flatten_bias = projected_position
        elif projected_position <= -self.ASH_SIMPLE_FLATTEN_THRESHOLD_HARD:
            flatten_bias = projected_position
        elif projected_position >= self.ASH_SIMPLE_FLATTEN_THRESHOLD:
            flatten_bias = projected_position - self.ASH_SIMPLE_FLATTEN_THRESHOLD
        elif projected_position <= -self.ASH_SIMPLE_FLATTEN_THRESHOLD:
            flatten_bias = projected_position + self.ASH_SIMPLE_FLATTEN_THRESHOLD

        if flatten_bias > 0:
            flatten_qty = min(flatten_bias, limit + projected_position)
            if flatten_qty > 0:
                orders.append(Order(self.ASH, self.ASH_SIMPLE_FLATTEN_PRICE, -int(flatten_qty)))
                sold += int(flatten_qty)
        elif flatten_bias < 0:
            flatten_qty = min(-flatten_bias, limit - projected_position)
            if flatten_qty > 0:
                orders.append(Order(self.ASH, self.ASH_SIMPLE_FLATTEN_PRICE, int(flatten_qty)))
                bought += int(flatten_qty)

        projected_position = position + bought - sold

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        bid_quote = self.ASH_SIMPLE_BID_PRICE
        ask_quote = self.ASH_SIMPLE_ASK_PRICE
        if best_bid is not None and best_bid < fair_value:
            bid_quote = min(self.ASH_SIMPLE_BID_PRICE, int(best_bid) + 1)
        if best_ask is not None and best_ask > fair_value:
            ask_quote = max(self.ASH_SIMPLE_ASK_PRICE, int(best_ask) - 1)

        buy_size = self.ASH_SIMPLE_BASE_SIZE
        sell_size = self.ASH_SIMPLE_BASE_SIZE
        if projected_position <= -self.ASH_SIMPLE_FLATTEN_THRESHOLD:
            buy_size += self.ASH_SIMPLE_EXTRA_SIZE
        if projected_position >= self.ASH_SIMPLE_FLATTEN_THRESHOLD:
            sell_size += self.ASH_SIMPLE_EXTRA_SIZE

        buy_room = max(0, limit - (position + bought))
        sell_room = max(0, limit + (position - sold))
        passive_buy = min(buy_size, buy_room)
        passive_sell = min(sell_size, sell_room)
        if passive_buy > 0 and bid_quote < fair_value:
            orders.append(Order(self.ASH, int(bid_quote), int(passive_buy)))
        if passive_sell > 0 and ask_quote > fair_value:
            orders.append(Order(self.ASH, int(ask_quote), -int(passive_sell)))
        return orders

    def _build_book(self, product: str, order_depth: OrderDepth) -> Dict[str, object]:
        buy_levels = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_levels = sorted(order_depth.sell_orders.items())

        best_bid = buy_levels[0][0] if buy_levels else None
        best_ask = sell_levels[0][0] if sell_levels else None

        return {
            "buy_levels": buy_levels,
            "sell_levels": sell_levels,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "mid_price": self._mid_price(product, best_bid, best_ask),
            "spread": self._spread(product, best_bid, best_ask),
        }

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

    def _product_state(self, store: Dict[str, object], product: str) -> Dict[str, object]:
        product_state = store["product_state"]
        assert isinstance(product_state, dict)
        entry = product_state.get(product)
        if not isinstance(entry, dict):
            entry = {}
            product_state[product] = entry
        return entry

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

    def _unique_ints(self, values: List[int], reverse: bool) -> List[int]:
        seen = set()
        ordered: List[int] = []
        for value in sorted(values, reverse=reverse):
            if value in seen:
                continue
            seen.add(value)
            ordered.append(value)
        return ordered
