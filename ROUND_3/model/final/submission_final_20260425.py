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
        HYDRO: 32,
        VE: 32,
    }
    CASH_QUOTE_EDGE = {
        HYDRO: 4.0,
        VE: 1.3,
    }
    HYDRO_FAIR_PULL = 0.12
    HYDRO_MICRO_COEF = 0.20
    HYDRO_SKEW_THRESHOLD = 8.0
    HYDRO_INVENTORY_BAND = 210
    CASH_CROSS_EDGE = {
        HYDRO: 99.0,
        VE: 0.9,
    }
    CASH_TARGET_COEF = {
        HYDRO: 0.0,
        VE: 4.0,
    }
    CASH_TARGET_CAP = {
        HYDRO: 0,
        VE: 70,
    }

    OPTION_STRIP = [5200, 5300, 5400]
    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0025, 5400: -0.0130}
    OPTION4000_EDGE = 5.5
    OPTION4000_MIN_SPREAD = 10
    OPTION4000_BASE_SIZE = 18
    OPTION4000_SOFT_CAP = 220
    DELTA_LIMIT = 185.0
    HYDRO_FILL_CROSS_EDGE = {2: 5.2, 3: 6.6}
    HYDRO_FILL_CROSS_STEP = {2: 16, 3: 24}
    VE_STRONG_TARGET_COEF = 5.4
    VE_STRONG_TARGET_CAP = 140
    VE_FILL_HEDGE_WEIGHT = 0.60
    OPTION4000_LONG_FULL_SIGNAL = 0.95
    OPTION4000_LONG_ADD_SIGNAL = 0.25
    OPTION4000_NEGATIVE_CUTOFF = -0.05
    OPTION4000_LATE_TARGET_FRAC = 0.40

    VE_STATE_WEIGHTS = {
        "imbalance_l1": 1.1314114387185188,
        "micro_dev": -0.8901408580631021,
        "anchor_dev": -0.227856029001395,
        "imbalance_l3": -0.1027293250333357,
        "continuation_flag": 0.0327477618948816,
        "ret_1": -0.0301722405175448,
        "ret_5": 0.0223991523123732,
        "trade_imbalance_5": 0.0155447294849089,
    }
    VE_STATE_SCALE = {
        "imbalance_l1": (0.0, 0.3948891070726282),
        "micro_dev": (0.0, 0.9243224565763204),
        "anchor_dev": (-0.5, 15.630154927468462),
        "imbalance_l3": (0.0, 0.01991401758734533),
        "continuation_flag": (0.0, 0.2454049691609542),
        "ret_1": (0.0, 1.1311576421006206),
        "ret_5": (0.0, 2.187327032425702),
        "trade_imbalance_5": (1.0, 0.9709828738711457),
    }
    VE_STATE_THRESH_UP = 0.11972688399896958
    VE_STATE_THRESH_DOWN = -0.16948723321635656
    OPTION_STATE_EDGE = {
        ("long(~8d)", "mixed", "tight"): 0.17651888341543515,
        ("long(~8d)", "mixed", "normal"): -0.1148936170212766,
        ("long(~8d)", "mixed", "wide"): -0.06405693950177936,
        ("long(~8d)", "strong_down", "tight"): 0.7763157894736842,
        ("long(~8d)", "strong_down", "normal"): -0.07727272727272727,
        ("long(~8d)", "strong_down", "wide"): -0.9523809523809523,
        ("long(~8d)", "strong_up", "tight"): 0.8768115942028986,
        ("long(~8d)", "strong_up", "normal"): 0.21159638554216867,
        ("long(~8d)", "strong_up", "wide"): -0.4857142857142857,
        ("mid(~7d)", "mixed", "tight"): 0.5206521739130435,
        ("mid(~7d)", "mixed", "normal"): -0.008888888888888889,
        ("mid(~7d)", "mixed", "wide"): -0.36583184257602863,
        ("mid(~7d)", "strong_down", "tight"): 0.3869047619047619,
        ("mid(~7d)", "strong_down", "normal"): -0.36472346786248133,
        ("mid(~7d)", "strong_down", "wide"): -1.4666666666666666,
        ("mid(~7d)", "strong_up", "tight"): -1.1810344827586208,
        ("mid(~7d)", "strong_up", "normal"): 0.24052044609665427,
        ("mid(~7d)", "strong_up", "wide"): -0.5645161290322581,
        ("short(~6d)", "mixed", "tight"): 0.3576233183856502,
        ("short(~6d)", "mixed", "normal"): 0.036296791443850264,
        ("short(~6d)", "mixed", "wide"): -0.16400660429279032,
        ("short(~6d)", "strong_down", "tight"): 0.7034313725490197,
        ("short(~6d)", "strong_down", "normal"): -0.27737430167597765,
        ("short(~6d)", "strong_down", "wide"): -0.41358024691358025,
        ("short(~6d)", "strong_up", "tight"): 0.403030303030303,
        ("short(~6d)", "strong_up", "normal"): 0.27905701754385964,
        ("short(~6d)", "strong_up", "wide"): -0.275,
    }

    HYDRO_MODEL_SCALE = {
        "imbalance_l1": 0.05794017136977524,
        "micro_dev": 0.2304530421308037,
        "anchor_dev": 31.93521376335992,
        "imbalance_l3": 0.01621010096578835,
    }
    HYDRO_MODEL_ALPHA = 0.28
    HYDRO_PERSIST_CAP = 6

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
            "hp": 0,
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
            "hp": int(store.get("hp", 0)),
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

    def _shrink_factor(self, timestamp: int) -> float:
        if timestamp >= 95000:
            return 0.30
        if timestamp >= 85000:
            return 0.55
        if timestamp >= 70000:
            return 0.75
        return 1.0

    def _sign(self, value: float, eps: float = 1e-9) -> int:
        if value > eps:
            return 1
        if value < -eps:
            return -1
        return 0

    def _top3_imbalance(self, depth: Optional[OrderDepth]) -> float:
        if depth is None:
            return 0.0
        bid = 0.0
        ask = 0.0
        for _, vol in sorted(depth.buy_orders.items(), reverse=True)[:3]:
            bid += float(vol)
        for _, vol in sorted(depth.sell_orders.items())[:3]:
            ask += abs(float(vol))
        total = bid + ask
        if total <= 0.0:
            return 0.0
        return (bid - ask) / total

    def _trade_imbalance_now(self, trades: list[Any], depth: Optional[OrderDepth]) -> tuple[float, int, float]:
        if depth is None or not trades:
            return 0.0, 0, 0.0
        best_bid, best_ask = self._best_bid_ask(depth)
        mid = self._mid_price(depth)
        buy_vol = 0.0
        sell_vol = 0.0
        count = 0
        for trade in trades:
            price = float(trade.price)
            qty = abs(float(trade.quantity))
            if best_ask is not None and best_bid is not None:
                if abs(price - best_ask) < abs(price - best_bid):
                    buy_vol += qty
                elif abs(price - best_bid) < abs(price - best_ask):
                    sell_vol += qty
                elif mid is not None and price >= mid:
                    buy_vol += qty
                else:
                    sell_vol += qty
            elif mid is not None and price >= mid:
                buy_vol += qty
            else:
                sell_vol += qty
            count += 1
        total = buy_vol + sell_vol
        if total <= 0.0:
            return 0.0, count, 0.0
        return (buy_vol - sell_vol) / total, count, total

    def _ve_state_score(self, ve_mid: Optional[float], ve_micro: float, ve_imb_l1: float, ve_imb_l3: float, ve_ret: float, ve_trade_imb: float) -> tuple[float, str]:
        anchor_dev = 0.0 if ve_mid is None else ve_mid - self.ANCHORS[self.VE]
        continuation_flag = 1.0 if self._sign(ve_micro) == self._sign(ve_imb_l1) == self._sign(ve_ret) and self._sign(ve_ret) != 0 else 0.0
        values = {
            "imbalance_l1": ve_imb_l1,
            "micro_dev": ve_micro,
            "anchor_dev": anchor_dev,
            "imbalance_l3": ve_imb_l3,
            "continuation_flag": continuation_flag,
            "ret_1": ve_ret,
            "ret_5": ve_ret,
            "trade_imbalance_5": ve_trade_imb,
        }
        score = 0.0
        for feature, weight in self.VE_STATE_WEIGHTS.items():
            median, std = self.VE_STATE_SCALE[feature]
            score += weight * ((values.get(feature, 0.0) - median) / max(1e-6, std))
        if score >= self.VE_STATE_THRESH_UP:
            return score, "strong_up"
        if score <= self.VE_STATE_THRESH_DOWN:
            return score, "strong_down"
        return score, "mixed"

    def _tte_bucket(self, start_tte_days: float, timestamp: int) -> str:
        tte_days = start_tte_days - timestamp / 1_000_000.0
        if tte_days >= 7.5:
            return "long(~8d)"
        if tte_days >= 6.5:
            return "mid(~7d)"
        return "short(~6d)"

    def _spread_bucket(self, spread: float) -> str:
        if spread <= 20.0:
            return "tight"
        if spread <= 21.0:
            return "normal"
        return "wide"

    def _option_state_edge(self, tte_bucket: str, ve_state: str, spread_bucket: str) -> float:
        return float(self.OPTION_STATE_EDGE.get((tte_bucket, ve_state, spread_bucket), 0.0))

    def _option_budget_multiplier(self, edge_signal: float) -> float:
        if edge_signal > 0.50:
            return 1.18
        if edge_signal > 0.20:
            return 1.10
        if edge_signal > 0.05:
            return 1.03
        if edge_signal < -0.20:
            return 0.80
        if edge_signal < -0.05:
            return 0.92
        return 1.00

    def _ve_cash_bias_multiplier(self, edge_signal: float) -> float:
        if edge_signal > 0.20:
            return 0.78
        if edge_signal > 0.05:
            return 0.90
        return 1.00

    def _hydro_model_signal(
        self,
        store: dict[str, Any],
        hydro_micro: float,
        hydro_imb_l1: float,
        hydro_imb_l3: float,
        hydro_anchor_dev: float,
    ) -> tuple[float, float, int, float]:
        raw = (
            1.15 * hydro_imb_l1 / max(1e-6, self.HYDRO_MODEL_SCALE["imbalance_l1"])
            + 0.85 * hydro_micro / max(1e-6, self.HYDRO_MODEL_SCALE["micro_dev"])
            - 0.32 * hydro_anchor_dev / max(1e-6, self.HYDRO_MODEL_SCALE["anchor_dev"])
            + 0.12 * hydro_imb_l3 / max(1e-6, self.HYDRO_MODEL_SCALE["imbalance_l3"])
        )
        hydro_ret = float(store.get("hr", 0.0))
        ret_boost = self._clamp(hydro_ret / 1.8, -0.65, 0.65)
        raw = self._clamp(raw + ret_boost, -3.2, 3.2)

        prev_score = float(store.get("hs", 0.0))
        smooth = self._clamp((1.0 - self.HYDRO_MODEL_ALPHA) * prev_score + self.HYDRO_MODEL_ALPHA * raw, -3.0, 3.0)

        prev_persist = int(store.get("hp", 0))
        if abs(smooth) >= 0.85 and self._sign(smooth) == self._sign(prev_score) and self._sign(smooth) != 0:
            persist = min(self.HYDRO_PERSIST_CAP, prev_persist + 1)
        elif abs(smooth) >= 0.85:
            persist = 1
        else:
            persist = max(0, prev_persist - 1)

        store["hs"] = smooth
        store["hp"] = persist
        return raw, smooth, persist, ret_boost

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

        hydro_imb = self._weighted_imbalance(hydro_depth)
        ve_imb = self._weighted_imbalance(ve_depth)
        hydro_fair = self._cash_fair(self.HYDRO, hydro_mid, hydro_imb, float(store.get("hr", 0.0)))
        ve_fair = self._cash_fair(self.VE, ve_mid, ve_imb, float(store.get("vr", 0.0)))
        ve_micro = self._top_level_micro_dev(ve_depth, ve_mid) if ve_mid is not None else 0.0
        ve_imb_l1 = self._top_level_imbalance(ve_depth)
        ve_imb_l3 = self._top3_imbalance(ve_depth)
        ve_trade_imb, ve_trade_count, ve_trade_volume = self._trade_imbalance_now(state.market_trades.get(self.VE, []), ve_depth)
        ve_state_score, ve_state = self._ve_state_score(ve_mid, ve_micro, ve_imb_l1, ve_imb_l3, float(store.get("vr", 0.0)), ve_trade_imb)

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
        if ve_mid is not None:
            raw_4000 = self._bs_call(ve_mid, 4000, t_now, sigma_base)
            if opt_mid is not None:
                bias = (1.0 - self.BIAS_ALPHA) * float(store.get("b4", 0.0)) + self.BIAS_ALPHA * (opt_mid - raw_4000)
                store["b4"] = self._clamp(bias, -8.0, 8.0)
            fair_4000 = raw_4000 + 0.25 * float(store.get("b4", 0.0))
            delta_4000 = self._bs_delta(ve_mid, 4000, t_now, sigma_base)

        shrink = self._shrink_factor(state.timestamp)
        delta_limit = self.DELTA_LIMIT * (0.70 + 0.30 * shrink)
        tte_bucket = self._tte_bucket(start_tte_days, state.timestamp)

        result: dict[str, list[Order]] = {symbol: [] for symbol in self.ALL_PRODUCTS}

        hydro_position = int(state.position.get(self.HYDRO, 0))
        hydro_orders: list[Order] = []
        hydro_model_score = 0.0
        hydro_model_raw = 0.0
        hydro_model_persist = 0
        if hydro_depth is not None and hydro_mid is not None:
            hydro_micro = self._top_level_micro_dev(hydro_depth, hydro_mid)
            hydro_imb_l1 = self._top_level_imbalance(hydro_depth)
            hydro_imb_l3 = self._top3_imbalance(hydro_depth)
            hydro_anchor_dev = hydro_mid - self.ANCHORS[self.HYDRO]
            hydro_anchor_abs = abs(hydro_anchor_dev)
            hydro_favored_side = self._sign(-hydro_anchor_dev)
            if hydro_anchor_abs >= 65.0:
                hydro_regime = 3
            elif hydro_anchor_abs >= 49.0:
                hydro_regime = 2
            elif hydro_anchor_abs >= 35.0:
                hydro_regime = 1
            else:
                hydro_regime = 0
            hydro_fair = hydro_mid + self.HYDRO_FAIR_PULL * (self.ANCHORS[self.HYDRO] - hydro_mid) + self.HYDRO_MICRO_COEF * hydro_micro + 0.15 * hydro_imb_l1
            hydro_model_raw, hydro_model_score, hydro_model_persist, hydro_ret_boost = self._hydro_model_signal(
                store, hydro_micro, hydro_imb_l1, hydro_imb_l3, hydro_anchor_dev
            )

            buy_mult = 1.0
            sell_mult = 1.0
            buy_edge = self.CASH_QUOTE_EDGE[self.HYDRO]
            sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO]

            if hydro_anchor_dev <= -self.HYDRO_SKEW_THRESHOLD:
                buy_mult, sell_mult = 1.40, 0.66
                buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] - 0.55, self.CASH_QUOTE_EDGE[self.HYDRO] + 0.55
                if hydro_micro > 0:
                    buy_mult, sell_mult = 1.62, 0.46
                    buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] - 0.85, self.CASH_QUOTE_EDGE[self.HYDRO] + 0.85
            elif hydro_anchor_dev >= self.HYDRO_SKEW_THRESHOLD:
                buy_mult, sell_mult = 0.66, 1.40
                buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] + 0.55, self.CASH_QUOTE_EDGE[self.HYDRO] - 0.55
                if hydro_micro < 0:
                    buy_mult, sell_mult = 0.46, 1.62
                    buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] + 0.85, self.CASH_QUOTE_EDGE[self.HYDRO] - 0.85

            model_side = self._sign(hydro_model_score)
            side_votes = 0
            if model_side != 0 and model_side == self._sign(-hydro_anchor_dev):
                side_votes += 1
            if model_side != 0 and model_side == self._sign(hydro_micro + 0.20 * hydro_imb_l1):
                side_votes += 1
            if model_side != 0 and model_side == self._sign(float(store.get("hr", 0.0))):
                side_votes += 1
            alignment = 0.55 + 0.18 * side_votes
            model_bias = self._clamp(abs(hydro_model_score) - 0.55, 0.0, 2.1)
            model_conf = self._clamp(model_bias * alignment * (1.0 + 0.08 * hydro_model_persist), 0.0, 2.6)
            broad_carry_state = hydro_regime >= 2 and hydro_favored_side != 0 and model_side == hydro_favored_side

            if model_side > 0:
                buy_mult *= 1.0 + 0.14 * model_conf + 0.03 * hydro_model_persist
                sell_mult *= max(0.18, 1.0 - 0.14 * model_conf - 0.05 * hydro_model_persist)
                buy_edge -= min(0.95, 0.22 * model_conf + 0.04 * hydro_model_persist)
                sell_edge += min(1.20, 0.26 * model_conf + 0.08 * hydro_model_persist)
                if broad_carry_state:
                    buy_mult *= 1.10 if hydro_regime == 2 else 1.18
                    sell_mult *= 0.72 if hydro_regime == 2 else 0.60
                    buy_edge -= 0.20 if hydro_regime == 2 else 0.35
                    sell_edge += 0.35 if hydro_regime == 2 else 0.55
            elif model_side < 0:
                sell_mult *= 1.0 + 0.14 * model_conf + 0.03 * hydro_model_persist
                buy_mult *= max(0.18, 1.0 - 0.14 * model_conf - 0.05 * hydro_model_persist)
                sell_edge -= min(0.95, 0.22 * model_conf + 0.04 * hydro_model_persist)
                buy_edge += min(1.20, 0.26 * model_conf + 0.08 * hydro_model_persist)
                if broad_carry_state:
                    sell_mult *= 1.10 if hydro_regime == 2 else 1.18
                    buy_mult *= 0.72 if hydro_regime == 2 else 0.60
                    sell_edge -= 0.20 if hydro_regime == 2 else 0.35
                    buy_edge += 0.35 if hydro_regime == 2 else 0.55

            hydro_force_fill = broad_carry_state and (model_conf >= 0.95 or hydro_model_persist >= 2)
            hydro_base_size = max(6, int(round(self.CASH_BASE_SIZE[self.HYDRO] * shrink * (1.0 + 0.05 * model_conf + 0.02 * hydro_model_persist + [0.00, 0.03, 0.14, 0.24][hydro_regime]))))
            target_anchor_coef = [7.2, 7.75, 10.20, 11.80][hydro_regime]
            target_score_coef = [6.8, 7.75, 11.10, 13.00][hydro_regime]
            if broad_carry_state:
                target_anchor_coef += 0.35 if hydro_regime == 2 else 0.65
                target_score_coef += 0.55 if hydro_regime == 2 else 0.85
            if hydro_force_fill:
                target_anchor_coef += 0.45 if hydro_regime == 2 else 0.95
                target_score_coef += 0.65 if hydro_regime == 2 else 1.30
                hydro_base_size = int(round(hydro_base_size * (1.15 if hydro_regime == 2 else 1.25)))
                if model_side > 0:
                    buy_mult *= 1.08 if hydro_regime == 2 else 1.14
                    sell_mult *= 0.92 if hydro_regime == 2 else 0.86
                elif model_side < 0:
                    sell_mult *= 1.08 if hydro_regime == 2 else 1.14
                    buy_mult *= 0.92 if hydro_regime == 2 else 0.86
            hydro_target_cap = min(
                self.POSITION_LIMITS[self.HYDRO],
                112 + [0, 10, 36, 62][hydro_regime] + int(round(3.0 * hydro_model_persist + 8.0 * max(0.0, model_conf - 0.9))),
            )
            if hydro_force_fill:
                hydro_target_cap = min(
                    self.POSITION_LIMITS[self.HYDRO],
                    hydro_target_cap + (24 if hydro_regime == 2 else 48) + int(round(10.0 * max(0.0, model_conf - 0.8))),
                )
                if hydro_regime == 3 and model_conf >= 1.05:
                    hydro_target_cap = self.POSITION_LIMITS[self.HYDRO]
            hydro_target = self._round_target(
                (hydro_fair - hydro_mid) * (target_anchor_coef + 0.20 * model_conf) * shrink
                + target_score_coef * hydro_model_score * alignment * shrink,
                hydro_target_cap,
            )
            hydro_band_live = min(self.POSITION_LIMITS[self.HYDRO] + 30, self.HYDRO_INVENTORY_BAND + [0, 8, 14, 20][hydro_regime] + int(round(6.0 * hydro_model_persist + 8.0 * max(0.0, model_conf - 1.0))))
            if hydro_position > hydro_target + hydro_band_live:
                buy_mult = 0.0
                sell_mult = max(sell_mult, 1.3)
            elif hydro_position < hydro_target - hydro_band_live:
                sell_mult = 0.0
                buy_mult = max(buy_mult, 1.3)

            if hydro_force_fill and abs(hydro_target - hydro_position) >= max(16, hydro_target_cap // 6):
                crossed_hydro, hydro_position, _, _ = self._cross_toward_target(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    hydro_target,
                    hydro_fair,
                    max_step=max(10, int(round(self.HYDRO_FILL_CROSS_STEP.get(hydro_regime, 14) * shrink))),
                    cross_edge=self.HYDRO_FILL_CROSS_EDGE.get(hydro_regime, 4.8) + 0.6 * max(0.0, model_conf - 0.9),
                )
                hydro_orders.extend(crossed_hydro)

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

        opt_position = int(state.position.get(self.VEV_4000, 0))
        net_option_delta = opt_position * delta_4000
        current_net_delta = float(state.position.get(self.VE, 0)) + net_option_delta
        option_edge_signal = 0.0
        ve_cash_bias_mult = 1.0

        opt_orders: list[Order] = []
        if opt_depth is not None and opt_mid is not None and fair_4000 is not None:
            spread_4000 = self._spread(opt_depth)
            spread_bucket = self._spread_bucket(spread_4000)
            option_edge_signal = self._option_state_edge(tte_bucket, ve_state, spread_bucket)
            option_budget_mult = self._option_budget_multiplier(option_edge_signal)
            ve_cash_bias_mult = self._ve_cash_bias_multiplier(option_edge_signal)
            delta_limit_live = delta_limit * (1.0 + 0.18 * (option_budget_mult - 1.0))
            opt_cap = max(20, int(round(self.OPTION4000_SOFT_CAP * shrink * option_budget_mult)))
            option_long_signal = (fair_4000 - opt_mid) + 2.4 * option_edge_signal + 0.35 * max(0.0, ve_state_score) + 0.18 * max(0.0, float(store.get("vr", 0.0)))
            if ve_state == "strong_up":
                option_long_signal += 0.25
            elif ve_state == "strong_down":
                option_long_signal -= 0.15

            desired_opt_target = 0
            if option_long_signal >= self.OPTION4000_LONG_FULL_SIGNAL:
                desired_opt_target = opt_cap
            elif option_long_signal >= self.OPTION4000_LONG_ADD_SIGNAL:
                desired_opt_target = int(round(0.55 * opt_cap))
            elif option_long_signal < self.OPTION4000_NEGATIVE_CUTOFF:
                desired_opt_target = 0
            if state.timestamp >= 92000:
                desired_opt_target = min(desired_opt_target, int(round(self.OPTION4000_LATE_TARGET_FRAC * opt_cap)))

            delta_pressure = self._clamp(current_net_delta / max(1.0, delta_limit_live), -1.0, 1.0)
            inv_pressure = self._clamp(opt_position / max(1.0, float(opt_cap)), -1.5, 1.5)
            ve_state_dir = 1.0 if ve_state == "strong_up" else -1.0 if ve_state == "strong_down" else 0.0
            center = fair_4000 - 2.8 * inv_pressure - 3.5 * delta_pressure + 0.45 * ve_state_dir
            edge = self.OPTION4000_EDGE + 0.10 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
            if option_edge_signal > 0.20:
                edge = max(4.5, edge - 0.30)
            elif option_edge_signal < -0.10:
                edge += 0.35

            buy_ref = center - edge
            sell_ref = center + edge
            base_size = max(6, int(round(self.OPTION4000_BASE_SIZE * shrink * option_budget_mult)))

            buy_room_delta = max(0, int((delta_limit_live - current_net_delta) / max(0.05, delta_4000)))
            sell_room_delta = max(0, int((delta_limit_live + current_net_delta) / max(0.05, delta_4000)))

            if desired_opt_target > opt_position and option_long_signal >= self.OPTION4000_LONG_ADD_SIGNAL:
                cross_edge = 2.4 + 0.10 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
                crossed, opt_position_after, bought, sold = self._cross_toward_target(
                    self.VEV_4000,
                    opt_depth,
                    opt_position,
                    desired_opt_target,
                    fair_4000,
                    max_step=max(10, int(round(1.4 * base_size))),
                    cross_edge=cross_edge,
                )
                if crossed:
                    opt_orders.extend(crossed)
                    opt_position = opt_position_after
                    current_net_delta += (bought - sold) * delta_4000
                    buy_room_delta = max(0, int((delta_limit_live - current_net_delta) / max(0.05, delta_4000)))
                    sell_room_delta = max(0, int((delta_limit_live + current_net_delta) / max(0.05, delta_4000)))

            enable_bid = spread_4000 >= self.OPTION4000_MIN_SPREAD and opt_position < opt_cap and current_net_delta < delta_limit_live - 5.0 and option_long_signal > self.OPTION4000_NEGATIVE_CUTOFF
            enable_ask = spread_4000 >= self.OPTION4000_MIN_SPREAD and opt_position > 0 and current_net_delta > -delta_limit_live + 5.0
            if desired_opt_target >= max(20, opt_cap // 2) and opt_position < desired_opt_target - max(12, base_size):
                enable_ask = False
            if option_long_signal <= self.OPTION4000_NEGATIVE_CUTOFF:
                enable_bid = False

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
                    qty_cap = min(self._allowable_sell(self.VEV_4000, opt_position), sell_room_delta - used_sell, max(0, opt_position))
                    qty = min(-order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, -qty))
                        used_sell += qty
            opt_orders.extend(filtered)

            if state.timestamp >= 95000 and abs(opt_position - desired_opt_target) > max(8, opt_cap // 5):
                cross_edge = 2.6 + 0.12 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
                if option_long_signal < self.OPTION4000_NEGATIVE_CUTOFF:
                    cross_edge += 0.25
                crossed, opt_position_after, bought, sold = self._cross_toward_target(
                    self.VEV_4000,
                    opt_depth,
                    opt_position,
                    desired_opt_target,
                    fair_4000,
                    max_step=max(6, base_size),
                    cross_edge=cross_edge,
                )
                if crossed:
                    opt_orders = crossed + opt_orders
                    opt_position = opt_position_after
                    current_net_delta += (bought - sold) * delta_4000
        result[self.VEV_4000] = self._compress_orders(opt_orders)

        projected_opt_position = opt_position
        if result[self.VEV_4000]:
            for order in result[self.VEV_4000]:
                projected_opt_position += int(order.quantity)
        projected_option_delta = projected_opt_position * delta_4000

        ve_position = int(state.position.get(self.VE, 0))
        ve_strong_alpha = abs(ve_micro) >= 1.0 and abs(ve_imb_l1) >= 0.35 and self._sign(ve_micro) == self._sign(ve_imb_l1)
        ve_force_fill = ve_state != "mixed" and (abs(ve_state_score) >= 0.28 or ve_strong_alpha)
        ve_alpha_target = 0
        if ve_mid is not None:
            ve_target_coef = self.CASH_TARGET_COEF[self.VE]
            ve_target_cap_live = int(round(self.CASH_TARGET_CAP[self.VE] * shrink * ve_cash_bias_mult))
            if ve_force_fill:
                ve_target_coef = max(ve_target_coef, self.VE_STRONG_TARGET_COEF)
                ve_target_cap_live = max(ve_target_cap_live, int(round(self.VE_STRONG_TARGET_CAP * shrink * ve_cash_bias_mult)))
                if ve_strong_alpha:
                    ve_target_coef *= 1.12
                    ve_target_cap_live = max(ve_target_cap_live, int(round(min(self.POSITION_LIMITS[self.VE], self.VE_STRONG_TARGET_CAP + 35) * shrink * ve_cash_bias_mult)))
            if abs(ve_state_score) >= 0.55:
                ve_target_cap_live = max(ve_target_cap_live, int(round(min(self.POSITION_LIMITS[self.VE], 180) * shrink * ve_cash_bias_mult)))
            ve_alpha_target = self._round_target(
                (ve_fair - ve_mid) * ve_target_coef * shrink * ve_cash_bias_mult,
                min(self.POSITION_LIMITS[self.VE], ve_target_cap_live),
            )
        ve_target = int(self._clamp(ve_alpha_target - self.VE_FILL_HEDGE_WEIGHT * projected_option_delta, -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE]))

        ve_orders: list[Order] = []
        if ve_depth is not None and ve_mid is not None:
            ve_buy_mult = 1.0
            ve_sell_mult = 1.0
            ve_buy_edge = self.CASH_QUOTE_EDGE[self.VE]
            ve_sell_edge = self.CASH_QUOTE_EDGE[self.VE]
            ve_strong = ve_strong_alpha

            if ve_state == "strong_up":
                ve_buy_mult, ve_sell_mult = 1.20, 0.88
                ve_buy_edge, ve_sell_edge = 1.05, 1.55
                if ve_strong and ve_micro > 0:
                    ve_buy_mult, ve_sell_mult = 1.42, 0.72
                    ve_buy_edge, ve_sell_edge = 0.90, 1.70
            elif ve_state == "strong_down":
                ve_buy_mult, ve_sell_mult = 0.88, 1.20
                ve_buy_edge, ve_sell_edge = 1.55, 1.05
                if ve_strong and ve_micro < 0:
                    ve_buy_mult, ve_sell_mult = 0.72, 1.42
                    ve_buy_edge, ve_sell_edge = 1.70, 0.90

            if option_edge_signal > 0.20:
                ve_buy_mult *= 0.92
                ve_sell_mult *= 0.92

            if ve_force_fill:
                if ve_target > ve_position:
                    ve_buy_mult *= 1.18 if ve_state == "strong_up" else 1.10
                    ve_sell_mult *= 0.84
                    ve_buy_edge = max(0.85, ve_buy_edge - 0.10)
                elif ve_target < ve_position:
                    ve_sell_mult *= 1.18 if ve_state == "strong_down" else 1.10
                    ve_buy_mult *= 0.84
                    ve_sell_edge = max(0.85, ve_sell_edge - 0.10)

            if abs(ve_position - ve_target) >= 14 or state.timestamp >= 90000:
                ve_cross_step = 22
                ve_cross_edge = self.CASH_CROSS_EDGE[self.VE]
                if ve_force_fill:
                    ve_cross_step = 34 if ve_strong else 28
                    ve_cross_edge = max(0.75, self.CASH_CROSS_EDGE[self.VE] - 0.10)
                crossed, ve_position, _, _ = self._cross_toward_target(
                    self.VE,
                    ve_depth,
                    ve_position,
                    ve_target,
                    ve_fair,
                    max_step=max(10, int(round(ve_cross_step * shrink))),
                    cross_edge=ve_cross_edge,
                )
                ve_orders.extend(crossed)
            passive, _, _ = self._passive_quotes(
                self.VE,
                ve_depth,
                ve_position,
                ve_target,
                ve_fair - ve_buy_edge,
                ve_fair + ve_sell_edge,
                max(8, int(round(self.CASH_BASE_SIZE[self.VE] * shrink * (1.25 if ve_force_fill else 1.0)))),
            )
            if passive:
                scaled_ve: list[Order] = []
                for order in passive:
                    if order.quantity > 0:
                        qty = min(self._allowable_buy(self.VE, ve_position), int(round(order.quantity * ve_buy_mult)))
                        if qty > 0:
                            scaled_ve.append(Order(order.symbol, order.price, qty))
                    else:
                        qty = min(self._allowable_sell(self.VE, ve_position), int(round((-order.quantity) * ve_sell_mult)))
                        if qty > 0:
                            scaled_ve.append(Order(order.symbol, order.price, -qty))
                ve_orders.extend(scaled_ve)
        result[self.VE] = self._compress_orders(ve_orders)

        store["t"] = int(state.timestamp)
        if hydro_mid is not None:
            store["hm"] = round(hydro_mid, 4)
        if ve_mid is not None:
            store["vm"] = round(ve_mid, 4)

        trader_data = self._save_store(store)
        conversions = 0

        logger.print(
            f"sig={sigma_base:.4f} hydro_s={hydro_model_score:.3f} hydro_raw={hydro_model_raw:.3f} hydro_p={hydro_model_persist} "
            f"ve_mid={ve_mid if ve_mid is not None else 'na'} ve_fair={ve_fair:.2f} "
            f"ve_state={ve_state} ve_score={ve_state_score:.3f} opt_sig={option_edge_signal:.3f} "
            f"ve_tgt={ve_target} v4000_fair={round(fair_4000, 2) if fair_4000 is not None else 'na'} "
            f"delta={projected_option_delta + ve_position:.1f} shrink={shrink:.2f}"
        )
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data



class LowLatencyMicroCore(Trader):
    """Standalone low-latency tradable candidate: robust core only (no option-state-edge, no strip IV solve, micro-only VE state)."""

    ALL_PRODUCTS = [Trader.HYDRO, Trader.VE, Trader.VEV_4000]
    STATIC_SIGMA = 0.24195486077066464
    OPTION_STRIP = []
    STRIKE_SIGMA_OFFSET = {}
    SIGMA_ALPHA = 0.0
    OPTION_STATE_EDGE = {}
    VE_STATE_WEIGHTS = {'micro_dev': -0.14789399043533635}
    VE_STATE_SCALE = {'micro_dev': (0.0, 0.9243296621910613)}
    VE_STATE_THRESH_UP = 0.0
    VE_STATE_THRESH_DOWN = 0.0
    HYDRO_MODEL_SCALE = {'anchor_dev': 31.934681505361674,
 'imbalance_l1': 0.05793920569220502,
 'imbalance_l3': 0.016209830795187487,
 'micro_dev': 0.23044920121476029}

    def _trade_imbalance_now(self, trades: list[Any], depth: Optional[OrderDepth]) -> tuple[float, int, float]:
        return 0.0, 0, 0.0

    def _ve_state_score(self, ve_mid, ve_micro, ve_imb_l1, ve_imb_l3, ve_ret, ve_trade_imb):
        median, std = self.VE_STATE_SCALE['micro_dev']
        score = self.VE_STATE_WEIGHTS['micro_dev'] * ((ve_micro - median) / max(1e-6, std))
        if score >= self.VE_STATE_THRESH_UP:
            return score, 'strong_up'
        if score <= self.VE_STATE_THRESH_DOWN:
            return score, 'strong_down'
        return score, 'mixed'


Trader = LowLatencyMicroCore



class SubmissionFinal20260425(Trader):
    """Final submission-grade trader: low-latency micro-core with inventory policy hardened around the 200/200/300 hard caps."""

    # Hard caps remain 200 / 200 / 300 via POSITION_LIMITS from the base strategy.
    # These are soft-policy choices underneath the hard caps:
    # - option soft cap 260 leaves 40 lots of headroom under the 300 hard option cap
    # - delta limit 190 leaves a small hedge / inventory buffer under the 200 cash limits
    OPTION4000_SOFT_CAP = 260
    DELTA_LIMIT = 190.0


Trader = SubmissionFinal20260425
