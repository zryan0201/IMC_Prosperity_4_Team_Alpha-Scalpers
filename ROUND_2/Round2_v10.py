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
    ASH_CENTER_EMA_ALPHA = 0.03
    ASH_SIGNAL_LEVEL_1 = 1.5
    ASH_SIGNAL_LEVEL_2 = 3.0

    ASH_NEUTRAL_TARGET = 12
    ASH_LONG_TARGET = 24
    ASH_STRONG_LONG_TARGET = 48
    ASH_SHORT_TARGET = -16
    ASH_STRONG_SHORT_TARGET = -28

    ASH_BUY_LEVEL_SIZES = (20, 16, 10)
    ASH_SELL_LEVEL_SIZES = (20, 16, 10)
    ASH_ONE_SIDED_BONUS = 12

    ASH_LONG_SOFT_LIMIT = 52
    ASH_LONG_HARD_LIMIT = 68
    ASH_SHORT_SOFT_LIMIT = 60
    ASH_SHORT_HARD_LIMIT = 72
    ASH_DAY_BIAS_BLEND = 0.35
    ASH_HISTORY_LENGTH = 36
    ASH_HISTORY_FAIR_BLEND = 0.40
    ASH_RECYCLE_EDGE_1 = 3.0
    ASH_RECYCLE_EDGE_2 = 5.0
    ASH_RECYCLE_TARGET_CUT_1 = 12
    ASH_RECYCLE_TARGET_CUT_2 = 24
    ASH_RECYCLE_BUY_CUT_1 = 4
    ASH_RECYCLE_BUY_CUT_2 = 8
    ASH_RECYCLE_SELL_BONUS_1 = 4
    ASH_RECYCLE_SELL_BONUS_2 = 8
    ASH_ISOLATED_POP_TRADE = 10012.0
    ASH_ISOLATED_POP_CENTER_MAX_1 = 10005.0
    ASH_ISOLATED_POP_CENTER_MAX_2 = 10003.0
    ASH_ISOLATED_POP_EDGE_1 = 9.0
    ASH_ISOLATED_POP_EDGE_2 = 10.0
    ASH_ISOLATED_POP_HOLD_1 = 7_000
    ASH_ISOLATED_POP_HOLD_2 = 11_000
    ASH_ISOLATED_POP_TARGET_CUT_1 = 12
    ASH_ISOLATED_POP_TARGET_CUT_2 = 24
    ASH_ISOLATED_POP_LONG_SOFT_LIMIT_1 = 44
    ASH_ISOLATED_POP_LONG_HARD_LIMIT_1 = 58
    ASH_ISOLATED_POP_LONG_SOFT_LIMIT_2 = 36
    ASH_ISOLATED_POP_LONG_HARD_LIMIT_2 = 50
    ASH_DEEP_LOW_PRICE_1 = 9_994.0
    ASH_DEEP_LOW_PRICE_2 = 9_992.0
    ASH_DEEP_LOW_EDGE_1 = 6.0
    ASH_DEEP_LOW_EDGE_2 = 8.0
    ASH_DEEP_LOW_HOLD_1 = 6_000
    ASH_DEEP_LOW_HOLD_2 = 9_000
    ASH_DEEP_LOW_TARGET_1 = 36
    ASH_DEEP_LOW_TARGET_2 = 60
    ASH_DEEP_LOW_BUY_BONUS_1 = 4
    ASH_DEEP_LOW_BUY_BONUS_2 = 8
    ASH_DEEP_LOW_LONG_SOFT_LIMIT_1 = 60
    ASH_DEEP_LOW_LONG_HARD_LIMIT_1 = 74
    ASH_DEEP_LOW_LONG_SOFT_LIMIT_2 = 68
    ASH_DEEP_LOW_LONG_HARD_LIMIT_2 = 80
    ASH_DEEP_LOW_RECYCLE_EDGE_1 = 2.0
    ASH_DEEP_LOW_RECYCLE_EDGE_2 = 3.5
    ASH_HEAVY_LONG_EDGE_FLOOR_1 = 6.0
    ASH_HEAVY_LONG_EDGE_FLOOR_2 = 8.0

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
                center, center_ema, fair_value = self._update_ash_center_state(ash_state, book)
                pop_headroom_mode, deep_low_mode = self._update_ash_tail_modes(
                    ash_state,
                    state.market_trades.get(product, []),
                    center,
                    fair_value,
                    state.timestamp,
                )
                orders = self._trade_ash(
                    timestamp=state.timestamp,
                    book=book,
                    position=position,
                    limit=limit,
                    center=center,
                    center_ema=center_ema,
                    fair_value=fair_value,
                    pop_headroom_mode=pop_headroom_mode,
                    deep_low_mode=deep_low_mode,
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
        timestamp: int,
        book: Dict[str, object],
        position: int,
        limit: int,
        center: float,
        center_ema: float,
        fair_value: float,
        pop_headroom_mode: int,
        deep_low_mode: int,
    ) -> List[Order]:
        _ = timestamp
        orders: List[Order] = []

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        target_position = self._ash_target_position(center, center_ema)
        target_position = self._ash_deep_low_target_position(target_position, deep_low_mode)
        recycle_mode = self._ash_recycle_mode(
            book,
            position,
            target_position,
            fair_value,
            pop_headroom_mode,
            deep_low_mode,
        )
        target_position = self._ash_recycle_target_position(target_position, recycle_mode)
        target_position = self._ash_headroom_target_position(target_position, pop_headroom_mode, deep_low_mode)

        bid_only = best_bid is not None and best_ask is None
        ask_only = best_ask is not None and best_bid is None

        buy_rails = self._ash_buy_rails(book, recycle_mode, deep_low_mode) if not ask_only else []
        sell_rails = self._ash_sell_rails(book, recycle_mode, pop_headroom_mode, deep_low_mode) if not bid_only else []

        bought = 0
        sold = 0

        # When we are already long, unload first so the buy side can keep room for the deep reversion rails.
        place_sells_first = position >= target_position or (recycle_mode > 0 and position > 0)

        if place_sells_first:
            sold = self._post_ash_sell_rails(
                orders,
                sell_rails,
                position,
                sold,
                limit,
                target_position,
                ask_only,
                recycle_mode,
                pop_headroom_mode,
                deep_low_mode,
            )
            bought = self._post_ash_buy_rails(
                orders,
                buy_rails,
                position,
                bought,
                sold,
                limit,
                target_position,
                bid_only,
                recycle_mode,
                pop_headroom_mode,
                deep_low_mode,
                fair_value,
            )
        else:
            bought = self._post_ash_buy_rails(
                orders,
                buy_rails,
                position,
                bought,
                sold,
                limit,
                target_position,
                bid_only,
                recycle_mode,
                pop_headroom_mode,
                deep_low_mode,
                fair_value,
            )
            sold = self._post_ash_sell_rails(
                orders,
                sell_rails,
                position,
                sold,
                limit,
                target_position,
                ask_only,
                recycle_mode,
                pop_headroom_mode,
                deep_low_mode,
            )

        return orders

    def _ash_deep_low_target_position(self, target_position: int, deep_low_mode: int) -> int:
        if deep_low_mode <= 0:
            return target_position
        if deep_low_mode == 1:
            return max(target_position, self.ASH_DEEP_LOW_TARGET_1)
        return max(target_position, self.ASH_DEEP_LOW_TARGET_2)

    def _ash_headroom_target_position(
        self,
        target_position: int,
        pop_headroom_mode: int,
        deep_low_mode: int,
    ) -> int:
        if deep_low_mode > 0 or pop_headroom_mode <= 0:
            return target_position
        if pop_headroom_mode == 1:
            return max(-8, target_position - self.ASH_ISOLATED_POP_TARGET_CUT_1)
        return max(-16, target_position - self.ASH_ISOLATED_POP_TARGET_CUT_2)

    def _ash_target_position(
        self,
        center: float,
        center_ema: float,
    ) -> int:
        deviation = center - center_ema
        if deviation <= -self.ASH_SIGNAL_LEVEL_2:
            return self.ASH_STRONG_LONG_TARGET
        if deviation <= -self.ASH_SIGNAL_LEVEL_1:
            return self.ASH_LONG_TARGET
        if deviation >= self.ASH_SIGNAL_LEVEL_2:
            return self.ASH_STRONG_SHORT_TARGET
        if deviation >= self.ASH_SIGNAL_LEVEL_1:
            return self.ASH_SHORT_TARGET
        return self.ASH_NEUTRAL_TARGET

    def _ash_recycle_mode(
        self,
        book: Dict[str, object],
        position: int,
        target_position: int,
        fair_value: float,
        pop_headroom_mode: int,
        deep_low_mode: int,
    ) -> int:
        if position <= max(0, target_position) and pop_headroom_mode <= 0:
            return 0

        best_bid = book["best_bid"]
        rich_reference = float(best_bid) if best_bid is not None else float(book["mid_price"])
        rich_edge = rich_reference - fair_value
        edge_1 = self.ASH_RECYCLE_EDGE_1
        edge_2 = self.ASH_RECYCLE_EDGE_2
        if deep_low_mode >= 2:
            edge_1 = self.ASH_DEEP_LOW_RECYCLE_EDGE_1
            edge_2 = self.ASH_DEEP_LOW_RECYCLE_EDGE_2
        elif deep_low_mode >= 1:
            edge_1 = min(edge_1, self.ASH_DEEP_LOW_RECYCLE_EDGE_1 + 0.5)
            edge_2 = min(edge_2, self.ASH_DEEP_LOW_RECYCLE_EDGE_2 + 0.5)

        if rich_edge >= edge_2 and position >= max(16, target_position + 8):
            return 2
        if rich_edge >= edge_1:
            return 1
        if pop_headroom_mode >= 2 and position > max(8, target_position):
            return 1
        return 0

    def _ash_recycle_target_position(self, target_position: int, recycle_mode: int) -> int:
        if recycle_mode <= 0:
            return target_position
        if recycle_mode == 1:
            return max(0, target_position - self.ASH_RECYCLE_TARGET_CUT_1)
        return max(-8, target_position - self.ASH_RECYCLE_TARGET_CUT_2)

    def _ash_buy_rails(self, book: Dict[str, object], recycle_mode: int, deep_low_mode: int) -> List[int]:
        rails: List[int] = []
        buy_prices = [price for price, _ in book["buy_levels"]]
        if not buy_prices:
            return rails

        rails.extend(buy_prices[:2])
        if deep_low_mode >= 2 and recycle_mode <= 0:
            rails.extend([buy_prices[0] - 2, buy_prices[0] - 4, buy_prices[0] - 6])
            return self._unique_ints(rails, reverse=True)[:5]
        if deep_low_mode >= 1 and recycle_mode <= 0:
            rails.extend([buy_prices[0] - 2, buy_prices[0] - 4])
            return self._unique_ints(rails, reverse=True)[:4]
        if recycle_mode <= 0:
            rails.extend([buy_prices[0] - 2, buy_prices[0] - 3])
            return self._unique_ints(rails, reverse=True)[:3]
        return self._unique_ints(rails, reverse=True)[:2]

    def _ash_sell_rails(
        self,
        book: Dict[str, object],
        recycle_mode: int,
        pop_headroom_mode: int,
        deep_low_mode: int,
    ) -> List[int]:
        rails: List[int] = []
        sell_prices = [price for price, _ in book["sell_levels"]]
        if not sell_prices:
            return rails

        if recycle_mode >= 2:
            best_bid = book["best_bid"]
            if best_bid is not None:
                rails.append(int(best_bid))
        elif deep_low_mode >= 2 and recycle_mode >= 1:
            best_bid = book["best_bid"]
            if best_bid is not None:
                rails.append(int(best_bid))
        if pop_headroom_mode >= 2:
            rails.append(sell_prices[0] - 1)
        if recycle_mode >= 1:
            rails.append(sell_prices[0] - 1)
        rails.extend(sell_prices[:2])
        rails.extend([sell_prices[0] + 2, sell_prices[0] + 3])
        return self._unique_ints(rails, reverse=False)[:3]

    def _post_ash_buy_rails(
        self,
        orders: List[Order],
        buy_rails: List[int],
        position: int,
        bought: int,
        sold: int,
        limit: int,
        target_position: int,
        one_sided: bool,
        recycle_mode: int,
        pop_headroom_mode: int,
        deep_low_mode: int,
        fair_value: float,
    ) -> int:
        for level_index, price in enumerate(buy_rails):
            projected_position = position + bought - sold
            edge = fair_value - float(price)
            min_edge = self._ash_min_buy_edge(projected_position, deep_low_mode)
            if edge < min_edge:
                continue
            size = self._ash_buy_level_size(
                projected_position,
                target_position,
                one_sided,
                level_index,
                recycle_mode,
                pop_headroom_mode,
                deep_low_mode,
            )
            buy_room = max(0, limit - (position + bought))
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
        limit: int,
        target_position: int,
        one_sided: bool,
        recycle_mode: int,
        pop_headroom_mode: int,
        deep_low_mode: int,
    ) -> int:
        for level_index, price in enumerate(sell_rails):
            projected_position = position - sold
            size = self._ash_sell_level_size(
                projected_position,
                target_position,
                one_sided,
                level_index,
                recycle_mode,
                pop_headroom_mode,
                deep_low_mode,
            )
            sell_room = max(0, limit + projected_position)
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
        recycle_mode: int,
        pop_headroom_mode: int,
        deep_low_mode: int,
    ) -> int:
        size = self.ASH_BUY_LEVEL_SIZES[min(level_index, len(self.ASH_BUY_LEVEL_SIZES) - 1)]
        target_gap = target_position - projected_position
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
        if recycle_mode > 0 and projected_position > max(0, target_position):
            if recycle_mode >= 2:
                size -= self.ASH_RECYCLE_BUY_CUT_2
            else:
                size -= self.ASH_RECYCLE_BUY_CUT_1
        if deep_low_mode >= 2 and target_gap > 0:
            size += self.ASH_DEEP_LOW_BUY_BONUS_2
        elif deep_low_mode >= 1 and target_gap > 0:
            size += self.ASH_DEEP_LOW_BUY_BONUS_1

        long_soft_limit, long_hard_limit = self._ash_long_limits(pop_headroom_mode, deep_low_mode)
        if projected_position >= long_hard_limit:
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
        recycle_mode: int,
        pop_headroom_mode: int,
        deep_low_mode: int,
    ) -> int:
        _ = pop_headroom_mode
        _ = deep_low_mode
        size = self.ASH_SELL_LEVEL_SIZES[min(level_index, len(self.ASH_SELL_LEVEL_SIZES) - 1)]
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
        if recycle_mode > 0 and projected_position > target_position:
            if recycle_mode >= 2:
                size += self.ASH_RECYCLE_SELL_BONUS_2
            else:
                size += self.ASH_RECYCLE_SELL_BONUS_1

        if projected_position <= -self.ASH_SHORT_HARD_LIMIT:
            return 0
        if projected_position <= -self.ASH_SHORT_SOFT_LIMIT:
            if level_index == 0:
                return 0
            size = min(size, 6 if target_gap > 0 else 0)

        return max(0, size)

    def _ash_long_limits(self, pop_headroom_mode: int, deep_low_mode: int) -> Tuple[int, int]:
        if deep_low_mode >= 2:
            return self.ASH_DEEP_LOW_LONG_SOFT_LIMIT_2, self.ASH_DEEP_LOW_LONG_HARD_LIMIT_2
        if deep_low_mode >= 1:
            return self.ASH_DEEP_LOW_LONG_SOFT_LIMIT_1, self.ASH_DEEP_LOW_LONG_HARD_LIMIT_1
        if pop_headroom_mode >= 2:
            return self.ASH_ISOLATED_POP_LONG_SOFT_LIMIT_2, self.ASH_ISOLATED_POP_LONG_HARD_LIMIT_2
        if pop_headroom_mode >= 1:
            return self.ASH_ISOLATED_POP_LONG_SOFT_LIMIT_1, self.ASH_ISOLATED_POP_LONG_HARD_LIMIT_1
        return self.ASH_LONG_SOFT_LIMIT, self.ASH_LONG_HARD_LIMIT

    def _ash_min_buy_edge(self, projected_position: int, deep_low_mode: int) -> float:
        if deep_low_mode >= 2:
            return 0.0
        if deep_low_mode >= 1:
            if projected_position >= 64:
                return self.ASH_HEAVY_LONG_EDGE_FLOOR_1
            return 0.0
        if projected_position >= 64:
            return self.ASH_HEAVY_LONG_EDGE_FLOOR_2
        if projected_position >= 48:
            return self.ASH_HEAVY_LONG_EDGE_FLOOR_1
        return 0.0

    def _update_ash_tail_modes(
        self,
        product_state: Dict[str, object],
        market_trades: List[object],
        center: float,
        fair_value: float,
        timestamp: int,
    ) -> Tuple[int, int]:
        pop_mode = 0
        low_mode = 0
        for trade in market_trades:
            buyer = str(getattr(trade, "buyer", "") or "")
            seller = str(getattr(trade, "seller", "") or "")
            if buyer == "SUBMISSION" or seller == "SUBMISSION":
                continue

            price = float(getattr(trade, "price", 0.0) or 0.0)
            quantity = abs(int(getattr(trade, "quantity", 0) or 0))
            if quantity <= 0:
                continue

            edge_above_center = price - center
            edge_below_fair = fair_value - price
            if price >= self.ASH_ISOLATED_POP_TRADE and edge_above_center >= self.ASH_ISOLATED_POP_EDGE_1:
                if center <= self.ASH_ISOLATED_POP_CENTER_MAX_2 or edge_above_center >= self.ASH_ISOLATED_POP_EDGE_2:
                    pop_mode = max(pop_mode, 2)
                elif center <= self.ASH_ISOLATED_POP_CENTER_MAX_1:
                    pop_mode = max(pop_mode, 1)

            if price <= self.ASH_DEEP_LOW_PRICE_2 and edge_below_fair >= self.ASH_DEEP_LOW_EDGE_2:
                low_mode = max(low_mode, 2)
            elif price <= self.ASH_DEEP_LOW_PRICE_1 and edge_below_fair >= self.ASH_DEEP_LOW_EDGE_1:
                low_mode = max(low_mode, 1)

        if low_mode > 0:
            product_state["ash_low_mode"] = low_mode
            product_state["ash_low_until"] = timestamp + (
                self.ASH_DEEP_LOW_HOLD_2 if low_mode >= 2 else self.ASH_DEEP_LOW_HOLD_1
            )
            product_state["ash_pop_mode"] = 0
            product_state["ash_pop_until"] = -1
        elif pop_mode > 0:
            current_mode = int(product_state.get("ash_pop_mode", 0))
            current_until = int(product_state.get("ash_pop_until", -1))
            next_mode = max(current_mode, pop_mode)
            next_until = timestamp + (
                self.ASH_ISOLATED_POP_HOLD_2 if pop_mode >= 2 else self.ASH_ISOLATED_POP_HOLD_1
            )
            product_state["ash_pop_mode"] = next_mode
            product_state["ash_pop_until"] = max(current_until, next_until)

        active_pop_mode = int(product_state.get("ash_pop_mode", 0))
        active_pop_until = int(product_state.get("ash_pop_until", -1))
        if timestamp > active_pop_until:
            active_pop_mode = 0
            product_state["ash_pop_mode"] = 0
            product_state["ash_pop_until"] = -1

        active_low_mode = int(product_state.get("ash_low_mode", 0))
        active_low_until = int(product_state.get("ash_low_until", -1))
        if timestamp > active_low_until:
            active_low_mode = 0
            product_state["ash_low_mode"] = 0
            product_state["ash_low_until"] = -1

        return active_pop_mode, active_low_mode

    def _update_ash_center_state(
        self,
        product_state: Dict[str, object],
        book: Dict[str, object],
    ) -> Tuple[float, float, float]:
        center = self._infer_ash_center(book)
        center_ema = float(product_state.get("ash_center_ema", center))
        center_ema = (1.0 - self.ASH_CENTER_EMA_ALPHA) * center_ema + self.ASH_CENTER_EMA_ALPHA * center
        mid_price = float(book["mid_price"])
        if "ash_open_mid" not in product_state:
            product_state["ash_open_mid"] = mid_price
        ash_open_mid = float(product_state["ash_open_mid"])
        history = product_state.get("ash_mid_history")
        if not isinstance(history, list):
            history = []
        history.append(mid_price)
        if len(history) > self.ASH_HISTORY_LENGTH:
            history = history[-self.ASH_HISTORY_LENGTH :]
        history_avg = sum(float(value) for value in history) / len(history)
        base_fair = (
            (1.0 - self.ASH_DAY_BIAS_BLEND) * self.ASH_ANCHOR
            + self.ASH_DAY_BIAS_BLEND * ash_open_mid
        )
        fair_value = (
            (1.0 - self.ASH_HISTORY_FAIR_BLEND) * base_fair
            + self.ASH_HISTORY_FAIR_BLEND * history_avg
        )
        product_state["ash_center_ema"] = center_ema
        product_state["ash_center"] = center
        product_state["ash_mid_history"] = history
        product_state["ash_fair_value"] = fair_value
        return center, center_ema, fair_value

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
