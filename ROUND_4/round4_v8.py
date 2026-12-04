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
    WINGS = ["VEV_5200", "VEV_5300", "VEV_5400"]
    ALL_PRODUCTS = [
        HYDRO,
        VE,
        VEV_4000,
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

    POSITION_LIMITS = {symbol: 300 for symbol in ALL_PRODUCTS}
    POSITION_LIMITS[HYDRO] = 200
    POSITION_LIMITS[VE] = 200

    ANCHORS = {
        HYDRO: 10000.0,
        VE: 5250.0,
    }

    RET_ALPHA = 0.27
    SIGMA_ALPHA = 0.18
    BIAS_ALPHA = 0.06
    STATIC_SIGMA = 0.235

    HYDRO_PRIORS = {
        "Mark 14": 1.05,
        "Mark 38": -1.05,
    }
    HYDRO_CP_DECAY = 0.82
    HYDRO_CP_SCALE = 42.0
    HYDRO_CP_CAP = 2.4
    HYDRO_PAIR_RULES = [
        {"buyer": "Mark 14", "seller": "Mark 38", "score": 1.35},
        {"buyer": "Mark 38", "seller": "Mark 14", "score": -1.35},
    ]
    HYDRO_PAIR_DECAY = 0.80
    HYDRO_PAIR_SCALE = 8.0
    HYDRO_PAIR_CAP = 2.8

    VE_PRIORS = {
        "Mark 01": 1.00,
        "Mark 14": 0.80,
        "Mark 67": 0.35,
        "Mark 22": -0.05,
        "Mark 49": -0.35,
        "Mark 55": -0.95,
    }
    VE_CP_DECAY = 0.84
    VE_CP_SCALE = 60.0
    VE_CP_CAP = 2.2
    VE_PAIR_RULES = [
        {"buyer": "Mark 01", "seller": "Mark 55", "score": 1.15},
        {"buyer": "Mark 14", "seller": "Mark 55", "score": 0.92},
        {"buyer": "Mark 55", "seller": "Mark 01", "score": -1.20},
        {"buyer": "Mark 55", "seller": "Mark 14", "score": -0.85},
        {"buyer": "Mark 67", "score": 0.38, "max_qty": 6},
        {"seller": "Mark 67", "score": -0.22, "max_qty": 6},
    ]
    VE_PAIR_DECAY = 0.84
    VE_PAIR_SCALE = 18.0
    VE_PAIR_CAP = 2.2

    OPT_PRIORS = {
        "Mark 14": 1.15,
        "Mark 38": -1.15,
    }
    OPT_CP_DECAY = 0.80
    OPT_CP_SCALE = 18.0
    OPT_CP_CAP = 2.8
    OPT_PAIR_RULES = [
        {"buyer": "Mark 14", "seller": "Mark 38", "score": 1.60},
        {"buyer": "Mark 38", "seller": "Mark 14", "score": -1.60},
    ]
    OPT_PAIR_DECAY = 0.78
    OPT_PAIR_SCALE = 5.0
    OPT_PAIR_CAP = 3.0

    WING_PRIORS = {
        "VEV_5200": {"Mark 01": 1.10, "Mark 22": -1.05, "Mark 14": 0.20},
        "VEV_5300": {"Mark 01": 1.00, "Mark 22": -0.95, "Mark 14": 0.55},
        "VEV_5400": {"Mark 01": 0.75, "Mark 22": -0.70},
    }
    WING_CP_DECAY = {"VEV_5200": 0.96, "VEV_5300": 0.96, "VEV_5400": 0.97}
    WING_CP_SCALE = {"VEV_5200": 14.0, "VEV_5300": 18.0, "VEV_5400": 22.0}
    WING_CP_CAP = {"VEV_5200": 2.0, "VEV_5300": 1.9, "VEV_5400": 1.7}
    WING_STORE_KEYS = {"VEV_5200": "w2", "VEV_5300": "w3", "VEV_5400": "w4"}

    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0025, 5400: -0.0130}
    WING_CONFIG = {
        "VEV_5200": {
            "strike": 5200,
            "cap": 34,
            "base_size": 6,
            "mid_edge": 0.45,
            "bid_edge": 1.00,
            "ask_edge": 1.35,
            "fair_target": 9.5,
            "cp_target": 15.0,
            "cp_fair": 0.90,
            "cross_step": 7,
            "late_cap": 8,
            "delta_buffer": 10.0,
        },
        "VEV_5300": {
            "strike": 5300,
            "cap": 28,
            "base_size": 6,
            "mid_edge": 0.25,
            "bid_edge": 0.80,
            "ask_edge": 1.05,
            "fair_target": 9.5,
            "cp_target": 13.0,
            "cp_fair": 0.70,
            "cross_step": 7,
            "late_cap": 6,
            "delta_buffer": 8.0,
        },
        "VEV_5400": {
            "strike": 5400,
            "cap": 16,
            "base_size": 4,
            "mid_edge": 0.08,
            "bid_edge": 0.45,
            "ask_edge": 0.75,
            "fair_target": 6.0,
            "cp_target": 7.0,
            "cp_fair": 0.30,
            "cross_step": 5,
            "late_cap": 4,
            "delta_buffer": 6.0,
        },
    }

    DELTA_LIMIT = 138.0

    def _default_store(self) -> dict[str, Any]:
        return {
            "d": 0,
            "t": -1,
            "hm": None,
            "vm": None,
            "hr": 0.0,
            "vr": 0.0,
            "sg": self.STATIC_SIGMA,
            "b4": 0.0,
            "hc": 0.0,
            "hp": 0.0,
            "vc": 0.0,
            "vp": 0.0,
            "oc": 0.0,
            "op": 0.0,
            "w2": 0.0,
            "w3": 0.0,
            "w4": 0.0,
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
            "sg": round(float(store.get("sg", self.STATIC_SIGMA)), 6),
            "b4": round(float(store.get("b4", 0.0)), 4),
            "hc": round(float(store.get("hc", 0.0)), 4),
            "hp": round(float(store.get("hp", 0.0)), 4),
            "vc": round(float(store.get("vc", 0.0)), 4),
            "vp": round(float(store.get("vp", 0.0)), 4),
            "oc": round(float(store.get("oc", 0.0)), 4),
            "op": round(float(store.get("op", 0.0)), 4),
            "w2": round(float(store.get("w2", 0.0)), 4),
            "w3": round(float(store.get("w3", 0.0)), 4),
            "w4": round(float(store.get("w4", 0.0)), 4),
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

    def _round_target(self, value: float, cap: int) -> int:
        return int(round(self._clamp(value, -float(cap), float(cap))))

    def _shrink_factor(self, timestamp: int) -> float:
        if timestamp >= 96000:
            return 0.25
        if timestamp >= 90000:
            return 0.45
        if timestamp >= 78000:
            return 0.70
        return 1.0

    def _start_tte_days(self, store: dict[str, Any]) -> float:
        day_idx = max(0, int(store.get("d", 0)))
        return max(1.0, 4.0 - float(min(day_idx, 3)))

    def _event_flow(
        self,
        trades: list[Any],
        rules: list[dict[str, Any]],
        prev_key: str,
        decay: float,
        scale: float,
        cap: float,
        store: dict[str, Any],
        fast_weight: float,
        slow_weight: float,
    ) -> tuple[float, float, float]:
        raw = 0.0
        for trade in trades:
            qty = abs(int(trade.quantity))
            if qty <= 0:
                continue
            buyer = trade.buyer
            seller = trade.seller
            for rule in rules:
                rule_buyer = rule.get("buyer")
                rule_seller = rule.get("seller")
                if rule_buyer is not None and buyer != rule_buyer:
                    continue
                if rule_seller is not None and seller != rule_seller:
                    continue
                max_qty = int(rule.get("max_qty", qty))
                effective_qty = min(qty, max_qty)
                if effective_qty <= 0:
                    continue
                raw += float(rule["score"]) * effective_qty
                break
        fast = self._clamp(raw / scale, -cap, cap)
        prev = float(store.get(prev_key, 0.0))
        slow = decay * prev + (1.0 - decay) * fast
        store[prev_key] = slow
        flow = self._clamp(fast_weight * fast + slow_weight * slow, -cap, cap)
        return flow, fast, slow

    def _prior_flow(
        self,
        trades: list[Any],
        priors: dict[str, float],
        prev_key: str,
        decay: float,
        scale: float,
        cap: float,
        store: dict[str, Any],
        fast_weight: float = 0.30,
        slow_weight: float = 1.0,
    ) -> tuple[float, float, float]:
        raw = 0.0
        for trade in trades:
            qty = abs(int(trade.quantity))
            if qty <= 0:
                continue
            buyer_score = float(priors.get(trade.buyer, 0.0))
            seller_score = float(priors.get(trade.seller, 0.0))
            raw += (buyer_score - seller_score) * qty
        fast = self._clamp(raw / scale, -cap, cap)
        prev = float(store.get(prev_key, 0.0))
        slow = decay * prev + (1.0 - decay) * fast
        store[prev_key] = slow
        flow = self._clamp(fast_weight * fast + slow_weight * slow, -cap, cap)
        return flow, fast, slow

    def _estimate_sigma(
        self,
        state: TradingState,
        ve_mid: Optional[float],
        t_now: float,
        prev_sigma: float,
    ) -> float:
        if ve_mid is None:
            return prev_sigma
        candidates: list[float] = []
        for strike in [4000, 5200, 5300, 5400]:
            symbol = f"VEV_{strike}"
            depth = state.order_depths.get(symbol)
            mid = self._mid_price(depth)
            if mid is None:
                continue
            iv = self._implied_vol(mid, ve_mid, strike, t_now, prev_sigma)
            base_iv = iv - self.STRIKE_SIGMA_OFFSET.get(strike, 0.0)
            if 0.10 <= base_iv <= 0.70:
                candidates.append(base_iv)
        if not candidates:
            return prev_sigma
        candidates.sort()
        observed = candidates[len(candidates) // 2]
        return self._clamp((1.0 - self.SIGMA_ALPHA) * prev_sigma + self.SIGMA_ALPHA * observed, 0.12, 0.70)

    def _build_hydro_orders(
        self,
        depth: Optional[OrderDepth],
        position: int,
        mid: Optional[float],
        ret_ema: float,
        flow: float,
        cp_flow: float,
        anchor_signal: float,
        shrink: float,
    ) -> tuple[list[Order], int, dict[str, float]]:
        if depth is None or mid is None:
            return [], position, {"fair": self.ANCHORS[self.HYDRO], "target": 0, "event": flow, "imb": 0.0}

        anchor_dev = mid - self.ANCHORS[self.HYDRO]
        micro = self._top_level_micro_dev(depth, mid)
        imb_l1 = self._top_level_imbalance(depth)
        align = max(0.0, anchor_signal * (1.0 if flow >= 0.0 else -1.0))
        fair = (
            mid
            + self._clamp(0.18 * (self.ANCHORS[self.HYDRO] - mid), -7.0, 7.0)
            + 0.26 * micro
            + 0.10 * ret_ema
            + 0.14 * imb_l1
            + 1.05 * flow
            + 0.30 * cp_flow
        )

        base_target = self._round_target(12.0 * anchor_signal, 32)
        event_target = self._round_target((11.0 * flow + 2.5 * cp_flow) * (1.0 + 0.22 * align), 38)
        target = self._round_target((base_target + event_target) * shrink, 90)

        buy_edge = max(2.2, 3.9 - 0.55 * max(0.0, flow) - 0.18 * max(0.0, anchor_signal))
        sell_edge = max(2.2, 3.9 + 0.55 * min(0.0, flow) + 0.18 * max(0.0, -anchor_signal))
        quote_shift = 0.48 * flow + 0.16 * cp_flow

        buy_mult = 1.0
        sell_mult = 1.0
        if anchor_dev <= -10.0:
            buy_mult *= 1.28
            sell_mult *= 0.78
        elif anchor_dev >= 10.0:
            buy_mult *= 0.78
            sell_mult *= 1.28
        if flow > 0.0:
            buy_mult *= 1.0 + 0.22 * abs(flow)
            sell_mult *= max(0.35, 1.0 - 0.10 * abs(flow))
        elif flow < 0.0:
            sell_mult *= 1.0 + 0.22 * abs(flow)
            buy_mult *= max(0.35, 1.0 - 0.10 * abs(flow))

        base_size = max(6, int(round((21 + 2.0 * min(1.5, abs(flow))) * shrink)))
        if position > 135:
            buy_mult = 0.0
            sell_mult = max(sell_mult, 1.35)
        elif position < -135:
            sell_mult = 0.0
            buy_mult = max(buy_mult, 1.35)

        orders: list[Order] = []
        if abs(position - target) >= 10 and (abs(flow) >= 0.40 or abs(anchor_signal) >= 0.65):
            crossed, position, _, _ = self._cross_toward_target(
                self.HYDRO,
                depth,
                position,
                target,
                fair,
                max_step=max(6, int(round((10 + 4 * abs(flow) + 2 * align) * shrink))),
                cross_edge=1.7 + 0.35 * abs(flow),
            )
            orders.extend(crossed)

        passive, _, _ = self._passive_quotes(
            self.HYDRO,
            depth,
            position,
            target,
            fair - buy_edge + quote_shift,
            fair + sell_edge + quote_shift,
            base_size,
            enable_bid=buy_mult > 0.0,
            enable_ask=sell_mult > 0.0,
        )
        for order in passive:
            if order.quantity > 0:
                qty = min(self._allowable_buy(self.HYDRO, position), int(round(order.quantity * buy_mult)))
                if qty > 0:
                    orders.append(Order(order.symbol, order.price, qty))
            else:
                qty = min(self._allowable_sell(self.HYDRO, position), int(round((-order.quantity) * sell_mult)))
                if qty > 0:
                    orders.append(Order(order.symbol, order.price, -qty))

        return self._compress_orders(orders), position, {"fair": fair, "target": target, "event": flow, "imb": anchor_signal}

    def _build_option_orders(
        self,
        depth: Optional[OrderDepth],
        position: int,
        fair_value: Optional[float],
        delta: float,
        flow: float,
        anchor_signal: float,
        current_net_delta: float,
        delta_limit: float,
        shrink: float,
    ) -> tuple[list[Order], int, float, dict[str, float]]:
        if depth is None or fair_value is None:
            return [], position, current_net_delta, {"fair": fair_value or 0.0, "target": 0, "flow": flow}

        mid = self._mid_price(depth)
        spread = self._spread(depth)
        if mid is None:
            return [], position, current_net_delta, {"fair": fair_value, "target": 0, "flow": flow}

        gap_signal = self._clamp((fair_value - mid) / max(6.0, 0.60 * max(1.0, spread)), -1.8, 1.8)
        mispricing_target = self._round_target((14.0 * gap_signal) * shrink, int(round(40 * shrink)))
        flow_target = self._round_target((36.0 * flow + 3.0 * anchor_signal) * shrink, int(round(78 * shrink)))
        target = self._round_target(mispricing_target + flow_target, int(round(110 * shrink)))
        if spread < 8:
            target = self._round_target(0.60 * target, int(round(76 * shrink)))
        if self._timestamp >= 95000:
            target = self._round_target(0.55 * target, int(round(54 * shrink)))

        delta_pressure = self._clamp(current_net_delta / max(1.0, delta_limit), -1.0, 1.0)
        inv_pressure = self._clamp(position / max(1.0, 92.0 * shrink), -1.4, 1.4)
        center = fair_value + 2.35 * flow + 1.20 * gap_signal - 2.5 * inv_pressure - 3.2 * delta_pressure
        edge = max(3.2, 5.2 + 0.08 * max(0.0, spread - 10.0) - 0.85 * min(1.3, abs(flow)))
        base_size = max(4, int(round((15 + 2.0 * min(1.5, abs(flow))) * shrink)))

        orders: list[Order] = []
        buy_room_delta = max(0, int((delta_limit - current_net_delta) / max(0.05, delta)))
        sell_room_delta = max(0, int((delta_limit + current_net_delta) / max(0.05, delta)))

        if abs(position - target) >= max(5, base_size // 2) and (abs(flow) >= 0.40 or abs(fair_value - mid) >= 7.0):
            crossed, new_position, bought, sold = self._cross_toward_target(
                self.VEV_4000,
                depth,
                position,
                target,
                fair_value,
                max_step=max(4, int(round((8 + 4 * abs(flow)) * shrink))),
                cross_edge=2.4 + 0.40 * abs(flow),
            )
            if crossed:
                orders.extend(crossed)
                position = new_position
                current_net_delta += (bought - sold) * delta
                buy_room_delta = max(0, int((delta_limit - current_net_delta) / max(0.05, delta)))
                sell_room_delta = max(0, int((delta_limit + current_net_delta) / max(0.05, delta)))

        passive, _, _ = self._passive_quotes(
            self.VEV_4000,
            depth,
            position,
            target,
            center - edge,
            center + edge,
            base_size,
            enable_bid=spread >= 9 and current_net_delta < delta_limit - 5.0,
            enable_ask=spread >= 9 and current_net_delta > -delta_limit + 5.0,
        )
        used_buy = 0
        used_sell = 0
        for order in passive:
            if order.quantity > 0:
                cap = min(self._allowable_buy(self.VEV_4000, position), buy_room_delta - used_buy, int(round(92 * shrink)) - position)
                qty = min(order.quantity, max(0, cap))
                if qty > 0:
                    orders.append(Order(order.symbol, order.price, qty))
                    used_buy += qty
            else:
                cap = min(self._allowable_sell(self.VEV_4000, position), sell_room_delta - used_sell, int(round(92 * shrink)) + position)
                qty = min(-order.quantity, max(0, cap))
                if qty > 0:
                    orders.append(Order(order.symbol, order.price, -qty))
                    used_sell += qty
        if used_buy or used_sell:
            position += used_buy - used_sell
            current_net_delta += (used_buy - used_sell) * delta

        if self._timestamp >= 95500 and abs(position) > max(8, int(round(28 * shrink))):
            crossed, new_position, bought, sold = self._cross_toward_target(
                self.VEV_4000,
                depth,
                position,
                0,
                fair_value,
                max_step=max(4, base_size),
                cross_edge=3.0 + 0.15 * max(0.0, spread - 10.0),
            )
            if crossed:
                orders = crossed + orders
                position = new_position
                current_net_delta += (bought - sold) * delta

        return self._compress_orders(orders), position, current_net_delta, {"fair": fair_value, "target": target, "flow": flow}

    def _build_wing_orders(
        self,
        symbol: str,
        depth: Optional[OrderDepth],
        position: int,
        fair_value: Optional[float],
        delta: float,
        cp_flow: float,
        current_net_delta: float,
        delta_limit: float,
        shrink: float,
    ) -> tuple[list[Order], int, float]:
        if depth is None or fair_value is None:
            return [], position, current_net_delta

        best_bid, best_ask = self._best_bid_ask(depth)
        mid = self._mid_price(depth)
        if best_bid is None or best_ask is None or mid is None:
            return [], position, current_net_delta

        cfg = self.WING_CONFIG[symbol]
        effective_fair = fair_value + float(cfg["cp_fair"]) * cp_flow
        cap = max(int(cfg["base_size"]), int(round(float(cfg["cap"]) * shrink)))
        if self._timestamp >= 94000:
            cap = min(cap, int(cfg["late_cap"]))

        cheapness = effective_fair - mid
        target_signal = 0.0
        if cheapness > float(cfg["mid_edge"]):
            target_signal += float(cfg["fair_target"]) * (cheapness - float(cfg["mid_edge"]))
        if cp_flow > 0.0:
            target_signal += float(cfg["cp_target"]) * cp_flow
        if cp_flow < -0.25:
            target_signal *= max(0.0, 1.0 + cp_flow)
        target = int(round(self._clamp(target_signal, 0.0, float(cap))))
        if self._timestamp >= 97000:
            target = 0

        orders: list[Order] = []
        if (
            delta > 0.0
            and position < target
            and float(best_bid) <= effective_fair - float(cfg["bid_edge"])
            and current_net_delta < delta_limit - float(cfg["delta_buffer"])
        ):
            buy_room_delta = max(0, int((delta_limit - current_net_delta) / max(0.03, delta)))
            qty = min(target - position, int(cfg["base_size"]), self._allowable_buy(symbol, position), buy_room_delta)
            if qty > 0:
                self._append_order(orders, symbol, best_bid, qty)
                position += qty
                current_net_delta += qty * delta

        if position > target and float(best_ask) >= effective_fair + float(cfg["ask_edge"]):
            qty = min(position - target, int(cfg["base_size"]), self._allowable_sell(symbol, position))
            if qty > 0:
                self._append_order(orders, symbol, best_ask, -qty)
                position -= qty
                current_net_delta -= qty * delta

        if position > target and (self._timestamp >= 95500 or cp_flow < -0.30):
            crossed, new_position, bought, sold = self._cross_toward_target(
                symbol,
                depth,
                position,
                target,
                effective_fair,
                max_step=int(cfg["cross_step"]),
                cross_edge=0.80 + 0.25 * max(0.0, self._spread(depth) - 1.0) + 0.30 * max(0.0, -cp_flow),
            )
            if crossed:
                orders = crossed + orders
                position = new_position
                current_net_delta += (bought - sold) * delta

        return self._compress_orders(orders), position, current_net_delta

    def _build_ve_orders(
        self,
        depth: Optional[OrderDepth],
        position: int,
        mid: Optional[float],
        fair_value: float,
        alpha_target: int,
        projected_option_delta: float,
        flow: float,
        cp_flow: float,
        anchor_signal: float,
        shrink: float,
    ) -> tuple[list[Order], int, dict[str, float]]:
        target = int(self._clamp(alpha_target - projected_option_delta, -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE]))
        if depth is None or mid is None:
            return [], target, {"fair": fair_value, "target": target, "flow": flow}

        orders: list[Order] = []
        if abs(position - target) >= 12 or self._timestamp >= 90000 or abs(flow) >= 0.60:
            crossed, position, _, _ = self._cross_toward_target(
                self.VE,
                depth,
                position,
                target,
                fair_value,
                max_step=max(10, int(round((22 + 5 * abs(flow) + 3 * abs(cp_flow)) * shrink))),
                cross_edge=0.92 + 0.10 * abs(flow) + 0.06 * abs(cp_flow),
            )
            orders.extend(crossed)

        quote_shift = 0.18 * flow + 0.08 * cp_flow
        passive, _, _ = self._passive_quotes(
            self.VE,
            depth,
            position,
            target,
            fair_value - 1.20 + quote_shift,
            fair_value + 1.20 + quote_shift,
            max(10, int(round((30 + 3 * min(1.5, abs(anchor_signal))) * shrink))),
        )
        orders.extend(passive)
        return self._compress_orders(orders), target, {"fair": fair_value, "target": target, "flow": flow}

    def run(self, state: TradingState):
        self._timestamp = state.timestamp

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

        hydro_cp, hydro_cp_fast, hydro_cp_slow = self._prior_flow(
            state.market_trades.get(self.HYDRO, []),
            self.HYDRO_PRIORS,
            "hc",
            self.HYDRO_CP_DECAY,
            self.HYDRO_CP_SCALE,
            self.HYDRO_CP_CAP,
            store,
            fast_weight=0.28,
            slow_weight=1.00,
        )
        hydro_pair, hydro_pair_fast, hydro_pair_slow = self._event_flow(
            state.market_trades.get(self.HYDRO, []),
            self.HYDRO_PAIR_RULES,
            "hp",
            self.HYDRO_PAIR_DECAY,
            self.HYDRO_PAIR_SCALE,
            self.HYDRO_PAIR_CAP,
            store,
            fast_weight=0.90,
            slow_weight=1.00,
        )
        hydro_flow = self._clamp(0.45 * hydro_cp + 0.95 * hydro_pair, -self.HYDRO_PAIR_CAP, self.HYDRO_PAIR_CAP)

        ve_cp, ve_cp_fast, ve_cp_slow = self._prior_flow(
            state.market_trades.get(self.VE, []),
            self.VE_PRIORS,
            "vc",
            self.VE_CP_DECAY,
            self.VE_CP_SCALE,
            self.VE_CP_CAP,
            store,
            fast_weight=0.26,
            slow_weight=1.00,
        )
        ve_pair, ve_pair_fast, ve_pair_slow = self._event_flow(
            state.market_trades.get(self.VE, []),
            self.VE_PAIR_RULES,
            "vp",
            self.VE_PAIR_DECAY,
            self.VE_PAIR_SCALE,
            self.VE_PAIR_CAP,
            store,
            fast_weight=0.72,
            slow_weight=0.95,
        )

        opt_cp, opt_cp_fast, opt_cp_slow = self._prior_flow(
            state.market_trades.get(self.VEV_4000, []),
            self.OPT_PRIORS,
            "oc",
            self.OPT_CP_DECAY,
            self.OPT_CP_SCALE,
            self.OPT_CP_CAP,
            store,
            fast_weight=0.28,
            slow_weight=1.00,
        )
        opt_pair, opt_pair_fast, opt_pair_slow = self._event_flow(
            state.market_trades.get(self.VEV_4000, []),
            self.OPT_PAIR_RULES,
            "op",
            self.OPT_PAIR_DECAY,
            self.OPT_PAIR_SCALE,
            self.OPT_PAIR_CAP,
            store,
            fast_weight=0.92,
            slow_weight=1.00,
        )
        wing_flows: dict[str, float] = {}
        for symbol in self.WINGS:
            flow, _, _ = self._prior_flow(
                state.market_trades.get(symbol, []),
                self.WING_PRIORS[symbol],
                self.WING_STORE_KEYS[symbol],
                self.WING_CP_DECAY[symbol],
                self.WING_CP_SCALE[symbol],
                self.WING_CP_CAP[symbol],
                store,
                fast_weight=0.25,
                slow_weight=1.00,
            )
            wing_flows[symbol] = flow

        hydro_anchor_signal = 0.0 if hydro_mid is None else self._clamp((self.ANCHORS[self.HYDRO] - hydro_mid) / 20.0, -1.5, 1.5)
        ve_anchor_signal = 0.0 if ve_mid is None else self._clamp((self.ANCHORS[self.VE] - ve_mid) / 18.0, -1.5, 1.5)
        ve_flow = self._clamp(0.50 * ve_cp + 0.55 * ve_pair + 0.12 * ve_anchor_signal, -2.4, 2.4)
        opt_flow = self._clamp(0.85 * opt_cp + 0.95 * opt_pair + 0.20 * ve_anchor_signal, -3.0, 3.0)

        hydro_fair_mid = hydro_mid if hydro_mid is not None else self.ANCHORS[self.HYDRO]
        ve_fair_mid = ve_mid if ve_mid is not None else self.ANCHORS[self.VE]

        hydro_position = int(state.position.get(self.HYDRO, 0))
        ve_position = int(state.position.get(self.VE, 0))
        opt_position = int(state.position.get(self.VEV_4000, 0))
        wing_positions = {symbol: int(state.position.get(symbol, 0)) for symbol in self.WINGS}

        shrink = self._shrink_factor(state.timestamp)
        delta_limit = self.DELTA_LIMIT * (0.72 + 0.28 * shrink)

        result: dict[str, list[Order]] = {symbol: [] for symbol in self.ALL_PRODUCTS}

        hydro_orders, hydro_position, hydro_info = self._build_hydro_orders(
            hydro_depth,
            hydro_position,
            hydro_mid,
            float(store.get("hr", 0.0)),
            hydro_flow,
            hydro_cp,
            hydro_anchor_signal,
            shrink,
        )
        result[self.HYDRO] = hydro_orders

        ve_imb = self._weighted_imbalance(ve_depth)
        ve_fair = (
            ve_fair_mid
            + self._clamp(0.50 * (self.ANCHORS[self.VE] - ve_fair_mid), -9.5, 9.5)
            + 1.10 * ve_imb
            + 0.14 * float(store.get("vr", 0.0))
            + 0.40 * ve_cp
            + 0.36 * ve_pair
        )

        start_tte_days = self._start_tte_days(store)
        t_now = max(0.0001, (start_tte_days - state.timestamp / 100000.0) / 252.0)
        prev_sigma = float(store.get("sg", self.STATIC_SIGMA))
        sigma_base = self._estimate_sigma(state, ve_mid, t_now, prev_sigma)
        store["sg"] = sigma_base

        fair_4000 = None
        delta_4000 = 0.0
        wing_fairs: dict[str, float] = {}
        wing_deltas: dict[str, float] = {}
        if ve_mid is not None:
            spot_ref = ve_mid + 0.60 * (ve_fair - ve_mid)
            raw_4000_mid = self._bs_call(ve_mid, 4000, t_now, sigma_base)
            if opt_mid is not None:
                bias = (1.0 - self.BIAS_ALPHA) * float(store.get("b4", 0.0)) + self.BIAS_ALPHA * (opt_mid - raw_4000_mid)
                store["b4"] = self._clamp(bias, -12.0, 12.0)
            fair_4000 = self._bs_call(spot_ref, 4000, t_now, sigma_base) + 0.35 * float(store.get("b4", 0.0)) + 6.2 * opt_flow
            delta_4000 = self._bs_delta(max(1.0, spot_ref), 4000, t_now, sigma_base)

            for symbol in self.WINGS:
                strike = int(self.WING_CONFIG[symbol]["strike"])
                sigma = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.10, 0.75)
                wing_fairs[symbol] = self._bs_call(spot_ref, strike, t_now, sigma)
                wing_deltas[symbol] = self._bs_delta(max(1.0, spot_ref), strike, t_now, sigma)

        current_net_delta = float(ve_position) + opt_position * delta_4000
        for symbol in self.WINGS:
            current_net_delta += wing_positions[symbol] * wing_deltas.get(symbol, 0.0)

        opt_orders, opt_position, current_net_delta, opt_info = self._build_option_orders(
            opt_depth,
            opt_position,
            fair_4000,
            delta_4000,
            opt_flow,
            ve_anchor_signal,
            current_net_delta,
            delta_limit,
            shrink,
        )
        result[self.VEV_4000] = opt_orders

        for symbol in self.WINGS:
            wing_orders, new_pos, current_net_delta = self._build_wing_orders(
                symbol,
                state.order_depths.get(symbol),
                wing_positions[symbol],
                wing_fairs.get(symbol),
                wing_deltas.get(symbol, 0.0),
                wing_flows.get(symbol, 0.0),
                current_net_delta,
                delta_limit,
                shrink,
            )
            wing_positions[symbol] = new_pos
            result[symbol] = wing_orders

        projected_option_delta = current_net_delta - float(ve_position)
        ve_base_target = self._round_target((ve_fair - ve_fair_mid) * 4.6 * shrink + 14.0 * ve_anchor_signal * shrink, int(round(84 * shrink)))
        ve_event_target = self._round_target((3.4 * ve_cp + 5.4 * ve_pair) * shrink, int(round(22 * shrink)))
        ve_alpha_target = ve_base_target + ve_event_target
        ve_orders, ve_target, ve_info = self._build_ve_orders(
            ve_depth,
            ve_position,
            ve_mid,
            ve_fair,
            ve_alpha_target,
            projected_option_delta,
            ve_flow,
            ve_cp,
            ve_anchor_signal,
            shrink,
        )
        result[self.VE] = ve_orders

        store["t"] = int(state.timestamp)
        if hydro_mid is not None:
            store["hm"] = round(hydro_mid, 4)
        if ve_mid is not None:
            store["vm"] = round(ve_mid, 4)

        trader_data = self._save_store(store)
        conversions = 0

        logger.print(
            f"sg={sigma_base:.4f} hcp={hydro_cp_fast:.2f}/{hydro_cp_slow:.2f} hp={hydro_pair_fast:.2f}/{hydro_pair_slow:.2f} hf={hydro_flow:.2f} "
            f"vcp={ve_cp_fast:.2f}/{ve_cp_slow:.2f} vp={ve_pair_fast:.2f}/{ve_pair_slow:.2f} vf={ve_flow:.2f} "
            f"ocp={opt_cp_fast:.2f}/{opt_cp_slow:.2f} op={opt_pair_fast:.2f}/{opt_pair_slow:.2f} of={opt_flow:.2f} "
            f"hfai={float(hydro_info['fair']):.1f} ht={hydro_info['target']} "
            f"vfai={float(ve_info['fair']):.1f} vt={ve_target} "
            f"ofai={float(opt_info.get('fair', 0.0) or 0.0):.1f} ot={opt_info['target']} "
            f"delta={current_net_delta:.1f} shrink={shrink:.2f}"
        )
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data
