import json
import math
from typing import Any, Optional

try:
    from datamodel import Order, OrderDepth, ProsperityEncoder, TradingState  # type: ignore
except ImportError:
    from prosperitybt.datamodel import Order, OrderDepth, ProsperityEncoder, TradingState  # type: ignore


class Logger:
    def __init__(self) -> None:
        self.logs = ""
        self.max_log_length = 3750

    def print(self, *objects: Any, sep: str = " ", end: str = "\n") -> None:
        self.logs += sep.join(map(str, objects)) + end

    def flush(self, state: TradingState, orders: dict[str, list[Order]], conversions: int, trader_data: str) -> None:
        base_length = len(
            self.to_json(
                [
                    self.compress_state(state, ""),
                    self.compress_orders(orders),
                    conversions,
                    "",
                    "",
                ]
            )
        )
        max_item_length = max(0, (self.max_log_length - base_length) // 3)
        print(
            self.to_json(
                [
                    self.compress_state(state, self.truncate(state.traderData, max_item_length)),
                    self.compress_orders(orders),
                    conversions,
                    self.truncate(trader_data, max_item_length),
                    self.truncate(self.logs, max_item_length),
                ]
            )
        )
        self.logs = ""

    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        return [
            state.timestamp,
            trader_data,
            self.compress_listings(state.listings),
            self.compress_order_depths(state.order_depths),
            self.compress_trades(state.own_trades),
            self.compress_trades(state.market_trades),
            state.position,
            self.compress_observations(state.observations),
        ]

    def compress_listings(self, listings: dict[str, Any]) -> list[list[Any]]:
        return [[listing.symbol, listing.product, listing.denomination] for listing in listings.values()]

    def compress_order_depths(self, order_depths: dict[str, OrderDepth]) -> dict[str, list[Any]]:
        return {symbol: [depth.buy_orders, depth.sell_orders] for symbol, depth in order_depths.items()}

    def compress_trades(self, trades: dict[str, list[Any]]) -> list[list[Any]]:
        compressed: list[list[Any]] = []
        for arr in trades.values():
            for trade in arr:
                compressed.append([trade.symbol, trade.price, trade.quantity, trade.buyer, trade.seller, trade.timestamp])
        return compressed

    def compress_observations(self, observations: Any) -> list[Any]:
        conversion_observations = {}
        for product, observation in observations.conversionObservations.items():
            conversion_observations[product] = [
                observation.bidPrice,
                observation.askPrice,
                observation.transportFees,
                observation.exportTariff,
                observation.importTariff,
                observation.sugarPrice,
                observation.sunlightIndex,
            ]
        return [observations.plainValueObservations, conversion_observations]

    def compress_orders(self, orders: dict[str, list[Order]]) -> list[list[Any]]:
        compressed: list[list[Any]] = []
        for arr in orders.values():
            for order in arr:
                compressed.append([order.symbol, order.price, order.quantity])
        return compressed

    def to_json(self, value: Any) -> str:
        return json.dumps(value, cls=ProsperityEncoder, separators=(",", ":"))

    def truncate(self, value: str, max_length: int) -> str:
        if len(value) <= max_length:
            return value
        if max_length <= 3:
            return value[:max_length]
        return value[: max_length - 3] + "..."


logger = Logger()


class Trader:
    HYDRO = "HYDROGEL_PACK"
    VE = "VELVETFRUIT_EXTRACT"
    VEV_4000 = "VEV_4000"
    ALL_PRODUCTS = [
        HYDRO,
        VE,
        "VEV_4000",
        "VEV_4500",
        "VEV_5000",
        "VEV_5100",
        "VEV_5200",
        "VEV_5300",
        "VEV_5400",
        "VEV_5500",
        "VEV_6000",
        "VEV_6500",
    ]

    POSITION_LIMITS = {
        HYDRO: 200,
        VE: 200,
        VEV_4000: 300,
        "VEV_4500": 300,
        "VEV_5000": 300,
        "VEV_5100": 300,
        "VEV_5200": 300,
        "VEV_5300": 300,
        "VEV_5400": 300,
        "VEV_5500": 300,
        "VEV_6000": 300,
        "VEV_6500": 300,
    }

    ANCHORS = {
        HYDRO: 10000.0,
        VE: 5250.0,
    }

    RET_ALPHA = 0.30
    SIGMA_ALPHA = 0.12
    BIAS_ALPHA = 0.04
    STATIC_SIGMA = 0.2333

    CASH_BASE_SIZE = {
        HYDRO: 22,
        VE: 32,
    }
    CASH_QUOTE_EDGE = {
        HYDRO: 4.0,
        VE: 1.344,
    }
    HYDRO_FAIR_PULL = 0.126
    HYDRO_MICRO_COEF = 0.169
    HYDRO_SKEW_THRESHOLD = 8.0
    HYDRO_INVENTORY_BAND = 130
    CASH_CROSS_EDGE = {
        HYDRO: 1.6,
        VE: 0.9,
    }
    CASH_TARGET_COEF = {
        HYDRO: 0.0,
        VE: 4.447,
    }
    CASH_TARGET_CAP = {
        HYDRO: 0,
        VE: 76,
    }

    OPTION_STRIP = [5200, 5300, 5400]
    WING_SYMBOLS = ["VEV_5200", "VEV_5300", "VEV_5400"]
    WING_STORE_KEYS = {
        "VEV_5200": "o2",
        "VEV_5300": "o3",
        "VEV_5400": "o4",
    }
    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0025, 5400: -0.0130}
    OPTION4000_EDGE = 5.714
    OPTION4000_MIN_SPREAD = 10
    OPTION4000_BASE_SIZE = 18
    OPTION4000_SOFT_CAP = 91
    DELTA_LIMIT = 136.0
    WING_CONFIG = {
        "VEV_5200": {
            "strike": 5200,
            "cap": 42,
            "base_size": 7,
            "mid_edge": 0.35,
            "bid_edge": 0.90,
            "ask_edge": 1.20,
            "fair_target": 9.5,
            "cp_target": 18.0,
            "cp_fair": 0.90,
            "late_cap": 10,
            "cross_step": 8,
            "delta_buffer": 10.0,
        },
        "VEV_5300": {
            "strike": 5300,
            "cap": 36,
            "base_size": 7,
            "mid_edge": 0.20,
            "bid_edge": 0.75,
            "ask_edge": 0.95,
            "fair_target": 10.5,
            "cp_target": 15.0,
            "cp_fair": 0.65,
            "late_cap": 8,
            "cross_step": 8,
            "delta_buffer": 8.0,
        },
        "VEV_5400": {
            "strike": 5400,
            "cap": 20,
            "base_size": 5,
            "mid_edge": 0.05,
            "bid_edge": 0.45,
            "ask_edge": 0.70,
            "fair_target": 7.0,
            "cp_target": 8.0,
            "cp_fair": 0.35,
            "late_cap": 4,
            "cross_step": 6,
            "delta_buffer": 6.0,
        },
    }

    COUNTERPARTY_PRIORS = {
        HYDRO: {
            "Mark 14": 1.05,
            "Mark 38": -1.05,
        },
        VE: {
            "Mark 01": 1.00,
            "Mark 14": 0.80,
            "Mark 67": 0.35,
            "Mark 22": -0.05,
            "Mark 49": -0.35,
            "Mark 55": -0.95,
        },
        VEV_4000: {
            "Mark 14": 1.15,
            "Mark 38": -1.15,
        },
        "VEV_5200": {
            "Mark 01": 1.10,
            "Mark 14": 0.55,
            "Mark 22": -1.00,
            "Mark 38": -0.20,
        },
        "VEV_5300": {
            "Mark 01": 1.05,
            "Mark 14": 0.60,
            "Mark 22": -1.00,
        },
        "VEV_5400": {
            "Mark 01": 0.90,
            "Mark 14": 0.0,
            "Mark 22": -0.85,
        },
    }
    CP_DECAY = {
        HYDRO: 0.82,
        VE: 0.84,
        VEV_4000: 0.80,
        "VEV_5200": 0.97,
        "VEV_5300": 0.97,
        "VEV_5400": 0.97,
    }
    CP_QTY_SCALE = {
        HYDRO: 42.0,
        VE: 60.0,
        VEV_4000: 18.0,
        "VEV_5200": 14.0,
        "VEV_5300": 18.0,
        "VEV_5400": 22.0,
    }
    CP_SIGNAL_CAP = {
        HYDRO: 2.4,
        VE: 2.2,
        VEV_4000: 2.6,
        "VEV_5200": 2.2,
        "VEV_5300": 2.2,
        "VEV_5400": 2.0,
    }
    HYDRO_CP_FAIR_COEF = 0.0
    HYDRO_CP_TARGET_COEF = 0.0
    HYDRO_CP_TARGET_CAP = 0
    HYDRO_CP_QUOTE_SKEW = 0.0
    HYDRO_CP_TAKE_STEP = 18
    VE_CP_FAIR_COEF = 0.0
    VE_CP_TARGET_COEF = 0.0
    VE_CP_TARGET_CAP = 0
    VE_CP_QUOTE_SKEW = 0.0
    OPT4000_CP_FAIR_COEF = 7.40
    OPT4000_CP_TARGET_COEF = 32.017
    OPT4000_CP_TARGET_CAP = 68
    OPT4000_CP_CENTER_COEF = 2.295
    OPT4000_CP_EDGE_RELIEF = 0.590
    OPT4000_CP_CROSS_STEP = 10

    PAIR_EVENT_RULES = {
        HYDRO: [
            {"buyer": "Mark 14", "seller": "Mark 38", "score": 1.35},
            {"buyer": "Mark 38", "seller": "Mark 14", "score": -1.35},
        ],
        VE: [
            {"buyer": "Mark 01", "seller": "Mark 55", "score": 1.05},
            {"buyer": "Mark 14", "seller": "Mark 55", "score": 0.85},
            {"buyer": "Mark 55", "seller": "Mark 01", "score": -1.15},
            {"buyer": "Mark 55", "seller": "Mark 14", "score": -0.80},
            {"buyer": "Mark 67", "seller": "Mark 49", "score": 0.45, "max_qty": 6},
            {"buyer": "Mark 67", "seller": "Mark 22", "score": 0.25, "max_qty": 6},
        ],
        VEV_4000: [
            {"buyer": "Mark 14", "seller": "Mark 38", "score": 1.60},
            {"buyer": "Mark 38", "seller": "Mark 14", "score": -1.60},
        ],
    }
    PAIR_DECAY = {
        HYDRO: 0.55,
        VE: 0.68,
        VEV_4000: 0.58,
    }
    PAIR_QTY_SCALE = {
        HYDRO: 8.0,
        VE: 18.0,
        VEV_4000: 5.0,
    }
    PAIR_SIGNAL_CAP = {
        HYDRO: 2.8,
        VE: 2.4,
        VEV_4000: 3.0,
    }
    HYDRO_EVENT_FAIR_COEF = 0.55
    HYDRO_EVENT_TARGET_COEF = 7.143
    HYDRO_EVENT_TARGET_CAP = 14
    HYDRO_EVENT_QUOTE_SKEW = 0.683
    HYDRO_EVENT_TAKE_STEP = 12
    VE_EVENT_FAIR_COEF = 0.28
    VE_EVENT_TARGET_COEF = 3.0
    VE_EVENT_TARGET_CAP = 10
    VE_EVENT_QUOTE_SKEW = 0.08
    VE_FAST_PAIR_QUOTE_SKEW = 0.26
    VE_FAST_PAIR_CROSS_RELIEF = 0.20
    VE_FAST_PAIR_STEP_BONUS = 5
    VE_FAST_PAIR_GATE = 0.65
    VE_FAST_PAIR_HOLD = 0.75
    VE_LATE_REVERSION_START = 78000
    VE_LATE_REVERSION_FULL = 90000
    VE_LATE_REVERSION_FAIR = 0.85
    VE_LATE_REVERSION_TARGET = 8.0
    VE_LATE_REVERSION_QUOTE = 0.16
    VE_LATE_REVERSION_CROSS_RELIEF = 0.10
    VE_LATE_REVERSION_STEP_BONUS = 4
    VE_LATE_REVERSION_GATE = 0.40
    VE_LATE_REVERSION_HOLD = 0.35
    VE_BEAR_MEMORY_DECAY = 0.82
    VE_BEAR_MEMORY_GAIN = 0.42
    VE_BEAR_MEMORY_RET = 0.60
    VE_BEAR_MEMORY_RELIEF = 0.06
    VE_BEAR_MEMORY_CAP = 1.8
    VE_BEAR_MEMORY_GATE = 0.45

    OPT_FAST_PAIR_CENTER = 1.35
    OPT_FAST_PAIR_EDGE_RELIEF = 0.40
    OPT_FAST_PAIR_STEP_BONUS = 3
    OPT_FAST_PAIR_GATE = 0.70
    OPT_FAST_PAIR_HOLD = 0.85

    HYDRO_IMB_TRIGGER = 0.22
    HYDRO_IMB_FAST_EDGE = 0.55
    HYDRO_IMB_FAST_STEP = 2
    HYDRO_IMB_FAST_GATE = 0.38
    HYDRO_CORE_GATE = 0.95
    HYDRO_CORE_FRAC = 0.36
    HYDRO_CORE_CAP = 10
    HYDRO_CORE_EDGE = 1.80

    HYDRO_STATE_WEAK = 0.45
    HYDRO_STATE_STRONG = 1.10
    VE_STATE_WEAK = 0.35
    VE_STATE_STRONG = 0.90
    OPT_STATE_WEAK = 0.55
    OPT_STATE_STRONG = 1.25
    VE_CORE_GATE = 0.70
    VE_CORE_FRAC = 0.46
    VE_CORE_CAP = 18
    VE_CORE_EDGE = 0.80
    OPT_CORE_GATE = 1.05
    OPT_CORE_FRAC = 0.28
    OPT_CORE_CAP = 10
    OPT_CORE_EDGE = 2.20

    HYDRO_HOLD_FLOW = 0.75
    HYDRO_RELEASE_FLOW = 0.18
    VE_HOLD_ANCHOR = 0.55
    VE_RELEASE_ANCHOR = 0.18
    VE_RELEASE_FLOW = 0.22
    OPT_HOLD_FLOW = 0.90
    OPT_RELEASE_FLOW = 0.22
    OPT_RELEASE_GAP = 0.22
    VE_OPTION_HEDGE_VE_DOM = 0.95
    VE_OPTION_HEDGE_BAL = 0.72
    VE_OPTION_HEDGE_OPT_DOM = 0.45
    ALPHA_DOMINANCE_GAP = 0.35

    def _default_store(self) -> dict[str, Any]:
        return {
            "d": 0,
            "t": -1,
            "hm": None,
            "vm": None,
            "hr": 0.0,
            "vr": 0.0,
            "sv": self.STATIC_SIGMA,
            "b4": 0.0,
            "hs": 0.0,
            "vs": 0.0,
            "os": 0.0,
            "hp": 0.0,
            "vp": 0.0,
            "op": 0.0,
            "vb": 0.0,
            "o2": 0.0,
            "o3": 0.0,
            "o4": 0.0,
        }

    def _load_store(self, trader_data: str) -> dict[str, Any]:
        if not trader_data:
            return self._default_store()
        try:
            loaded = json.loads(trader_data)
        except Exception:
            return self._default_store()
        store = self._default_store()
        if isinstance(loaded, dict):
            for key in store:
                if key in loaded:
                    store[key] = loaded[key]
        return store

    def _save_store(self, store: dict[str, Any]) -> str:
        payload = {
            "d": int(store.get("d", 0)),
            "t": int(store.get("t", -1)),
            "hm": store.get("hm"),
            "vm": store.get("vm"),
            "hr": round(float(store.get("hr", 0.0)), 4),
            "vr": round(float(store.get("vr", 0.0)), 4),
            "sv": round(float(store.get("sv", self.STATIC_SIGMA)), 6),
            "b4": round(float(store.get("b4", 0.0)), 4),
            "hs": round(float(store.get("hs", 0.0)), 4),
            "vs": round(float(store.get("vs", 0.0)), 4),
            "os": round(float(store.get("os", 0.0)), 4),
            "hp": round(float(store.get("hp", 0.0)), 4),
            "vp": round(float(store.get("vp", 0.0)), 4),
            "op": round(float(store.get("op", 0.0)), 4),
            "vb": round(float(store.get("vb", 0.0)), 4),
            "o2": round(float(store.get("o2", 0.0)), 4),
            "o3": round(float(store.get("o3", 0.0)), 4),
            "o4": round(float(store.get("o4", 0.0)), 4),
        }
        return json.dumps(payload, separators=(",", ":"))

    def _reset_if_new_day(self, store: dict[str, Any], timestamp: int) -> None:
        last_timestamp = int(store.get("t", -1))
        if last_timestamp >= 0 and timestamp < last_timestamp:
            next_day = int(store.get("d", 0)) + 1
            fresh = self._default_store()
            fresh["d"] = next_day
            store.clear()
            store.update(fresh)

    def _clamp(self, value: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, value))

    def _best_bid_ask(self, depth: Optional[OrderDepth]) -> tuple[Optional[int], Optional[int]]:
        if depth is None:
            return None, None
        best_bid = max(depth.buy_orders) if depth.buy_orders else None
        best_ask = min(depth.sell_orders) if depth.sell_orders else None
        return best_bid, best_ask

    def _mid_price(self, depth: Optional[OrderDepth]) -> Optional[float]:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None and best_ask is None:
            return None
        if best_bid is None:
            return float(best_ask)
        if best_ask is None:
            return float(best_bid)
        return (best_bid + best_ask) / 2.0

    def _spread(self, depth: Optional[OrderDepth]) -> float:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        return float(best_ask - best_bid)

    def _weighted_imbalance(self, depth: Optional[OrderDepth]) -> float:
        if depth is None:
            return 0.0
        weights = [1.0, 0.65, 0.4]
        bid_levels = sorted(depth.buy_orders.items(), reverse=True)[: len(weights)]
        ask_levels = sorted(depth.sell_orders.items())[: len(weights)]
        signed = 0.0
        total = 0.0
        for idx, (_, qty) in enumerate(bid_levels):
            w = weights[idx]
            size = max(0, int(qty))
            signed += w * size
            total += w * size
        for idx, (_, qty) in enumerate(ask_levels):
            w = weights[idx]
            size = abs(int(qty))
            signed -= w * size
            total += w * size
        if total <= 0:
            return 0.0
        return signed / total

    def _top_level_imbalance(self, depth: Optional[OrderDepth]) -> float:
        if depth is None:
            return 0.0
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        bid_v = abs(int(depth.buy_orders.get(best_bid, 0)))
        ask_v = abs(int(depth.sell_orders.get(best_ask, 0)))
        denom = bid_v + ask_v
        if denom <= 0:
            return 0.0
        return (bid_v - ask_v) / denom

    def _top_level_micro_dev(self, depth: Optional[OrderDepth], mid: Optional[float]) -> float:
        if depth is None or mid is None:
            return 0.0
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        bid_v = abs(int(depth.buy_orders.get(best_bid, 0)))
        ask_v = abs(int(depth.sell_orders.get(best_ask, 0)))
        denom = bid_v + ask_v
        if denom <= 0:
            return 0.0
        micro = (best_ask * bid_v + best_bid * ask_v) / denom
        return float(micro - mid)

    def _allowable_buy(self, symbol: str, position: int) -> int:
        return max(0, self.POSITION_LIMITS[symbol] - position)

    def _allowable_sell(self, symbol: str, position: int) -> int:
        return max(0, self.POSITION_LIMITS[symbol] + position)

    def _append_order(self, orders: list[Order], symbol: str, price: int, quantity: int) -> None:
        if quantity != 0:
            orders.append(Order(symbol, int(price), int(quantity)))

    def _compress_orders(self, orders: list[Order]) -> list[Order]:
        bucket: dict[tuple[str, int], int] = {}
        for order in orders:
            key = (order.symbol, int(order.price))
            bucket[key] = bucket.get(key, 0) + int(order.quantity)
        out: list[Order] = []
        for (symbol, price), qty in bucket.items():
            if qty != 0:
                out.append(Order(symbol, price, qty))
        out.sort(key=lambda o: (o.symbol, o.price, o.quantity))
        return out

    def _take_book(
        self,
        symbol: str,
        depth: OrderDepth,
        position: int,
        buy_limit_price: Optional[float],
        sell_limit_price: Optional[float],
        buy_cap: Optional[int] = None,
        sell_cap: Optional[int] = None,
    ) -> tuple[list[Order], int, int, int]:
        orders: list[Order] = []
        bought = 0
        sold = 0

        buy_room = self._allowable_buy(symbol, position)
        if buy_cap is not None:
            buy_room = min(buy_room, max(0, buy_cap))
        if buy_limit_price is not None and buy_room > 0:
            for ask_price in sorted(depth.sell_orders):
                if ask_price > buy_limit_price or buy_room <= 0:
                    break
                available = abs(int(depth.sell_orders[ask_price]))
                qty = min(available, buy_room)
                if qty > 0:
                    self._append_order(orders, symbol, ask_price, qty)
                    position += qty
                    bought += qty
                    buy_room -= qty

        sell_room = self._allowable_sell(symbol, position)
        if sell_cap is not None:
            sell_room = min(sell_room, max(0, sell_cap))
        if sell_limit_price is not None and sell_room > 0:
            for bid_price in sorted(depth.buy_orders, reverse=True):
                if bid_price < sell_limit_price or sell_room <= 0:
                    break
                available = max(0, int(depth.buy_orders[bid_price]))
                qty = min(available, sell_room)
                if qty > 0:
                    self._append_order(orders, symbol, bid_price, -qty)
                    position -= qty
                    sold += qty
                    sell_room -= qty

        return orders, position, bought, sold

    def _cross_toward_target(
        self,
        symbol: str,
        depth: OrderDepth,
        position: int,
        target: int,
        fair_value: float,
        max_step: int,
        cross_edge: float,
    ) -> tuple[list[Order], int, int, int]:
        best_bid, best_ask = self._best_bid_ask(depth)
        orders: list[Order] = []
        bought = 0
        sold = 0
        if target > position and best_ask is not None and best_ask <= fair_value + cross_edge:
            available = abs(int(depth.sell_orders.get(best_ask, 0)))
            qty = min(target - position, max_step, self._allowable_buy(symbol, position), available)
            if qty > 0:
                self._append_order(orders, symbol, best_ask, qty)
                position += qty
                bought = qty
        elif target < position and best_bid is not None and best_bid >= fair_value - cross_edge:
            available = max(0, int(depth.buy_orders.get(best_bid, 0)))
            qty = min(position - target, max_step, self._allowable_sell(symbol, position), available)
            if qty > 0:
                self._append_order(orders, symbol, best_bid, -qty)
                position -= qty
                sold = qty
        return orders, position, bought, sold

    def _core_step_target(self, position: int, target: int, frac: float, cap: int) -> int:
        gap = target - position
        if gap == 0:
            return target
        step = max(1, min(abs(gap), max(1, cap), int(round(abs(gap) * frac))))
        return position + self._sign(float(gap)) * step

    def _sweep_toward_target(
        self,
        symbol: str,
        depth: OrderDepth,
        position: int,
        target: int,
        fair_value: float,
        direct_edge: float,
        cap: int,
    ) -> tuple[list[Order], int, int, int]:
        if target > position:
            buy_cap = min(max(0, target - position), max(0, cap))
            return self._take_book(symbol, depth, position, fair_value + direct_edge, None, buy_cap=buy_cap)
        if target < position:
            sell_cap = min(max(0, position - target), max(0, cap))
            return self._take_book(symbol, depth, position, None, fair_value - direct_edge, sell_cap=sell_cap)
        return [], position, 0, 0

    def _passive_quotes(
        self,
        symbol: str,
        depth: OrderDepth,
        position: int,
        target: int,
        buy_ref: float,
        sell_ref: float,
        base_size: int,
        enable_bid: bool = True,
        enable_ask: bool = True,
    ) -> tuple[list[Order], int, int]:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return [], 0, 0

        spread = best_ask - best_bid
        inside_bid = best_bid + 1 if spread > 1 else best_bid
        inside_ask = best_ask - 1 if spread > 1 else best_ask

        buy_quote = min(inside_bid, int(math.floor(buy_ref)))
        sell_quote = max(inside_ask, int(math.ceil(sell_ref)))

        if buy_quote >= best_ask:
            buy_quote = best_bid
        if sell_quote <= best_bid:
            sell_quote = best_ask
        if buy_quote >= sell_quote:
            buy_quote = min(buy_quote, sell_quote - 1)

        limit = self.POSITION_LIMITS[symbol]
        soft_band = max(1.0, 0.55 * limit)
        residual = position - target
        buy_scale = self._clamp(1.0 - residual / soft_band, 0.0, 2.0)
        sell_scale = self._clamp(1.0 + residual / soft_band, 0.0, 2.0)

        buy_size = min(self._allowable_buy(symbol, position), int(round(base_size * buy_scale)))
        sell_size = min(self._allowable_sell(symbol, position), int(round(base_size * sell_scale)))

        if abs(residual) > 0.85 * limit:
            if residual > 0:
                buy_size = 0
            else:
                sell_size = 0

        if not enable_bid:
            buy_size = 0
        if not enable_ask:
            sell_size = 0

        orders: list[Order] = []
        if buy_size > 0:
            self._append_order(orders, symbol, buy_quote, buy_size)
        if sell_size > 0 and sell_quote > buy_quote:
            self._append_order(orders, symbol, sell_quote, -sell_size)
        return orders, buy_size, sell_size

    def _normal_cdf(self, x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    def _bs_call(self, spot: float, strike: int, t: float, sigma: float) -> float:
        intrinsic = max(0.0, spot - float(strike))
        if t <= 0.0 or sigma <= 1e-9:
            return intrinsic
        spot = max(1.0, spot)
        sigma = max(1e-6, sigma)
        root_t = math.sqrt(t)
        d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
        d2 = d1 - sigma * root_t
        return spot * self._normal_cdf(d1) - float(strike) * self._normal_cdf(d2)

    def _bs_delta(self, spot: float, strike: int, t: float, sigma: float) -> float:
        if t <= 0.0:
            return 1.0 if spot > strike else 0.0
        spot = max(1.0, spot)
        sigma = max(1e-6, sigma)
        root_t = math.sqrt(t)
        d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
        return self._normal_cdf(d1)

    def _implied_vol(self, price: float, spot: float, strike: int, t: float, fallback: float) -> float:
        if t <= 0.0:
            return fallback
        intrinsic = max(0.0, spot - float(strike))
        if price <= intrinsic + 1e-9:
            return fallback
        lo = 1e-4
        hi = 2.5
        for _ in range(35):
            mid = (lo + hi) / 2.0
            model = self._bs_call(spot, strike, t, mid)
            if model < price:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2.0

    def _start_tte_days(self, store: dict[str, Any]) -> float:
        day_idx = max(0, int(store.get("d", 0)))
        return self._clamp(8.0 - float(day_idx), 5.0, 8.0)

    def _cash_fair(self, product: str, mid: Optional[float], imbalance: float, ret_ema: float) -> float:
        anchor = self.ANCHORS[product]
        if mid is None:
            return anchor
        if product == self.HYDRO:
            pull = self._clamp(self.HYDRO_FAIR_PULL * (anchor - mid), -4.0, 4.0)
            signal = 0.15 * imbalance + 0.04 * ret_ema
            return mid + pull + signal
        pull = self._clamp(0.42 * (anchor - mid), -7.0, 7.0)
        signal = 1.85 * imbalance + 0.35 * ret_ema
        return mid + pull + signal

    def _round_target(self, value: float, cap: int) -> int:
        return int(round(self._clamp(value, -float(cap), float(cap))))

    def _signal_state(self, strength: float, weak: float, strong: float) -> int:
        if strength >= strong:
            return 2
        if strength >= weak:
            return 1
        return 0

    def _convex_signal(self, value: float, weak: float, strong: float) -> float:
        sign = 1.0 if value >= 0.0 else -1.0
        x = abs(value)
        if x <= weak:
            y = 0.40 * x
        elif x <= strong:
            y = 0.40 * weak + 1.05 * (x - weak)
        else:
            y = 0.40 * weak + 1.05 * (strong - weak) + 1.65 * (x - strong)
        return sign * y

    def _sign(self, value: float) -> int:
        if value > 0.0:
            return 1
        if value < 0.0:
            return -1
        return 0

    def _shrink_factor(self, timestamp: int) -> float:
        if timestamp >= 95000:
            return 0.30
        if timestamp >= 85000:
            return 0.55
        if timestamp >= 70000:
            return 0.75
        return 1.0

    def _counterparty_signal(
        self,
        symbol: str,
        trades: list[Any],
        store: dict[str, Any],
        key: str,
    ) -> float:
        prev = float(store.get(key, 0.0))
        priors = self.COUNTERPARTY_PRIORS.get(symbol)
        if not priors:
            return prev

        raw = 0.0
        for trade in trades:
            qty = abs(int(trade.quantity))
            if qty <= 0:
                continue
            buyer_score = float(priors.get(trade.buyer, 0.0))
            seller_score = float(priors.get(trade.seller, 0.0))
            raw += (buyer_score - seller_score) * qty

        normalized = self._clamp(raw / self.CP_QTY_SCALE[symbol], -self.CP_SIGNAL_CAP[symbol], self.CP_SIGNAL_CAP[symbol])
        decay = self.CP_DECAY[symbol]
        signal = decay * prev + (1.0 - decay) * normalized
        store[key] = signal
        return signal

    def _pair_event_signal(
        self,
        symbol: str,
        trades: list[Any],
        store: dict[str, Any],
        key: str,
    ) -> float:
        prev = float(store.get(key, 0.0))
        rules = self.PAIR_EVENT_RULES.get(symbol)
        if not rules:
            return prev

        raw = 0.0
        for trade in trades:
            qty = abs(int(trade.quantity))
            if qty <= 0:
                continue
            buyer = trade.buyer
            seller = trade.seller
            for rule in rules:
                if buyer != rule["buyer"] or seller != rule["seller"]:
                    continue
                max_qty = int(rule.get("max_qty", qty))
                if qty > max_qty and bool(rule.get("skip_above_max", False)):
                    continue
                effective_qty = min(qty, max_qty)
                if effective_qty <= 0:
                    continue
                raw += float(rule["score"]) * effective_qty
                break

        normalized = self._clamp(raw / self.PAIR_QTY_SCALE[symbol], -self.PAIR_SIGNAL_CAP[symbol], self.PAIR_SIGNAL_CAP[symbol])
        decay = self.PAIR_DECAY[symbol]
        signal = decay * prev + (1.0 - decay) * normalized
        store[key] = signal
        return signal

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)

        hydro_depth = state.order_depths.get(self.HYDRO)
        ve_depth = state.order_depths.get(self.VE)
        opt_depth = state.order_depths.get(self.VEV_4000)

        hydro_mid = self._mid_price(hydro_depth)
        ve_mid = self._mid_price(ve_depth)
        opt_mid = self._mid_price(opt_depth)

        if hydro_mid is not None and store.get("hm") is not None:
            hydro_ret = hydro_mid - float(store.get("hm", hydro_mid))
            store["hr"] = (1.0 - self.RET_ALPHA) * float(store.get("hr", 0.0)) + self.RET_ALPHA * hydro_ret
        if ve_mid is not None and store.get("vm") is not None:
            ve_ret = ve_mid - float(store.get("vm", ve_mid))
            store["vr"] = (1.0 - self.RET_ALPHA) * float(store.get("vr", 0.0)) + self.RET_ALPHA * ve_ret

        hydro_cp = self._counterparty_signal(self.HYDRO, state.market_trades.get(self.HYDRO, []), store, "hs")
        ve_cp = self._counterparty_signal(self.VE, state.market_trades.get(self.VE, []), store, "vs")
        opt_cp = self._counterparty_signal(self.VEV_4000, state.market_trades.get(self.VEV_4000, []), store, "os")
        hydro_pair = self._pair_event_signal(self.HYDRO, state.market_trades.get(self.HYDRO, []), store, "hp")
        ve_pair = self._pair_event_signal(self.VE, state.market_trades.get(self.VE, []), store, "vp")
        opt_pair = self._pair_event_signal(self.VEV_4000, state.market_trades.get(self.VEV_4000, []), store, "op")
        wing_signals: dict[str, float] = {}
        for symbol, key in self.WING_STORE_KEYS.items():
            wing_signals[symbol] = self._counterparty_signal(symbol, state.market_trades.get(symbol, []), store, key)
        hydro_flow = self._clamp(0.25 * hydro_cp + hydro_pair, -self.PAIR_SIGNAL_CAP[self.HYDRO], self.PAIR_SIGNAL_CAP[self.HYDRO])
        ve_flow = 0.20 * ve_cp
        opt_flow = opt_cp
        ve_fast_flow = self._clamp(0.15 * ve_cp + 0.95 * ve_pair, -self.PAIR_SIGNAL_CAP[self.VE], self.PAIR_SIGNAL_CAP[self.VE])
        opt_fast_flow = self._clamp(0.30 * opt_cp + 0.90 * opt_pair, -self.PAIR_SIGNAL_CAP[self.VEV_4000], self.PAIR_SIGNAL_CAP[self.VEV_4000])
        hydro_cp_exec = hydro_cp if (self.HYDRO_CP_FAIR_COEF > 0.0 or self.HYDRO_CP_TARGET_COEF > 0.0 or self.HYDRO_CP_QUOTE_SKEW > 0.0) else 0.0
        ve_cp_exec = ve_cp if (self.VE_CP_FAIR_COEF > 0.0 or self.VE_CP_TARGET_COEF > 0.0 or self.VE_CP_QUOTE_SKEW > 0.0) else 0.0

        hydro_imb = self._weighted_imbalance(hydro_depth)
        ve_imb = self._weighted_imbalance(ve_depth)
        hydro_fair = self._cash_fair(self.HYDRO, hydro_mid, hydro_imb, float(store.get("hr", 0.0))) + self.HYDRO_CP_FAIR_COEF * hydro_cp_exec + self.HYDRO_EVENT_FAIR_COEF * hydro_flow
        ve_fair = self._cash_fair(self.VE, ve_mid, ve_imb, float(store.get("vr", 0.0))) + self.VE_CP_FAIR_COEF * ve_cp_exec + self.VE_EVENT_FAIR_COEF * ve_flow + 0.10 * ve_fast_flow
        ve_late_reversion = 0.0
        ve_bear_memory = float(store.get("vb", 0.0))
        if ve_mid is not None:
            late_clock = self._clamp(
                (state.timestamp - self.VE_LATE_REVERSION_START)
                / max(1.0, float(self.VE_LATE_REVERSION_FULL - self.VE_LATE_REVERSION_START)),
                0.0,
                1.0,
            )
            anchor_rich = self._clamp((ve_mid - self.ANCHORS[self.VE] - 1.0) / 8.0, 0.0, 1.4)
            gap_rich = self._clamp((ve_mid - ve_fair - 0.5) / 4.5, 0.0, 1.4)
            flow_headwind = self._clamp(1.10 - max(0.0, ve_fast_flow) - 0.25 * max(0.0, ve_flow), 0.0, 1.25)
            ve_late_reversion = self._clamp(
                late_clock * (0.70 * anchor_rich + 0.55 * gap_rich) * flow_headwind,
                0.0,
                1.6,
            )
            ve_down_pulse = self._clamp((-float(store.get("vr", 0.0)) - 0.30) / 1.60, 0.0, 1.2)
            ve_bear_seed = ve_late_reversion
            if ve_bear_memory > 0.10 or ve_late_reversion > 0.20:
                ve_bear_seed += self.VE_BEAR_MEMORY_RET * ve_down_pulse
            if ve_bear_memory > 0.10:
                ve_drop_extension = self._clamp((self.ANCHORS[self.VE] - ve_mid + 5.0) / 10.0, 0.0, 1.0)
                ve_bear_seed += 0.35 * ve_drop_extension * ve_down_pulse
            ve_bear_memory = self._clamp(
                self.VE_BEAR_MEMORY_DECAY * ve_bear_memory
                + self.VE_BEAR_MEMORY_GAIN * ve_bear_seed
                - self.VE_BEAR_MEMORY_RELIEF * max(0.0, ve_fast_flow),
                0.0,
                self.VE_BEAR_MEMORY_CAP,
            )
            ve_bear_memory = max(0.45 * ve_late_reversion, ve_bear_memory)
            store["vb"] = ve_bear_memory
            ve_late_reversion = max(ve_late_reversion, ve_bear_memory)
            ve_fair -= self.VE_LATE_REVERSION_FAIR * ve_late_reversion
        else:
            store["vb"] = ve_bear_memory

        start_tte_days = self._start_tte_days(store)
        t_now = max(0.0001, (start_tte_days - state.timestamp / 1_000_000.0) / 365.0)

        sigma_obs: list[float] = []
        if ve_mid is not None:
            prev_sigma = float(store.get("sv", self.STATIC_SIGMA))
            for strike in self.OPTION_STRIP:
                symbol = f"VEV_{strike}"
                depth = state.order_depths.get(symbol)
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                raw_iv = self._implied_vol(mid, ve_mid, strike, t_now, prev_sigma)
                base_iv = raw_iv - self.STRIKE_SIGMA_OFFSET.get(strike, 0.0)
                if 0.10 <= base_iv <= 0.60:
                    sigma_obs.append(base_iv)
        obs_sigma = float(store.get("sv", self.STATIC_SIGMA))
        if sigma_obs:
            sigma_obs.sort()
            obs_sigma = sigma_obs[len(sigma_obs) // 2]
        sigma_base = self._clamp(
            (1.0 - self.SIGMA_ALPHA) * float(store.get("sv", self.STATIC_SIGMA)) + self.SIGMA_ALPHA * obs_sigma,
            0.12,
            0.60,
        )
        store["sv"] = sigma_base

        fair_4000 = None
        delta_4000 = 0.0
        wing_fairs: dict[str, float] = {}
        wing_deltas: dict[str, float] = {}
        if ve_mid is not None:
            raw_4000 = self._bs_call(ve_mid, 4000, t_now, sigma_base)
            if opt_mid is not None:
                bias = (1.0 - self.BIAS_ALPHA) * float(store.get("b4", 0.0)) + self.BIAS_ALPHA * (opt_mid - raw_4000)
                store["b4"] = self._clamp(bias, -8.0, 8.0)
            fair_4000 = raw_4000 + 0.25 * float(store.get("b4", 0.0)) + self.OPT4000_CP_FAIR_COEF * opt_flow + 0.55 * opt_fast_flow
            delta_4000 = self._bs_delta(ve_mid, 4000, t_now, sigma_base)
            for symbol in self.WING_SYMBOLS:
                cfg = self.WING_CONFIG[symbol]
                strike = int(cfg["strike"])
                sigma = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.75)
                wing_fairs[symbol] = self._bs_call(ve_mid, strike, t_now, sigma)
                wing_deltas[symbol] = self._bs_delta(ve_mid, strike, t_now, sigma)

        shrink = self._shrink_factor(state.timestamp)
        delta_limit = self.DELTA_LIMIT * (0.72 + 0.28 * shrink)
        ve_anchor_sig = self._clamp((self.ANCHORS[self.VE] - ve_mid) / 14.0, -1.8, 1.8) if ve_mid is not None else 0.0
        ve_gap_sig = self._clamp((ve_fair - ve_mid) / 4.0, -1.8, 1.8) if ve_mid is not None else 0.0
        ve_alpha_strength = (
            0.95 * abs(ve_anchor_sig)
            + 0.75 * abs(ve_gap_sig)
            + 0.20 * abs(ve_flow)
            + 0.35 * abs(ve_fast_flow)
            + 0.45 * ve_late_reversion
        )
        allocation_mode = 0
        option_target_scale = 1.0
        ve_base_scale = 1.0
        ve_pair_scale = 1.0
        option_hedge_ratio = self.VE_OPTION_HEDGE_BAL

        result: dict[str, list[Order]] = {symbol: [] for symbol in self.ALL_PRODUCTS}

        hydro_position = int(state.position.get(self.HYDRO, 0))
        hydro_orders: list[Order] = []
        if hydro_depth is not None and hydro_mid is not None:
            hydro_micro = self._top_level_micro_dev(hydro_depth, hydro_mid)
            hydro_imb_l1 = self._top_level_imbalance(hydro_depth)
            hydro_imb_fast = self._clamp((hydro_imb_l1 - self.HYDRO_IMB_TRIGGER) / 0.30, 0.0, 1.4)
            hydro_exec_flow = self._clamp(hydro_flow + 0.45 * hydro_imb_fast, -self.PAIR_SIGNAL_CAP[self.HYDRO], self.PAIR_SIGNAL_CAP[self.HYDRO] + 0.6)
            hydro_anchor_dev = hydro_mid - self.ANCHORS[self.HYDRO]
            hydro_anchor_sig = self._clamp((self.ANCHORS[self.HYDRO] - hydro_mid) / 16.0, -1.6, 1.6)
            hydro_strength = abs(hydro_exec_flow) + 0.28 * max(0.0, hydro_anchor_sig * (1.0 if hydro_exec_flow >= 0.0 else -1.0))
            hydro_state = self._signal_state(hydro_strength, self.HYDRO_STATE_WEAK, self.HYDRO_STATE_STRONG)
            hydro_state_boost = [0.65, 1.00, 1.45][hydro_state]
            hydro_target_signal = self._convex_signal(hydro_exec_flow, self.HYDRO_STATE_WEAK, self.HYDRO_STATE_STRONG)
            hydro_target = self._round_target(
                self.HYDRO_EVENT_TARGET_COEF * hydro_target_signal * hydro_state_boost * shrink,
                int(round((self.HYDRO_EVENT_TARGET_CAP + 4 * hydro_state) * shrink)),
            )
            hydro_hold_active = hydro_position != 0 and hydro_position * hydro_exec_flow > 0 and abs(hydro_exec_flow) >= self.HYDRO_HOLD_FLOW
            hydro_release_mode = hydro_position != 0 and abs(hydro_exec_flow) <= self.HYDRO_RELEASE_FLOW and abs(hydro_anchor_sig) <= 0.22
            if hydro_hold_active:
                hydro_hold_floor = min(abs(hydro_position), max(2, int(round((8 + 4 * hydro_state) * shrink))))
                hydro_target = self._sign(hydro_position) * max(abs(hydro_target), hydro_hold_floor)
            elif hydro_release_mode:
                hydro_target = self._round_target(0.60 * hydro_target, max(0, int(round(0.35 * abs(hydro_position)))))
            hydro_fair = hydro_mid + self.HYDRO_FAIR_PULL * (self.ANCHORS[self.HYDRO] - hydro_mid) + self.HYDRO_MICRO_COEF * hydro_micro + 0.15 * hydro_imb_l1 + self.HYDRO_CP_FAIR_COEF * hydro_cp_exec + self.HYDRO_EVENT_FAIR_COEF * hydro_flow + self.HYDRO_IMB_FAST_EDGE * hydro_imb_fast

            buy_mult = 1.0
            sell_mult = 1.0
            buy_edge = self.CASH_QUOTE_EDGE[self.HYDRO]
            sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO]

            if hydro_anchor_dev <= -self.HYDRO_SKEW_THRESHOLD:
                buy_mult, sell_mult = 1.35, 0.70
                buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] - 0.5, self.CASH_QUOTE_EDGE[self.HYDRO] + 0.5
                if hydro_micro > 0:
                    buy_mult, sell_mult = 1.55, 0.55
                    buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] - 0.8, self.CASH_QUOTE_EDGE[self.HYDRO] + 0.8
            elif hydro_anchor_dev >= self.HYDRO_SKEW_THRESHOLD:
                buy_mult, sell_mult = 0.70, 1.35
                buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] + 0.5, self.CASH_QUOTE_EDGE[self.HYDRO] - 0.5
                if hydro_micro < 0:
                    buy_mult, sell_mult = 0.55, 1.55
                    buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] + 0.8, self.CASH_QUOTE_EDGE[self.HYDRO] - 0.8

            if hydro_exec_flow > 0.0:
                buy_mult *= 1.0 + 0.18 * abs(hydro_exec_flow)
                sell_mult *= max(0.35, 1.0 - 0.10 * abs(hydro_exec_flow))
            elif hydro_exec_flow < 0.0:
                sell_mult *= 1.0 + 0.18 * abs(hydro_exec_flow)
                buy_mult *= max(0.35, 1.0 - 0.10 * abs(hydro_exec_flow))
            buy_edge = max(1.8, buy_edge - self.HYDRO_EVENT_QUOTE_SKEW * max(0.0, hydro_exec_flow) - 0.30 * hydro_imb_fast)
            sell_edge = max(2.0, sell_edge + self.HYDRO_EVENT_QUOTE_SKEW * min(0.0, hydro_exec_flow))

            hydro_base_size = max(6, int(round(self.CASH_BASE_SIZE[self.HYDRO] * shrink * (0.90 + 0.20 * hydro_state_boost))))
            if hydro_position > self.HYDRO_INVENTORY_BAND:
                buy_mult = 0.0
                sell_mult = max(sell_mult, 1.3)
            elif hydro_position < -self.HYDRO_INVENTORY_BAND:
                sell_mult = 0.0
                buy_mult = max(buy_mult, 1.3)

            hydro_cross_threshold = 6 if hydro_release_mode else [14, 12, 8][hydro_state]
            hydro_cross_gate = 0.0 if hydro_release_mode else max(0.0, [0.55, 0.45, 0.35][hydro_state] - self.HYDRO_IMB_FAST_GATE * hydro_imb_fast)
            if abs(hydro_position - hydro_target) >= hydro_cross_threshold and (hydro_release_mode or abs(hydro_exec_flow) >= hydro_cross_gate):
                hydro_core_aggr = hydro_release_mode or (hydro_state >= 2 and abs(hydro_exec_flow) >= self.HYDRO_CORE_GATE)
                if hydro_core_aggr:
                    hydro_core_target = self._core_step_target(
                        hydro_position,
                        hydro_target,
                        self._clamp(self.HYDRO_CORE_FRAC + 0.04 * hydro_imb_fast, 0.25, 0.48),
                        max(4, int(round((self.HYDRO_CORE_CAP + 2 * hydro_state + 2 * hydro_imb_fast) * shrink))),
                    )
                    swept, hydro_position, _, _ = self._sweep_toward_target(
                        self.HYDRO,
                        hydro_depth,
                        hydro_position,
                        hydro_core_target,
                        hydro_fair,
                        direct_edge=max(1.4, self.HYDRO_CORE_EDGE + 0.18 * hydro_imb_fast + 0.10 * hydro_state),
                        cap=max(4, int(round((self.HYDRO_CORE_CAP + 2 * hydro_state + 2 * hydro_imb_fast) * shrink))),
                    )
                    hydro_orders.extend(swept)
                crossed, hydro_position, _, _ = self._cross_toward_target(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    hydro_target,
                    hydro_fair,
                    max_step=max(6, int(round((self.HYDRO_EVENT_TAKE_STEP + 2 * hydro_state + self.HYDRO_IMB_FAST_STEP * hydro_imb_fast + (2 if hydro_release_mode else 0)) * shrink))),
                    cross_edge=max(1.2, self.CASH_CROSS_EDGE[self.HYDRO] + 0.20 * abs(hydro_exec_flow) + 0.12 * hydro_state - 0.12 * hydro_imb_fast - (0.10 if hydro_release_mode else 0.0)),
                )
                hydro_orders.extend(crossed)

            passive, _, _ = self._passive_quotes(
                self.HYDRO,
                hydro_depth,
                hydro_position,
                hydro_target,
                hydro_fair - buy_edge,
                hydro_fair + sell_edge,
                hydro_base_size,
                enable_bid=buy_mult > 0.0,
                enable_ask=sell_mult > 0.0,
            )

            if passive:
                scaled: list[Order] = []
                for order in passive:
                    if order.quantity > 0:
                        qty = min(self._allowable_buy(self.HYDRO, hydro_position), int(round(order.quantity * buy_mult)))
                        if qty > 0:
                            scaled.append(Order(order.symbol, order.price, qty))
                    else:
                        qty = min(self._allowable_sell(self.HYDRO, hydro_position), int(round((-order.quantity) * sell_mult)))
                        if qty > 0:
                            scaled.append(Order(order.symbol, order.price, -qty))
                hydro_orders.extend(scaled)
        result[self.HYDRO] = self._compress_orders(hydro_orders)

        ve_position = int(state.position.get(self.VE, 0))
        opt_position = int(state.position.get(self.VEV_4000, 0))
        projected_wing_positions = {symbol: int(state.position.get(symbol, 0)) for symbol in self.WING_SYMBOLS}
        current_net_delta = float(ve_position) + opt_position * delta_4000
        for symbol in self.WING_SYMBOLS:
            current_net_delta += projected_wing_positions[symbol] * wing_deltas.get(symbol, 0.0)

        opt_orders: list[Order] = []
        if opt_depth is not None and opt_mid is not None and fair_4000 is not None:
            spread_4000 = self._spread(opt_depth)
            opt_cap = max(20, int(round(self.OPTION4000_SOFT_CAP * shrink)))
            opt_gap_sig = self._clamp((fair_4000 - opt_mid) / max(7.0, 0.60 * max(1.0, spread_4000)), -1.8, 1.8)
            opt_exec_flow = self._clamp(0.75 * opt_flow + 0.60 * opt_fast_flow, -self.PAIR_SIGNAL_CAP[self.VEV_4000] - 0.4, self.PAIR_SIGNAL_CAP[self.VEV_4000] + 0.4)
            opt_alpha_strength = 1.00 * abs(opt_flow) + 0.70 * abs(opt_exec_flow) + 0.55 * abs(opt_gap_sig)
            if opt_alpha_strength > ve_alpha_strength + self.ALPHA_DOMINANCE_GAP:
                allocation_mode = -1
                option_target_scale = 1.18
                ve_base_scale = 0.96
                ve_pair_scale = 0.55
                option_hedge_ratio = self.VE_OPTION_HEDGE_OPT_DOM
            elif ve_alpha_strength > opt_alpha_strength + self.ALPHA_DOMINANCE_GAP:
                allocation_mode = 1
                option_target_scale = 0.82
                ve_base_scale = 1.10
                ve_pair_scale = 0.90
                option_hedge_ratio = self.VE_OPTION_HEDGE_VE_DOM
            else:
                allocation_mode = 0
                option_target_scale = 1.00
                ve_base_scale = 1.00
                ve_pair_scale = 1.00
                option_hedge_ratio = self.VE_OPTION_HEDGE_BAL

            opt_strength = max(abs(opt_exec_flow), abs(opt_gap_sig))
            opt_state = self._signal_state(opt_strength, self.OPT_STATE_WEAK, self.OPT_STATE_STRONG)
            opt_state_boost = [0.65, 1.00, 1.45][opt_state]
            desired_opt_target = self._round_target(
                self.OPT4000_CP_TARGET_COEF * self._convex_signal(opt_flow, self.OPT_STATE_WEAK, self.OPT_STATE_STRONG) * opt_state_boost * option_target_scale * shrink,
                int(round((self.OPT4000_CP_TARGET_CAP + 10 * opt_state) * shrink)),
            )
            opt_hold_active = opt_position != 0 and opt_position * opt_exec_flow > 0 and abs(opt_exec_flow) >= self.OPT_HOLD_FLOW
            if opt_position != 0 and opt_position * opt_fast_flow > 0 and abs(opt_fast_flow) >= self.OPT_FAST_PAIR_HOLD:
                opt_hold_active = True
            opt_release_mode = opt_position != 0 and abs(opt_exec_flow) <= self.OPT_RELEASE_FLOW and abs(opt_fast_flow) <= self.OPT_RELEASE_FLOW and abs(opt_gap_sig) <= self.OPT_RELEASE_GAP
            if state.timestamp >= 94000:
                late_scale = 0.65 if (allocation_mode == -1 and opt_hold_active) else 0.50
                desired_opt_target = self._round_target(late_scale * desired_opt_target, int(round(0.6 * self.OPT4000_CP_TARGET_CAP * shrink)))
            if opt_hold_active:
                opt_hold_floor = min(abs(opt_position), max(4, int(round((14 + 8 * opt_state_boost) * shrink))))
                desired_opt_target = self._sign(opt_position) * max(abs(desired_opt_target), opt_hold_floor)
            elif opt_release_mode:
                desired_opt_target = self._round_target(0.35 * desired_opt_target, max(0, int(round(0.20 * abs(opt_position)))))

            delta_pressure = self._clamp(current_net_delta / max(1.0, delta_limit), -1.0, 1.0)
            inv_pressure = self._clamp(opt_position / max(1.0, float(opt_cap)), -1.5, 1.5)
            center = fair_4000 + self.OPT4000_CP_CENTER_COEF * opt_flow + self.OPT_FAST_PAIR_CENTER * opt_fast_flow + 0.80 * opt_gap_sig - 2.8 * inv_pressure - 3.5 * delta_pressure
            edge = self.OPTION4000_EDGE + 0.10 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD) - self.OPT4000_CP_EDGE_RELIEF * min(1.2, abs(opt_flow)) - self.OPT_FAST_PAIR_EDGE_RELIEF * min(1.3, abs(opt_fast_flow)) - 0.18 * opt_state
            edge = max(3.2, edge)

            buy_ref = center - edge
            sell_ref = center + edge
            base_size = max(4, int(round(self.OPTION4000_BASE_SIZE * shrink * (0.90 + 0.18 * opt_state_boost))))

            buy_room_delta = max(0, int((delta_limit - current_net_delta) / max(0.05, delta_4000)))
            sell_room_delta = max(0, int((delta_limit + current_net_delta) / max(0.05, delta_4000)))

            opt_cross_gate = 0.0 if opt_release_mode else max(0.0, [0.60, 0.45, 0.30][opt_state] - (0.12 if abs(opt_fast_flow) >= self.OPT_FAST_PAIR_GATE else 0.0))
            if abs(opt_position - desired_opt_target) >= max(5, base_size // 2) and (opt_release_mode or abs(opt_exec_flow) >= opt_cross_gate or abs(opt_gap_sig) >= 0.55):
                opt_core_aggr = opt_release_mode or (opt_state >= 2 and abs(opt_exec_flow) >= self.OPT_CORE_GATE and abs(opt_gap_sig) >= 0.70)
                if opt_core_aggr:
                    opt_core_target = self._core_step_target(
                        opt_position,
                        desired_opt_target,
                        self._clamp(self.OPT_CORE_FRAC + 0.04 * abs(opt_gap_sig) + 0.03 * abs(opt_fast_flow), 0.18, 0.40),
                        max(4, int(round((self.OPT_CORE_CAP + 2 * opt_state + 2 * abs(opt_fast_flow)) * shrink))),
                    )
                    swept, opt_position_after, bought, sold = self._sweep_toward_target(
                        self.VEV_4000,
                        opt_depth,
                        opt_position,
                        opt_core_target,
                        fair_4000,
                        direct_edge=max(1.8, self.OPT_CORE_EDGE + 0.10 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD) + 0.10 * opt_state),
                        cap=max(4, int(round((self.OPT_CORE_CAP + 2 * opt_state + 2 * abs(opt_fast_flow)) * shrink))),
                    )
                    if swept:
                        opt_orders.extend(swept)
                        opt_position = opt_position_after
                        current_net_delta += (bought - sold) * delta_4000
                        buy_room_delta = max(0, int((delta_limit - current_net_delta) / max(0.05, delta_4000)))
                        sell_room_delta = max(0, int((delta_limit + current_net_delta) / max(0.05, delta_4000)))
                crossed, opt_position_after, bought, sold = self._cross_toward_target(
                    self.VEV_4000,
                    opt_depth,
                    opt_position,
                    desired_opt_target,
                    fair_4000,
                    max_step=max(4, int(round((self.OPT4000_CP_CROSS_STEP + 2 * opt_state + (self.OPT_FAST_PAIR_STEP_BONUS if abs(opt_fast_flow) >= self.OPT_FAST_PAIR_GATE else 0) + (2 if opt_release_mode else 0)) * shrink))),
                    cross_edge=max(1.8, 2.5 + 0.25 * abs(opt_flow) + 0.12 * opt_state - 0.12 * min(1.5, abs(opt_fast_flow)) - (0.10 if opt_release_mode else 0.0)),
                )
                if crossed:
                    opt_orders.extend(crossed)
                    opt_position = opt_position_after
                    current_net_delta += (bought - sold) * delta_4000
                    buy_room_delta = max(0, int((delta_limit - current_net_delta) / max(0.05, delta_4000)))
                    sell_room_delta = max(0, int((delta_limit + current_net_delta) / max(0.05, delta_4000)))

            enable_bid = spread_4000 >= self.OPTION4000_MIN_SPREAD and opt_position < opt_cap and current_net_delta < delta_limit - 5.0
            enable_ask = spread_4000 >= self.OPTION4000_MIN_SPREAD and opt_position > -opt_cap and current_net_delta > -delta_limit + 5.0

            passive, _, _ = self._passive_quotes(
                self.VEV_4000,
                opt_depth,
                opt_position,
                desired_opt_target,
                buy_ref,
                sell_ref,
                base_size,
                enable_bid=enable_bid,
                enable_ask=enable_ask,
            )

            used_buy = 0
            used_sell = 0
            filtered: list[Order] = []
            for order in passive:
                if order.quantity > 0:
                    qty_cap = min(self._allowable_buy(self.VEV_4000, opt_position), buy_room_delta - used_buy, opt_cap - opt_position)
                    qty = min(order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, qty))
                        used_buy += qty
                else:
                    qty_cap = min(self._allowable_sell(self.VEV_4000, opt_position), sell_room_delta - used_sell, opt_cap + opt_position)
                    qty = min(-order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, -qty))
                        used_sell += qty
            if filtered:
                opt_orders.extend(filtered)
                opt_position += used_buy - used_sell
                current_net_delta += (used_buy - used_sell) * delta_4000

            if state.timestamp >= 95000 and abs(opt_position) > max(8, opt_cap // 3):
                late_target = 0
                if allocation_mode == -1 and opt_hold_active:
                    late_target = self._round_target(0.40 * desired_opt_target, int(round(0.45 * opt_cap)))
                elif allocation_mode == 0 and not opt_release_mode and abs(opt_exec_flow) >= 0.55:
                    late_target = self._round_target(0.22 * desired_opt_target, int(round(0.30 * opt_cap)))
                cross_edge = 3.0 + 0.15 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
                crossed, opt_position_after, bought, sold = self._cross_toward_target(
                    self.VEV_4000,
                    opt_depth,
                    opt_position,
                    late_target,
                    fair_4000,
                    max_step=max(4, base_size),
                    cross_edge=cross_edge,
                )
                if crossed:
                    opt_orders = crossed + opt_orders
                    opt_position = opt_position_after
                    current_net_delta += (bought - sold) * delta_4000
        result[self.VEV_4000] = self._compress_orders(opt_orders)

        for symbol in self.WING_SYMBOLS:
            wing_orders: list[Order] = []
            depth = state.order_depths.get(symbol)
            fair = wing_fairs.get(symbol)
            delta = wing_deltas.get(symbol, 0.0)
            position = projected_wing_positions[symbol]
            if depth is None or fair is None or ve_mid is None:
                result[symbol] = []
                continue

            best_bid, best_ask = self._best_bid_ask(depth)
            mid = self._mid_price(depth)
            if best_bid is None or best_ask is None or mid is None:
                result[symbol] = []
                continue

            cfg = self.WING_CONFIG[symbol]
            cp = wing_signals.get(symbol, 0.0)
            effective_fair = fair + float(cfg["cp_fair"]) * cp
            cap = max(int(cfg["base_size"]), int(round(float(cfg["cap"]) * shrink)))
            if state.timestamp >= 94000:
                cap = min(cap, int(cfg["late_cap"]))

            mid_edge = effective_fair - mid
            target_signal = 0.0
            if mid_edge > float(cfg["mid_edge"]):
                target_signal += float(cfg["fair_target"]) * (mid_edge - float(cfg["mid_edge"]))
            if cp > 0.0:
                target_signal += float(cfg["cp_target"]) * cp
            if cp < -0.25:
                target_signal *= max(0.0, 1.0 + cp)

            target = int(round(self._clamp(target_signal, 0.0, float(cap))))
            if state.timestamp >= 97000:
                target = 0

            buy_edge = effective_fair - float(best_bid)
            if (
                delta > 0.0
                and position < target
                and buy_edge >= float(cfg["bid_edge"])
                and current_net_delta < delta_limit - float(cfg["delta_buffer"])
            ):
                buy_room_delta = max(0, int((delta_limit - current_net_delta) / max(0.03, delta)))
                qty = min(
                    target - position,
                    int(cfg["base_size"]),
                    self._allowable_buy(symbol, position),
                    buy_room_delta,
                )
                if qty > 0:
                    self._append_order(wing_orders, symbol, best_bid, qty)
                    position += qty
                    current_net_delta += qty * delta

            if position > target and float(best_ask) >= effective_fair + float(cfg["ask_edge"]):
                qty = min(
                    position - target,
                    int(cfg["base_size"]),
                    self._allowable_sell(symbol, position),
                )
                if qty > 0:
                    self._append_order(wing_orders, symbol, best_ask, -qty)
                    position -= qty
                    current_net_delta -= qty * delta

            if position > target and (state.timestamp >= 95500 or cp < -0.30):
                crossed, position_after, bought, sold = self._cross_toward_target(
                    symbol,
                    depth,
                    position,
                    target,
                    effective_fair,
                    max_step=int(cfg["cross_step"]),
                    cross_edge=0.80 + 0.25 * max(0.0, self._spread(depth) - 1.0) + 0.30 * max(0.0, -cp),
                )
                if crossed:
                    wing_orders = crossed + wing_orders
                    position = position_after
                    current_net_delta += (bought - sold) * delta

            projected_wing_positions[symbol] = position
            result[symbol] = self._compress_orders(wing_orders)

        projected_option_delta = current_net_delta - float(ve_position)

        ve_alpha_target = 0
        ve_release_mode = False
        if ve_mid is not None:
            base_target = self._round_target(
                (ve_fair - ve_mid) * self.CASH_TARGET_COEF[self.VE] * ve_base_scale * shrink,
                int(round(self.CASH_TARGET_CAP[self.VE] * shrink)),
            )
            late_target_bias = int(round(min(14.0, self.VE_LATE_REVERSION_TARGET * ve_late_reversion * shrink)))
            base_target -= late_target_bias
            cp_target = self._round_target(self.VE_CP_TARGET_COEF * ve_cp_exec * shrink, int(round(self.VE_CP_TARGET_CAP * shrink)))
            pair_target = self._round_target(self.VE_EVENT_TARGET_COEF * ve_flow * ve_pair_scale * shrink, int(round(self.VE_EVENT_TARGET_CAP * shrink)))
            ve_hold_active = ve_position != 0 and ve_position * ve_anchor_sig > 0 and abs(ve_anchor_sig) >= self.VE_HOLD_ANCHOR
            if ve_position != 0 and ve_position * ve_fast_flow > 0 and abs(ve_fast_flow) >= self.VE_FAST_PAIR_HOLD:
                ve_hold_active = True
            if ve_position < 0 and ve_late_reversion >= self.VE_LATE_REVERSION_HOLD:
                ve_hold_active = True
            ve_release_mode = ve_position != 0 and abs(ve_anchor_sig) <= self.VE_RELEASE_ANCHOR and abs(ve_flow) <= self.VE_RELEASE_FLOW and abs(ve_fast_flow) <= self.VE_RELEASE_FLOW
            if ve_position <= 0 and ve_late_reversion >= 0.25:
                ve_release_mode = False
            if ve_hold_active:
                ve_hold_floor = min(abs(ve_position), max(6, int(round((18 + 8 * min(1.5, abs(ve_anchor_sig))) * shrink))))
                base_target = self._sign(ve_position) * max(abs(base_target), ve_hold_floor)
            elif ve_release_mode:
                base_target = self._round_target(0.35 * base_target, max(0, int(round(0.20 * abs(ve_position)))))
            ve_alpha_target = base_target + cp_target + pair_target
        hedge_delta = int(round(option_hedge_ratio * projected_option_delta))
        ve_target = int(self._clamp(ve_alpha_target - hedge_delta, -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE]))

        ve_orders: list[Order] = []
        if ve_depth is not None and ve_mid is not None:
            ve_fast_aggr = abs(ve_fast_flow) >= self.VE_FAST_PAIR_GATE or ve_late_reversion >= self.VE_BEAR_MEMORY_GATE
            ve_exec_cross_threshold = 8 if ve_fast_aggr else (10 if ve_release_mode else 14)
            ve_exec_time_gate = 88000 if (ve_release_mode or ve_fast_aggr) else 90000
            if ve_late_reversion >= 0.55:
                ve_exec_time_gate = min(ve_exec_time_gate, 86000)
            if (
                abs(ve_position - ve_target) >= ve_exec_cross_threshold
                or state.timestamp >= ve_exec_time_gate
                or abs(ve_flow) >= 0.70
                or abs(ve_fast_flow) >= self.VE_FAST_PAIR_GATE
                or ve_late_reversion >= self.VE_LATE_REVERSION_GATE
                or abs(ve_anchor_sig) >= 1.05
            ):
                ve_core_aggr = ve_fast_aggr or abs(ve_flow) >= self.VE_CORE_GATE or abs(ve_anchor_sig) >= 1.20
                if ve_core_aggr:
                    ve_core_target = self._core_step_target(
                        ve_position,
                        ve_target,
                        self._clamp(
                            self.VE_CORE_FRAC + 0.05 * abs(ve_flow) + 0.04 * abs(ve_fast_flow) + 0.04 * ve_late_reversion,
                            0.30,
                            0.62,
                        ),
                        max(
                            6,
                            int(
                                round(
                                    (
                                        self.VE_CORE_CAP
                                        + 4 * abs(ve_flow)
                                        + 4 * abs(ve_fast_flow)
                                        + 4 * ve_late_reversion
                                    )
                                    * shrink
                                )
                            ),
                        ),
                    )
                    swept, ve_position, _, _ = self._sweep_toward_target(
                        self.VE,
                        ve_depth,
                        ve_position,
                        ve_core_target,
                        ve_fair,
                        direct_edge=max(0.60, self.VE_CORE_EDGE + 0.08 * abs(ve_flow) + 0.06 * ve_late_reversion),
                        cap=max(
                            6,
                            int(
                                round(
                                    (
                                        self.VE_CORE_CAP
                                        + 4 * abs(ve_flow)
                                        + 4 * abs(ve_fast_flow)
                                        + 4 * ve_late_reversion
                                    )
                                    * shrink
                                )
                            ),
                        ),
                    )
                    ve_orders.extend(swept)
                crossed, ve_position, _, _ = self._cross_toward_target(
                    self.VE,
                    ve_depth,
                    ve_position,
                    ve_target,
                    ve_fair,
                    max_step=max(
                        10,
                        int(
                            round(
                                (
                                    22
                                    + 8 * abs(ve_cp_exec)
                                    + 6 * abs(ve_flow)
                                    + self.VE_FAST_PAIR_STEP_BONUS * min(1.5, abs(ve_fast_flow))
                                    + self.VE_LATE_REVERSION_STEP_BONUS * min(1.5, ve_late_reversion)
                                    + (4 if ve_release_mode else 0)
                                )
                                * shrink
                            )
                        ),
                    ),
                    cross_edge=max(
                        0.50,
                        self.CASH_CROSS_EDGE[self.VE]
                        + 0.12 * abs(ve_cp_exec)
                        + 0.08 * abs(ve_flow)
                        - self.VE_FAST_PAIR_CROSS_RELIEF * min(1.5, abs(ve_fast_flow))
                        - self.VE_LATE_REVERSION_CROSS_RELIEF * min(1.5, ve_late_reversion)
                        - (0.08 if ve_release_mode else 0.0),
                    ),
                )
                ve_orders.extend(crossed)
            quote_shift = (
                self.VE_CP_QUOTE_SKEW * ve_cp_exec
                + self.VE_EVENT_QUOTE_SKEW * ve_flow
                + self.VE_FAST_PAIR_QUOTE_SKEW * ve_fast_flow
                - self.VE_LATE_REVERSION_QUOTE * ve_late_reversion
            )
            passive, _, _ = self._passive_quotes(
                self.VE,
                ve_depth,
                ve_position,
                ve_target,
                ve_fair - self.CASH_QUOTE_EDGE[self.VE] + quote_shift,
                ve_fair + self.CASH_QUOTE_EDGE[self.VE] + quote_shift,
                max(
                    6 if ve_release_mode else 8,
                    int(
                        round(
                            self.CASH_BASE_SIZE[self.VE]
                            * shrink
                            * (0.75 if ve_release_mode else 1.0)
                            * (1.0 + 0.12 * min(1.5, abs(ve_fast_flow)) + 0.10 * min(1.5, ve_late_reversion))
                        )
                    ),
                ),
            )
            ve_orders.extend(passive)
        result[self.VE] = self._compress_orders(ve_orders)

        store["t"] = int(state.timestamp)
        if hydro_mid is not None:
            store["hm"] = round(hydro_mid, 4)
        if ve_mid is not None:
            store["vm"] = round(ve_mid, 4)

        trader_data = self._save_store(store)
        conversions = 0

        logger.print(
            f"sig={sigma_base:.4f} hcp={hydro_cp:.2f}/{hydro_pair:.2f}/{hydro_flow:.2f} vcp={ve_cp:.2f}/{ve_pair:.2f}/{ve_fast_flow:.2f}/{ve_late_reversion:.2f} ocp={opt_cp:.2f}/{opt_pair:.2f}/{opt_fast_flow:.2f} "
            f"wcp={[round(wing_signals[s], 2) for s in self.WING_SYMBOLS]} mode={allocation_mode} hedge={option_hedge_ratio:.2f} "
            f"ve_mid={ve_mid if ve_mid is not None else 'na'} ve_fair={ve_fair:.2f} "
            f"ve_tgt={ve_target} v4000_fair={round(fair_4000, 2) if fair_4000 is not None else 'na'} "
            f"delta={projected_option_delta + ve_position:.1f} shrink={shrink:.2f}"
        )
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data
