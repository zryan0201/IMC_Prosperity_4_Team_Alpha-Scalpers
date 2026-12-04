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
    MARKET_ACCESS_BID = 7_500

    POSITION_LIMITS = {ASH: 80, PEPPER: 80}
    TYPICAL_SPREAD = {ASH: 16, PEPPER: 13}

    ASH_ANCHOR = 10_000.0
    PEPPER_SLOPE_PER_MS = 0.001
    PEPPER_OPEN_MID_OFFSET = 1.5

    TAKE_EDGE = {ASH: 1.5, PEPPER: 1.5}
    QUOTE_EDGE = {ASH: 2.0, PEPPER: 1.0}
    INVENTORY_SKEW = {ASH: 0.10, PEPPER: 0.24}

    # Final version: combine the strongest hidden-day ASH execution from
    # 247474 with the best PEPPER carry/entry path from v29/237350.
    PASSIVE_SIZE = {ASH: 18, PEPPER: 14}
    SOFT_POSITION_FRACTION = {ASH: 0.82, PEPPER: 1.00}

    ASH_SIGNAL_CAP = 1.5
    PEPPER_SIGNAL_CAP = 3.0
    QUOTE_SIGNAL_CAP = {ASH: 6.0, PEPPER: 3.0}
    TAKE_BIAS_WEIGHT = {ASH: 0.35, PEPPER: 0.30}
    QUOTE_BIAS_WEIGHT = {ASH: 1.00, PEPPER: 0.22}

    ASH_DAY_BIAS_BLEND = 0.35
    ASH_HISTORY_LENGTH = 36
    ASH_HISTORY_FAIR_BLEND = 0.40
    ASH_QUOTE_WIDTH = 1
    ASH_PASSIVE_BASE_SIZE = 34
    ASH_OUTER_QUOTE_WIDTH = 3
    ASH_OUTER_PASSIVE_SIZE = 28
    ASH_MISSING_SIDE_DECAY = 0.65
    ASH_MISSING_SIDE_BIAS = 1.2
    ASH_SIGNAL_CAP = 2.0
    ASH_SIGNAL_TIER_LOW = 0.70
    ASH_SIGNAL_TIER_HIGH = 1.30
    ASH_OUTER_STRETCH = 4.0
    ASH_RUN_BONUS = 0.15
    ASH_REBALANCE_POSITION_THRESHOLD = 20
    ASH_INVENTORY_SHIFT_STEPS = 6.0
    ASH_BID_SELECTIVE_DISCOUNT = 0
    ASH_BID_SELECTIVE_FLOOR = 2
    ASH_SPOOF_GAP_RATIO = 2.0
    ASH_SPOOF_MAX_SPREAD = 13
    ASH_SPOOF_FILTER_SIZE_CUT = 6
    ASH_SPOOF_DECAY = 0.0
    ASH_SPOOF_ACTIVE_THRESHOLD = 0.5
    ASH_SPOOF_MAIN_WIDEN = 1
    ASH_INSIDE_MIN_EDGE = 5.5
    ASH_INSIDE_SIZE_BONUS = 2
    ASH_INSIDE_ANCHOR_DEV_MAX = 4.0
    ASH_INSIDE_POSITION_BUFFER = 18
    ASH_SIMPLE_FLATTEN_POS = 60
    ASH_SIMPLE_FLATTEN_HARD_POS = 72
    ASH_SIMPLE_FLATTEN_SIZE = 4
    ASH_SIMPLE_FLATTEN_HARD_SIZE = 8
    ASH_TAIL_BID_EDGE = 6.5
    ASH_TAIL_BID_TIGHT_EDGE = 8.0
    ASH_TAIL_BID_TIGHT_OFFSET = 2
    ASH_TAIL_BID_OFFSET = 3
    ASH_TAIL_BID_SIZE = 2
    ASH_TAIL_BID_SIZE_HEAVY = 4
    ASH_FILL_STREAK_WINDOW_MS = 1_200
    ASH_LIGHT_STREAK_DECAY_2 = 0.93
    ASH_LIGHT_STREAK_DECAY_3 = 0.80
    ASH_LIGHT_INSIDE_BLOCK_STREAK = 4
    ASH_LIGHT_INSIDE_BLOCK_MS = 180
    ASH_EXTREME_JUMP_TICKS = 6
    ASH_EXTREME_JUMP_BLOCK_MS = 100
    ASH_EXTREME_JUMP_SIZE_DECAY = 0.92
    ASH_GUARD_POSITION_TRIGGER = 20
    ASH_GUARD_HARD_POSITION_TRIGGER = 32

    PEPPER_IMB_COEF = 2.2
    PEPPER_REPRICE_COEF = -0.25
    PEPPER_FLOW_EMA_ALPHA = 0.45
    PEPPER_FLOW_BIAS_COEF = 0.85
    PEPPER_FLOW_TARGET_COEF = 7.0
    PEPPER_STAIR_EMA_ALPHA = 0.35
    PEPPER_STAIR_BIAS_COEF = 0.90
    PEPPER_STAIR_TARGET_COEF = 7.0
    PEPPER_LADDER_BONUS = 0.35
    PEPPER_LADDER_TARGET_BONUS = 4.0
    PEPPER_FLOW_CONFIRM = 0.15
    PEPPER_STAIR_CONFIRM = 0.45
    PEPPER_TREND_BASE_ALPHA = 0.04
    PEPPER_FAST_SLOPE_ALPHA = 0.18
    PEPPER_SLOW_SLOPE_ALPHA = 0.05
    PEPPER_SLOPE_CONFIRM_LOW = 0.45
    PEPPER_SLOPE_CONFIRM_HIGH = 1.0
    PEPPER_TAKE_SIGNAL_THRESHOLD = 1.5
    PEPPER_TREND_CONFIRM_LOW = 0.8
    PEPPER_TREND_CONFIRM_HIGH = 1.8
    PEPPER_IMB_CONFIRM_THRESHOLD = 0.08
    PEPPER_SELL_RICH_LOW = 1.0
    PEPPER_SELL_RICH_HIGH = 2.0
    PEPPER_PASSIVE_SIZE_BY_TIER = {0: 10, 1: 18, 2: 28}
    PEPPER_TAKE_SIZE_BY_TIER = {0: 0, 1: 12, 2: 24}
    PEPPER_TARGET_BUFFER = 18
    PEPPER_BASE_TARGET_LONG = 24
    PEPPER_MAX_TARGET_LONG = 80
    PEPPER_PULLBACK_TARGET_COEF = 6.0
    PEPPER_POSITIVE_IMB_TARGET_COEF = 20.0
    PEPPER_OVERFAIR_TARGET_PENALTY = 3.0
    PEPPER_NEGATIVE_IMB_TARGET_PENALTY = 10.0
    PEPPER_TARGET_CAUTIOUS_CUT = 4
    PEPPER_POSITIVE_SLOPE_TARGET_COEF = 6.0
    PEPPER_NEGATIVE_SLOPE_TARGET_PENALTY = 6.0
    PEPPER_TREND_BREAK_SIGNAL = 2.0
    PEPPER_TREND_BREAK_IMBALANCE = -0.15
    PEPPER_TREND_BREAK_TARGET = 4
    PEPPER_TIME_ASSIST_START = 99_000
    PEPPER_REFERENCE_DAY_END = 100_000
    PEPPER_TIME_ASSIST_MAX_CUT = 0.03
    PEPPER_STATE_CAUTION_SHRINK = 0.08
    PEPPER_STATE_HEAVY_LONG_SHRINK = 0.22
    PEPPER_STATE_MIN_TARGET_FRACTION = 0.40
    PEPPER_WIDE_SPREAD = 14
    PEPPER_TIGHT_SPREAD = 12
    PEPPER_WIDE_SPREAD_TAKE_PENALTY = 1.0
    PEPPER_CAUTIOUS_QUOTE_WIDENING = 1.0
    PEPPER_WITHHOLD_THRESHOLD = 3.2
    PEPPER_AGREE_SIZE_BONUS = 6
    PEPPER_DISAGREE_SIZE_CUT = 4
    PEPPER_MIN_EXIT_SIZE = 4
    PEPPER_ACQUIRE_END_TS = 18_000
    PEPPER_ACQUIRE_TARGET = 72
    PEPPER_CARRY_TARGET = 68
    PEPPER_STRONG_CARRY_TARGET = 80
    PEPPER_CARRY_TREND_MIN = 0.8
    PEPPER_CARRY_BIAS_MIN = 0.75
    PEPPER_HARD_HOLD_TARGET = 80
    PEPPER_HARD_HOLD_PASSIVE_SIZE = 40
    PEPPER_ENTRY_STAGE_1_END = 300
    PEPPER_ENTRY_STAGE_2_END = 1_000
    PEPPER_ENTRY_STAGE_3_END = 2_000
    PEPPER_ENTRY_STAGE_1_TARGET = 56
    PEPPER_ENTRY_STAGE_2_TARGET = 72
    PEPPER_ENTRY_STAGE_3_TARGET = 80
    PEPPER_ENTRY_TAKE_CAP_1 = 44
    PEPPER_ENTRY_TAKE_CAP_2 = 20
    PEPPER_ENTRY_TAKE_CAP_3 = 24
    PEPPER_ENTRY_TAKE_CAP_LATE = 80
    PEPPER_ENTRY_PASSIVE_SIZE_1 = 22
    PEPPER_ENTRY_PASSIVE_SIZE_2 = 18
    PEPPER_ENTRY_PASSIVE_SIZE_3 = 16
    PEPPER_ENTRY_MAX_LEVELS_1 = 2
    PEPPER_ENTRY_MAX_LEVELS_2 = 2
    PEPPER_ENTRY_MAX_LEVELS_3 = 3

    def bid(self) -> int:
        return self.MARKET_ACCESS_BID

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)
        self._update_ash_own_fill_state(store, state.own_trades.get(self.ASH, []), state.timestamp)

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
                if product == self.ASH:
                    ash_state = self._product_state(store, product)
                    side_signal = self._update_ash_missing_side_event(book, ash_state)
                    fair_value = self._fallback_fair_value(product, state.timestamp, store)
                    if fair_value is None:
                        result[product] = []
                        continue
                    result[product] = self._compress_orders(
                        self._post_ash_missing_side_quotes(
                            order_depth=order_depth,
                            fair_value=fair_value,
                            position=position,
                            limit=limit,
                            side_signal=side_signal,
                        )
                    )
                    continue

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

            signal = self._estimate_signal(
                product,
                state.timestamp,
                book,
                store,
                position,
                state.market_trades.get(product, []),
            )
            take_reference = (
                float(signal["fair_value"])
                + self.TAKE_BIAS_WEIGHT[product] * float(signal["directional_bias"])
            )

            orders, bought, sold = self._take_aggressive_orders(
                product=product,
                timestamp=state.timestamp,
                order_depth=order_depth,
                fair_value=take_reference,
                position=position,
                limit=limit,
                directional_bias=float(signal["directional_bias"]),
                spread=float(book["spread"]),
                agreement=bool(signal["agreement"]),
                caution=bool(signal["caution"]),
                target_position=int(signal.get("target_position", 0)),
                trend_break=bool(signal.get("trend_break", False)),
                signal_tier=int(signal.get("signal_tier", 0)),
                signal_side=int(signal.get("signal_side", 0)),
                buy_signal_tier=int(signal.get("buy_signal_tier", 0)),
                sell_signal_tier=int(signal.get("sell_signal_tier", 0)),
                acquisition_mode=bool(signal.get("acquisition_mode", False)),
                carry_mode=bool(signal.get("carry_mode", False)),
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

            if product == self.ASH:
                bought, sold = self._post_ash_simple_flatten(
                    orders=orders,
                    order_depth=order_depth,
                    fair_value=float(signal["fair_value"]),
                    position=position,
                    bought=bought,
                    sold=sold,
                    limit=limit,
                )

            passive_orders = self._post_passive_quotes(
                product=product,
                timestamp=state.timestamp,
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
                target_position=int(signal.get("target_position", 0)),
                trend_break=bool(signal.get("trend_break", False)),
                signal_tier=int(signal.get("signal_tier", 0)),
                signal_side=int(signal.get("signal_side", 0)),
                buy_signal_tier=int(signal.get("buy_signal_tier", 0)),
                sell_signal_tier=int(signal.get("sell_signal_tier", 0)),
                acquisition_mode=bool(signal.get("acquisition_mode", False)),
                carry_mode=bool(signal.get("carry_mode", False)),
                anchor_dev=float(signal.get("anchor_dev", 0.0)),
                bid_spoof_like=bool(signal.get("bid_spoof_like", False)),
                ask_spoof_like=bool(signal.get("ask_spoof_like", False)),
                bid_inside_block=bool(signal.get("bid_inside_block", False)),
                ask_inside_block=bool(signal.get("ask_inside_block", False)),
                bid_size_mult=float(signal.get("bid_size_mult", 1.0)),
                ask_size_mult=float(signal.get("ask_size_mult", 1.0)),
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
        spread = self._spread(product, best_bid, best_ask)
        bid_gap_12 = 0 if best_bid is None or second_bid is None else int(best_bid) - int(second_bid)
        ask_gap_12 = 0 if best_ask is None or second_ask is None else int(second_ask) - int(best_ask)
        bid_gap_23 = 0 if second_bid is None or third_bid is None else int(second_bid) - int(third_bid)
        ask_gap_23 = 0 if second_ask is None or third_ask is None else int(third_ask) - int(second_ask)

        if product == self.ASH:
            bid_spoof_like = (
                third_bid is not None
                and bid_gap_23 > 0
                and bid_gap_12 >= self.ASH_SPOOF_GAP_RATIO * bid_gap_23
                and spread <= self.ASH_SPOOF_MAX_SPREAD
            )
            ask_spoof_like = (
                third_ask is not None
                and ask_gap_23 > 0
                and ask_gap_12 >= self.ASH_SPOOF_GAP_RATIO * ask_gap_23
                and spread <= self.ASH_SPOOF_MAX_SPREAD
            )
        else:
            bid_spoof_like = False
            ask_spoof_like = False

        shadow_best_bid = second_bid if bid_spoof_like and second_bid is not None else best_bid
        shadow_best_ask = second_ask if ask_spoof_like and second_ask is not None else best_ask
        shadow_bid_vol_1 = bid_vol_2 if bid_spoof_like and second_bid is not None else bid_vol_1
        shadow_ask_vol_1 = ask_vol_2 if ask_spoof_like and second_ask is not None else ask_vol_1
        shadow_second_bid = third_bid if bid_spoof_like and third_bid is not None else second_bid
        shadow_second_ask = third_ask if ask_spoof_like and third_ask is not None else second_ask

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
            "spread": spread,
            "imbalance": self._imbalance(bid_vol_1, ask_vol_1),
            "gap_asym": self._gap_asymmetry(best_bid, second_bid, best_ask, second_ask),
            "shadow_best_bid": shadow_best_bid,
            "shadow_best_ask": shadow_best_ask,
            "shadow_bid_vol_1": shadow_bid_vol_1,
            "shadow_ask_vol_1": shadow_ask_vol_1,
            "shadow_second_bid": shadow_second_bid,
            "shadow_second_ask": shadow_second_ask,
            "shadow_mid_price": self._mid_price(product, shadow_best_bid, shadow_best_ask),
            "shadow_spread": self._spread(product, shadow_best_bid, shadow_best_ask),
            "shadow_imbalance": self._imbalance(shadow_bid_vol_1, shadow_ask_vol_1),
            "shadow_gap_asym": self._gap_asymmetry(
                shadow_best_bid,
                shadow_second_bid,
                shadow_best_ask,
                shadow_second_ask,
            ),
            "bid_spoof_like": bid_spoof_like,
            "ask_spoof_like": ask_spoof_like,
            "bid_gap_12": bid_gap_12,
            "ask_gap_12": ask_gap_12,
        }

    def _estimate_signal(
        self,
        product: str,
        timestamp: int,
        book: Dict[str, object],
        store: Dict[str, object],
        position: int,
        market_trades: List[object],
    ) -> Dict[str, float | bool]:
        product_state = self._product_state(store, product)
        if product == self.ASH:
            mid_price = float(book["shadow_mid_price"])
            imbalance = float(book["shadow_imbalance"])
            gap_asym = float(book["shadow_gap_asym"])
        else:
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
        repr_bid = 0
        repr_ask = 0
        if (
            previous_bid is not None
            and previous_ask is not None
            and book["best_bid"] is not None
            and book["best_ask"] is not None
        ):
            repr_bid = int(book["best_bid"]) - int(previous_bid)
            repr_ask = int(book["best_ask"]) - int(previous_ask)
            repr_move = (
                repr_bid
                + repr_ask
            )
            if repr_move != 0:
                quote_reprice_dir = math.copysign(1.0, repr_move)

        if product == self.ASH:
            bid_spoof_score = float(product_state.get("ash_bid_spoof_score", 0.0)) * self.ASH_SPOOF_DECAY
            ask_spoof_score = float(product_state.get("ash_ask_spoof_score", 0.0)) * self.ASH_SPOOF_DECAY
            if bool(book["bid_spoof_like"]):
                bid_spoof_score = 1.0
            if bool(book["ask_spoof_like"]):
                ask_spoof_score = 1.0
            product_state["ash_bid_spoof_score"] = bid_spoof_score
            product_state["ash_ask_spoof_score"] = ask_spoof_score
            bid_spoof_active = bid_spoof_score >= self.ASH_SPOOF_ACTIVE_THRESHOLD
            ask_spoof_active = ask_spoof_score >= self.ASH_SPOOF_ACTIVE_THRESHOLD
            if "ash_open_mid" not in product_state:
                product_state["ash_open_mid"] = mid_price
            ash_open_mid = float(product_state["ash_open_mid"])

            history = product_state.get("ash_mid_history")
            if not isinstance(history, list):
                history = []
            history.append(mid_price)
            if len(history) > self.ASH_HISTORY_LENGTH:
                history = history[-self.ASH_HISTORY_LENGTH :]
            product_state["ash_mid_history"] = history

            history_avg = sum(float(value) for value in history) / len(history)
            base_fair = (
                (1.0 - self.ASH_DAY_BIAS_BLEND) * self.ASH_ANCHOR
                + self.ASH_DAY_BIAS_BLEND * ash_open_mid
            )
            ash_fair_value = (
                (1.0 - self.ASH_HISTORY_FAIR_BLEND) * base_fair
                + self.ASH_HISTORY_FAIR_BLEND * history_avg
            )
            product_state["ash_fair_value"] = ash_fair_value
            up_run = int(product_state.get("ash_up_run", 0))
            down_run = int(product_state.get("ash_down_run", 0))
            if quote_reprice_dir > 0:
                up_run += 1
                down_run = 0
            elif quote_reprice_dir < 0:
                down_run += 1
                up_run = 0
            else:
                up_run = max(0, up_run - 1)
                down_run = max(0, down_run - 1)
            product_state["ash_up_run"] = up_run
            product_state["ash_down_run"] = down_run

            missing_side_signal = float(product_state.get("ash_missing_side_signal", 0.0))
            missing_side_signal *= self.ASH_MISSING_SIDE_DECAY
            product_state["ash_missing_side_signal"] = missing_side_signal

            directional_bias = (
                0.75 * imbalance
                + 0.08 * gap_asym
                + 0.03 * d_queue_pressure
                - 0.20 * quote_reprice_dir
                + self.ASH_MISSING_SIDE_BIAS * missing_side_signal
            )
            directional_bias = self._cap(directional_bias, self.ASH_SIGNAL_CAP)
            anchor_dev = mid_price - ash_fair_value
            signal_strength = (
                abs(directional_bias)
                + self.ASH_RUN_BONUS * max(up_run, down_run)
                + 0.20 * max(0.0, abs(anchor_dev) - self.ASH_OUTER_STRETCH)
            )
            signal_side = 1 if directional_bias > 0 else -1 if directional_bias < 0 else 0
            signal_tier = 0
            if signal_strength >= self.ASH_SIGNAL_TIER_LOW:
                signal_tier = 1
            if signal_strength >= self.ASH_SIGNAL_TIER_HIGH:
                signal_tier = 2

            buy_fill_streak = int(product_state.get("ash_buy_fill_streak", 0))
            sell_fill_streak = int(product_state.get("ash_sell_fill_streak", 0))
            last_buy_fill_ts = int(product_state.get("ash_last_buy_fill_ts", -10**9))
            last_sell_fill_ts = int(product_state.get("ash_last_sell_fill_ts", -10**9))
            if timestamp - last_buy_fill_ts > self.ASH_FILL_STREAK_WINDOW_MS:
                buy_fill_streak = 0
                product_state["ash_buy_fill_streak"] = 0
            if timestamp - last_sell_fill_ts > self.ASH_FILL_STREAK_WINDOW_MS:
                sell_fill_streak = 0
                product_state["ash_sell_fill_streak"] = 0

            jump_block_until = int(product_state.get("ash_extreme_jump_block_until", -1))
            if abs(repr_bid) >= self.ASH_EXTREME_JUMP_TICKS or abs(repr_ask) >= self.ASH_EXTREME_JUMP_TICKS:
                jump_block_until = max(jump_block_until, int(timestamp + self.ASH_EXTREME_JUMP_BLOCK_MS))
                product_state["ash_extreme_jump_block_until"] = jump_block_until
            jump_guard_active = abs(position) >= self.ASH_GUARD_HARD_POSITION_TRIGGER and timestamp < jump_block_until
            mild_guard_active = abs(position) >= self.ASH_GUARD_POSITION_TRIGGER
            hard_guard_active = abs(position) >= self.ASH_GUARD_HARD_POSITION_TRIGGER

            bid_inside_block = jump_guard_active or (
                hard_guard_active and timestamp < int(product_state.get("ash_buy_inside_block_until", -1))
            )
            ask_inside_block = jump_guard_active or (
                hard_guard_active and timestamp < int(product_state.get("ash_sell_inside_block_until", -1))
            )

            bid_size_mult = 1.0
            ask_size_mult = 1.0
            if mild_guard_active:
                if buy_fill_streak >= 4:
                    bid_size_mult *= self.ASH_LIGHT_STREAK_DECAY_3
                elif buy_fill_streak >= 3:
                    bid_size_mult *= self.ASH_LIGHT_STREAK_DECAY_2
                if sell_fill_streak >= 4:
                    ask_size_mult *= self.ASH_LIGHT_STREAK_DECAY_3
                elif sell_fill_streak >= 3:
                    ask_size_mult *= self.ASH_LIGHT_STREAK_DECAY_2
            if jump_guard_active:
                bid_size_mult *= self.ASH_EXTREME_JUMP_SIZE_DECAY
                ask_size_mult *= self.ASH_EXTREME_JUMP_SIZE_DECAY

            return {
                "fair_value": ash_fair_value,
                "directional_bias": directional_bias,
                "agreement": signal_tier > 0,
                "caution": False,
                "signal_side": signal_side,
                "signal_tier": signal_tier,
                "anchor_dev": anchor_dev,
                "bid_spoof_like": bid_spoof_active,
                "ask_spoof_like": ask_spoof_active,
                "bid_inside_block": bid_inside_block,
                "ask_inside_block": ask_inside_block,
                "bid_size_mult": bid_size_mult,
                "ask_size_mult": ask_size_mult,
            }

        observed_trend_base = mid_price - self.PEPPER_SLOPE_PER_MS * timestamp
        trend_base = product_state.get("trend_base")
        if trend_base is None:
            trend_base = observed_trend_base
        fast_slope_ema = float(product_state.get("pepper_fast_slope_ema", observed_trend_base))
        slow_slope_ema = float(product_state.get("pepper_slow_slope_ema", observed_trend_base))
        fast_slope_ema = (
            (1.0 - self.PEPPER_FAST_SLOPE_ALPHA) * fast_slope_ema
            + self.PEPPER_FAST_SLOPE_ALPHA * observed_trend_base
        )
        slow_slope_ema = (
            (1.0 - self.PEPPER_SLOW_SLOPE_ALPHA) * slow_slope_ema
            + self.PEPPER_SLOW_SLOPE_ALPHA * observed_trend_base
        )
        slope_signal = fast_slope_ema - slow_slope_ema
        product_state["pepper_fast_slope_ema"] = fast_slope_ema
        product_state["pepper_slow_slope_ema"] = slow_slope_ema
        flow_signal = self._market_trade_flow_signal(
            market_trades=market_trades,
            best_bid=book["best_bid"],
            best_ask=book["best_ask"],
            mid_price=mid_price,
        )
        flow_ema = float(product_state.get("pepper_flow_ema", 0.0))
        flow_ema = (1.0 - self.PEPPER_FLOW_EMA_ALPHA) * flow_ema + self.PEPPER_FLOW_EMA_ALPHA * flow_signal
        product_state["pepper_flow_ema"] = flow_ema
        stair_step = 0.0
        if (repr_bid, repr_ask) in ((0, 3), (3, 0), (3, 3)):
            stair_step = 1.0
        elif (repr_bid, repr_ask) in ((0, -3), (-3, 0), (-3, -3)):
            stair_step = -1.0
        stair_ema = float(product_state.get("pepper_stair_ema", 0.0))
        stair_ema = (1.0 - self.PEPPER_STAIR_EMA_ALPHA) * stair_ema + self.PEPPER_STAIR_EMA_ALPHA * stair_step
        product_state["pepper_stair_ema"] = stair_ema
        bid_gap = 0 if book["best_bid"] is None or book["second_bid"] is None else int(book["best_bid"]) - int(book["second_bid"])
        ask_gap = 0 if book["best_ask"] is None or book["second_ask"] is None else int(book["second_ask"]) - int(book["best_ask"])
        ladder_ok = 2 <= bid_gap <= 4 and 2 <= ask_gap <= 4
        trend_fair = float(trend_base) + self.PEPPER_OPEN_MID_OFFSET + self.PEPPER_SLOPE_PER_MS * timestamp
        trend_signal = trend_fair - mid_price
        directional_bias = (
            trend_signal
            + self.PEPPER_IMB_COEF * imbalance
            + self.PEPPER_REPRICE_COEF * quote_reprice_dir
            + self.PEPPER_FLOW_BIAS_COEF * flow_ema
            + self.PEPPER_STAIR_BIAS_COEF * stair_ema
            + (self.PEPPER_LADDER_BONUS if ladder_ok and trend_signal > 0 else 0.0)
        )
        directional_bias = self._cap(directional_bias, self.PEPPER_SIGNAL_CAP)
        product_state["trend_base"] = (
            (1.0 - self.PEPPER_TREND_BASE_ALPHA) * float(trend_base)
            + self.PEPPER_TREND_BASE_ALPHA * observed_trend_base
        )
        agreement = (
            imbalance != 0.0
            and trend_signal != 0.0
            and math.copysign(1.0, imbalance) == math.copysign(1.0, trend_signal)
        ) or (
            flow_ema != 0.0
            and trend_signal != 0.0
            and math.copysign(1.0, flow_ema) == math.copysign(1.0, trend_signal)
        )
        caution = (
            imbalance != 0.0
            and trend_signal != 0.0
            and math.copysign(1.0, imbalance) != math.copysign(1.0, trend_signal)
        )
        acquisition_mode = timestamp <= self.PEPPER_ACQUIRE_END_TS
        carry_mode = (
            ladder_ok
            and trend_signal > self.PEPPER_CARRY_TREND_MIN
            and directional_bias > self.PEPPER_CARRY_BIAS_MIN
            and flow_ema >= -0.05
            and stair_ema >= -0.10
        )
        strong_carry_mode = (
            carry_mode
            and trend_signal > 1.5
            and directional_bias > 1.25
            and flow_ema >= 0.0
            and stair_ema >= 0.0
        )
        trend_break = (
            trend_signal > self.PEPPER_TREND_BREAK_SIGNAL
            and imbalance < self.PEPPER_TREND_BREAK_IMBALANCE
            and quote_reprice_dir < 0.0
        )
        raw_target_position = (
            self.PEPPER_BASE_TARGET_LONG
            + self.PEPPER_PULLBACK_TARGET_COEF * max(0.0, trend_signal)
            + self.PEPPER_POSITIVE_IMB_TARGET_COEF * max(0.0, imbalance)
            + self.PEPPER_POSITIVE_SLOPE_TARGET_COEF * max(0.0, slope_signal)
            + self.PEPPER_FLOW_TARGET_COEF * max(0.0, flow_ema)
            + self.PEPPER_STAIR_TARGET_COEF * max(0.0, stair_ema)
            + (self.PEPPER_LADDER_TARGET_BONUS if ladder_ok and trend_signal > 0 else 0.0)
            - self.PEPPER_OVERFAIR_TARGET_PENALTY * max(0.0, -trend_signal)
            - self.PEPPER_NEGATIVE_IMB_TARGET_PENALTY * max(0.0, -imbalance)
            - self.PEPPER_NEGATIVE_SLOPE_TARGET_PENALTY * max(0.0, -slope_signal)
        )
        if acquisition_mode and not trend_break:
            raw_target_position = max(raw_target_position, float(self.PEPPER_ACQUIRE_TARGET))
        elif carry_mode and not trend_break:
            raw_target_position = max(raw_target_position, float(self.PEPPER_CARRY_TARGET))
        if strong_carry_mode and not trend_break:
            raw_target_position = max(raw_target_position, float(self.PEPPER_STRONG_CARRY_TARGET))
        target_shrink = 1.0
        if caution and not (acquisition_mode or carry_mode):
            raw_target_position -= self.PEPPER_TARGET_CAUTIOUS_CUT
            target_shrink -= self.PEPPER_STATE_CAUTION_SHRINK
        if trend_break:
            raw_target_position = min(raw_target_position, self.PEPPER_TREND_BREAK_TARGET)
            target_shrink = min(target_shrink, self.PEPPER_STATE_MIN_TARGET_FRACTION)

        clipped_target = max(0.0, min(float(self.PEPPER_MAX_TARGET_LONG), raw_target_position))
        if (
            position > clipped_target
            and not (acquisition_mode or carry_mode)
            and (caution or trend_signal < self.PEPPER_SELL_RICH_LOW or slope_signal < 0.0)
        ):
            excess_fraction = min(
                1.0,
                (position - clipped_target) / max(1.0, float(self.POSITION_LIMITS[self.PEPPER])),
            )
            target_shrink -= self.PEPPER_STATE_HEAVY_LONG_SHRINK * excess_fraction

        if timestamp >= self.PEPPER_TIME_ASSIST_START and not carry_mode and (caution or trend_break or position > clipped_target):
            late_progress = min(
                1.0,
                (timestamp - self.PEPPER_TIME_ASSIST_START)
                / max(1, self.PEPPER_REFERENCE_DAY_END - self.PEPPER_TIME_ASSIST_START),
            )
            time_fraction = 1.0 - self.PEPPER_TIME_ASSIST_MAX_CUT * late_progress
            target_shrink = min(target_shrink, time_fraction)

        target_shrink = max(self.PEPPER_STATE_MIN_TARGET_FRACTION, min(1.0, target_shrink))
        target_position = int(
            max(0.0, min(float(self.PEPPER_MAX_TARGET_LONG), clipped_target * target_shrink))
        )
        buy_signal_tier = 0
        if (
            not trend_break
            and not caution
            and directional_bias > 0.35
            and trend_signal > self.PEPPER_TREND_CONFIRM_LOW
        ):
            buy_signal_tier = 1
            if (
                trend_signal > self.PEPPER_TREND_CONFIRM_HIGH
                and imbalance > -self.PEPPER_IMB_CONFIRM_THRESHOLD
                and directional_bias > 1.0
            ):
                buy_signal_tier = 2
        if slope_signal > self.PEPPER_SLOPE_CONFIRM_LOW and buy_signal_tier > 0:
            buy_signal_tier = min(2, buy_signal_tier + 1)
        elif slope_signal < -self.PEPPER_SLOPE_CONFIRM_LOW:
            buy_signal_tier = max(0, buy_signal_tier - 1)
        if flow_ema > self.PEPPER_FLOW_CONFIRM and buy_signal_tier > 0:
            buy_signal_tier = min(2, buy_signal_tier + 1)
        if stair_ema > self.PEPPER_STAIR_CONFIRM and ladder_ok:
            buy_signal_tier = min(2, buy_signal_tier + 1)
        if acquisition_mode and not trend_break:
            buy_signal_tier = 2
        elif carry_mode and not trend_break:
            buy_signal_tier = max(1, buy_signal_tier)

        sell_signal_tier = 0
        if trend_break or (trend_signal < -self.PEPPER_SELL_RICH_HIGH and directional_bias < -0.5):
            sell_signal_tier = 2
        elif caution or trend_signal < -self.PEPPER_SELL_RICH_LOW:
            sell_signal_tier = 1
        if slope_signal > self.PEPPER_SLOPE_CONFIRM_HIGH and not trend_break:
            sell_signal_tier = max(0, sell_signal_tier - 1)
        elif slope_signal < -self.PEPPER_SLOPE_CONFIRM_LOW and (caution or trend_signal < 0.0):
            sell_signal_tier = min(2, sell_signal_tier + 1)
        if flow_ema > self.PEPPER_FLOW_CONFIRM and not trend_break:
            sell_signal_tier = max(0, sell_signal_tier - 1)
        if stair_ema < -self.PEPPER_STAIR_CONFIRM and (caution or trend_signal < 0.75 or trend_break):
            sell_signal_tier = min(2, sell_signal_tier + 1)
        if acquisition_mode and not trend_break:
            sell_signal_tier = 0
        elif carry_mode and not trend_break:
            sell_signal_tier = min(sell_signal_tier, 1 if position > clipped_target + 8 else 0)
        return {
            "fair_value": trend_fair,
            "directional_bias": directional_bias,
            "agreement": agreement,
            "caution": caution,
            "target_position": target_position,
            "trend_break": trend_break,
            "signal_side": 1 if directional_bias > 0 else -1 if directional_bias < 0 else 0,
            "signal_tier": buy_signal_tier,
            "buy_signal_tier": buy_signal_tier,
            "sell_signal_tier": sell_signal_tier,
            "slope_signal": slope_signal,
            "flow_signal": flow_ema,
            "stair_signal": stair_ema,
            "acquisition_mode": acquisition_mode,
            "carry_mode": carry_mode and not trend_break,
            "anchor_dev": 0.0,
        }

    def _take_aggressive_orders(
        self,
        product: str,
        timestamp: int,
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        limit: int,
        directional_bias: float,
        spread: float,
        agreement: bool,
        caution: bool,
        target_position: int,
        trend_break: bool,
        signal_tier: int,
        signal_side: int,
        buy_signal_tier: int,
        sell_signal_tier: int,
        acquisition_mode: bool,
        carry_mode: bool,
    ) -> Tuple[List[Order], int, int]:
        orders: List[Order] = []
        bought = 0
        sold = 0

        if product == self.ASH:
            rounded_fair = round(fair_value)
            buy_capacity = limit - (position + bought)
            sell_capacity = limit + (position - sold)

            for ask_price, ask_volume in sorted(order_depth.sell_orders.items()):
                available = min(-ask_volume, buy_capacity)
                if available <= 0:
                    break

                should_take = ask_price <= fair_value - self.TAKE_EDGE[product]
                should_rebalance = (
                    ask_price <= rounded_fair
                    and position + bought < -self.ASH_REBALANCE_POSITION_THRESHOLD
                )
                if not should_take and not should_rebalance:
                    continue

                quantity = available
                if should_rebalance and not should_take:
                    quantity = min(quantity, max(1, -(position + bought)))
                if quantity > 0:
                    orders.append(Order(product, ask_price, quantity))
                    bought += quantity
                    buy_capacity -= quantity

            for bid_price, bid_volume in sorted(order_depth.buy_orders.items(), reverse=True):
                available = min(bid_volume, sell_capacity)
                if available <= 0:
                    break

                should_take = bid_price >= fair_value + self.TAKE_EDGE[product]
                should_rebalance = (
                    bid_price >= rounded_fair
                    and position - sold > self.ASH_REBALANCE_POSITION_THRESHOLD
                )
                if not should_take and not should_rebalance:
                    continue

                quantity = available
                if should_rebalance and not should_take:
                    quantity = min(quantity, max(1, position - sold))
                if quantity > 0:
                    orders.append(Order(product, bid_price, -quantity))
                    sold += quantity
                    sell_capacity -= quantity
            return orders, bought, sold

        hard_target = self._pepper_entry_target(timestamp, limit)
        if position + bought < hard_target:
            remaining_take_cap = self._pepper_entry_take_cap(timestamp)
            max_levels = self._pepper_entry_max_levels(timestamp)
            for level_idx, (ask_price, ask_volume) in enumerate(sorted(order_depth.sell_orders.items())):
                if level_idx >= max_levels:
                    break
                remaining_target = hard_target - (position + bought)
                if remaining_target <= 0 or remaining_take_cap <= 0:
                    break
                available = min(
                    -ask_volume,
                    limit - (position + bought),
                    remaining_target,
                    remaining_take_cap,
                )
                if available <= 0:
                    continue
                orders.append(Order(product, ask_price, available))
                bought += available
                remaining_take_cap -= available
            return orders, bought, sold

        max_buy_take = self.PEPPER_TAKE_SIZE_BY_TIER.get(buy_signal_tier, 0)
        max_sell_take = self.PEPPER_TAKE_SIZE_BY_TIER.get(sell_signal_tier, 0)
        if (max_buy_take <= 0 and max_sell_take <= 0) or abs(directional_bias) < self.PEPPER_TAKE_SIGNAL_THRESHOLD:
            return orders, bought, sold

        take_edge = self.TAKE_EDGE[product]
        if spread >= self.PEPPER_WIDE_SPREAD:
            take_edge += self.PEPPER_WIDE_SPREAD_TAKE_PENALTY
        elif spread <= self.PEPPER_TIGHT_SPREAD and agreement:
            take_edge = max(0.5, take_edge - 0.5)

        if not trend_break and max_buy_take > 0 and (acquisition_mode or carry_mode or not caution):
            remaining_buy_take = max_buy_take
            for ask_price, ask_volume in sorted(order_depth.sell_orders.items()):
                if ask_price > fair_value - take_edge or remaining_buy_take <= 0:
                    break
                available = -ask_volume
                buy_capacity = limit - (position + bought)
                extra_room = 12 if acquisition_mode else 6 if carry_mode else 0
                target_buy_room = max(0, target_position + self.PEPPER_TARGET_BUFFER + extra_room - (position + bought))
                quantity = min(available, buy_capacity, target_buy_room, remaining_buy_take)
                if quantity > 0:
                    orders.append(Order(product, ask_price, quantity))
                    bought += quantity
                    remaining_buy_take -= quantity

        if max_sell_take > 0 and not acquisition_mode and not (carry_mode and not trend_break):
            remaining_sell_take = max_sell_take
            for bid_price, bid_volume in sorted(order_depth.buy_orders.items(), reverse=True):
                if bid_price < fair_value + take_edge or remaining_sell_take <= 0:
                    break
                sell_capacity = limit + (position - sold)
                target_sell_room = max(0, (position - sold) - max(0, target_position - self.PEPPER_TARGET_BUFFER))
                quantity = min(bid_volume, sell_capacity, target_sell_room, remaining_sell_take)
                if quantity > 0:
                    orders.append(Order(product, bid_price, -quantity))
                    sold += quantity
                    remaining_sell_take -= quantity

        return orders, bought, sold

    def _inventory_cleanup(
        self,
        product: str,
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        limit: int,
    ) -> Tuple[List[Order], int, int]:
        if product == self.ASH:
            return [], 0, 0

        if product == self.PEPPER:
            return [], 0, 0

    def _post_passive_quotes(
        self,
        product: str,
        timestamp: int,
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
        target_position: int,
        trend_break: bool,
        signal_tier: int,
        signal_side: int,
        buy_signal_tier: int,
        sell_signal_tier: int,
        acquisition_mode: bool,
        carry_mode: bool,
        anchor_dev: float,
        bid_spoof_like: bool,
        ask_spoof_like: bool,
        bid_inside_block: bool,
        ask_inside_block: bool,
        bid_size_mult: float,
        ask_size_mult: float,
    ) -> List[Order]:
        best_bid = max(order_depth.buy_orders) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders) if order_depth.sell_orders else None
        if best_bid is None and best_ask is None:
            return []
        if product == self.ASH:
            buy_levels = sorted(order_depth.buy_orders, reverse=True)
            sell_levels = sorted(order_depth.sell_orders)
            if bid_spoof_like and len(buy_levels) >= 2:
                best_bid = buy_levels[1]
            if ask_spoof_like and len(sell_levels) >= 2:
                best_ask = sell_levels[1]

        if product == self.PEPPER:
            projected_position = position + bought - sold
            stage_target = self._pepper_entry_target(timestamp, limit)
            final_target = min(limit, self.PEPPER_HARD_HOLD_TARGET)
            buy_room = max(0, stage_target - projected_position)
            if buy_room <= 0 and projected_position < final_target and timestamp >= self.PEPPER_ENTRY_STAGE_3_END:
                buy_room = final_target - projected_position
            if buy_room <= 0:
                return []
            if best_bid is None:
                assert best_ask is not None
                bid_quote = best_ask
            elif best_ask is None:
                bid_quote = best_bid + 1
            else:
                spread_now = best_ask - best_bid
                if timestamp < self.PEPPER_ENTRY_STAGE_1_END:
                    bid_quote = best_bid + 1 if spread_now > 1 else best_bid
                elif timestamp < self.PEPPER_ENTRY_STAGE_2_END:
                    bid_quote = best_bid + 1 if spread_now > 2 else best_bid
                else:
                    bid_quote = best_ask - 1 if spread_now > 1 else best_bid
            if timestamp < self.PEPPER_ENTRY_STAGE_1_END:
                passive_floor = self.PEPPER_ENTRY_PASSIVE_SIZE_1
            elif timestamp < self.PEPPER_ENTRY_STAGE_2_END:
                passive_floor = self.PEPPER_ENTRY_PASSIVE_SIZE_2
            elif timestamp < self.PEPPER_ENTRY_STAGE_3_END:
                passive_floor = self.PEPPER_ENTRY_PASSIVE_SIZE_3
            else:
                passive_floor = self.PEPPER_HARD_HOLD_PASSIVE_SIZE
            bid_size = min(buy_room, max(passive_floor, buy_room))
            return [Order(product, bid_quote, bid_size)]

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
            - self.INVENTORY_SKEW[product] * (projected_position - target_position)
        )
        ash_inside_bid = False
        ash_inside_ask = False

        quote_edge = self.QUOTE_EDGE[product]
        if product == self.PEPPER and (caution or trend_break):
            quote_edge += self.PEPPER_CAUTIOUS_QUOTE_WIDENING

        if product == self.ASH:
            rounded_fair = round(fair_value)
            inventory_shift = round((projected_position / max(limit, 1)) * self.ASH_INVENTORY_SHIFT_STEPS)
            ash_shift = int(round(directional_bias))
            target_bid = math.floor(fair_value) - self.ASH_QUOTE_WIDTH - inventory_shift + ash_shift
            target_ask = math.ceil(fair_value) + self.ASH_QUOTE_WIDTH - inventory_shift + ash_shift
            if bid_spoof_like:
                target_bid -= self.ASH_SPOOF_MAIN_WIDEN
            if ask_spoof_like:
                target_ask += self.ASH_SPOOF_MAIN_WIDEN
            bid_quote = min(best_bid + 1, target_bid)
            ask_quote = max(best_ask - 1, target_ask)
            near_fair_bid = math.floor(fair_value) - self.ASH_BID_SELECTIVE_FLOOR
            if projected_position <= 0 and bid_quote >= near_fair_bid:
                bid_quote -= self.ASH_BID_SELECTIVE_DISCOUNT
            if bid_quote >= ask_quote:
                bid_quote = min(bid_quote, math.floor(fair_value))
                ask_quote = max(ask_quote, math.ceil(fair_value))
                if bid_quote >= ask_quote:
                    bid_quote = math.floor(fair_value) - self.ASH_QUOTE_WIDTH
                    ask_quote = math.ceil(fair_value) + self.ASH_QUOTE_WIDTH
            if (
                best_bid is not None
                and best_ask is not None
                and best_bid < best_ask
                and signal_tier == 0
                and abs(anchor_dev) <= self.ASH_INSIDE_ANCHOR_DEV_MAX
                and spread <= self.TYPICAL_SPREAD[self.ASH] + 2
            ):
                inside_bid = best_bid + 1
                inside_ask = best_ask - 1
                if (
                    not bid_spoof_like
                    and not bid_inside_block
                    and projected_position <= target_position + self.ASH_INSIDE_POSITION_BUFFER
                    and inside_bid < best_ask
                    and fair_value - float(inside_bid) >= self.ASH_INSIDE_MIN_EDGE
                ):
                    if inside_bid > bid_quote:
                        bid_quote = inside_bid
                    ash_inside_bid = bid_quote == inside_bid
                if (
                    not ask_spoof_like
                    and not ask_inside_block
                    and projected_position >= target_position - self.ASH_INSIDE_POSITION_BUFFER
                    and inside_ask > best_bid
                    and float(inside_ask) - fair_value >= self.ASH_INSIDE_MIN_EDGE
                ):
                    if inside_ask < ask_quote:
                        ask_quote = inside_ask
                    ash_inside_ask = ask_quote == inside_ask
        else:
            if buy_signal_tier == 0 and sell_signal_tier == 0:
                quote_edge += 0.5
            desired_bid = math.floor(reservation_price - quote_edge)
            desired_ask = math.ceil(reservation_price + quote_edge)
            if not caution and not trend_break and directional_bias > 0.75:
                desired_bid += 1
                desired_ask += 1
            if not caution and not trend_break and directional_bias > 1.5 and projected_position < target_position:
                desired_bid += 1
                desired_ask += 1
            if acquisition_mode:
                desired_bid += 2
                desired_ask += 2
            elif carry_mode:
                desired_bid += 1
                desired_ask += 1
            improve_bid = directional_bias > 0 and spread <= self.PEPPER_WIDE_SPREAD
            improve_ask = directional_bias < 0 and spread <= self.PEPPER_WIDE_SPREAD
            bid_quote = self._clamp_bid_quote(best_bid, best_ask, desired_bid, improve=improve_bid)
            ask_quote = self._clamp_ask_quote(best_bid, best_ask, desired_ask, improve=improve_ask)

        buy_room = max(0, limit - (position + bought))
        sell_room = max(0, limit + (position - sold))
        if product == self.ASH:
            bid_size = min(
                buy_room,
                self._inventory_capped_size(self.ASH_PASSIVE_BASE_SIZE, projected_position, limit),
            )
            ask_size = min(
                sell_room,
                self._inventory_capped_size(self.ASH_PASSIVE_BASE_SIZE, -projected_position, limit),
            )
            if signal_tier > 0:
                if signal_side > 0:
                    bid_size = min(buy_room, bid_size + 3 * signal_tier)
                    ask_size = max(0, ask_size - 2 * signal_tier)
                elif signal_side < 0:
                    ask_size = min(sell_room, ask_size + 3 * signal_tier)
                    bid_size = max(0, bid_size - 2 * signal_tier)
            if bid_spoof_like:
                bid_size = max(0, bid_size - self.ASH_SPOOF_FILTER_SIZE_CUT)
            if ask_spoof_like:
                ask_size = max(0, ask_size - self.ASH_SPOOF_FILTER_SIZE_CUT)
            if ash_inside_bid:
                bid_size = min(buy_room, bid_size + self.ASH_INSIDE_SIZE_BONUS)
            if ash_inside_ask:
                ask_size = min(sell_room, ask_size + self.ASH_INSIDE_SIZE_BONUS)
            bid_size = self._apply_size_multiplier(bid_size, buy_room, bid_size_mult)
            ask_size = self._apply_size_multiplier(ask_size, sell_room, ask_size_mult)
        else:
            bid_size = min(self.PEPPER_PASSIVE_SIZE_BY_TIER.get(buy_signal_tier, 6), buy_room)
            ask_floor = self.PEPPER_MIN_EXIT_SIZE if projected_position > 0 else 2
            ask_size = min(
                sell_room,
                max(ask_floor, self.PEPPER_PASSIVE_SIZE_BY_TIER.get(sell_signal_tier, 6)),
            )

        soft_limit = int(limit * self.SOFT_POSITION_FRACTION[product])
        if projected_position >= soft_limit:
            bid_size = 0
            ask_size = min(sell_room, ask_size + max(0, projected_position - soft_limit))
        elif projected_position <= -soft_limit:
            ask_size = 0
            bid_size = min(buy_room, bid_size + max(0, (-soft_limit) - projected_position))

        if product == self.PEPPER:
            target_gap = target_position - projected_position
            target_units = max(-4, min(4, int(target_gap / 6)))
            if target_units > 0:
                bid_size = min(buy_room, bid_size + 4 * target_units)
                ask_floor = self.PEPPER_MIN_EXIT_SIZE if projected_position > 0 else 0
                ask_size = max(ask_floor, ask_size - 2 * target_units)
            elif target_units < 0:
                ask_size = min(sell_room, ask_size + 3 * (-target_units))
                bid_size = max(0, bid_size - 2 * (-target_units))

            if agreement:
                if directional_bias > 0:
                    bid_size = min(buy_room, bid_size + self.PEPPER_AGREE_SIZE_BONUS)
                elif directional_bias < 0:
                    ask_size = min(sell_room, ask_size + self.PEPPER_AGREE_SIZE_BONUS)
            if caution:
                bid_size = max(0, bid_size - self.PEPPER_DISAGREE_SIZE_CUT)
                ask_size = max(0, ask_size - self.PEPPER_DISAGREE_SIZE_CUT)
            if trend_break:
                bid_size = min(bid_size, self.PEPPER_MIN_EXIT_SIZE)
                if projected_position > 0:
                    ask_size = max(
                        ask_size,
                        min(sell_room, self.PEPPER_MIN_EXIT_SIZE + projected_position // 6),
                    )
            elif directional_bias > self.PEPPER_WITHHOLD_THRESHOLD:
                ask_size = max(min(sell_room, self.PEPPER_MIN_EXIT_SIZE), ask_size // 3)
            elif directional_bias < -self.PEPPER_WITHHOLD_THRESHOLD:
                bid_size = max(min(buy_room, self.PEPPER_MIN_EXIT_SIZE), bid_size // 3)

            if not caution and not trend_break and directional_bias > 0.75:
                ask_floor = self.PEPPER_MIN_EXIT_SIZE if projected_position > 0 else 0
                ask_size = max(ask_floor, ask_size - 2)
            if acquisition_mode:
                bid_size = min(buy_room, max(bid_size, self.PEPPER_PASSIVE_SIZE_BY_TIER[2] + 8))
                ask_size = 0
            elif carry_mode:
                ask_floor = self.PEPPER_MIN_EXIT_SIZE if projected_position > target_position + 6 else 0
                bid_size = min(buy_room, bid_size + 4)
                ask_size = max(ask_floor, min(ask_size, self.PEPPER_MIN_EXIT_SIZE if ask_floor > 0 else 0))

        orders: List[Order] = []
        if bid_size > 0 and bid_quote < fair_value:
            orders.append(Order(product, bid_quote, bid_size))
        if ask_size > 0 and ask_quote > fair_value:
            orders.append(Order(product, ask_quote, -ask_size))
        if product == self.ASH:
            outer_bias = int(round(directional_bias / 2))
            outer_bid = min(best_bid + 1, math.floor(fair_value) - self.ASH_OUTER_QUOTE_WIDTH + outer_bias)
            outer_ask = max(best_ask - 1, math.ceil(fair_value) + self.ASH_OUTER_QUOTE_WIDTH + outer_bias)
            outer_bid_size = min(
                buy_room - bid_size if buy_room > bid_size else 0,
                self._inventory_capped_size(self.ASH_OUTER_PASSIVE_SIZE, projected_position, limit),
            )
            outer_ask_size = min(
                sell_room - ask_size if sell_room > ask_size else 0,
                self._inventory_capped_size(self.ASH_OUTER_PASSIVE_SIZE, -projected_position, limit),
            )
            if signal_tier == 0 and abs(anchor_dev) < self.ASH_OUTER_STRETCH:
                outer_bid_size = max(0, outer_bid_size - 4)
                outer_ask_size = max(0, outer_ask_size - 4)
            if signal_side > 0 and signal_tier > 0:
                outer_bid_size = min(max(0, buy_room - bid_size), outer_bid_size + 2 * signal_tier)
            elif signal_side < 0 and signal_tier > 0:
                outer_ask_size = min(max(0, sell_room - ask_size), outer_ask_size + 2 * signal_tier)
            if bid_spoof_like:
                outer_bid_size = 0
            if ask_spoof_like:
                outer_ask_size = 0
            outer_bid_size = self._apply_size_multiplier(outer_bid_size, max(0, buy_room - bid_size), bid_size_mult)
            outer_ask_size = self._apply_size_multiplier(outer_ask_size, max(0, sell_room - ask_size), ask_size_mult)
            if outer_bid_size > 0 and outer_bid < fair_value and outer_bid != bid_quote:
                orders.append(Order(product, outer_bid, outer_bid_size))
            if outer_ask_size > 0 and outer_ask > fair_value and outer_ask != ask_quote:
                orders.append(Order(product, outer_ask, -outer_ask_size))
            self._post_ash_tail_bid(
                orders=orders,
                order_depth=order_depth,
                fair_value=fair_value,
                position=position,
                bought=bought,
                sold=sold,
                limit=limit,
            )
        return orders

    def _post_ash_simple_flatten(
        self,
        orders: List[Order],
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        bought: int,
        sold: int,
        limit: int,
    ) -> Tuple[int, int]:
        projected_position = position + bought - sold
        best_bid = max(order_depth.buy_orders) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders) if order_depth.sell_orders else None

        if projected_position >= self.ASH_SIMPLE_FLATTEN_POS:
            flatten_price = self._clamp_ask_quote(best_bid, best_ask, int(math.ceil(fair_value)), improve=False)
            size = self.ASH_SIMPLE_FLATTEN_HARD_SIZE if projected_position >= self.ASH_SIMPLE_FLATTEN_HARD_POS else self.ASH_SIMPLE_FLATTEN_SIZE
            quantity = min(size, limit + projected_position)
            if flatten_price is not None and quantity > 0:
                orders.append(Order(self.ASH, int(flatten_price), -int(quantity)))
                sold += int(quantity)
        elif projected_position <= -self.ASH_SIMPLE_FLATTEN_POS:
            flatten_price = self._clamp_bid_quote(best_bid, best_ask, int(math.floor(fair_value)), improve=False)
            size = self.ASH_SIMPLE_FLATTEN_HARD_SIZE if projected_position <= -self.ASH_SIMPLE_FLATTEN_HARD_POS else self.ASH_SIMPLE_FLATTEN_SIZE
            quantity = min(size, limit - projected_position)
            if flatten_price is not None and quantity > 0:
                orders.append(Order(self.ASH, int(flatten_price), int(quantity)))
                bought += int(quantity)
        return bought, sold

    def _post_ash_tail_bid(
        self,
        orders: List[Order],
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        bought: int,
        sold: int,
        limit: int,
    ) -> None:
        best_bid = max(order_depth.buy_orders) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders) if order_depth.sell_orders else None
        if best_bid is None:
            return

        projected_position = position + bought - sold
        if projected_position < self.ASH_REBALANCE_POSITION_THRESHOLD:
            return

        quote_price = None
        for candidate, edge_req in (
            (int(best_bid) - self.ASH_TAIL_BID_TIGHT_OFFSET, self.ASH_TAIL_BID_TIGHT_EDGE),
            (int(best_bid) - self.ASH_TAIL_BID_OFFSET, self.ASH_TAIL_BID_EDGE),
        ):
            if best_ask is not None and candidate >= int(best_ask):
                continue
            if fair_value - float(candidate) >= edge_req:
                quote_price = candidate
                break
        if quote_price is None:
            return

        buy_room = max(0, limit - projected_position)
        size = self.ASH_TAIL_BID_SIZE_HEAVY if projected_position >= int(limit * self.SOFT_POSITION_FRACTION[self.ASH]) else self.ASH_TAIL_BID_SIZE
        quantity = min(size, buy_room)
        if quantity > 0:
            orders.append(Order(self.ASH, int(quote_price), int(quantity)))

    def _update_ash_own_fill_state(
        self,
        store: Dict[str, object],
        own_trades: List[object],
        timestamp: int,
    ) -> None:
        product_state = self._product_state(store, self.ASH)
        seen_keys = product_state.get("ash_seen_own_trade_keys")
        if not isinstance(seen_keys, list):
            seen_keys = []
        seen_set = {tuple(item) for item in seen_keys if isinstance(item, list) or isinstance(item, tuple)}

        new_keys = list(seen_keys)
        sorted_trades = sorted(
            own_trades,
            key=lambda tr: (
                int(getattr(tr, "timestamp", 0) or 0),
                float(getattr(tr, "price", 0) or 0),
                int(getattr(tr, "quantity", 0) or 0),
            ),
        )
        for trade in sorted_trades:
            trade_ts = int(getattr(trade, "timestamp", timestamp) or timestamp)
            quantity = abs(int(getattr(trade, "quantity", 0) or 0))
            if quantity <= 0:
                continue
            buyer = getattr(trade, "buyer", None)
            seller = getattr(trade, "seller", None)
            side = None
            if buyer == "SUBMISSION":
                side = "BUY"
            elif seller == "SUBMISSION":
                side = "SELL"
            if side is None:
                continue
            key = (trade_ts, int(getattr(trade, "price", 0) or 0), quantity, side)
            if key in seen_set:
                continue
            seen_set.add(key)
            new_keys.append(list(key))
            self._register_ash_fill(product_state, side, trade_ts)

        if len(new_keys) > 80:
            new_keys = new_keys[-80:]
        product_state["ash_seen_own_trade_keys"] = new_keys

    def _register_ash_fill(self, product_state: Dict[str, object], side: str, trade_ts: int) -> None:
        if side == "BUY":
            last_ts = int(product_state.get("ash_last_buy_fill_ts", -10**9))
            streak = int(product_state.get("ash_buy_fill_streak", 0))
            streak = streak + 1 if trade_ts - last_ts <= self.ASH_FILL_STREAK_WINDOW_MS else 1
            product_state["ash_last_buy_fill_ts"] = trade_ts
            product_state["ash_buy_fill_streak"] = min(6, streak)
            if streak >= self.ASH_LIGHT_INSIDE_BLOCK_STREAK:
                block_until = max(int(product_state.get("ash_buy_inside_block_until", -1)), trade_ts + self.ASH_LIGHT_INSIDE_BLOCK_MS)
                product_state["ash_buy_inside_block_until"] = block_until
        else:
            last_ts = int(product_state.get("ash_last_sell_fill_ts", -10**9))
            streak = int(product_state.get("ash_sell_fill_streak", 0))
            streak = streak + 1 if trade_ts - last_ts <= self.ASH_FILL_STREAK_WINDOW_MS else 1
            product_state["ash_last_sell_fill_ts"] = trade_ts
            product_state["ash_sell_fill_streak"] = min(6, streak)
            if streak >= self.ASH_LIGHT_INSIDE_BLOCK_STREAK:
                block_until = max(int(product_state.get("ash_sell_inside_block_until", -1)), trade_ts + self.ASH_LIGHT_INSIDE_BLOCK_MS)
                product_state["ash_sell_inside_block_until"] = block_until

    def _apply_size_multiplier(self, size: int, room: int, multiplier: float) -> int:
        if size <= 0 or room <= 0:
            return 0
        if multiplier >= 0.999:
            return min(size, room)
        scaled = int(math.floor(size * multiplier))
        if scaled <= 0 and size > 0:
            scaled = 1
        return min(room, scaled)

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
        if product == self.ASH:
            product_state["best_bid"] = book["shadow_best_bid"]
            product_state["best_ask"] = book["shadow_best_ask"]
            product_state["bid_vol_1"] = book["shadow_bid_vol_1"]
            product_state["ask_vol_1"] = book["shadow_ask_vol_1"]
            return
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
            product_state = self._product_state(store, product)
            last_fair = product_state.get("ash_fair_value")
            if last_fair is not None:
                return float(last_fair)
            ash_open_mid = product_state.get("ash_open_mid")
            if ash_open_mid is not None:
                return (
                    (1.0 - self.ASH_DAY_BIAS_BLEND) * self.ASH_ANCHOR
                    + self.ASH_DAY_BIAS_BLEND * float(ash_open_mid)
                )
            return self.ASH_ANCHOR

        product_state = self._product_state(store, product)
        trend_base = product_state.get("trend_base")
        if trend_base is None:
            return None
        return float(trend_base) + self.PEPPER_OPEN_MID_OFFSET + self.PEPPER_SLOPE_PER_MS * timestamp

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

    def _inventory_capped_size(self, base_size: int, inventory_bias: int, limit: int) -> int:
        magnitude = abs(inventory_bias)
        if magnitude >= int(limit * 0.80):
            return 0
        if magnitude >= int(limit * 0.60):
            return max(1, base_size // 4)
        if magnitude >= int(limit * 0.40):
            return max(1, base_size // 2)
        return base_size

    def _pepper_entry_target(self, timestamp: int, limit: int) -> int:
        if timestamp < self.PEPPER_ENTRY_STAGE_1_END:
            return min(limit, self.PEPPER_ENTRY_STAGE_1_TARGET)
        if timestamp < self.PEPPER_ENTRY_STAGE_2_END:
            return min(limit, self.PEPPER_ENTRY_STAGE_2_TARGET)
        if timestamp < self.PEPPER_ENTRY_STAGE_3_END:
            return min(limit, self.PEPPER_ENTRY_STAGE_3_TARGET)
        return min(limit, self.PEPPER_HARD_HOLD_TARGET)

    def _pepper_entry_take_cap(self, timestamp: int) -> int:
        if timestamp < self.PEPPER_ENTRY_STAGE_1_END:
            return self.PEPPER_ENTRY_TAKE_CAP_1
        if timestamp < self.PEPPER_ENTRY_STAGE_2_END:
            return self.PEPPER_ENTRY_TAKE_CAP_2
        if timestamp < self.PEPPER_ENTRY_STAGE_3_END:
            return self.PEPPER_ENTRY_TAKE_CAP_3
        return self.PEPPER_ENTRY_TAKE_CAP_LATE

    def _pepper_entry_max_levels(self, timestamp: int) -> int:
        if timestamp < self.PEPPER_ENTRY_STAGE_1_END:
            return self.PEPPER_ENTRY_MAX_LEVELS_1
        if timestamp < self.PEPPER_ENTRY_STAGE_2_END:
            return self.PEPPER_ENTRY_MAX_LEVELS_2
        if timestamp < self.PEPPER_ENTRY_STAGE_3_END:
            return self.PEPPER_ENTRY_MAX_LEVELS_3
        return 99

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

    def _update_ash_missing_side_event(
        self,
        book: Dict[str, object],
        product_state: Dict[str, object],
    ) -> float:
        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        if best_bid is not None and best_ask is None:
            signal = 1.0
        elif best_ask is not None and best_bid is None:
            signal = -1.0
        else:
            signal = float(product_state.get("ash_missing_side_signal", 0.0)) * self.ASH_MISSING_SIDE_DECAY
        product_state["ash_missing_side_signal"] = signal
        return signal

    def _post_ash_missing_side_quotes(
        self,
        order_depth: OrderDepth,
        fair_value: float,
        position: int,
        limit: int,
        side_signal: float,
    ) -> List[Order]:
        orders: List[Order] = []
        buy_room = max(0, limit - position)
        sell_room = max(0, limit + position)

        if side_signal > 0 and order_depth.buy_orders:
            best_bid = max(order_depth.buy_orders)
            quote = min(best_bid + 1, math.floor(fair_value) - 1)
            size = min(
                buy_room,
                self._inventory_capped_size(max(6, self.ASH_OUTER_PASSIVE_SIZE), position, limit),
            )
            if size > 0 and quote < fair_value:
                orders.append(Order(self.ASH, quote, size))
        elif side_signal < 0 and order_depth.sell_orders:
            best_ask = min(order_depth.sell_orders)
            quote = max(best_ask - 1, math.ceil(fair_value) + 1)
            size = min(
                sell_room,
                self._inventory_capped_size(max(6, self.ASH_OUTER_PASSIVE_SIZE), -position, limit),
            )
            if size > 0 and quote > fair_value:
                orders.append(Order(self.ASH, quote, -size))
        return orders

    def _market_trade_flow_signal(
        self,
        market_trades: List[object],
        best_bid: Optional[int],
        best_ask: Optional[int],
        mid_price: float,
    ) -> float:
        if not market_trades:
            return 0.0
        signed_volume = 0.0
        total_volume = 0.0
        for trade in market_trades:
            quantity = abs(int(getattr(trade, "quantity", 0) or 0))
            if quantity <= 0:
                continue
            price = float(getattr(trade, "price", mid_price) or mid_price)
            side = 0
            if best_ask is not None and price >= best_ask:
                side = 1
            elif best_bid is not None and price <= best_bid:
                side = -1
            elif price > mid_price:
                side = 1
            elif price < mid_price:
                side = -1
            if side == 0:
                continue
            signed_volume += side * quantity
            total_volume += quantity
        if total_volume <= 0:
            return 0.0
        return max(-1.0, min(1.0, signed_volume / total_volume))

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