import json
import math
from typing import Any, Optional

from datamodel import Order, OrderDepth, ProsperityEncoder, TradingState  # type: ignore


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

    ACTIVE_STRIKES = [5000, 5100, 5200, 5300, 5400, 5500]
    EXTRA_STRIKES = [4000, 4500, 6000, 6500]
    ALL_STRIKES = ACTIVE_STRIKES + EXTRA_STRIKES
    OPTION_PRIORITY = [5300, 5400, 5200, 5500, 5100, 5000]
    RESPONSIVE_STRIKES = {5000, 5100, 5200}
    STICKY_STRIKES = {5300, 5400, 5500}

    POSITION_LIMITS = {
        HYDRO: 200,
        VE: 200,
        "VEV_4000": 300,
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

    HYDRO_SIMPLE_ANCHOR = 9991.0
    HYDRO_SIMPLE_EMA_ALPHA = 0.18
    HYDRO_SIMPLE_TAKE_EDGE = 2.0
    HYDRO_SIMPLE_QUOTE_EDGE = 3.0
    HYDRO_SIMPLE_PASSIVE_SIZE = 24

    ANCHORS = {
        HYDRO: 10_000.0,
        VE: 5_250.0,
    }

    STATIC_SIGMA = 0.2420
    SIGMA_ALPHA = 0.18
    BIAS_ALPHA = 0.05
    RET_ALPHA = 0.35
    DELTA_LIMIT = 145.0
    OPTION_WARMUP_END = 500
    CASH_WARMUP_END = 2_500
    CASH_RAMP_END = 6_000
    VE_WARMUP_SCALE = 0.78
    VE_TAKE_BUFFER = 16
    VE_CATCHUP_STEP = 30
    VE_CATCHUP_EDGE = 1.10
    VE_LATE_PASSIVE_START = 96_500
    VE_LATE_TARGET_BAND = 24

    HYDRO_WARMUP_LIMIT = 160
    HYDRO_RAMP_LIMIT = 180
    HYDRO_LATE_PASSIVE_START = 96_000
    HYDRO_LATE_PASSIVE_SIZE = 16
    HYDRO_LATE_TRIM_START = 97_500
    HYDRO_LATE_TRIM_LIMIT = 180
    HYDRO_LATE_TRIM_SIZE = 8
    HYDRO_ADVERSE_TRIM_DEV = 6.0
    HYDRO_TREND_REGIME_THRESHOLD = 0.52
    HYDRO_TREND_RET_THRESHOLD = 0.85
    HYDRO_TREND_IMB_THRESHOLD = 0.12
    HYDRO_TREND_LIMIT = 120
    HYDRO_TREND_TARGET_CAP = 90
    HYDRO_TREND_TAKE_EDGE = 2.8
    HYDRO_TREND_QUOTE_EDGE = 5.6
    HYDRO_TREND_PASSIVE_SIZE = 10
    HYDRO_TREND_CROSS_STEP = 24

    VE_HEDGE_DEADBAND = 18.0
    VE_HEDGE_RATIO = 0.55
    VE_HEDGE_CAP = 110

    CASH_ADAPTIVE_ALPHA = {
        HYDRO: 0.025,
        VE: 0.040,
    }
    CASH_REGIME_SCALE = {
        HYDRO: 22.0,
        VE: 18.0,
    }
    CASH_ADVERSE_DEV = {
        HYDRO: 14.0,
        VE: 11.0,
    }
    CASH_ADVERSE_RET = {
        HYDRO: 1.20,
        VE: 1.00,
    }
    CASH_ESCAPE_SIZE = {
        HYDRO: 36,
        VE: 24,
    }

    HIST_DELTA = {
        5000: 0.6535,
        5100: 0.5773,
        5200: 0.4367,
        5300: 0.2727,
        5400: 0.1289,
        5500: 0.0549,
    }
    MICRO_SIGNAL_COEF = {
        5000: 0.30,
        5100: 0.35,
        5200: 0.45,
        5300: 0.95,
        5400: 1.35,
        5500: 1.75,
    }
    MICRO_SIGNAL_CAP = {
        5000: 1.20,
        5100: 1.20,
        5200: 1.00,
        5300: 0.90,
        5400: 0.75,
        5500: 0.60,
    }
    MICRO_TAKE_ADJUST = {
        5000: 0.20,
        5100: 0.20,
        5200: 0.22,
        5300: 0.28,
        5400: 0.30,
        5500: 0.25,
    }
    MICRO_QUOTE_SKEW = {
        5000: 0.18,
        5100: 0.20,
        5200: 0.22,
        5300: 0.38,
        5400: 0.42,
        5500: 0.36,
    }

    STRIKE_SIGMA_OFFSET = {
        5000: 0.0000,
        5100: -0.0030,
        5200: 0.0000,
        5300: 0.0025,
        5400: -0.0130,
        5500: 0.0065,
        4000: 0.0000,
        4500: 0.0000,
        6000: 0.0000,
        6500: 0.0000,
    }

    OPTION_BASE_SIZE = {
        5000: 2,
        5100: 4,
        5200: 12,
        5300: 4,
        5400: 10,
        5500: 3,
    }
    OPTION_TARGET_COEF = {
        5000: 8.0,
        5100: 12.0,
        5200: 12.0,
        5300: 19.0,
        5400: 15.0,
        5500: 12.0,
    }
    OPTION_TARGET_CAP = {
        5000: 24,
        5100: 36,
        5200: 100,
        5300: 54,
        5400: 80,
        5500: 30,
    }
    OPTION_TAKE_EDGE = {
        5000: 1.60,
        5100: 1.20,
        5200: 1.10,
        5300: 0.90,
        5400: 0.95,
        5500: 0.75,
    }
    OPTION_PASSIVE_EDGE = {
        5000: 1.65,
        5100: 1.20,
        5200: 1.05,
        5300: 0.80,
        5400: 0.75,
        5500: 0.60,
    }
    OPTION_LONG_BONUS = {
        5000: 0.00,
        5100: 0.00,
        5200: 0.01,
        5300: 0.08,
        5400: 0.00,
        5500: 0.00,
    }
    BID_FIRST_STRIKES = {5300}

    CASH_BASE_SIZE = {
        HYDRO: 6,
        VE: 24,
    }
    CASH_TAKE_EDGE = {
        HYDRO: 1.6,
        VE: 1.0,
    }
    CASH_QUOTE_EDGE = {
        HYDRO: 4.8,
        VE: 1.5,
    }
    CASH_TARGET_COEF = {
        HYDRO: 2.2,
        VE: 6.5,
    }
    CASH_TARGET_CAP = {
        HYDRO: 28,
        VE: 100,
    }
    CASH_PULL_COEF = {
        HYDRO: 0.42,
        VE: 0.48,
    }
    CASH_PULL_CAP = {
        HYDRO: 7.5,
        VE: 8.0,
    }
    CASH_IMBALANCE_COEF = {
        HYDRO: 0.20,
        VE: 2.35,
    }
    CASH_RET_COEF = {
        HYDRO: 0.55,
        VE: 0.35,
    }

    VE_DISLOC_COEF = 0.60
    VE_DISLOC_CAP = 2.40
    VE_GAP_COEF = 0.32
    VE_DQP_COEF = 0.030
    VE_WING_COEF = 0.12
    VE_IMB_EXTREME_BONUS = 0.85
    VE_FLOW_COEF_POS = 0.95
    VE_FLOW_COEF_NEG = 0.70
    VE_FLOW_CONFIRM_BONUS = 0.40

    HYDRO_GAP_COEF = 0.28
    HYDRO_DQP_COEF = 0.085
    HYDRO_IMB_EXTRA_COEF = 0.55

    OPTION_BOOK_IMB_COEF = {
        5000: 0.10,
        5100: 0.12,
        5200: 0.16,
        5300: 0.22,
        5400: 0.18,
        5500: 0.16,
    }
    OPTION_BOOK_GAP_COEF = {
        5000: 0.04,
        5100: 0.05,
        5200: 0.06,
        5300: 0.10,
        5400: 0.08,
        5500: 0.07,
    }
    OPTION_BOOK_DQP_COEF = {
        5000: 0.004,
        5100: 0.005,
        5200: 0.007,
        5300: 0.011,
        5400: 0.009,
        5500: 0.008,
    }
    OPTION_FLOW_WING_PENALTY = {
        5000: 0.02,
        5100: 0.03,
        5200: 0.05,
        5300: 0.08,
        5400: 0.11,
        5500: 0.13,
    }
    OPTION_BOOK_ALPHA_CAP = {
        5000: 0.35,
        5100: 0.40,
        5200: 0.45,
        5300: 0.60,
        5400: 0.50,
        5500: 0.45,
    }
    OPTION_EXTRA_QUOTE_SKEW = {
        5000: 0.06,
        5100: 0.08,
        5200: 0.10,
        5300: 0.16,
        5400: 0.13,
        5500: 0.11,
    }
    OPTION_SURFACE_RV_COEF = {
        5000: 1.20,
        5100: 1.00,
        5200: 0.85,
        5300: 0.95,
        5400: 1.05,
        5500: 0.90,
    }

    HYDRO_OPP_WINDOWS = ((0, 10_000, -1.10), (40_000, 50_000, 1.25))
    VE_OPP_WINDOWS = ((0, 10_000, -0.85), (50_000, 60_000, 0.95), (60_000, 70_000, -1.05))
    HYDRO_OPP_TARGET_COEF = 48.0
    HYDRO_OPP_TARGET_CAP = 70
    HYDRO_OPP_FAIR_COEF = 1.15
    VE_OPP_TARGET_COEF = 26.0
    VE_OPP_TARGET_CAP = 42
    VE_OPP_FAIR_COEF = 0.55

    def _default_store(self) -> dict[str, Any]:
        queue_symbols = [self.HYDRO, self.VE] + [self._option_symbol(strike) for strike in self.ALL_STRIKES]
        return {
            "d": 0,
            "t": -1,
            "he": None,
            "hm": None,
            "vm": None,
            "ha": None,
            "va": None,
            "hr": 0.0,
            "vr": 0.0,
            "sv": self.STATIC_SIGMA,
            "wf": 0.0,
            "hf": 0.0,
            "vf": 0.0,
            "oh": 0.0,
            "ov": 0.0,
            "b": {str(strike): 0.0 for strike in self.ALL_STRIKES},
            "m": {str(strike): None for strike in self.ACTIVE_STRIKES},
            "q": {symbol: [None, None] for symbol in queue_symbols},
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
            store.update({k: v for k, v in loaded.items() if k in store and k not in {"b", "m", "q"}})
            if isinstance(loaded.get("b"), dict):
                for strike in self.ALL_STRIKES:
                    key = str(strike)
                    try:
                        store["b"][key] = float(loaded["b"].get(key, store["b"][key]))
                    except Exception:
                        pass
            if isinstance(loaded.get("m"), dict):
                for strike in self.ACTIVE_STRIKES:
                    key = str(strike)
                    value = loaded["m"].get(key, store["m"][key])
                    try:
                        store["m"][key] = None if value is None else float(value)
                    except Exception:
                        pass
            if isinstance(loaded.get("q"), dict):
                for symbol in store["q"]:
                    value = loaded["q"].get(symbol, store["q"][symbol])
                    if isinstance(value, list) and len(value) == 2:
                        b1, a1 = value
                        try:
                            b1 = None if b1 is None else int(b1)
                        except Exception:
                            b1 = None
                        try:
                            a1 = None if a1 is None else int(a1)
                        except Exception:
                            a1 = None
                        store["q"][symbol] = [b1, a1]
        return store

    def _save_store(self, store: dict[str, Any]) -> str:
        payload = {
            "d": int(store.get("d", 0)),
            "t": int(store.get("t", -1)),
            "he": store.get("he"),
            "hm": store.get("hm"),
            "vm": store.get("vm"),
            "ha": store.get("ha"),
            "va": store.get("va"),
            "hr": round(float(store.get("hr", 0.0)), 4),
            "vr": round(float(store.get("vr", 0.0)), 4),
            "sv": round(float(store.get("sv", self.STATIC_SIGMA)), 6),
            "wf": round(float(store.get("wf", 0.0)), 4),
            "vf": round(float(store.get("vf", 0.0)), 4),
            "b": {k: round(float(v), 4) for k, v in store.get("b", {}).items()},
            "m": {k: (None if v is None else round(float(v), 4)) for k, v in store.get("m", {}).items()},
            "q": {k: v for k, v in store.get("q", {}).items()},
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
        weights = [1.0, 0.65, 0.40]
        bid_levels = sorted(depth.buy_orders.items(), reverse=True)[: len(weights)]
        ask_levels = sorted(depth.sell_orders.items())[: len(weights)]
        signed = 0.0
        total = 0.0
        for idx, (_, qty) in enumerate(bid_levels):
            weight = weights[idx]
            size = max(0, int(qty))
            signed += weight * size
            total += weight * size
        for idx, (_, qty) in enumerate(ask_levels):
            weight = weights[idx]
            size = abs(int(qty))
            signed -= weight * size
            total += weight * size
        if total <= 0:
            return 0.0
        return signed / total

    def _best_sizes(self, depth: Optional[OrderDepth]) -> tuple[int, int]:
        best_bid, best_ask = self._best_bid_ask(depth)
        bid_size = 0 if depth is None or best_bid is None else max(0, int(depth.buy_orders.get(best_bid, 0)))
        ask_size = 0 if depth is None or best_ask is None else abs(int(depth.sell_orders.get(best_ask, 0)))
        return bid_size, ask_size

    def _gap_asym(self, depth: Optional[OrderDepth]) -> float:
        if depth is None or not depth.buy_orders or not depth.sell_orders:
            return 0.0
        bid_prices = sorted(depth.buy_orders, reverse=True)
        ask_prices = sorted(depth.sell_orders)
        if len(bid_prices) < 2 or len(ask_prices) < 2:
            return 0.0
        return float((ask_prices[1] - ask_prices[0]) - (bid_prices[0] - bid_prices[1]))

    def _queue_pressure(self, symbol: str, depth: Optional[OrderDepth], store: dict[str, Any]) -> float:
        bid_size, ask_size = self._best_sizes(depth)
        prev_bid, prev_ask = store.get("q", {}).get(symbol, [None, None])
        if prev_bid is None or prev_ask is None:
            return 0.0
        return float((bid_size - int(prev_bid)) - (ask_size - int(prev_ask)))

    def _wing_flow_signal(self, state: TradingState, store: dict[str, Any]) -> float:
        prev = float(store.get("wf", 0.0))
        raw = 0.0
        for strike in (6000, 6500):
            symbol = self._option_symbol(strike)
            depth = state.order_depths.get(symbol)
            best_bid, best_ask = self._best_bid_ask(depth)
            if best_bid is None or best_ask is None:
                continue
            for trade in state.market_trades.get(symbol, []):
                qty = abs(int(trade.quantity))
                if trade.price <= best_bid:
                    raw -= qty
                elif trade.price >= best_ask:
                    raw += qty
        wing_flow = 0.82 * prev + 0.18 * raw
        store["wf"] = wing_flow
        return wing_flow

    def _trade_flow_signal(self, symbol: str, state: TradingState, store: dict[str, Any], key: str) -> float:
        prev = float(store.get(key, 0.0))
        depth = state.order_depths.get(symbol)
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            store[key] = 0.78 * prev
            return float(store[key])

        bid_size, ask_size = self._best_sizes(depth)
        denom = max(12.0, 0.6 * (bid_size + ask_size))
        raw = 0.0
        mid = (best_bid + best_ask) / 2.0
        for trade in state.market_trades.get(symbol, []):
            qty = abs(int(trade.quantity))
            if qty <= 0:
                continue
            if trade.price >= best_ask:
                raw += qty
            elif trade.price <= best_bid:
                raw -= qty
            elif trade.price > mid:
                raw += 0.35 * qty
            elif trade.price < mid:
                raw -= 0.35 * qty

        normalized = self._clamp(raw / denom, -4.0, 4.0)
        flow = 0.74 * prev + 0.26 * normalized
        store[key] = flow
        return flow

    def _option_book_alpha(self, strike: int, depth: Optional[OrderDepth], store: dict[str, Any]) -> float:
        imbalance = self._weighted_imbalance(depth)
        gap = self._clamp(self._gap_asym(depth), -2.0, 2.0)
        dqp = self._clamp(self._queue_pressure(self._option_symbol(strike), depth, store), -20.0, 20.0)
        alpha = (
            self.OPTION_BOOK_IMB_COEF[strike] * imbalance
            + self.OPTION_BOOK_GAP_COEF[strike] * gap
            + self.OPTION_BOOK_DQP_COEF[strike] * dqp
        )
        return self._clamp(alpha, -self.OPTION_BOOK_ALPHA_CAP[strike], self.OPTION_BOOK_ALPHA_CAP[strike])

    def _allowable_buy(self, symbol: str, position: int) -> int:
        return max(0, self.POSITION_LIMITS[symbol] - position)

    def _allowable_sell(self, symbol: str, position: int) -> int:
        return max(0, self.POSITION_LIMITS[symbol] + position)

    def _hydro_limit(self, timestamp: int) -> int:
        if timestamp < self.CASH_WARMUP_END:
            return self.HYDRO_WARMUP_LIMIT
        if timestamp < self.CASH_RAMP_END:
            return self.HYDRO_RAMP_LIMIT
        return self.POSITION_LIMITS[self.HYDRO]

    def _ve_alpha_scale(self, timestamp: int) -> float:
        if timestamp < self.CASH_WARMUP_END:
            return self.VE_WARMUP_SCALE
        if timestamp < self.CASH_RAMP_END:
            frac = (timestamp - self.CASH_WARMUP_END) / max(1.0, self.CASH_RAMP_END - self.CASH_WARMUP_END)
            return self.VE_WARMUP_SCALE + (1.0 - self.VE_WARMUP_SCALE) * frac
        return 1.0

    def _hydro_trend_signal(self, regime: float, ret_ema: float, imbalance: float, gap: float) -> float:
        raw = 1.25 * ret_ema + 2.10 * imbalance + 0.22 * gap
        if regime < self.HYDRO_TREND_REGIME_THRESHOLD:
            raw *= max(0.0, regime / max(self.HYDRO_TREND_REGIME_THRESHOLD, 1e-6))
        return self._clamp(raw, -3.0, 3.0)

    def _hydro_trend_target(self, regime: float, signal: float) -> int:
        strength = max(0.0, regime - self.HYDRO_TREND_REGIME_THRESHOLD) + 0.22 * max(0.0, abs(signal) - 0.7)
        raw = 85.0 * strength * (1.0 if signal > 0 else (-1.0 if signal < 0 else 0.0))
        return self._round_target(raw, self.HYDRO_TREND_TARGET_CAP)

    def _delta_hedge_target(self, option_delta: float) -> int:
        excess = abs(option_delta) - self.VE_HEDGE_DEADBAND
        if excess <= 0:
            return 0
        hedge = self.VE_HEDGE_RATIO * excess
        return self._round_target(-math.copysign(hedge, option_delta), self.VE_HEDGE_CAP)

    def _window_prior(self, timestamp: int, windows: tuple[tuple[int, int, float], ...]) -> float:
        prior = 0.0
        for start, end, value in windows:
            if start <= timestamp < end:
                span = max(1.0, float(end - start))
                center = 0.5 * (start + end)
                dist = abs(timestamp - center) / (0.5 * span)
                weight = max(0.35, 1.0 - 0.55 * dist)
                prior += value * weight
        return prior

    def _opponent_state(self, symbol: str, timestamp: int, flow: float, imbalance: float, dqp: float, store: dict[str, Any]) -> tuple[float, float]:
        if symbol == self.HYDRO:
            key = 'oh'
            prior = self._window_prior(timestamp, self.HYDRO_OPP_WINDOWS)
            raw = 0.80 * prior + 0.90 * flow + 0.70 * imbalance + 0.032 * dqp
            state = 0.74 * float(store.get(key, 0.0)) + 0.26 * self._clamp(raw, -2.6, 2.6)
            reversal = 0.0
            if abs(state) > 0.85:
                reversal = max(0.0, 0.70 - abs(flow))
                if state > 0:
                    reversal += max(0.0, (-imbalance) - 0.02) * 1.8 + max(0.0, (-dqp) - 4.0) / 18.0
                else:
                    reversal += max(0.0, imbalance - 0.02) * 1.8 + max(0.0, dqp - 4.0) / 18.0
        else:
            key = 'ov'
            prior = self._window_prior(timestamp, self.VE_OPP_WINDOWS)
            raw = 0.95 * prior + 0.45 * flow + 1.10 * imbalance + 0.040 * dqp
            state = 0.80 * float(store.get(key, 0.0)) + 0.20 * self._clamp(raw, -2.5, 2.5)
            reversal = 0.0
            if abs(state) > 0.70:
                reversal = max(0.0, 0.45 - abs(flow))
                if state > 0:
                    reversal += max(0.0, (-imbalance) - 0.01) * 2.0 + max(0.0, (-dqp) - 3.0) / 16.0
                else:
                    reversal += max(0.0, imbalance - 0.01) * 2.0 + max(0.0, dqp - 3.0) / 16.0
        state = self._clamp(state, -2.3, 2.3)
        reversal = self._clamp(reversal, 0.0, 1.4)
        store[key] = state
        return state, reversal

    def _compress_orders(self, orders: list[Order]) -> list[Order]:
        bucket: dict[tuple[str, int], int] = {}
        for order in orders:
            key = (order.symbol, int(order.price))
            bucket[key] = bucket.get(key, 0) + int(order.quantity)
        compressed: list[Order] = []
        for (symbol, price), qty in bucket.items():
            if qty != 0:
                compressed.append(Order(symbol, price, qty))
        compressed.sort(key=lambda order: (order.symbol, order.price, order.quantity))
        return compressed

    def _append_order(self, orders: list[Order], symbol: str, price: int, quantity: int) -> None:
        if quantity == 0:
            return
        orders.append(Order(symbol, int(price), int(quantity)))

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

        buy_quote = max(0, min(inside_bid, int(math.floor(buy_ref))))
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

        if not enable_bid or buy_ref < best_bid - 4:
            buy_size = 0
        if not enable_ask or sell_ref > best_ask + 8:
            sell_size = 0

        orders: list[Order] = []
        if buy_size > 0 and buy_quote >= 0:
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

    def _option_symbol(self, strike: int) -> str:
        return f"VEV_{strike}"

    def _simple_book(self, depth: Optional[OrderDepth]) -> dict[str, Optional[float]]:
        if depth is None:
            return {
                "depth": None,
                "best_bid": None,
                "best_ask": None,
                "mid": None,
                "micro": None,
                "spread": None,
                "imbalance": None,
                "micro_dev": None,
            }

        best_bid = max(depth.buy_orders) if depth.buy_orders else None
        best_ask = min(depth.sell_orders) if depth.sell_orders else None
        mid = None
        micro = None
        spread = None
        imbalance = None
        micro_dev = None

        if best_bid is not None and best_ask is not None:
            mid = (best_bid + best_ask) / 2.0
            spread = float(best_ask - best_bid)
            bid_size = abs(int(depth.buy_orders[best_bid]))
            ask_size = abs(int(depth.sell_orders[best_ask]))
            denom = bid_size + ask_size
            if denom > 0:
                micro = (best_ask * bid_size + best_bid * ask_size) / denom
                imbalance = (bid_size - ask_size) / denom
            else:
                micro = mid
                imbalance = 0.0
            micro_dev = micro - mid
        elif best_bid is not None:
            mid = float(best_bid)
            micro = float(best_bid)
        elif best_ask is not None:
            mid = float(best_ask)
            micro = float(best_ask)

        return {
            "depth": depth,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "mid": mid,
            "micro": micro,
            "spread": spread,
            "imbalance": imbalance,
            "micro_dev": micro_dev,
        }

    def _hydro_fair_simple(self, book: dict[str, Optional[float]], store: dict[str, Any]) -> float:
        micro = book["micro"] if book["micro"] is not None else book["mid"]
        if micro is None:
            micro = self.HYDRO_SIMPLE_ANCHOR
        prev = store.get("he")
        ema = micro if prev is None else self.HYDRO_SIMPLE_EMA_ALPHA * micro + (1.0 - self.HYDRO_SIMPLE_EMA_ALPHA) * float(prev)
        store["he"] = ema
        return 0.55 * ema + 0.45 * self.HYDRO_SIMPLE_ANCHOR

    def _inventory_capped_size(self, base_size: int, inventory_bias: int, limit: int) -> int:
        magnitude = abs(inventory_bias)
        if magnitude >= int(limit * 0.85):
            return 0
        if magnitude >= int(limit * 0.65):
            return max(2, base_size // 4)
        if magnitude >= int(limit * 0.45):
            return max(2, base_size // 2)
        return base_size

    def _trade_delta_one(
        self,
        product: str,
        fair: float,
        book: dict[str, Optional[float]],
        position: int,
        take_edge: float,
        quote_edge: float,
        passive_size: int,
        limit_override: Optional[int] = None,
        enable_bid: bool = True,
        enable_ask: bool = True,
    ) -> list[Order]:
        orders: list[Order] = []
        depth = book["depth"]
        if depth is None:
            return orders

        limit = limit_override if limit_override is not None else self.POSITION_LIMITS[product]
        buy_capacity = limit - position
        sell_capacity = limit + position

        if enable_bid:
            for ask, ask_volume in sorted(depth.sell_orders.items()):
                size = min(-int(ask_volume), buy_capacity)
                if size <= 0:
                    break
                if ask <= fair - take_edge:
                    orders.append(Order(product, ask, size))
                    buy_capacity -= size
                    position += size

        if enable_ask:
            for bid, bid_volume in sorted(depth.buy_orders.items(), reverse=True):
                size = min(int(bid_volume), sell_capacity)
                if size <= 0:
                    break
                if bid >= fair + take_edge:
                    orders.append(Order(product, bid, -size))
                    sell_capacity -= size
                    position -= size

        inventory_shift = (position / max(limit, 1)) * 4.0
        bid_quote = math.floor(fair - quote_edge - inventory_shift)
        ask_quote = math.ceil(fair + quote_edge - inventory_shift)

        best_bid = book["best_bid"]
        best_ask = book["best_ask"]
        if best_bid is not None:
            bid_quote = min(int(best_bid) + 1, bid_quote)
        if best_ask is not None:
            ask_quote = max(int(best_ask) - 1, ask_quote)

        if bid_quote < ask_quote:
            if enable_bid and buy_capacity > 0:
                size = min(buy_capacity, self._inventory_capped_size(passive_size, position, limit))
                if size > 0 and bid_quote > 0:
                    orders.append(Order(product, bid_quote, size))
            if enable_ask and sell_capacity > 0:
                size = min(sell_capacity, self._inventory_capped_size(passive_size, -position, limit))
                if size > 0:
                    orders.append(Order(product, ask_quote, -size))

        return self._compress_orders(orders)

    def _adaptive_anchor(self, product: str, mid: Optional[float], store: dict[str, Any]) -> float:
        key = "ha" if product == self.HYDRO else "va"
        prev = store.get(key)
        if mid is None:
            return self.ANCHORS[product] if prev is None else float(prev)
        alpha = self.CASH_ADAPTIVE_ALPHA[product]
        anchor = float(mid if prev is None else (1.0 - alpha) * float(prev) + alpha * mid)
        store[key] = anchor
        return anchor

    def _cash_regime(self, product: str, mid: Optional[float], ret_ema: float) -> float:
        if mid is None:
            return 0.0
        static_anchor = self.ANCHORS[product]
        trend_away = max(0.0, (mid - static_anchor) * ret_ema)
        stretched = max(0.0, abs(mid - static_anchor) - 6.0)
        scale = self.CASH_REGIME_SCALE[product]
        return self._clamp((trend_away + 0.40 * stretched) / scale, 0.0, 1.0)

    def _cash_fair(
        self,
        product: str,
        mid: Optional[float],
        imbalance: float,
        ret_ema: float,
        anchor_override: Optional[float] = None,
        pull_scale: float = 1.0,
        signal_scale: float = 1.0,
    ) -> float:
        anchor = self.ANCHORS[product] if anchor_override is None else anchor_override
        if mid is None:
            return anchor
        pull = self._clamp(
            pull_scale * self.CASH_PULL_COEF[product] * (anchor - mid),
            -self.CASH_PULL_CAP[product],
            self.CASH_PULL_CAP[product],
        )
        signal = signal_scale * (
            self.CASH_IMBALANCE_COEF[product] * imbalance + self.CASH_RET_COEF[product] * ret_ema
        )
        return mid + pull + signal

    def _option_micro_signal(self, strike: int, mid: float, ve_mid: Optional[float], store: dict[str, Any]) -> float:
        if ve_mid is None:
            return 0.0
        last_ve = store.get("vm")
        last_mid = store.get("m", {}).get(str(strike))
        if last_ve is None or last_mid is None:
            return 0.0

        spot_move = ve_mid - float(last_ve)
        if abs(spot_move) < 0.5:
            return 0.0

        opt_move = mid - float(last_mid)
        expected_move = self.HIST_DELTA[strike] * spot_move
        lag = expected_move - opt_move
        return self._clamp(lag, -self.MICRO_SIGNAL_CAP[strike], self.MICRO_SIGNAL_CAP[strike])

    def _round_target(self, value: float, cap: int) -> int:
        return int(round(self._clamp(value, -float(cap), float(cap))))

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)

        hydro_depth = state.order_depths.get(self.HYDRO)
        ve_depth = state.order_depths.get(self.VE)
        hydro_book = self._simple_book(hydro_depth)
        hydro_mid = self._mid_price(hydro_depth)
        ve_mid = self._mid_price(ve_depth)

        if hydro_mid is not None and store.get("hm") is not None:
            hydro_ret = hydro_mid - float(store.get("hm", hydro_mid))
            store["hr"] = (1.0 - self.RET_ALPHA) * float(store.get("hr", 0.0)) + self.RET_ALPHA * hydro_ret
        if ve_mid is not None and store.get("vm") is not None:
            ve_ret = ve_mid - float(store.get("vm", ve_mid))
            store["vr"] = (1.0 - self.RET_ALPHA) * float(store.get("vr", 0.0)) + self.RET_ALPHA * ve_ret

        hydro_ret_ema = float(store.get("hr", 0.0))
        ve_ret_ema = float(store.get("vr", 0.0))
        hydro_imbalance = self._weighted_imbalance(hydro_depth)
        ve_imbalance = self._weighted_imbalance(ve_depth)
        hydro_gap = self._clamp(self._gap_asym(hydro_depth), -3.0, 3.0)
        ve_gap = self._clamp(self._gap_asym(ve_depth), -3.0, 3.0)
        hydro_dqp = self._clamp(self._queue_pressure(self.HYDRO, hydro_depth, store), -40.0, 40.0)
        ve_dqp = self._clamp(self._queue_pressure(self.VE, ve_depth, store), -40.0, 40.0)
        hydro_anchor_ema = self._adaptive_anchor(self.HYDRO, hydro_mid, store)
        ve_anchor_ema = self._adaptive_anchor(self.VE, ve_mid, store)
        hydro_regime = self._cash_regime(self.HYDRO, hydro_mid, hydro_ret_ema)
        ve_regime = self._cash_regime(self.VE, ve_mid, ve_ret_ema)
        hydro_anchor = (1.0 - hydro_regime) * self.ANCHORS[self.HYDRO] + hydro_regime * hydro_anchor_ema
        ve_anchor = (1.0 - 0.50 * ve_regime) * self.ANCHORS[self.VE] + 0.50 * ve_regime * ve_anchor_ema

        wing_flow = self._wing_flow_signal(state, store)
        wing_bearish = self._clamp(-wing_flow / 18.0, 0.0, 2.5)
        hydro_trade_flow = self._trade_flow_signal(self.HYDRO, state, store, "hf")
        ve_trade_flow = self._trade_flow_signal(self.VE, state, store, "vf")
        hydro_opp_state, hydro_opp_reversal = self._opponent_state(self.HYDRO, state.timestamp, hydro_trade_flow, hydro_imbalance, hydro_dqp, store)
        ve_opp_state, ve_opp_reversal = self._opponent_state(self.VE, state.timestamp, ve_trade_flow, ve_imbalance, ve_dqp, store)

        disloc_4500 = 0.0
        depth_4500 = state.order_depths.get(self._option_symbol(4500))
        mid_4500 = self._mid_price(depth_4500)
        depth_4000 = state.order_depths.get(self._option_symbol(4000))
        mid_4000 = self._mid_price(depth_4000)
        if ve_mid is not None:
            if mid_4500 is not None:
                disloc_4500 += (mid_4500 + 4500.0 - ve_mid)
            if mid_4000 is not None:
                disloc_4500 = 0.75 * disloc_4500 + 0.25 * (mid_4000 + 4000.0 - ve_mid)
        disloc_4500 = self._clamp(disloc_4500, -4.0, 4.0)
        ve_disloc_adj = self._clamp(self.VE_DISLOC_COEF * disloc_4500, -self.VE_DISLOC_CAP, self.VE_DISLOC_CAP)
        ve_flow_alpha = (
            self.VE_FLOW_COEF_POS * max(0.0, ve_trade_flow)
            - self.VE_FLOW_COEF_NEG * max(0.0, -ve_trade_flow)
        )
        if ve_trade_flow > 0.85 and ve_imbalance > 0.08:
            ve_flow_alpha += self.VE_FLOW_CONFIRM_BONUS
        elif ve_trade_flow < -0.85 and ve_imbalance < -0.08:
            ve_flow_alpha -= 0.80 * self.VE_FLOW_CONFIRM_BONUS

        ve_book_alpha = self._clamp(
            self.VE_GAP_COEF * ve_gap + self.VE_DQP_COEF * ve_dqp + 0.55 * ve_imbalance + ve_flow_alpha,
            -2.4,
            2.8,
        )
        if ve_imbalance >= 0.20:
            ve_book_alpha += self.VE_IMB_EXTREME_BONUS
        elif ve_imbalance <= -0.20:
            ve_book_alpha -= 0.75 * self.VE_IMB_EXTREME_BONUS
        ve_book_alpha -= self.VE_WING_COEF * wing_bearish
        ve_book_alpha = self._clamp(ve_book_alpha, -3.2, 3.2)

        hydro_book_alpha = self._clamp(
            self.HYDRO_GAP_COEF * hydro_gap
            + self.HYDRO_DQP_COEF * hydro_dqp
            + self.HYDRO_IMB_EXTRA_COEF * hydro_imbalance,
            -7.0,
            7.0,
        )

        hydro_fair = self._cash_fair(
            self.HYDRO,
            hydro_mid,
            hydro_imbalance,
            hydro_ret_ema,
            anchor_override=hydro_anchor,
            pull_scale=1.0 - 0.85 * hydro_regime,
            signal_scale=1.0 - 0.25 * hydro_regime,
        ) + hydro_book_alpha
        ve_fair = self._cash_fair(
            self.VE,
            ve_mid,
            ve_imbalance,
            ve_ret_ema,
            anchor_override=ve_anchor,
            pull_scale=1.0 - 0.30 * ve_regime,
            signal_scale=1.0 - 0.10 * ve_regime,
        ) + ve_disloc_adj + ve_book_alpha
        ve_signal_spot = ve_mid if ve_mid is None else ve_mid + 0.75 * ve_disloc_adj + 0.35 * ve_book_alpha + 0.20 * ve_flow_alpha

        start_tte_days = self._start_tte_days(store)
        t_now = max(0.0001, (start_tte_days - state.timestamp / 1_000_000.0) / 365.0)
        t_end = max(0.0001, (start_tte_days - 1.0) / 365.0)

        sigma_obs: list[float] = []
        if ve_mid is not None:
            prev_sigma = float(store.get("sv", self.STATIC_SIGMA))
            for strike in (5200, 5300, 5400):
                depth = state.order_depths.get(self._option_symbol(strike))
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                raw_iv = self._implied_vol(mid, ve_mid, strike, t_now, prev_sigma)
                base_iv = raw_iv - self.STRIKE_SIGMA_OFFSET.get(strike, 0.0)
                if 0.10 <= base_iv <= 0.60:
                    sigma_obs.append(base_iv)
        if sigma_obs:
            sigma_obs.sort()
            obs_sigma = sigma_obs[len(sigma_obs) // 2]
        else:
            obs_sigma = float(store.get("sv", self.STATIC_SIGMA))
        sigma_base = self._clamp(
            (1.0 - self.SIGMA_ALPHA) * float(store.get("sv", self.STATIC_SIGMA)) + self.SIGMA_ALPHA * obs_sigma,
            0.12,
            0.60,
        )
        store["sv"] = sigma_base

        option_surface_residual: dict[int, float] = {strike: 0.0 for strike in self.ACTIVE_STRIKES}
        raw_option_residuals: dict[int, float] = {}
        if ve_mid is not None:
            for strike in self.ACTIVE_STRIKES:
                depth = state.order_depths.get(self._option_symbol(strike))
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.70)
                raw_model = self._bs_call(ve_signal_spot, strike, t_now, sigma_k)
                raw_residuals = mid - raw_model
                raw_option_residuals[strike] = raw_residuals
            if raw_option_residuals:
                center = sorted(raw_option_residuals.values())[len(raw_option_residuals) // 2]
                for strike, residual in raw_option_residuals.items():
                    option_surface_residual[strike] = self._clamp(residual - center, -6.0, 6.0)
            for strike in self.ACTIVE_STRIKES:
                residual = raw_option_residuals.get(strike)
                if residual is None:
                    continue
                key = str(strike)
                old_bias = float(store["b"].get(key, 0.0))
                new_bias = (1.0 - self.BIAS_ALPHA) * old_bias + self.BIAS_ALPHA * residual
                store["b"][key] = self._clamp(new_bias, -4.0, 4.0)

        option_delta_now = 0.0
        option_deltas: dict[int, float] = {}
        projected_positions: dict[str, int] = dict(state.position)
        if ve_mid is not None:
            for strike in self.ACTIVE_STRIKES:
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.70)
                delta = self._bs_delta(ve_mid, strike, t_now, sigma_k)
                option_deltas[strike] = delta
                option_delta_now += delta * float(state.position.get(self._option_symbol(strike), 0))
        current_net_delta = float(state.position.get(self.VE, 0)) + option_delta_now
        pending_buy_delta = 0.0
        pending_sell_delta = 0.0

        result: dict[str, list[Order]] = {}
        option_models: dict[int, dict[str, float]] = {}

        for strike in self.ACTIVE_STRIKES:
            symbol = self._option_symbol(strike)
            depth = state.order_depths.get(symbol)
            if depth is None or ve_mid is None:
                result[symbol] = []
                continue
            mid = self._mid_price(depth)
            if mid is None:
                result[symbol] = []
                continue

            sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.70)
            bias_adj = 0.60 * float(store["b"].get(str(strike), 0.0))
            own_book_alpha = self._option_book_alpha(strike, depth, store)
            wing_penalty = self.OPTION_FLOW_WING_PENALTY[strike] * wing_bearish
            signal_spot = max(1.0, ve_signal_spot - 0.15 * wing_penalty)
            fair_now = self._bs_call(signal_spot, strike, t_now, sigma_k) + bias_adj + own_book_alpha
            fair_end = self._bs_call(max(1.0, ve_fair - 0.10 * wing_penalty), strike, t_end, sigma_k) + bias_adj + 0.55 * own_book_alpha
            micro_signal = self._option_micro_signal(strike, mid, ve_mid, store)
            carry_penalty = max(0.0, mid - fair_end)
            surface_residual = option_surface_residual.get(strike, 0.0)
            score = (
                (fair_now - mid)
                - 0.03 * carry_penalty
                + self.OPTION_LONG_BONUS.get(strike, 0.0)
                + self.MICRO_SIGNAL_COEF[strike] * micro_signal
                + own_book_alpha
                - wing_penalty
                - self.OPTION_SURFACE_RV_COEF[strike] * surface_residual
            )
            if strike == 5300:
                score += 0.12 * own_book_alpha
            elif strike in (5400, 5500):
                score += 0.08 * own_book_alpha
            target = self._round_target(score * self.OPTION_TARGET_COEF[strike], self.OPTION_TARGET_CAP[strike])
            if strike in (5400, 5500):
                target = self._round_target(0.65 * target, self.OPTION_TARGET_CAP[strike])
            elif strike == 5000:
                target = self._round_target(0.85 * target, self.OPTION_TARGET_CAP[strike])
            option_models[strike] = {
                "mid": mid,
                "fair_now": fair_now,
                "fair_end": fair_end,
                "score": score,
                "target": float(target),
                "delta": option_deltas.get(strike, 0.0),
                "micro_signal": micro_signal,
                "book_alpha": own_book_alpha,
                "wing_penalty": wing_penalty,
                "surface_residual": surface_residual,
            }

        for strike in self.OPTION_PRIORITY:
            symbol = self._option_symbol(strike)
            depth = state.order_depths.get(symbol)
            model = option_models.get(strike)
            if depth is None or model is None:
                continue

            position = int(projected_positions.get(symbol, state.position.get(symbol, 0)))
            if state.timestamp < self.OPTION_WARMUP_END and position == 0:
                result[symbol] = []
                continue

            target = int(model["target"])
            fair_now = model["fair_now"]
            fair_end = model["fair_end"]
            delta = max(0.05, option_deltas.get(strike, 0.0))
            score = model["score"]
            micro_signal = model["micro_signal"]
            own_book_alpha = float(model.get("book_alpha", 0.0))
            wing_penalty = float(model.get("wing_penalty", 0.0))

            if state.timestamp < self.OPTION_WARMUP_END:
                target = 0
                score = 0.0
                micro_signal = 0.0
                own_book_alpha = 0.0
                wing_penalty = 0.0

            buy_room_delta = max(0, int((self.DELTA_LIMIT - (current_net_delta + pending_buy_delta)) / delta))
            sell_room_delta = max(0, int((self.DELTA_LIMIT + (current_net_delta - pending_sell_delta)) / delta))

            orders: list[Order] = []

            target_gap = target - position
            if target_gap > 0:
                buy_cap = min(target_gap, buy_room_delta)
                allow_take_buy = True
                if strike in (5400, 5500):
                    allow_take_buy = (
                        score > 0.55
                        or position < -12
                        or (micro_signal > 0.35 and own_book_alpha > 0.08 and target_gap >= 10)
                    )
                elif strike == 5000:
                    allow_take_buy = score > 0.35 or position < -10
                if allow_take_buy:
                    take_edge = max(
                        0.05,
                        self.OPTION_TAKE_EDGE[strike] - self.MICRO_TAKE_ADJUST[strike] * max(0.0, micro_signal),
                    )
                    take_limit = fair_now - take_edge
                    taken, position, bought, _ = self._take_book(symbol, depth, position, take_limit, None, buy_cap=buy_cap)
                    orders.extend(taken)
                    pending_buy_delta += bought * delta
            elif target_gap < 0:
                sell_cap = min(-target_gap, sell_room_delta)
                allow_take_sell = True
                if strike in (5400, 5500):
                    allow_take_sell = (
                        score < -0.45
                        or position > 12
                        or (micro_signal < -0.35 and own_book_alpha < -0.08 and target_gap <= -10)
                    )
                elif strike == 5000:
                    allow_take_sell = score < -0.30 or position > 10
                if allow_take_sell:
                    take_edge = max(
                        0.05,
                        self.OPTION_TAKE_EDGE[strike] - self.MICRO_TAKE_ADJUST[strike] * max(0.0, -micro_signal),
                    )
                    take_limit = fair_now + take_edge
                    taken, position, _, sold = self._take_book(symbol, depth, position, None, take_limit, sell_cap=sell_cap)
                    orders.extend(taken)
                    pending_sell_delta += sold * delta

            target_gap = target - position
            buy_room_delta = max(0, int((self.DELTA_LIMIT - (current_net_delta + pending_buy_delta)) / delta))
            sell_room_delta = max(0, int((self.DELTA_LIMIT + (current_net_delta - pending_sell_delta)) / delta))

            passive_buy_ref = min(
                fair_now
                - self.OPTION_PASSIVE_EDGE[strike]
                + self.MICRO_QUOTE_SKEW[strike] * max(0.0, micro_signal)
                + self.OPTION_EXTRA_QUOTE_SKEW[strike] * max(0.0, own_book_alpha),
                fair_end + 0.75,
            )
            passive_sell_ref = max(
                fair_now
                + self.OPTION_PASSIVE_EDGE[strike]
                - self.MICRO_QUOTE_SKEW[strike] * max(0.0, -micro_signal)
                - self.OPTION_EXTRA_QUOTE_SKEW[strike] * max(0.0, -own_book_alpha)
                + 0.35 * wing_penalty,
                fair_end + 0.25,
            )

            enable_bid = score > -0.25 or position < target
            if strike in self.BID_FIRST_STRIKES:
                enable_bid = enable_bid or position <= 0
            if wing_bearish > 1.25 and strike in (5300, 5400, 5500):
                enable_bid = enable_bid and position < max(0, target)
            enable_ask = position > 0 or score < -0.35 or position > target

            base_size = self.OPTION_BASE_SIZE[strike]
            if target_gap > 0:
                base_size += min(8, max(0, target_gap) // 20)
            elif target_gap < 0:
                base_size += min(8, max(0, -target_gap) // 20)
            if strike in self.STICKY_STRIKES and micro_signal > 0.20:
                base_size += 2
            if strike in self.RESPONSIVE_STRIKES and abs(micro_signal) > 0.80:
                base_size += 1

            passive, bid_size, ask_size = self._passive_quotes(
                symbol,
                depth,
                position,
                target,
                passive_buy_ref,
                passive_sell_ref,
                base_size,
                enable_bid=enable_bid and buy_room_delta > 0,
                enable_ask=enable_ask and sell_room_delta > 0,
            )

            filtered: list[Order] = []
            used_bid = 0
            used_ask = 0
            for order in passive:
                if order.quantity > 0:
                    qty_cap = min(buy_room_delta - used_bid, self._allowable_buy(symbol, position))
                    qty = min(order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, qty))
                        used_bid += qty
                else:
                    qty_cap = min(sell_room_delta - used_ask, self._allowable_sell(symbol, position))
                    qty = min(-order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, -qty))
                        used_ask += qty
            orders.extend(filtered)
            pending_buy_delta += used_bid * delta
            pending_sell_delta += used_ask * delta
            projected_positions[symbol] = position
            result[symbol] = self._compress_orders(orders)

        ve_position = int(state.position.get(self.VE, 0))
        projected_option_delta = 0.0
        if ve_mid is not None:
            for strike in self.ACTIVE_STRIKES:
                symbol = self._option_symbol(strike)
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.70)
                delta = self._bs_delta(ve_mid, strike, t_now, sigma_k)
                projected_option_delta += delta * float(projected_positions.get(symbol, state.position.get(symbol, 0)))

        ve_alpha_target = 0
        if ve_mid is not None:
            target_signal = (ve_fair - ve_mid) * self.CASH_TARGET_COEF[self.VE] * (1.0 - 0.25 * ve_regime)
            if wing_bearish > 1.0:
                target_signal -= 10.0 * wing_bearish
            target_signal += 5.5 * ve_flow_alpha
            target_signal += self.VE_OPP_TARGET_COEF * ve_opp_state * (1.0 - 0.55 * ve_opp_reversal) / max(self.CASH_TARGET_COEF[self.VE], 1e-6)
            ve_alpha_target = self._round_target(
                target_signal,
                self.CASH_TARGET_CAP[self.VE],
            )
            ve_alpha_target = int(round(ve_alpha_target * self._ve_alpha_scale(state.timestamp)))
        ve_hedge_target = self._delta_hedge_target(projected_option_delta)
        ve_target = int(self._clamp(ve_alpha_target + ve_hedge_target, -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE]))

        hydro_fair_simple = self._hydro_fair_simple(hydro_book, store)
        hydro_position = int(state.position.get(self.HYDRO, 0))
        hydro_orders: list[Order] = []
        if hydro_depth is not None and hydro_mid is not None:
            hydro_trend_signal = self._hydro_trend_signal(hydro_regime, hydro_ret_ema, hydro_imbalance, hydro_gap)
            hydro_trend_active = hydro_regime >= self.HYDRO_TREND_REGIME_THRESHOLD and (
                abs(hydro_ret_ema) >= self.HYDRO_TREND_RET_THRESHOLD or abs(hydro_imbalance) >= self.HYDRO_TREND_IMB_THRESHOLD
            )
            hydro_target = self._hydro_trend_target(hydro_regime, hydro_trend_signal) if hydro_trend_active else 0
            hydro_target += self._round_target(
                self.HYDRO_OPP_TARGET_COEF * hydro_opp_state * (1.0 - 0.45 * hydro_opp_reversal),
                self.HYDRO_OPP_TARGET_CAP,
            )
            hydro_target = int(self._clamp(hydro_target, -self.POSITION_LIMITS[self.HYDRO], self.POSITION_LIMITS[self.HYDRO]))
            hydro_trade_fair = 0.70 * hydro_fair_simple + 0.30 * hydro_fair + self.HYDRO_OPP_FAIR_COEF * hydro_opp_state
            if hydro_trend_active:
                hydro_trade_fair = 0.35 * hydro_fair_simple + 0.65 * hydro_fair + 0.80 * hydro_trend_signal + self.HYDRO_OPP_FAIR_COEF * hydro_opp_state
            if hydro_opp_reversal > 0.35:
                hydro_trade_fair -= 0.80 * hydro_opp_reversal * (1.0 if hydro_opp_state > 0 else (-1.0 if hydro_opp_state < 0 else 0.0))

            hydro_dev = hydro_mid - hydro_fair_simple
            if state.timestamp >= self.HYDRO_LATE_TRIM_START:
                if hydro_position > self.HYDRO_LATE_TRIM_LIMIT and hydro_dev <= -self.HYDRO_ADVERSE_TRIM_DEV:
                    trimmed, hydro_position, _, _ = self._take_book(
                        self.HYDRO,
                        hydro_depth,
                        hydro_position,
                        None,
                        -10**9,
                        sell_cap=min(hydro_position - self.HYDRO_LATE_TRIM_LIMIT, self.HYDRO_LATE_TRIM_SIZE),
                    )
                    hydro_orders.extend(trimmed)
                elif hydro_position < -self.HYDRO_LATE_TRIM_LIMIT and hydro_dev >= self.HYDRO_ADVERSE_TRIM_DEV:
                    trimmed, hydro_position, _, _ = self._take_book(
                        self.HYDRO,
                        hydro_depth,
                        hydro_position,
                        10**9,
                        None,
                        buy_cap=min((-hydro_position) - self.HYDRO_LATE_TRIM_LIMIT, self.HYDRO_LATE_TRIM_SIZE),
                    )
                    hydro_orders.extend(trimmed)

            if hydro_trend_active and abs(hydro_position - hydro_target) >= 24:
                crossed, hydro_position, _, _ = self._cross_toward_target(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    hydro_target,
                    hydro_trade_fair,
                    max_step=self.HYDRO_TREND_CROSS_STEP,
                    cross_edge=1.35 + 0.15 * max(0.0, abs(hydro_trend_signal) - 1.0),
                )
                hydro_orders.extend(crossed)

            hydro_limit = self._hydro_limit(state.timestamp)
            hydro_passive_size = self.HYDRO_SIMPLE_PASSIVE_SIZE
            hydro_take_edge = self.HYDRO_SIMPLE_TAKE_EDGE
            hydro_quote_edge = self.HYDRO_SIMPLE_QUOTE_EDGE
            if state.timestamp < self.CASH_RAMP_END:
                hydro_passive_size = max(20, hydro_passive_size - 4)
            elif state.timestamp >= self.HYDRO_LATE_PASSIVE_START:
                hydro_passive_size = self.HYDRO_LATE_PASSIVE_SIZE
            hydro_enable_bid = True
            hydro_enable_ask = True
            if hydro_trend_active:
                hydro_limit = min(hydro_limit, self.HYDRO_TREND_LIMIT)
                hydro_passive_size = min(hydro_passive_size, self.HYDRO_TREND_PASSIVE_SIZE)
                hydro_take_edge = self.HYDRO_TREND_TAKE_EDGE
                hydro_quote_edge = self.HYDRO_TREND_QUOTE_EDGE
                if hydro_trend_signal > 1.10:
                    hydro_enable_ask = hydro_position > hydro_target + 24
                elif hydro_trend_signal < -1.10:
                    hydro_enable_bid = hydro_position < hydro_target - 24
            if hydro_opp_state > 0.85 and hydro_opp_reversal < 0.45:
                hydro_enable_ask = hydro_enable_ask and hydro_position > hydro_target + 18
                hydro_quote_edge += 0.35
            elif hydro_opp_state < -0.85 and hydro_opp_reversal < 0.45:
                hydro_enable_bid = hydro_enable_bid and hydro_position < hydro_target - 18
                hydro_quote_edge += 0.35

            hydro_orders.extend(
                self._trade_delta_one(
                    product=self.HYDRO,
                    fair=hydro_trade_fair,
                    book=hydro_book,
                    position=hydro_position,
                    take_edge=hydro_take_edge,
                    quote_edge=hydro_quote_edge,
                    passive_size=hydro_passive_size,
                    limit_override=hydro_limit,
                    enable_bid=hydro_enable_bid,
                    enable_ask=hydro_enable_ask,
                )
            )
        result[self.HYDRO] = self._compress_orders(hydro_orders)

        ve_orders: list[Order] = []
        if ve_depth is not None and ve_mid is not None:
            ve_exec_fair = ve_fair + self.VE_OPP_FAIR_COEF * ve_opp_state
            if ve_opp_reversal > 0.30:
                ve_exec_fair -= 0.50 * ve_opp_reversal * (1.0 if ve_opp_state > 0 else (-1.0 if ve_opp_state < 0 else 0.0))
            ve_take_edge = self.CASH_TAKE_EDGE[self.VE] + 0.25 * wing_bearish
            take_buy_limit = ve_exec_fair - ve_take_edge
            take_sell_limit = ve_exec_fair + ve_take_edge
            if ve_disloc_adj > 1.0 and ve_imbalance > 0.15 and wing_bearish < 0.8:
                take_buy_limit += 0.75
            if ve_trade_flow > 0.90 and wing_bearish < 1.0:
                take_buy_limit += 0.55
            if ve_disloc_adj < -1.0 or wing_bearish > 1.3:
                take_sell_limit -= 0.50
            if ve_trade_flow < -0.90:
                take_sell_limit -= 0.45
            taken, ve_position, _, _ = self._take_book(
                self.VE,
                ve_depth,
                ve_position,
                take_buy_limit,
                take_sell_limit,
                buy_cap=max(0, (ve_target - ve_position) + self.VE_TAKE_BUFFER),
                sell_cap=max(0, (ve_position - ve_target) + self.VE_TAKE_BUFFER),
            )
            ve_orders.extend(taken)
            gap_to_target = abs(ve_target - ve_position)
            crossed, ve_position, _, _ = self._cross_toward_target(
                self.VE,
                ve_depth,
                ve_position,
                ve_target,
                ve_exec_fair,
                max_step=self.VE_CATCHUP_STEP
                if gap_to_target > 55
                else (34 if abs(ve_disloc_adj) > 1.1 or abs(ve_imbalance) > 0.18 or abs(ve_trade_flow) > 0.95 else 22),
                cross_edge=self.VE_CATCHUP_EDGE
                if gap_to_target > 45
                else (1.25 if (abs(ve_disloc_adj) > 1.0 or abs(ve_trade_flow) > 0.95) and wing_bearish < 1.0 else 0.85),
            )
            ve_orders.extend(crossed)
            passive_enable_bid = wing_bearish < 1.8 or ve_position < 0
            passive_enable_ask = True
            if state.timestamp >= self.VE_LATE_PASSIVE_START:
                if ve_position > ve_target + self.VE_LATE_TARGET_BAND:
                    passive_enable_bid = False
                elif ve_position < ve_target - self.VE_LATE_TARGET_BAND:
                    passive_enable_ask = False
            if ve_opp_state > 0.70 and ve_opp_reversal < 0.40:
                passive_enable_ask = passive_enable_ask and ve_position > ve_target + 12
            elif ve_opp_state < -0.70 and ve_opp_reversal < 0.40:
                passive_enable_bid = passive_enable_bid and ve_position < ve_target - 12
            passive, _, _ = self._passive_quotes(
                self.VE,
                ve_depth,
                ve_position,
                ve_target,
                ve_exec_fair - self.CASH_QUOTE_EDGE[self.VE] + 0.45 * max(0.0, ve_book_alpha) + 0.35 * max(0.0, ve_flow_alpha),
                ve_exec_fair + self.CASH_QUOTE_EDGE[self.VE] - 0.45 * max(0.0, -ve_book_alpha) - 0.22 * min(0.0, ve_flow_alpha) + 0.30 * wing_bearish,
                max(10, self.CASH_BASE_SIZE[self.VE] - (4 if state.timestamp < self.CASH_RAMP_END else 0) - (4 if state.timestamp >= self.VE_LATE_PASSIVE_START else 0))
                + (4 if abs(ve_disloc_adj) > 1.2 else 0)
                + (2 if abs(ve_trade_flow) > 1.0 else 0),
                enable_bid=passive_enable_bid,
                enable_ask=passive_enable_ask,
            )
            ve_orders.extend(passive)
        result[self.VE] = self._compress_orders(ve_orders)

        for strike in self.EXTRA_STRIKES:
            symbol = self._option_symbol(strike)
            result.setdefault(symbol, [])

        store["t"] = int(state.timestamp)
        if hydro_mid is not None:
            store["hm"] = round(hydro_mid, 4)
        if ve_mid is not None:
            store["vm"] = round(ve_mid, 4)
        for strike in self.ACTIVE_STRIKES:
            option_mid = option_models.get(strike, {}).get("mid")
            if option_mid is not None:
                store["m"][str(strike)] = round(float(option_mid), 4)
        for symbol, depth in state.order_depths.items():
            if symbol in store.get("q", {}):
                b1, a1 = self._best_sizes(depth)
                store["q"][symbol] = [int(b1), int(a1)]
        trader_data = self._save_store(store)
        conversions = 0

        logger.print(
            f"sigma={sigma_base:.4f} hydro_fair={hydro_fair_simple:.1f} ve_mid={ve_mid if ve_mid is not None else 'na'} "
            f"ve_fair={ve_fair:.2f} ve_target={ve_target} ve_hedge={ve_hedge_target} opt_delta={projected_option_delta:.1f} "
            f"d4500={disloc_4500:.2f} wing={wing_flow:.1f} hflow={hydro_trade_flow:.2f} vflow={ve_trade_flow:.2f} "
            f"hopp={hydro_opp_state:.2f}/{hydro_opp_reversal:.2f} vopp={ve_opp_state:.2f}/{ve_opp_reversal:.2f} hreg={hydro_regime:.2f}"
        )
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data
