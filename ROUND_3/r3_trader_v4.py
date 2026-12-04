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

    WORKING_LIMITS = {
        HYDRO: 48,
        VE: 120,
        "VEV_4000": 0,
        "VEV_4500": 0,
        "VEV_5000": 36,
        "VEV_5100": 42,
        "VEV_5200": 50,
        "VEV_5300": 36,
        "VEV_5400": 42,
        "VEV_5500": 34,
        "VEV_6000": 0,
        "VEV_6500": 0,
    }

    ANCHORS = {
        HYDRO: 10_000.0,
        VE: 5_250.0,
    }

    STATIC_SIGMA = 0.2420
    SIGMA_ALPHA = 0.18
    BIAS_ALPHA = 0.05
    RET_ALPHA = 0.35
    DELTA_LIMIT = 110.0
    OPTION_WARMUP_END = 1_200
    VE_ALPHA_WARMUP_END = 1_000
    VE_MAX_ALPHA_TARGET = 88
    VE_HEDGE_RATIO = 0.92
    VE_SAME_SIGN_DAMP = 0.85
    VE_IMBALANCE_TRIGGER = 0.15
    HYDRO_IMBALANCE_TRIGGER = 0.45
    HYDRO_MISPRICE_TO_CROSS = 2.2
    VE_MISPRICE_TO_CROSS = 1.00

    CASH_ADAPTIVE_ALPHA = {
        HYDRO: 0.020,
        VE: 0.035,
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
        5000: 0.18,
        5100: 0.20,
        5200: 0.28,
        5300: 0.80,
        5400: 1.20,
        5500: 1.55,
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
        5000: 5,
        5100: 6,
        5200: 8,
        5300: 8,
        5400: 10,
        5500: 8,
    }
    OPTION_TARGET_COEF = {
        5000: 5.0,
        5100: 6.0,
        5200: 7.0,
        5300: 9.0,
        5400: 11.0,
        5500: 10.0,
    }
    OPTION_TARGET_CAP = {
        5000: 22,
        5100: 26,
        5200: 32,
        5300: 28,
        5400: 32,
        5500: 24,
    }
    OPTION_TAKE_EDGE = {
        5000: 1.70,
        5100: 1.40,
        5200: 1.10,
        5300: 0.90,
        5400: 0.65,
        5500: 0.40,
    }
    OPTION_PASSIVE_EDGE = {
        5000: 1.80,
        5100: 1.45,
        5200: 1.10,
        5300: 0.85,
        5400: 0.60,
        5500: 0.42,
    }
    OPTION_LONG_BONUS = {
        5000: 0.00,
        5100: 0.00,
        5200: 0.00,
        5300: 0.00,
        5400: 0.00,
        5500: 0.00,
    }
    BID_FIRST_STRIKES = {5300, 5400, 5500}

    CASH_BASE_SIZE = {
        HYDRO: 5,
        VE: 16,
    }
    CASH_TAKE_EDGE = {
        HYDRO: 1.6,
        VE: 0.75,
    }
    CASH_QUOTE_EDGE = {
        HYDRO: 4.4,
        VE: 1.15,
    }
    CASH_TARGET_COEF = {
        HYDRO: 1.5,
        VE: 4.0,
    }
    CASH_TARGET_CAP = {
        HYDRO: 18,
        VE: 88,
    }
    CASH_PULL_COEF = {
        HYDRO: 0.34,
        VE: 0.42,
    }
    CASH_PULL_CAP = {
        HYDRO: 5.0,
        VE: 6.2,
    }
    CASH_IMBALANCE_COEF = {
        HYDRO: 0.08,
        VE: 1.85,
    }
    CASH_RET_COEF = {
        HYDRO: 0.16,
        VE: 0.18,
    }

    def _default_store(self) -> dict[str, Any]:
        return {
            "d": 0,
            "t": -1,
            "hm": None,
            "vm": None,
            "ha": None,
            "va": None,
            "hr": 0.0,
            "vr": 0.0,
            "sv": self.STATIC_SIGMA,
            "b": {str(strike): 0.0 for strike in self.ALL_STRIKES},
            "m": {str(strike): None for strike in self.ACTIVE_STRIKES},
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
            store.update({k: v for k, v in loaded.items() if k in store and k not in {"b", "m"}})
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
        return store

    def _save_store(self, store: dict[str, Any]) -> str:
        payload = {
            "d": int(store.get("d", 0)),
            "t": int(store.get("t", -1)),
            "hm": store.get("hm"),
            "vm": store.get("vm"),
            "ha": store.get("ha"),
            "va": store.get("va"),
            "hr": round(float(store.get("hr", 0.0)), 4),
            "vr": round(float(store.get("vr", 0.0)), 4),
            "sv": round(float(store.get("sv", self.STATIC_SIGMA)), 6),
            "b": {k: round(float(v), 4) for k, v in store.get("b", {}).items()},
            "m": {k: (None if v is None else round(float(v), 4)) for k, v in store.get("m", {}).items()},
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

    def _working_limit(self, symbol: str) -> int:
        return int(self.WORKING_LIMITS.get(symbol, self.POSITION_LIMITS[symbol]))

    def _allowable_buy(self, symbol: str, position: int) -> int:
        return max(0, self._working_limit(symbol) - position)

    def _allowable_sell(self, symbol: str, position: int) -> int:
        return max(0, self._working_limit(symbol) + position)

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

        limit = self._working_limit(symbol)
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

    def _blended_delta(self, strike: int, bs_delta: float) -> float:
        hist_delta = self.HIST_DELTA.get(strike, bs_delta)
        return self._clamp(0.65 * bs_delta + 0.35 * hist_delta, 0.0, 1.0)

    def _ve_alpha_target(
        self,
        ve_mid: Optional[float],
        ve_fair: float,
        ve_imbalance: float,
        ve_regime: float,
        projected_option_delta: float,
        timestamp: int,
    ) -> int:
        if ve_mid is None:
            return 0

        if timestamp < self.VE_ALPHA_WARMUP_END:
            return 0

        edge = ve_fair - ve_mid
        imbalance_edge = 0.0
        if abs(ve_imbalance) >= self.VE_IMBALANCE_TRIGGER:
            imbalance_edge = 0.35 * ve_imbalance

        alpha_signal = edge + imbalance_edge
        alpha_target = self._round_target(
            alpha_signal * self.CASH_TARGET_COEF[self.VE] * (1.0 - 0.40 * ve_regime),
            self.VE_MAX_ALPHA_TARGET,
        )

        hedge_target = -self.VE_HEDGE_RATIO * projected_option_delta
        if alpha_target * hedge_target > 0:
            alpha_target = int(round(alpha_target * self.VE_SAME_SIGN_DAMP))
        return alpha_target

    def _option_score(
        self,
        strike: int,
        fair_now: float,
        fair_end: float,
        mid: float,
        micro_signal: float,
    ) -> float:
        residual = fair_now - mid
        carry_penalty = max(0.0, mid - fair_end)
        if strike in self.RESPONSIVE_STRIKES:
            score = residual + 0.30 * micro_signal - 0.05 * carry_penalty
        else:
            score = 0.65 * residual + self.MICRO_SIGNAL_COEF[strike] * micro_signal - 0.02 * carry_penalty
        if abs(score) < (0.55 if strike in self.RESPONSIVE_STRIKES else 0.28):
            return 0.0
        return score

    def _round_target(self, value: float, cap: int) -> int:
        return int(round(self._clamp(value, -float(cap), float(cap))))

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)

        hydro_depth = state.order_depths.get(self.HYDRO)
        ve_depth = state.order_depths.get(self.VE)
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
        hydro_signal_imbalance = hydro_imbalance if abs(hydro_imbalance) >= self.HYDRO_IMBALANCE_TRIGGER else 0.0
        if abs(ve_imbalance) >= self.VE_IMBALANCE_TRIGGER:
            ve_signal_imbalance = ve_imbalance
        else:
            ve_signal_imbalance = 0.50 * ve_imbalance
        hydro_anchor_ema = self._adaptive_anchor(self.HYDRO, hydro_mid, store)
        ve_anchor_ema = self._adaptive_anchor(self.VE, ve_mid, store)
        hydro_regime = self._cash_regime(self.HYDRO, hydro_mid, hydro_ret_ema)
        ve_regime = self._cash_regime(self.VE, ve_mid, ve_ret_ema)
        hydro_anchor = (1.0 - hydro_regime) * self.ANCHORS[self.HYDRO] + hydro_regime * hydro_anchor_ema
        ve_anchor = (1.0 - 0.50 * ve_regime) * self.ANCHORS[self.VE] + 0.50 * ve_regime * ve_anchor_ema
        hydro_fair = self._cash_fair(
            self.HYDRO,
            hydro_mid,
            hydro_signal_imbalance,
            hydro_ret_ema,
            anchor_override=hydro_anchor,
            pull_scale=1.0 - 0.70 * hydro_regime,
            signal_scale=0.45 - 0.15 * hydro_regime,
        )
        ve_fair = self._cash_fair(
            self.VE,
            ve_mid,
            ve_signal_imbalance,
            ve_ret_ema,
            anchor_override=ve_anchor,
            pull_scale=1.0 - 0.20 * ve_regime,
            signal_scale=0.85 - 0.10 * ve_regime,
        )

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

        if ve_mid is not None:
            for strike in self.ACTIVE_STRIKES:
                depth = state.order_depths.get(self._option_symbol(strike))
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.70)
                raw_model = self._bs_call(ve_mid, strike, t_now, sigma_k)
                key = str(strike)
                old_bias = float(store["b"].get(key, 0.0))
                new_bias = (1.0 - self.BIAS_ALPHA) * old_bias + self.BIAS_ALPHA * (mid - raw_model)
                store["b"][key] = self._clamp(new_bias, -4.0, 4.0)

        option_delta_now = 0.0
        option_deltas: dict[int, float] = {}
        projected_positions: dict[str, int] = dict(state.position)
        if ve_mid is not None:
            for strike in self.ACTIVE_STRIKES:
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.70)
                bs_delta = self._bs_delta(ve_mid, strike, t_now, sigma_k)
                delta = self._blended_delta(strike, bs_delta)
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
            fair_now = self._bs_call(ve_mid, strike, t_now, sigma_k) + bias_adj
            fair_end = self._bs_call(max(1.0, ve_fair), strike, t_end, sigma_k) + bias_adj
            micro_signal = self._option_micro_signal(strike, mid, ve_mid, store)
            score = self._option_score(strike, fair_now, fair_end, mid, micro_signal)
            target = self._round_target(score * self.OPTION_TARGET_COEF[strike], self.OPTION_TARGET_CAP[strike])
            option_models[strike] = {
                "mid": mid,
                "fair_now": fair_now,
                "fair_end": fair_end,
                "score": score,
                "target": float(target),
                "delta": option_deltas.get(strike, 0.0),
                "micro_signal": micro_signal,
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

            if state.timestamp < self.OPTION_WARMUP_END:
                target = 0
                score = 0.0
                micro_signal = 0.0

            buy_room_delta = max(0, int((self.DELTA_LIMIT - (current_net_delta + pending_buy_delta)) / delta))
            sell_room_delta = max(0, int((self.DELTA_LIMIT + (current_net_delta - pending_sell_delta)) / delta))

            orders: list[Order] = []

            target_gap = target - position
            if target_gap > 0:
                buy_cap = min(target_gap, buy_room_delta)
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
                fair_now - self.OPTION_PASSIVE_EDGE[strike] + self.MICRO_QUOTE_SKEW[strike] * max(0.0, micro_signal),
                fair_end + 0.75,
            )
            passive_sell_ref = max(
                fair_now + self.OPTION_PASSIVE_EDGE[strike] - self.MICRO_QUOTE_SKEW[strike] * max(0.0, -micro_signal),
                fair_end + 0.25,
            )

            enable_bid = score > -0.25 or position < target
            if strike in self.BID_FIRST_STRIKES:
                enable_bid = enable_bid or position <= 0
            enable_ask = position > 0 or score < -0.35 or position > target
            if strike in self.RESPONSIVE_STRIKES and score == 0.0 and position == 0:
                enable_bid = False
                enable_ask = False

            base_size = self.OPTION_BASE_SIZE[strike]
            if target_gap > 0:
                base_size += min(4, max(0, target_gap) // 10)
            elif target_gap < 0:
                base_size += min(4, max(0, -target_gap) // 10)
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
                bs_delta = self._bs_delta(ve_mid, strike, t_now, sigma_k)
                delta = self._blended_delta(strike, bs_delta)
                projected_option_delta += delta * float(projected_positions.get(symbol, state.position.get(symbol, 0)))

        ve_alpha_target = self._ve_alpha_target(
            ve_mid,
            ve_fair,
            ve_imbalance,
            ve_regime,
            projected_option_delta,
            state.timestamp,
        )
        hedge_target = -self.VE_HEDGE_RATIO * projected_option_delta
        ve_target = int(
            self._clamp(
                hedge_target + ve_alpha_target,
                -float(self._working_limit(self.VE)),
                float(self._working_limit(self.VE)),
            )
        )

        hydro_orders: list[Order] = []
        hydro_position = int(state.position.get(self.HYDRO, 0))
        if hydro_depth is not None and hydro_mid is not None:
            hydro_target_scale = 1.0 - 0.80 * hydro_regime
            hydro_target = self._round_target(
                (hydro_fair - hydro_mid) * self.CASH_TARGET_COEF[self.HYDRO] * hydro_target_scale,
                self.CASH_TARGET_CAP[self.HYDRO],
            )
            if abs(hydro_signal_imbalance) == 0.0 and abs(hydro_fair - hydro_mid) < 1.4:
                hydro_target = 0
            long_adverse = (
                hydro_position > 0
                and hydro_mid < hydro_anchor - self.CASH_ADVERSE_DEV[self.HYDRO]
                and hydro_ret_ema < -self.CASH_ADVERSE_RET[self.HYDRO]
            )
            short_adverse = (
                hydro_position < 0
                and hydro_mid > hydro_anchor + self.CASH_ADVERSE_DEV[self.HYDRO]
                and hydro_ret_ema > self.CASH_ADVERSE_RET[self.HYDRO]
            )
            if long_adverse:
                hydro_target = min(hydro_target, 0)
            if short_adverse:
                hydro_target = max(hydro_target, 0)

            hydro_take_edge = self.CASH_TAKE_EDGE[self.HYDRO] + 0.60 * hydro_regime
            hydro_quote_edge = self.CASH_QUOTE_EDGE[self.HYDRO] + 0.90 * hydro_regime
            hydro_misprice = abs(hydro_fair - hydro_mid)
            if hydro_misprice > hydro_take_edge or long_adverse or short_adverse:
                taken, hydro_position, _, _ = self._take_book(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    hydro_fair - hydro_take_edge,
                    hydro_fair + hydro_take_edge,
                )
                hydro_orders.extend(taken)
            if hydro_misprice > self.HYDRO_MISPRICE_TO_CROSS or long_adverse or short_adverse:
                crossed, hydro_position, _, _ = self._cross_toward_target(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    hydro_target,
                    hydro_fair,
                    max_step=4 if hydro_regime > 0.45 else 6,
                    cross_edge=0.60 if hydro_regime > 0.45 else 0.90,
                )
                hydro_orders.extend(crossed)
            if long_adverse:
                escape, hydro_position, _, _ = self._take_book(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    None,
                    -10**9,
                    sell_cap=min(self.CASH_ESCAPE_SIZE[self.HYDRO], max(0, hydro_position)),
                )
                hydro_orders.extend(escape)
            elif short_adverse:
                escape, hydro_position, _, _ = self._take_book(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    10**9,
                    None,
                    buy_cap=min(self.CASH_ESCAPE_SIZE[self.HYDRO], max(0, -hydro_position)),
                )
                hydro_orders.extend(escape)
            passive, _, _ = self._passive_quotes(
                self.HYDRO,
                hydro_depth,
                hydro_position,
                hydro_target,
                hydro_fair - hydro_quote_edge,
                hydro_fair + hydro_quote_edge,
                max(2, int(round(self.CASH_BASE_SIZE[self.HYDRO] * (1.0 - 0.35 * hydro_regime)))),
                enable_bid=not long_adverse and hydro_fair >= hydro_mid - 4.0,
                enable_ask=not short_adverse and hydro_fair <= hydro_mid + 4.0,
            )
            hydro_orders.extend(passive)
        result[self.HYDRO] = self._compress_orders(hydro_orders)

        ve_orders: list[Order] = []
        if ve_depth is not None and ve_mid is not None:
            ve_take_edge = self.CASH_TAKE_EDGE[self.VE] + 0.30 * ve_regime
            ve_quote_edge = self.CASH_QUOTE_EDGE[self.VE] + 0.20 * ve_regime
            ve_misprice = abs(ve_fair - ve_mid)
            need_hedge_rebalance = abs(hedge_target - ve_position) >= 12
            if ve_misprice > ve_take_edge or need_hedge_rebalance:
                taken, ve_position, _, _ = self._take_book(
                    self.VE,
                    ve_depth,
                    ve_position,
                    ve_fair - ve_take_edge,
                    ve_fair + ve_take_edge,
                )
                ve_orders.extend(taken)
            if (
                abs(ve_target - ve_position) >= 8
                and (
                    ve_misprice > self.VE_MISPRICE_TO_CROSS
                    or abs(hedge_target) >= 18
                    or ve_target * ve_position < 0
                )
            ):
                crossed, ve_position, _, _ = self._cross_toward_target(
                    self.VE,
                    ve_depth,
                    ve_position,
                    ve_target,
                    ve_fair,
                    max_step=8 if state.timestamp < self.VE_ALPHA_WARMUP_END else 12,
                    cross_edge=0.70 if need_hedge_rebalance else 0.95,
                )
                ve_orders.extend(crossed)
            passive, _, _ = self._passive_quotes(
                self.VE,
                ve_depth,
                ve_position,
                ve_target,
                ve_fair - ve_quote_edge + 0.30 * max(0.0, ve_signal_imbalance),
                ve_fair + ve_quote_edge - 0.30 * max(0.0, -ve_signal_imbalance),
                self.CASH_BASE_SIZE[self.VE],
                enable_bid=ve_target >= ve_position - 12,
                enable_ask=ve_target <= ve_position + 12,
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
        trader_data = self._save_store(store)
        conversions = 0

        logger.print(
            f"sigma={sigma_base:.4f} ve_mid={ve_mid if ve_mid is not None else 'na'} "
            f"ve_fair={ve_fair:.2f} ve_target={ve_target} opt_delta={projected_option_delta:.1f}"
        )
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data
