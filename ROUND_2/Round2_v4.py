from __future__ import annotations

import json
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
    ASH_CENTER_EMA_ALPHA = 0.03
    ASH_SIGNAL_LEVEL_1 = 1.5
    ASH_SIGNAL_LEVEL_2 = 3.0

    ASH_CORE_TARGET = 12
    ASH_LONG_TARGET = 24
    ASH_STRONG_LONG_TARGET = 48
    ASH_SHORT_TARGET = -16
    ASH_STRONG_SHORT_TARGET = -28

    ASH_RESERVE_TARGET_FLOOR = 24
    ASH_EXTREME_TARGET_FLOOR = 80

    ASH_CORE_LONG_CAP = 68
    ASH_RESERVE_LONG_CAP = 80
    ASH_EXTREME_LONG_CAP = 80

    ASH_SHORT_SOFT_LIMIT = 60
    ASH_SHORT_HARD_LIMIT = 72

    ASH_BUY_LEVEL_SIZES = (20, 16, 10)
    ASH_SELL_LEVEL_SIZES = (20, 16, 10)
    ASH_RESERVE_LEVEL_BONUS = (6, 6, 4)
    ASH_EXTREME_LEVEL_BONUS = (8, 6, 4)
    ASH_ONE_SIDED_BONUS = 10

    ASH_BEST_GAP_LEVEL_1 = 11.0
    ASH_BEST_GAP_LEVEL_2 = 13.0

    ASH_DENSE_WINDOW_MS = 1_500
    ASH_EXTREME_WINDOW_MS = 3_000
    ASH_EVENT_KEEP_MS = 3_200
    ASH_DENSE_MODE_TRIGGER = 4
    ASH_EXTREME_MODE_TRIGGER = 8
    ASH_TRADE_DENSE_GAP = 6.0
    ASH_TRADE_EXTREME_GAP = 8.0
    ASH_INSTANT_DENSE_TRIGGER = 3
    ASH_INSTANT_EXTREME_TRIGGER = 5

    ASH_SELL_RESERVE_LEVEL_BONUS = (4, 3, 2)
    ASH_SELL_EXTREME_LEVEL_BONUS = (6, 4, 2)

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
                ash_state = self._product_state(store, product)
                center, center_ema = self._update_ash_center_state(ash_state, book)
                orders = self._trade_ash(
                    product_state=ash_state,
                    book=book,
                    position=position,
                    limit=limit,
                    center=center,
                    center_ema=center_ema,
                    market_trades=state.market_trades.get(product, []),
                    timestamp=state.timestamp,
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
        product_state: Dict[str, object],
        book: Dict[str, object],
        position: int,
        limit: int,
        center: float,
        center_ema: float,
        market_trades: List[object],
        timestamp: int,
    ) -> List[Order]:
        orders: List[Order] = []

        context = self._ash_context(
            product_state,
            book,
            limit,
            center,
            center_ema,
            market_trades,
            timestamp,
        )
        target_position = int(context["target_position"])
        buy_mode = int(context["buy_mode"])
        sell_mode = int(context["sell_mode"])
        long_cap = int(context["long_cap"])
        bid_only = bool(context["bid_only"])
        ask_only = bool(context["ask_only"])

        buy_rails = self._ash_buy_rails(book, buy_mode)
        sell_rails = self._ash_sell_rails(book, sell_mode)

        bought = 0
        sold = 0
        place_sells_first = position >= target_position or (sell_mode >= 1 and position >= self.ASH_STRONG_LONG_TARGET)

        if place_sells_first:
            sold = self._post_ash_sell_rails(
                orders,
                sell_rails,
                position,
                sold,
                target_position,
                ask_only,
                sell_mode,
            )
            bought = self._post_ash_buy_rails(
                orders,
                buy_rails,
                position,
                bought,
                sold,
                target_position,
                bid_only,
                buy_mode,
                long_cap,
            )
        else:
            bought = self._post_ash_buy_rails(
                orders,
                buy_rails,
                position,
                bought,
                sold,
                target_position,
                bid_only,
                buy_mode,
                long_cap,
            )
            sold = self._post_ash_sell_rails(
                orders,
                sell_rails,
                position,
                sold,
                target_position,
                ask_only,
                sell_mode,
            )

        return orders

    def _ash_context(
        self,
        product_state: Dict[str, object],
        book: Dict[str, object],
        limit: int,
        center: float,
        center_ema: float,
        market_trades: List[object],
        timestamp: int,
    ) -> Dict[str, object]:
        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        bid_only = best_bid is not None and best_ask is None
        ask_only = best_ask is not None and best_bid is None

        downward_deviation = max(0.0, center_ema - center)
        upward_deviation = max(0.0, center - center_ema)
        best_bid_gap = (center_ema - float(best_bid)) if best_bid is not None else 0.0
        best_ask_gap = (float(best_ask) - center_ema) if best_ask is not None else 0.0

        buy_score = 0
        if downward_deviation >= self.ASH_SIGNAL_LEVEL_1:
            buy_score += 1
        if downward_deviation >= self.ASH_SIGNAL_LEVEL_2:
            buy_score += 1
        if best_bid_gap >= self.ASH_BEST_GAP_LEVEL_1:
            buy_score += 1
        if best_bid_gap >= self.ASH_BEST_GAP_LEVEL_2:
            buy_score += 1
        if bid_only:
            buy_score += 2

        sell_score = 0
        if upward_deviation >= self.ASH_SIGNAL_LEVEL_1:
            sell_score += 1
        if upward_deviation >= self.ASH_SIGNAL_LEVEL_2:
            sell_score += 1
        if best_ask_gap >= self.ASH_BEST_GAP_LEVEL_1:
            sell_score += 1
        if best_ask_gap >= self.ASH_BEST_GAP_LEVEL_2:
            sell_score += 1
        if ask_only:
            sell_score += 2

        trade_buy_dense, trade_buy_extreme, trade_sell_dense, trade_sell_extreme = self._ash_trade_event_flags(
            market_trades,
            center_ema,
        )
        if trade_buy_dense:
            buy_score += 1
        if trade_buy_extreme:
            buy_score += 1
        if trade_sell_dense:
            sell_score += 1
        if trade_sell_extreme:
            sell_score += 1

        dense_buy_now = buy_score >= self.ASH_INSTANT_DENSE_TRIGGER or trade_buy_dense
        extreme_buy_now = buy_score >= self.ASH_INSTANT_EXTREME_TRIGGER or trade_buy_extreme
        dense_sell_now = sell_score >= self.ASH_INSTANT_DENSE_TRIGGER or trade_sell_dense
        extreme_sell_now = sell_score >= self.ASH_INSTANT_EXTREME_TRIGGER or trade_sell_extreme

        dense_buy_count = self._ash_event_count(
            product_state,
            "ash_dense_buy_events",
            dense_buy_now,
            timestamp,
            self.ASH_DENSE_WINDOW_MS,
        )
        extreme_buy_count = self._ash_event_count(
            product_state,
            "ash_extreme_buy_events",
            extreme_buy_now,
            timestamp,
            self.ASH_EXTREME_WINDOW_MS,
        )
        dense_sell_count = self._ash_event_count(
            product_state,
            "ash_dense_sell_events",
            dense_sell_now,
            timestamp,
            self.ASH_DENSE_WINDOW_MS,
        )
        extreme_sell_count = self._ash_event_count(
            product_state,
            "ash_extreme_sell_events",
            extreme_sell_now,
            timestamp,
            self.ASH_EXTREME_WINDOW_MS,
        )

        buy_density_score = dense_buy_count + 2 * extreme_buy_count
        sell_density_score = dense_sell_count + 2 * extreme_sell_count
        buy_mode = self._ash_density_mode(buy_density_score, buy_score, extreme_buy_now)
        sell_mode = self._ash_density_mode(sell_density_score, sell_score, extreme_sell_now)

        product_state["ash_buy_score"] = buy_score
        product_state["ash_buy_mode"] = buy_mode
        product_state["ash_buy_density_score"] = buy_density_score
        product_state["ash_sell_score"] = sell_score
        product_state["ash_sell_mode"] = sell_mode
        product_state["ash_sell_density_score"] = sell_density_score

        target_position = self._ash_target_position(
            center=center,
            center_ema=center_ema,
            buy_mode=buy_mode,
            bid_only=bid_only,
        )

        return {
            "target_position": target_position,
            "buy_mode": buy_mode,
            "sell_mode": sell_mode,
            "long_cap": min(limit, self._ash_long_cap(buy_mode)),
            "bid_only": bid_only,
            "ask_only": ask_only,
        }

    def _ash_trade_event_flags(
        self,
        market_trades: List[object],
        center_ema: float,
    ) -> Tuple[bool, bool, bool, bool]:
        trade_buy_dense = False
        trade_buy_extreme = False
        trade_sell_dense = False
        trade_sell_extreme = False

        for trade in market_trades:
            price = getattr(trade, "price", None)
            if price is None:
                continue
            trade_price = float(price)
            if center_ema - trade_price >= self.ASH_TRADE_DENSE_GAP:
                trade_buy_dense = True
            if center_ema - trade_price >= self.ASH_TRADE_EXTREME_GAP:
                trade_buy_extreme = True
            if trade_price - center_ema >= self.ASH_TRADE_DENSE_GAP:
                trade_sell_dense = True
            if trade_price - center_ema >= self.ASH_TRADE_EXTREME_GAP:
                trade_sell_extreme = True

        return trade_buy_dense, trade_buy_extreme, trade_sell_dense, trade_sell_extreme

    def _ash_event_count(
        self,
        product_state: Dict[str, object],
        key: str,
        triggered: bool,
        timestamp: int,
        window_ms: int,
    ) -> int:
        raw_values = product_state.get(key, [])
        values: List[int] = []
        if isinstance(raw_values, list):
            keep_cutoff = timestamp - self.ASH_EVENT_KEEP_MS
            for raw in raw_values:
                if isinstance(raw, (int, float)):
                    candidate = int(raw)
                    if candidate >= keep_cutoff:
                        values.append(candidate)

        if triggered:
            values.append(timestamp)

        product_state[key] = values[-64:]
        count_cutoff = timestamp - window_ms
        return sum(1 for value in values if value >= count_cutoff)

    def _ash_density_mode(
        self,
        density_score: int,
        instant_score: int,
        extreme_now: bool,
    ) -> int:
        mode = 0
        if density_score >= self.ASH_EXTREME_MODE_TRIGGER:
            mode = 2
        elif density_score >= self.ASH_DENSE_MODE_TRIGGER:
            mode = 1

        if instant_score >= self.ASH_INSTANT_EXTREME_TRIGGER:
            mode = max(mode, 2 if extreme_now else 1)
        elif instant_score >= self.ASH_INSTANT_DENSE_TRIGGER:
            mode = max(mode, 1)

        return mode

    def _ash_long_cap(self, buy_mode: int) -> int:
        if buy_mode >= 2:
            return self.ASH_EXTREME_LONG_CAP
        if buy_mode >= 1:
            return self.ASH_RESERVE_LONG_CAP
        return self.ASH_CORE_LONG_CAP

    def _ash_target_position(
        self,
        center: float,
        center_ema: float,
        buy_mode: int,
        bid_only: bool,
    ) -> int:
        deviation = center - center_ema
        target = self.ASH_CORE_TARGET

        if deviation <= -self.ASH_SIGNAL_LEVEL_2:
            target = self.ASH_STRONG_LONG_TARGET
        elif deviation <= -self.ASH_SIGNAL_LEVEL_1:
            target = self.ASH_LONG_TARGET
        elif deviation >= self.ASH_SIGNAL_LEVEL_2:
            target = self.ASH_STRONG_SHORT_TARGET
        elif deviation >= self.ASH_SIGNAL_LEVEL_1:
            target = self.ASH_SHORT_TARGET

        if deviation <= 0:
            if buy_mode >= 1:
                target = max(target, self.ASH_RESERVE_TARGET_FLOOR)
            if buy_mode >= 2:
                target = max(target, self.ASH_EXTREME_TARGET_FLOOR)

        if bid_only and deviation <= 0:
            target = max(target, self.ASH_RESERVE_TARGET_FLOOR if buy_mode >= 1 else self.ASH_CORE_TARGET)

        return target

    def _ash_buy_rails(self, book: Dict[str, object], buy_mode: int) -> List[int]:
        rails: List[int] = []
        buy_prices = [price for price, _ in book["buy_levels"]]
        if not buy_prices:
            return rails

        rails.extend(buy_prices[:2])
        rails.extend([buy_prices[0] - 2, buy_prices[0] - 3])
        if buy_mode >= 1:
            rails.append(buy_prices[0] - 4)
        if buy_mode >= 2:
            rails.append(buy_prices[0] - 5)

        max_levels = 5 if buy_mode >= 2 else 4 if buy_mode >= 1 else 3
        return self._unique_ints(rails, reverse=True)[:max_levels]

    def _ash_sell_rails(self, book: Dict[str, object], sell_mode: int) -> List[int]:
        rails: List[int] = []
        sell_prices = [price for price, _ in book["sell_levels"]]
        if not sell_prices:
            return rails

        rails.extend(sell_prices[:2])
        rails.extend([sell_prices[0] + 2, sell_prices[0] + 3])
        if sell_mode >= 1:
            rails.append(sell_prices[0] + 4)
        if sell_mode >= 2:
            rails.append(sell_prices[0] + 5)
        max_levels = 5 if sell_mode >= 2 else 4 if sell_mode >= 1 else 3
        return self._unique_ints(rails, reverse=False)[:max_levels]

    def _post_ash_buy_rails(
        self,
        orders: List[Order],
        buy_rails: List[int],
        position: int,
        bought: int,
        sold: int,
        target_position: int,
        one_sided: bool,
        buy_mode: int,
        long_cap: int,
    ) -> int:
        long_soft_limit = max(self.ASH_CORE_LONG_CAP - 4, long_cap - 12)
        for level_index, price in enumerate(buy_rails):
            projected_position = position + bought - sold
            size = self._ash_buy_level_size(
                projected_position,
                target_position,
                one_sided,
                level_index,
                buy_mode,
                long_soft_limit,
                long_cap,
            )
            buy_room = max(0, long_cap - projected_position)
            quantity = min(size, buy_room)
            if quantity <= 0:
                continue
            orders.append(Order(self.ASH, price, quantity))
            bought += quantity
        return bought

    def _post_ash_sell_rails(
        self,
        orders: List[Order],
        sell_rails: List[int],
        position: int,
        sold: int,
        target_position: int,
        one_sided: bool,
        sell_mode: int,
    ) -> int:
        for level_index, price in enumerate(sell_rails):
            projected_position = position - sold
            size = self._ash_sell_level_size(
                projected_position,
                target_position,
                one_sided,
                level_index,
                sell_mode,
            )
            sell_room = max(0, self.POSITION_LIMITS[self.ASH] + projected_position)
            quantity = min(size, sell_room)
            if quantity <= 0:
                continue
            orders.append(Order(self.ASH, price, -quantity))
            sold += quantity
        return sold

    def _ash_buy_level_size(
        self,
        projected_position: int,
        target_position: int,
        one_sided: bool,
        level_index: int,
        buy_mode: int,
        long_soft_limit: int,
        long_cap: int,
    ) -> int:
        base_index = min(level_index, len(self.ASH_BUY_LEVEL_SIZES) - 1)
        size = self.ASH_BUY_LEVEL_SIZES[base_index]
        if buy_mode >= 1:
            size += self.ASH_RESERVE_LEVEL_BONUS[min(level_index, len(self.ASH_RESERVE_LEVEL_BONUS) - 1)]
        if buy_mode >= 2:
            size += self.ASH_EXTREME_LEVEL_BONUS[min(level_index, len(self.ASH_EXTREME_LEVEL_BONUS) - 1)]

        target_gap = target_position - projected_position
        if target_gap >= 28:
            size += 8
        elif target_gap >= 12:
            size += 4
        elif target_gap <= -20:
            size -= 12
        elif target_gap <= -8:
            size -= 6

        if one_sided:
            size += self.ASH_ONE_SIDED_BONUS

        if projected_position >= long_cap:
            return 0
        if projected_position >= long_soft_limit:
            if level_index == 0:
                return 0
            size = min(size, 6 if target_gap > 0 else 0)

        return max(0, size)

    def _ash_sell_level_size(
        self,
        projected_position: int,
        target_position: int,
        one_sided: bool,
        level_index: int,
        sell_mode: int,
    ) -> int:
        size = self.ASH_SELL_LEVEL_SIZES[min(level_index, len(self.ASH_SELL_LEVEL_SIZES) - 1)]
        if sell_mode >= 1:
            size += self.ASH_SELL_RESERVE_LEVEL_BONUS[min(level_index, len(self.ASH_SELL_RESERVE_LEVEL_BONUS) - 1)]
        if sell_mode >= 2:
            size += self.ASH_SELL_EXTREME_LEVEL_BONUS[min(level_index, len(self.ASH_SELL_EXTREME_LEVEL_BONUS) - 1)]
        target_gap = projected_position - target_position
        if target_gap >= 36:
            size += 10
        elif target_gap >= 18:
            size += 5
        elif target_gap <= -30:
            size -= 12
        elif target_gap <= -12:
            size -= 6

        if one_sided:
            size += self.ASH_ONE_SIDED_BONUS
        if projected_position >= 56:
            size += 6
        elif projected_position >= 40:
            size += 3

        if projected_position <= -self.ASH_SHORT_HARD_LIMIT:
            return 0
        if projected_position <= -self.ASH_SHORT_SOFT_LIMIT:
            if level_index == 0:
                return 0
            size = min(size, 6 if target_gap > 0 else 0)

        return max(0, size)

    def _update_ash_center_state(
        self,
        product_state: Dict[str, object],
        book: Dict[str, object],
    ) -> Tuple[float, float]:
        center = self._infer_ash_center(book)
        center_ema = float(product_state.get("ash_center_ema", center))
        center_ema = (1.0 - self.ASH_CENTER_EMA_ALPHA) * center_ema + self.ASH_CENTER_EMA_ALPHA * center
        product_state["ash_center_ema"] = center_ema
        product_state["ash_center"] = center
        return center, center_ema

    def _infer_ash_center(self, book: Dict[str, object]) -> float:
        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        if best_bid is not None and best_ask is not None:
            return (float(best_bid) + float(best_ask)) / 2.0
        if best_bid is not None:
            return float(best_bid) + 8.0
        if best_ask is not None:
            return float(best_ask) - 8.0
        return self.ASH_ANCHOR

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
