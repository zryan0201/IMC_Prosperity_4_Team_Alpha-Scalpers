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
    ASH_HEAVY_LONG_RECYCLE_POS = 44
    ASH_HEAVY_LONG_RECYCLE_EDGE_SHIFT = 0.75
    ASH_BUY_SIZE_POS_1 = 48
    ASH_BUY_SIZE_POS_2 = 64
    ASH_BUY_EDGE_LOW = 4.0
    ASH_BUY_EDGE_MID = 6.0
    ASH_BUY_EDGE_DEEP = 8.0
    ASH_BUY_SIZE_SHALLOW_CUT_1 = 8
    ASH_BUY_SIZE_SHALLOW_CUT_2 = 12
    ASH_BUY_SIZE_MID_CUT_1 = 3
    ASH_BUY_SIZE_MID_CUT_2 = 6
    ASH_BUY_SIZE_DEEP_BONUS_1 = 2
    ASH_BUY_SIZE_DEEP_BONUS_2 = 4
    ASH_SELL_SIZE_POS_1 = 40
    ASH_SELL_SIZE_POS_2 = 56
    ASH_SELL_EDGE_RICH = 4.0
    ASH_SELL_EDGE_VERY_RICH = 6.0
    ASH_SELL_SIZE_RICH_BONUS_1 = 2
    ASH_SELL_SIZE_RICH_BONUS_2 = 4
    ASH_SELL_SIZE_VERY_RICH_BONUS_1 = 4
    ASH_SELL_SIZE_VERY_RICH_BONUS_2 = 8
    ASH_SIMPLE_TAKE_EDGE = 5.0
    ASH_SIMPLE_TAKE_STRONG_EDGE = 6.5
    ASH_SIMPLE_TAKE_SIZE = 6
    ASH_SIMPLE_TAKE_STRONG_SIZE = 10
    ASH_SIMPLE_TAKE_DEPTH = 2
    ASH_SIMPLE_FLATTEN_POS = 68
    ASH_SIMPLE_FLATTEN_HARD_POS = 68
    ASH_SIMPLE_FLATTEN_SIZE = 4
    ASH_SIMPLE_FLATTEN_HARD_SIZE = 8
    ASH_MARKET_FLOW_MAX = 48
    ASH_BURST_WINDOW_MS = 1200
    ASH_BURST_MIN_TRADES = 2
    ASH_BURST_IMBALANCE_QTY = 8
    ASH_INSIDE_MIN_SPREAD = 16.0
    ASH_INSIDE_MIN_EDGE = 5.0
    ASH_INSIDE_SIZE = 2
    ASH_INSIDE_BURST_SIZE = 4
    ASH_TAIL_BID_EDGE = 6.5
    ASH_TAIL_BID_OFFSET = 3
    ASH_TAIL_BID_SIZE = 2
    ASH_TAIL_BID_SIZE_HEAVY = 4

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
                self._ingest_ash_market_trades(
                    product_state=ash_state,
                    trades=state.market_trades.get(product, []),
                    mid_price=float(book["mid_price"]),
                )
                center, center_ema, fair_value = self._update_ash_center_state(ash_state, book)
                orders = self._trade_ash(
                    book=book,
                    position=position,
                    limit=limit,
                    center=center,
                    center_ema=center_ema,
                    fair_value=fair_value,
                    burst_side=self._ash_burst_side(ash_state, int(state.timestamp)),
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
        center: float,
        center_ema: float,
        fair_value: float,
        burst_side: Optional[str],
    ) -> List[Order]:
        orders: List[Order] = []

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        target_position = self._ash_target_position(center, center_ema)
        recycle_mode = self._ash_recycle_mode(book, position, target_position, fair_value)
        target_position = self._ash_recycle_target_position(target_position, recycle_mode)

        bid_only = best_bid is not None and best_ask is None
        ask_only = best_ask is not None and best_bid is None

        buy_rails = self._ash_buy_rails(book, recycle_mode) if not ask_only else []
        sell_rails = self._ash_sell_rails(book, recycle_mode) if not bid_only else []

        bought, sold = self._take_ash_simple_edges(
            orders=orders,
            book=book,
            position=position,
            limit=limit,
            fair_value=fair_value,
        )
        bought, sold = self._post_ash_inside_quotes(
            orders=orders,
            book=book,
            position=position,
            bought=bought,
            sold=sold,
            limit=limit,
            fair_value=fair_value,
            burst_side=burst_side,
        )

        # When we are already long, unload first so the buy side can keep room for the deep reversion rails.
        projected_position = position + bought - sold
        place_sells_first = projected_position >= target_position or (recycle_mode > 0 and projected_position > 0)

        if place_sells_first:
            bought, sold = self._post_ash_simple_flatten(
                orders=orders,
                book=book,
                position=position,
                bought=bought,
                sold=sold,
                limit=limit,
                fair_value=fair_value,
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
                fair_value,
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
                fair_value,
            )
            bought = self._post_ash_tail_bid(
                orders=orders,
                book=book,
                position=position,
                bought=bought,
                sold=sold,
                limit=limit,
                fair_value=fair_value,
                recycle_mode=recycle_mode,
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
                fair_value,
            )
            bought = self._post_ash_tail_bid(
                orders=orders,
                book=book,
                position=position,
                bought=bought,
                sold=sold,
                limit=limit,
                fair_value=fair_value,
                recycle_mode=recycle_mode,
            )
            bought, sold = self._post_ash_simple_flatten(
                orders=orders,
                book=book,
                position=position,
                bought=bought,
                sold=sold,
                limit=limit,
                fair_value=fair_value,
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
                fair_value,
            )

        return orders

    def _take_ash_simple_edges(
        self,
        orders: List[Order],
        book: Dict[str, object],
        position: int,
        limit: int,
        fair_value: float,
    ) -> Tuple[int, int]:
        bought = 0
        sold = 0

        for ask_price, ask_volume in book["sell_levels"][: self.ASH_SIMPLE_TAKE_DEPTH]:
            buy_edge = fair_value - float(ask_price)
            if buy_edge < self.ASH_SIMPLE_TAKE_EDGE:
                continue
            size = self.ASH_SIMPLE_TAKE_STRONG_SIZE if buy_edge >= self.ASH_SIMPLE_TAKE_STRONG_EDGE else self.ASH_SIMPLE_TAKE_SIZE
            projected_position = position + bought - sold
            quantity = min(size, -ask_volume, limit - projected_position)
            if quantity <= 0:
                continue
            orders.append(Order(self.ASH, int(ask_price), int(quantity)))
            bought += int(quantity)

        for bid_price, bid_volume in book["buy_levels"][: self.ASH_SIMPLE_TAKE_DEPTH]:
            sell_edge = float(bid_price) - fair_value
            if sell_edge < self.ASH_SIMPLE_TAKE_EDGE:
                continue
            size = self.ASH_SIMPLE_TAKE_STRONG_SIZE if sell_edge >= self.ASH_SIMPLE_TAKE_STRONG_EDGE else self.ASH_SIMPLE_TAKE_SIZE
            projected_position = position + bought - sold
            quantity = min(size, int(bid_volume), limit + projected_position)
            if quantity <= 0:
                continue
            orders.append(Order(self.ASH, int(bid_price), -int(quantity)))
            sold += int(quantity)

        return bought, sold

    def _post_ash_inside_quotes(
        self,
        orders: List[Order],
        book: Dict[str, object],
        position: int,
        bought: int,
        sold: int,
        limit: int,
        fair_value: float,
        burst_side: Optional[str],
    ) -> Tuple[int, int]:
        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        spread = float(book["spread"])
        if best_bid is None or best_ask is None or spread < self.ASH_INSIDE_MIN_SPREAD:
            return bought, sold

        buy_size = self.ASH_INSIDE_SIZE
        sell_size = self.ASH_INSIDE_SIZE
        if burst_side == "buy":
            buy_size = 0
            sell_size = self.ASH_INSIDE_BURST_SIZE
        elif burst_side == "sell":
            buy_size = self.ASH_INSIDE_BURST_SIZE
            sell_size = 0

        projected_position = position + bought - sold

        inside_bid = int(best_bid) + 1
        if buy_size > 0 and inside_bid < int(best_ask):
            buy_edge = fair_value - float(inside_bid)
            buy_room = max(0, limit - projected_position)
            if buy_edge >= self.ASH_INSIDE_MIN_EDGE and buy_room > 0 and projected_position < self.ASH_LONG_SOFT_LIMIT:
                quantity = min(buy_size, buy_room)
                orders.append(Order(self.ASH, inside_bid, int(quantity)))
                bought += int(quantity)
                projected_position += int(quantity)

        inside_ask = int(best_ask) - 1
        if sell_size > 0 and inside_ask > int(best_bid):
            sell_edge = float(inside_ask) - fair_value
            sell_room = max(0, limit + projected_position)
            if sell_edge >= self.ASH_INSIDE_MIN_EDGE and sell_room > 0 and projected_position > -self.ASH_SHORT_SOFT_LIMIT:
                quantity = min(sell_size, sell_room)
                orders.append(Order(self.ASH, inside_ask, -int(quantity)))
                sold += int(quantity)

        return bought, sold

    def _post_ash_tail_bid(
        self,
        orders: List[Order],
        book: Dict[str, object],
        position: int,
        bought: int,
        sold: int,
        limit: int,
        fair_value: float,
        recycle_mode: int,
    ) -> int:
        best_bid = book["best_bid"]
        if best_bid is None:
            return bought

        projected_position = position + bought - sold
        if recycle_mode <= 0 and projected_position < self.ASH_HEAVY_LONG_RECYCLE_POS:
            return bought

        quote_price = int(best_bid) - self.ASH_TAIL_BID_OFFSET
        buy_edge = fair_value - float(quote_price)
        if buy_edge < self.ASH_TAIL_BID_EDGE:
            return bought

        size = self.ASH_TAIL_BID_SIZE_HEAVY if projected_position >= self.ASH_LONG_SOFT_LIMIT else self.ASH_TAIL_BID_SIZE
        buy_room = max(0, limit - projected_position)
        quantity = min(size, buy_room)
        if quantity <= 0:
            return bought

        orders.append(Order(self.ASH, int(quote_price), int(quantity)))
        return bought + int(quantity)

    def _ingest_ash_market_trades(
        self,
        product_state: Dict[str, object],
        trades: List[object],
        mid_price: float,
    ) -> None:
        history = product_state.get("ash_market_flow")
        if not isinstance(history, list):
            history = []

        last_ts = int(product_state.get("ash_last_market_trade_ts", -1))
        latest_ts = last_ts
        for trade in trades:
            trade_ts = int(getattr(trade, "timestamp", -1))
            if trade_ts <= last_ts:
                continue
            price = float(getattr(trade, "price", mid_price))
            quantity = abs(int(getattr(trade, "quantity", 0)))
            if quantity <= 0:
                continue
            side = "buy" if price >= mid_price else "sell"
            history.append([trade_ts, side, quantity])
            latest_ts = max(latest_ts, trade_ts)

        if len(history) > self.ASH_MARKET_FLOW_MAX:
            history = history[-self.ASH_MARKET_FLOW_MAX :]
        product_state["ash_market_flow"] = history
        product_state["ash_last_market_trade_ts"] = latest_ts

    def _ash_burst_side(
        self,
        product_state: Dict[str, object],
        now_ts: int,
    ) -> Optional[str]:
        history = product_state.get("ash_market_flow")
        if not isinstance(history, list):
            return None

        recent = [entry for entry in history if now_ts - int(entry[0]) <= self.ASH_BURST_WINDOW_MS]
        if len(recent) < self.ASH_BURST_MIN_TRADES:
            return None

        buy_qty = sum(int(entry[2]) for entry in recent if entry[1] == "buy")
        sell_qty = sum(int(entry[2]) for entry in recent if entry[1] == "sell")
        imbalance = buy_qty - sell_qty
        if imbalance >= self.ASH_BURST_IMBALANCE_QTY:
            return "buy"
        if imbalance <= -self.ASH_BURST_IMBALANCE_QTY:
            return "sell"
        return None

    def _post_ash_simple_flatten(
        self,
        orders: List[Order],
        book: Dict[str, object],
        position: int,
        bought: int,
        sold: int,
        limit: int,
        fair_value: float,
    ) -> Tuple[int, int]:
        projected_position = position + bought - sold
        best_bid = book["best_bid"]
        best_ask = book["best_ask"]

        if projected_position >= self.ASH_SIMPLE_FLATTEN_POS:
            flatten_price = self._clamp_ask_quote(best_bid, best_ask, int(math.ceil(fair_value)))
            if flatten_price is not None:
                size = self.ASH_SIMPLE_FLATTEN_HARD_SIZE if projected_position >= self.ASH_SIMPLE_FLATTEN_HARD_POS else self.ASH_SIMPLE_FLATTEN_SIZE
                quantity = min(size, limit + projected_position)
                if quantity > 0:
                    orders.append(Order(self.ASH, int(flatten_price), -int(quantity)))
                    sold += int(quantity)
        elif projected_position <= -self.ASH_SIMPLE_FLATTEN_POS:
            flatten_price = self._clamp_bid_quote(best_bid, best_ask, int(math.floor(fair_value)))
            if flatten_price is not None:
                size = self.ASH_SIMPLE_FLATTEN_HARD_SIZE if projected_position <= -self.ASH_SIMPLE_FLATTEN_HARD_POS else self.ASH_SIMPLE_FLATTEN_SIZE
                quantity = min(size, limit - projected_position)
                if quantity > 0:
                    orders.append(Order(self.ASH, int(flatten_price), int(quantity)))
                    bought += int(quantity)

        return bought, sold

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
    ) -> int:
        if position <= max(0, target_position):
            return 0

        best_bid = book["best_bid"]
        rich_reference = float(best_bid) if best_bid is not None else float(book["mid_price"])
        rich_edge = rich_reference - fair_value
        edge_1 = self.ASH_RECYCLE_EDGE_1
        edge_2 = self.ASH_RECYCLE_EDGE_2
        if position >= self.ASH_HEAVY_LONG_RECYCLE_POS:
            edge_1 -= self.ASH_HEAVY_LONG_RECYCLE_EDGE_SHIFT
            edge_2 -= self.ASH_HEAVY_LONG_RECYCLE_EDGE_SHIFT
        if rich_edge >= edge_2 and position >= max(16, target_position + 8):
            return 2
        if rich_edge >= edge_1:
            return 1
        return 0

    def _ash_recycle_target_position(self, target_position: int, recycle_mode: int) -> int:
        if recycle_mode <= 0:
            return target_position
        if recycle_mode == 1:
            return max(0, target_position - self.ASH_RECYCLE_TARGET_CUT_1)
        return max(-8, target_position - self.ASH_RECYCLE_TARGET_CUT_2)

    def _ash_buy_rails(self, book: Dict[str, object], recycle_mode: int) -> List[int]:
        rails: List[int] = []
        buy_prices = [price for price, _ in book["buy_levels"]]
        if not buy_prices:
            return rails

        rails.extend(buy_prices[:2])
        if recycle_mode <= 0:
            rails.extend([buy_prices[0] - 2, buy_prices[0] - 3])
            return self._unique_ints(rails, reverse=True)[:3]
        return self._unique_ints(rails, reverse=True)[:2]

    def _ash_sell_rails(self, book: Dict[str, object], recycle_mode: int) -> List[int]:
        rails: List[int] = []
        sell_prices = [price for price, _ in book["sell_levels"]]
        if not sell_prices:
            return rails

        if recycle_mode >= 2:
            best_bid = book["best_bid"]
            if best_bid is not None:
                rails.append(int(best_bid))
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
        fair_value: float,
    ) -> int:
        for level_index, price in enumerate(buy_rails):
            projected_position = position + bought - sold
            buy_edge = fair_value - float(price)
            size = self._ash_buy_level_size(
                projected_position,
                target_position,
                one_sided,
                level_index,
                recycle_mode,
                buy_edge,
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
        fair_value: float,
    ) -> int:
        for level_index, price in enumerate(sell_rails):
            projected_position = position - sold
            sell_edge = float(price) - fair_value
            size = self._ash_sell_level_size(
                projected_position,
                target_position,
                one_sided,
                level_index,
                recycle_mode,
                sell_edge,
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
        buy_edge: float,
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
        size += self._ash_buy_edge_size_adjust(projected_position, buy_edge)

        if projected_position >= self.ASH_LONG_HARD_LIMIT:
            return 0
        if projected_position >= self.ASH_LONG_SOFT_LIMIT:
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
        sell_edge: float,
    ) -> int:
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
        size += self._ash_sell_edge_size_adjust(projected_position, sell_edge)

        if projected_position <= -self.ASH_SHORT_HARD_LIMIT:
            return 0
        if projected_position <= -self.ASH_SHORT_SOFT_LIMIT:
            if level_index == 0:
                return 0
            size = min(size, 6 if target_gap > 0 else 0)

        return max(0, size)

    def _ash_buy_edge_size_adjust(self, projected_position: int, buy_edge: float) -> int:
        if projected_position >= self.ASH_BUY_SIZE_POS_2:
            if buy_edge < self.ASH_BUY_EDGE_LOW:
                return -self.ASH_BUY_SIZE_SHALLOW_CUT_2
            if buy_edge < self.ASH_BUY_EDGE_MID:
                return -self.ASH_BUY_SIZE_MID_CUT_2
            if buy_edge >= self.ASH_BUY_EDGE_DEEP:
                return self.ASH_BUY_SIZE_DEEP_BONUS_2
            return 0
        if projected_position >= self.ASH_BUY_SIZE_POS_1:
            if buy_edge < self.ASH_BUY_EDGE_LOW:
                return -self.ASH_BUY_SIZE_SHALLOW_CUT_1
            if buy_edge < self.ASH_BUY_EDGE_MID:
                return -self.ASH_BUY_SIZE_MID_CUT_1
            if buy_edge >= self.ASH_BUY_EDGE_DEEP:
                return self.ASH_BUY_SIZE_DEEP_BONUS_1
        return 0

    def _ash_sell_edge_size_adjust(self, projected_position: int, sell_edge: float) -> int:
        if projected_position <= 0:
            return 0
        if projected_position >= self.ASH_SELL_SIZE_POS_2:
            if sell_edge >= self.ASH_SELL_EDGE_VERY_RICH:
                return self.ASH_SELL_SIZE_VERY_RICH_BONUS_2
            if sell_edge >= self.ASH_SELL_EDGE_RICH:
                return self.ASH_SELL_SIZE_RICH_BONUS_2
            return 0
        if projected_position >= self.ASH_SELL_SIZE_POS_1:
            if sell_edge >= self.ASH_SELL_EDGE_VERY_RICH:
                return self.ASH_SELL_SIZE_VERY_RICH_BONUS_1
            if sell_edge >= self.ASH_SELL_EDGE_RICH:
                return self.ASH_SELL_SIZE_RICH_BONUS_1
        return 0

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
