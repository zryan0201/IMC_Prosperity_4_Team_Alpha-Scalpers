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
    POSITION_LIMIT = 10
    PAIR_BIAS_ALPHA = 0.03

    PEBBLES = ["PEBBLES_XS", "PEBBLES_S", "PEBBLES_M", "PEBBLES_L", "PEBBLES_XL"]
    PEBBLES_TOTAL = 50000.0

    GROUPS = {
        "GALAXY_SOUNDS": [
            "GALAXY_SOUNDS_DARK_MATTER",
            "GALAXY_SOUNDS_BLACK_HOLES",
            "GALAXY_SOUNDS_PLANETARY_RINGS",
            "GALAXY_SOUNDS_SOLAR_WINDS",
            "GALAXY_SOUNDS_SOLAR_FLAMES",
        ],
        "SLEEP_POD": [
            "SLEEP_POD_SUEDE",
            "SLEEP_POD_LAMB_WOOL",
            "SLEEP_POD_POLYESTER",
            "SLEEP_POD_NYLON",
            "SLEEP_POD_COTTON",
        ],
        "MICROCHIP": [
            "MICROCHIP_CIRCLE",
            "MICROCHIP_OVAL",
            "MICROCHIP_SQUARE",
            "MICROCHIP_RECTANGLE",
            "MICROCHIP_TRIANGLE",
        ],
        "PEBBLES": PEBBLES,
        "ROBOT": [
            "ROBOT_VACUUMING",
            "ROBOT_MOPPING",
            "ROBOT_DISHES",
            "ROBOT_LAUNDRY",
            "ROBOT_IRONING",
        ],
        "UV_VISOR": [
            "UV_VISOR_YELLOW",
            "UV_VISOR_AMBER",
            "UV_VISOR_ORANGE",
            "UV_VISOR_RED",
            "UV_VISOR_MAGENTA",
        ],
        "TRANSLATOR": [
            "TRANSLATOR_SPACE_GRAY",
            "TRANSLATOR_ASTRO_BLACK",
            "TRANSLATOR_ECLIPSE_CHARCOAL",
            "TRANSLATOR_GRAPHITE_MIST",
            "TRANSLATOR_VOID_BLUE",
        ],
        "PANEL": ["PANEL_1X2", "PANEL_2X2", "PANEL_1X4", "PANEL_2X4", "PANEL_4X4"],
        "OXYGEN_SHAKE": [
            "OXYGEN_SHAKE_MORNING_BREATH",
            "OXYGEN_SHAKE_EVENING_BREATH",
            "OXYGEN_SHAKE_MINT",
            "OXYGEN_SHAKE_CHOCOLATE",
            "OXYGEN_SHAKE_GARLIC",
        ],
        "SNACKPACK": [
            "SNACKPACK_CHOCOLATE",
            "SNACKPACK_VANILLA",
            "SNACKPACK_PISTACHIO",
            "SNACKPACK_STRAWBERRY",
            "SNACKPACK_RASPBERRY",
        ],
    }

    PRODUCT_TO_GROUP = {
        product: group_name
        for group_name, products in GROUPS.items()
        for product in products
    }

    GROUP_OFFSETS = {
        "GALAXY_SOUNDS": {
            "GALAXY_SOUNDS_DARK_MATTER": -571.4,
            "GALAXY_SOUNDS_BLACK_HOLES": 668.8,
            "GALAXY_SOUNDS_PLANETARY_RINGS": -31.4,
            "GALAXY_SOUNDS_SOLAR_WINDS": -360.5,
            "GALAXY_SOUNDS_SOLAR_FLAMES": 294.5,
        },
        "SLEEP_POD": {
            "SLEEP_POD_SUEDE": 376.7,
            "SLEEP_POD_LAMB_WOOL": -319.3,
            "SLEEP_POD_POLYESTER": 819.9,
            "SLEEP_POD_NYLON": -1384.2,
            "SLEEP_POD_COTTON": 506.9,
        },
        "MICROCHIP": {
            "MICROCHIP_CIRCLE": -666.7,
            "MICROCHIP_OVAL": -1702.0,
            "MICROCHIP_SQUARE": 3713.1,
            "MICROCHIP_RECTANGLE": -1149.2,
            "MICROCHIP_TRIANGLE": -195.2,
        },
        "PEBBLES": {
            "PEBBLES_XS": -2595.3,
            "PEBBLES_S": -1067.6,
            "PEBBLES_M": 263.3,
            "PEBBLES_L": 174.1,
            "PEBBLES_XL": 3225.6,
        },
        "ROBOT": {
            "ROBOT_VACUUMING": -595.2,
            "ROBOT_MOPPING": 1338.3,
            "ROBOT_DISHES": 256.4,
            "ROBOT_LAUNDRY": 60.8,
            "ROBOT_IRONING": -1060.4,
        },
        "UV_VISOR": {
            "UV_VISOR_YELLOW": 663.3,
            "UV_VISOR_AMBER": -2382.5,
            "UV_VISOR_ORANGE": 132.4,
            "UV_VISOR_RED": 769.1,
            "UV_VISOR_MAGENTA": 817.6,
        },
        "TRANSLATOR": {
            "TRANSLATOR_SPACE_GRAY": -482.9,
            "TRANSLATOR_ASTRO_BLACK": -529.6,
            "TRANSLATOR_ECLIPSE_CHARCOAL": -101.1,
            "TRANSLATOR_GRAPHITE_MIST": 169.8,
            "TRANSLATOR_VOID_BLUE": 943.8,
        },
        "PANEL": {
            "PANEL_1X2": -885.5,
            "PANEL_2X2": -231.6,
            "PANEL_1X4": -410.6,
            "PANEL_2X4": 1457.2,
            "PANEL_4X4": 70.5,
        },
        "OXYGEN_SHAKE": {
            "OXYGEN_SHAKE_MORNING_BREATH": -118.2,
            "OXYGEN_SHAKE_EVENING_BREATH": -846.8,
            "OXYGEN_SHAKE_MINT": -280.3,
            "OXYGEN_SHAKE_CHOCOLATE": -561.8,
            "OXYGEN_SHAKE_GARLIC": 1807.0,
        },
        "SNACKPACK": {
            "SNACKPACK_CHOCOLATE": -200.8,
            "SNACKPACK_VANILLA": 53.1,
            "SNACKPACK_PISTACHIO": -548.3,
            "SNACKPACK_STRAWBERRY": 662.4,
            "SNACKPACK_RASPBERRY": 33.6,
        },
    }

    SNACK_PAIR_CONST = {
        "SNACKPACK_CHOCOLATE": ("SNACKPACK_VANILLA", 19940.674),
        "SNACKPACK_VANILLA": ("SNACKPACK_CHOCOLATE", 19940.674),
        "SNACKPACK_PISTACHIO": ("SNACKPACK_RASPBERRY", 19573.656),
        "SNACKPACK_RASPBERRY": ("SNACKPACK_PISTACHIO", 19573.656),
    }
    BASE_EMA_ALPHA = 0.08
    FAST_EMA_ALPHA = 0.18
    PAIR_BIAS_ALPHA = 0.03

    BOT_CONFIG: dict[str, dict[str, Any]] = {
        "TRANSLATOR_ECLIPSE_CHARCOAL": {
            "mode": "FOLLOW",
            "trigger_side": "BUY",
            "touch": "ASK_TOUCH",
            "min_qty": 4,
            "shift": 0.55,
            "limit": 1,
        },
    }
    BOT_PRODUCTS: set[str] = set(BOT_CONFIG)
    HYBRID_BOT_PRODUCTS: set[str] = {"TRANSLATOR_ECLIPSE_CHARCOAL"}

    OFFICIAL_ALLOW_PRODUCTS = {
        "TRANSLATOR_ECLIPSE_CHARCOAL",
        "MICROCHIP_SQUARE",
        "TRANSLATOR_VOID_BLUE",
        "SLEEP_POD_NYLON",
        "ROBOT_IRONING",
        "SNACKPACK_CHOCOLATE",
        "SNACKPACK_VANILLA",
        "SNACKPACK_STRAWBERRY",
    }
    OFFICIAL_BAN_PRODUCTS = {
        "MICROCHIP_RECTANGLE",
        "PANEL_4X4",
        "PANEL_2X2",
        "SLEEP_POD_COTTON",
        "SLEEP_POD_LAMB_WOOL",
        "ROBOT_LAUNDRY",
        "TRANSLATOR_GRAPHITE_MIST",
        "UV_VISOR_AMBER",
    }

    SNACK_PRODUCTS = {
        "SNACKPACK_CHOCOLATE",
        "SNACKPACK_VANILLA",
        "SNACKPACK_STRAWBERRY",
    }

    STATE_PLAN = {
        "SNACKPACK_CHOCOLATE": {
            "TREND": "FOLLOW_READY",
            "RANGE": "REVERT_READY",
            "HIGH_VOL_UNCERTAIN": "AVOID_OR_DE-RISK",
            "MIXED": "FOLLOW_SELECTIVE",
        },
        "SNACKPACK_STRAWBERRY": {
            "TREND": "FOLLOW_SELECTIVE",
            "RANGE": "REVERT_SELECTIVE",
            "HIGH_VOL_UNCERTAIN": "AVOID_OR_DE-RISK",
            "MIXED": "WATCH_ONLY",
        },
        "SNACKPACK_VANILLA": {
            "TREND": "FOLLOW_SELECTIVE",
            "RANGE": "REVERT_READY",
            "HIGH_VOL_UNCERTAIN": "AVOID_OR_DE-RISK",
            "MIXED": "FOLLOW_SELECTIVE",
        },
    }

    FOLLOW_ACTIONS = {"FOLLOW_READY", "FOLLOW_SELECTIVE"}
    REVERT_ACTIONS = {"REVERT_READY", "REVERT_SELECTIVE", "SMALL_REVERT"}
    RISK_OFF_ACTIONS = {"WATCH_ONLY", "AVOID_OR_DE-RISK"}

    STABILIZER_PRODUCTS: set[str] = {
        "MICROCHIP_SQUARE",
        "TRANSLATOR_VOID_BLUE",
        "SLEEP_POD_NYLON",
        "ROBOT_IRONING",
    }
    STABILIZER_ALLOWED_STATES: dict[str, set[str]] = {
        "MICROCHIP_SQUARE": {"RANGE", "MIXED"},
        "TRANSLATOR_VOID_BLUE": {"RANGE", "MIXED"},
        "SLEEP_POD_NYLON": {"RANGE", "MIXED"},
        "ROBOT_IRONING": {"RANGE", "MIXED"},
    }

    PASSIVE_CORE_PRODUCTS = set(STATE_PLAN)
    ACTIVE_PRODUCTS = set(PASSIVE_CORE_PRODUCTS) | BOT_PRODUCTS | STABILIZER_PRODUCTS
    PASSIVE_ONLY_PRODUCTS = set(PASSIVE_CORE_PRODUCTS) | STABILIZER_PRODUCTS

    PRODUCT_LIMITS = {product: int(cfg["limit"]) for product, cfg in BOT_CONFIG.items()} | {
        "SNACKPACK_CHOCOLATE": 2,
        "SNACKPACK_STRAWBERRY": 1,
        "SNACKPACK_VANILLA": 1,
        "MICROCHIP_SQUARE": 1,
        "TRANSLATOR_VOID_BLUE": 1,
        "SLEEP_POD_NYLON": 1,
        "ROBOT_IRONING": 1,
    }

    FAST_PRODUCTS = {
        "SNACKPACK_CHOCOLATE",
        "SNACKPACK_STRAWBERRY",
        "SNACKPACK_VANILLA",
        "TRANSLATOR_ECLIPSE_CHARCOAL",
        "MICROCHIP_SQUARE",
    }
    EARLY_ALPHA_END = {
        "TRANSLATOR_ECLIPSE_CHARCOAL": 18000,
    }
    OPENING_STRIKE = {
        "TRANSLATOR_ECLIPSE_CHARCOAL": {
            "min_visible": 3,
            "min_edge": 155.0,
            "min_spread": 8.0,
            "limit": 1,
            "quote_size": 1,
        },
    }

    OPEN_START = {
        "TRANSLATOR_ECLIPSE_CHARCOAL": 2600,
        "SNACKPACK_CHOCOLATE": 1800,
        "SNACKPACK_VANILLA": 1900,
        "SNACKPACK_STRAWBERRY": 2400,
        "MICROCHIP_SQUARE": 4000,
        "TRANSLATOR_VOID_BLUE": 4000,
        "SLEEP_POD_NYLON": 4200,
        "ROBOT_IRONING": 4200,
    }
    OPEN_CADENCE = {
        "SNACKPACK_CHOCOLATE": 300,
        "SNACKPACK_VANILLA": 300,
        "SNACKPACK_STRAWBERRY": 500,
        "MICROCHIP_SQUARE": 700,
        "TRANSLATOR_VOID_BLUE": 700,
        "SLEEP_POD_NYLON": 900,
        "ROBOT_IRONING": 900,
    }
    OPEN_PHASE = {
        "SNACKPACK_CHOCOLATE": 0,
        "SNACKPACK_VANILLA": 100,
        "SNACKPACK_STRAWBERRY": 200,
        "MICROCHIP_SQUARE": 0,
        "TRANSLATOR_VOID_BLUE": 100,
        "SLEEP_POD_NYLON": 200,
        "ROBOT_IRONING": 300,
    }
    PRODUCT_COOLDOWN = {
        "TRANSLATOR_ECLIPSE_CHARCOAL": 700,
        "SNACKPACK_CHOCOLATE": 500,
        "SNACKPACK_VANILLA": 700,
        "SNACKPACK_STRAWBERRY": 900,
        "MICROCHIP_SQUARE": 1200,
        "TRANSLATOR_VOID_BLUE": 1200,
        "SLEEP_POD_NYLON": 1500,
        "ROBOT_IRONING": 1500,
    }
    EXECUTION_CONFIG: dict[str, dict[str, float]] = {
        "TRANSLATOR_ECLIPSE_CHARCOAL": {
            "quote_mult": 0.93,
            "cross_mult": 0.92,
            "min_quote": 0.9,
            "min_cross": 0.7,
            "skew_mult": 0.84,
            "urgency_cap": 3,
            "aggr_after": 2,
            "aggr_start": 3800,
            "visible_trigger": 2,
            "strong_signal": 1.12,
        },
        "SNACKPACK_CHOCOLATE": {
            "quote_mult": 0.94,
            "cross_mult": 0.93,
            "min_quote": 0.95,
            "min_cross": 0.8,
            "skew_mult": 0.86,
            "urgency_cap": 3,
            "aggr_after": 2,
            "aggr_start": 4200,
            "visible_trigger": 0,
            "strong_signal": 0.62,
        },
        "MICROCHIP_SQUARE": {
            "quote_mult": 0.92,
            "cross_mult": 0.92,
            "min_quote": 1.0,
            "min_cross": 1.0,
            "skew_mult": 0.82,
            "urgency_cap": 2,
            "aggr_after": 2,
            "aggr_start": 62000,
            "visible_trigger": 0,
            "strong_signal": 0.95,
        },
    }
    EXECUTION_OVERRIDE_PRODUCTS = {
        "TRANSLATOR_ECLIPSE_CHARCOAL",
        "SNACKPACK_CHOCOLATE",
    }
    EXECUTION_OVERRIDE_LIMITS = {
        "TRANSLATOR_ECLIPSE_CHARCOAL": 1,
        "SNACKPACK_CHOCOLATE": 1,
    }
    SLEEVE_GROSS_LIMITS = {
        "SNACK": 3,
        "STABILIZER": 2,
    }

    DISABLED_PRODUCTS = (set(PRODUCT_TO_GROUP) - ACTIVE_PRODUCTS) | OFFICIAL_BAN_PRODUCTS

    def _default_store(self) -> dict[str, Any]:
        return {"t": -1, "m": {}, "b": {}, "q": {}, "x": {}, "r": {}, "c": {}, "e": {}, "u": {}, "g": {}}

    def _load_store(self, trader_data: str) -> dict[str, Any]:
        if not trader_data:
            return self._default_store()
        try:
            loaded = json.loads(trader_data)
        except Exception:
            return self._default_store()
        store = self._default_store()
        if isinstance(loaded, dict):
            if isinstance(loaded.get("m"), dict):
                store["m"] = loaded["m"]
            if isinstance(loaded.get("b"), dict):
                store["b"] = loaded["b"]
            if isinstance(loaded.get("q"), dict):
                store["q"] = loaded["q"]
            if isinstance(loaded.get("x"), dict):
                store["x"] = loaded["x"]
            if isinstance(loaded.get("r"), dict):
                store["r"] = loaded["r"]
            if isinstance(loaded.get("c"), dict):
                store["c"] = loaded["c"]
            if isinstance(loaded.get("e"), dict):
                store["e"] = loaded["e"]
            if isinstance(loaded.get("u"), dict):
                store["u"] = loaded["u"]
            if isinstance(loaded.get("g"), dict):
                store["g"] = loaded["g"]
            if "t" in loaded:
                store["t"] = int(loaded["t"])
        return store

    def _save_store(self, store: dict[str, Any]) -> str:
        mids = {k: round(float(v), 3) for k, v in store.get("m", {}).items()}
        bias = {k: round(float(v), 3) for k, v in store.get("b", {}).items()}
        quotes = {}
        for product, snapshot in store.get("q", {}).items():
            if isinstance(snapshot, (list, tuple)) and len(snapshot) == 4:
                quotes[product] = [
                    int(snapshot[0]),
                    int(snapshot[1]),
                    round(float(snapshot[2]), 3),
                    round(float(snapshot[3]), 3),
                ]
        seen = {k: int(v) for k, v in store.get("x", {}).items()}
        cooldowns = {k: int(v) for k, v in store.get("c", {}).items()}
        early = {k: int(v) for k, v in store.get("e", {}).items()}
        urgency = {k: int(v) for k, v in store.get("u", {}).items()}
        override_counts = {k: int(v) for k, v in store.get("g", {}).items()}
        regimes = {}
        for product, snapshot in store.get("r", {}).items():
            if isinstance(snapshot, (list, tuple)) and len(snapshot) == 9:
                regimes[product] = [round(float(value), 4) for value in snapshot]
        payload = {"t": int(store.get("t", -1)), "m": mids, "b": bias, "q": quotes, "x": seen, "r": regimes, "c": cooldowns, "e": early, "u": urgency, "g": override_counts}
        return json.dumps(payload, separators=(",", ":"))

    def _reset_if_new_day(self, store: dict[str, Any], timestamp: int) -> None:
        last_timestamp = int(store.get("t", -1))
        if last_timestamp >= 0 and timestamp < last_timestamp:
            store.clear()
            store.update(self._default_store())

    def _best_bid_ask(self, depth: OrderDepth) -> tuple[Optional[int], Optional[int]]:
        best_bid = max(depth.buy_orders) if depth.buy_orders else None
        best_ask = min(depth.sell_orders) if depth.sell_orders else None
        return best_bid, best_ask

    def _mid_price(self, depth: Optional[OrderDepth]) -> Optional[float]:
        if depth is None:
            return None
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is not None and best_ask is not None:
            return (best_bid + best_ask) / 2.0
        if best_bid is not None:
            return float(best_bid)
        if best_ask is not None:
            return float(best_ask)
        return None

    def _spread(self, depth: Optional[OrderDepth]) -> float:
        if depth is None:
            return 0.0
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        return float(best_ask - best_bid)

    def _top_imbalance(self, depth: Optional[OrderDepth]) -> float:
        if depth is None:
            return 0.0
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        bid_volume = abs(int(depth.buy_orders.get(best_bid, 0)))
        ask_volume = abs(int(depth.sell_orders.get(best_ask, 0)))
        total = bid_volume + ask_volume
        if total <= 0:
            return 0.0
        return (bid_volume - ask_volume) / total

    def _ema_alpha(self, product: str) -> float:
        return self.FAST_EMA_ALPHA if product in self.FAST_PRODUCTS else self.BASE_EMA_ALPHA

    def _update_mid_ema(self, store: dict[str, Any], product: str, mid: Optional[float]) -> Optional[float]:
        if mid is None:
            value = store["m"].get(product)
            return float(value) if value is not None else None
        prev = store["m"].get(product)
        if prev is None:
            ema = float(mid)
        else:
            alpha = self._ema_alpha(product)
            ema = (1.0 - alpha) * float(prev) + alpha * float(mid)
        store["m"][product] = ema
        return ema

    def _update_regime_state(
        self,
        store: dict[str, Any],
        product: str,
        mid: float,
        spread: float,
    ) -> dict[str, float | str | int]:
        snapshot = store.get("r", {}).get(product)
        if not isinstance(snapshot, (list, tuple)) or len(snapshot) != 9:
            snapshot = [
                float(mid),
                float(mid),
                float(mid),
                max(1.0, float(spread)),
                max(1.0, float(spread)),
                0.0,
                max(1.0, float(spread)),
                0.0,
                float(mid),
            ]

        fast, medium, slow, atr_fast, atr_slow, dir_ema, vol_ema, jump_ema, last_mid = [float(v) for v in snapshot]
        delta = float(mid) - last_mid
        abs_delta = abs(delta)
        tr = max(float(spread), abs_delta, 1.0)

        fast = 0.18 * float(mid) + 0.82 * fast
        medium = 0.08 * float(mid) + 0.92 * medium
        slow = 0.04 * float(mid) + 0.96 * slow
        atr_fast = 0.18 * tr + 0.82 * atr_fast
        atr_slow = 0.05 * tr + 0.95 * atr_slow
        dir_ema = 0.20 * delta + 0.80 * dir_ema
        vol_ema = 0.20 * abs_delta + 0.80 * vol_ema

        jump_flag = 1.0 if abs_delta > max(1.5 * float(spread), 2.6 * max(vol_ema, 1e-6)) else 0.0
        jump_ema = 0.10 * jump_flag + 0.90 * jump_ema

        store["r"][product] = [fast, medium, slow, atr_fast, atr_slow, dir_ema, vol_ema, jump_ema, float(mid)]

        atr_ref = max(1.0, atr_fast)
        vol_ref = max(1e-6, vol_ema)
        directionality = min(1.5, abs(dir_ema) / vol_ref) / 1.5
        slope_signal = (abs(fast - medium) + 0.7 * abs(medium - slow)) / atr_ref
        slope_norm = min(2.5, slope_signal) / 2.5
        dist_norm = min(2.0, abs(float(mid) - medium) / atr_ref) / 2.0
        vol_ratio = atr_fast / max(1.0, atr_slow)

        trend_score = 0.45 * directionality + 0.35 * slope_norm + 0.20 * dist_norm
        range_distance = abs(float(mid) - medium) / atr_ref
        range_score = (
            0.55 * (1.0 - directionality)
            + 0.25 * (1.0 - slope_norm)
            + 0.20 * (1.0 - min(1.0, range_distance / 1.25))
        )

        if vol_ratio >= 1.55 or jump_ema >= 0.12:
            regime_state = "HIGH_VOL_UNCERTAIN"
        elif trend_score >= 0.63 and abs(fast - slow) >= 0.35 * atr_ref:
            regime_state = "TREND"
        elif range_score >= 0.58 and range_distance <= 1.35:
            regime_state = "RANGE"
        else:
            regime_state = "MIXED"

        return {
            "state": regime_state,
            "trend_bias": 1 if fast >= slow else -1,
            "trend_score": trend_score,
            "range_score": range_score,
            "vol_ratio": vol_ratio,
            "jump_ema": jump_ema,
            "atr": atr_fast,
            "range_distance": range_distance,
        }

    def _state_action(self, product: str, regime_state: str) -> str:
        return self.STATE_PLAN.get(product, {}).get(regime_state, "WATCH_ONLY")

    def _action_limit(self, product: str, action: str) -> int:
        base = self.PRODUCT_LIMITS.get(product, 1)
        if action in self.RISK_OFF_ACTIONS:
            return 0
        if action == "SMALL_REVERT":
            return 1
        if action.endswith("SELECTIVE"):
            return max(1, min(base, 1))
        return base

    def _action_params(self, action: str, spread: float) -> tuple[float, float, float, int]:
        if action == "FOLLOW_READY":
            return max(0.8, 0.16 * spread), max(0.6, 0.12 * spread), max(0.9, 0.16 * spread), 1
        if action == "FOLLOW_SELECTIVE":
            return max(1.0, 0.20 * spread), max(0.8, 0.14 * spread), max(1.05, 0.20 * spread), 1
        if action == "REVERT_READY":
            return max(0.9, 0.18 * spread), max(0.7, 0.14 * spread), max(1.0, 0.22 * spread), 1
        if action == "REVERT_SELECTIVE":
            return max(1.2, 0.24 * spread), max(0.8, 0.16 * spread), max(1.15, 0.24 * spread), 1
        if action == "SMALL_REVERT":
            return max(1.5, 0.30 * spread), max(1.0, 0.18 * spread), max(1.35, 0.28 * spread), 1
        return max(1.2, 0.25 * spread), max(0.9, 0.16 * spread), max(1.2, 0.24 * spread), 1

    def _min_spread_for_action(self, action: str) -> float:
        if action in {"FOLLOW_READY", "REVERT_READY"}:
            return 6.0
        if action in {"FOLLOW_SELECTIVE", "REVERT_SELECTIVE"}:
            return 7.0
        if action == "SMALL_REVERT":
            return 8.0
        return 99.0

    def _baseline_fair(
        self,
        state: TradingState,
        store: dict[str, Any],
        product: str,
        mid: float,
        mids: dict[str, float],
        action: str,
    ) -> float:
        fair = float(store["m"].get(product, mid))

        group_fair = self._group_fair(product, mids)
        if group_fair is not None:
            group_weight = 0.52 if action in self.REVERT_ACTIONS else 0.20
            fair = (1.0 - group_weight) * fair + group_weight * group_fair

        if product == "PEBBLES_S":
            pebble_fair = self._pebble_fair(product, mids)
            if pebble_fair is not None:
                pebble_weight = 0.80 if action in self.REVERT_ACTIONS else 0.35
                fair = (1.0 - pebble_weight) * fair + pebble_weight * pebble_fair

        if product in self.SNACK_PAIR_CONST:
            snack_pair_fair, raw_pair_fair = self._snack_pair_fair(store, product, mids)
            if snack_pair_fair is not None and raw_pair_fair is not None:
                pair_weight = 0.70 if action in self.REVERT_ACTIONS else 0.35
                fair = (1.0 - pair_weight) * fair + pair_weight * snack_pair_fair
                self._update_pair_bias(store, product, raw_pair_fair, mid)

        observation_fair = self._observation_fair(state, product)
        if observation_fair is not None:
            fair = 0.75 * fair + 0.25 * observation_fair
        return fair

    def _stabilizer_fair(
        self,
        state: TradingState,
        store: dict[str, Any],
        product: str,
        mid: float,
        mids: dict[str, float],
    ) -> float:
        fair = float(store["m"].get(product, mid))
        group_fair = self._group_fair(product, mids)
        if group_fair is not None:
            fair = 0.62 * fair + 0.38 * group_fair
        observation_fair = self._observation_fair(state, product)
        if observation_fair is not None:
            fair = 0.78 * fair + 0.22 * observation_fair
        return fair

    def _group_fair(self, product: str, mids: dict[str, float]) -> Optional[float]:
        group_name = self.PRODUCT_TO_GROUP.get(product)
        if group_name is None:
            return None
        group_products = self.GROUPS[group_name]
        if not all(other in mids for other in group_products):
            return None
        group_mean = sum(mids[other] for other in group_products) / len(group_products)
        return group_mean + self.GROUP_OFFSETS[group_name][product]

    def _pebble_fair(self, product: str, mids: dict[str, float]) -> Optional[float]:
        if not all(other in mids for other in self.PEBBLES):
            return None
        total_mid = sum(mids[other] for other in self.PEBBLES)
        return self.PEBBLES_TOTAL - total_mid + mids[product]

    def _snack_pair_fair(self, store: dict[str, Any], product: str, mids: dict[str, float]) -> tuple[Optional[float], Optional[float]]:
        pair_info = self.SNACK_PAIR_CONST.get(product)
        if pair_info is None:
            return None, None
        partner, constant = pair_info
        if partner not in mids:
            return None, None
        raw_fair = constant - mids[partner]
        bias = float(store["b"].get(product, 0.0))
        return raw_fair - bias, raw_fair

    def _update_pair_bias(self, store: dict[str, Any], product: str, raw_fair: float, mid: float) -> None:
        observed = raw_fair - mid
        prev = float(store["b"].get(product, 0.0))
        store["b"][product] = (1.0 - self.PAIR_BIAS_ALPHA) * prev + self.PAIR_BIAS_ALPHA * observed

    def _observation_fair(self, state: TradingState, product: str) -> Optional[float]:
        plain = getattr(state.observations, "plainValueObservations", {})
        if isinstance(plain, dict) and product in plain:
            try:
                return float(plain[product])
            except Exception:
                pass

        conversion = getattr(state.observations, "conversionObservations", {})
        if product in conversion:
            observation = conversion[product]
            try:
                return (float(observation.bidPrice) + float(observation.askPrice)) / 2.0
            except Exception:
                return None
        return None

    def _record_book_snapshot(self, store: dict[str, Any], product: str, depth: OrderDepth, mid: Optional[float]) -> None:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None or mid is None:
            return
        store["q"][product] = [int(best_bid), int(best_ask), float(mid), float(best_ask - best_bid)]

    def _extract_bot_signal(self, state: TradingState, store: dict[str, Any], product: str) -> Optional[dict[str, Any]]:
        config = self.BOT_CONFIG.get(product)
        if config is None:
            return None
        snapshot = store.get("q", {}).get(product)
        if not isinstance(snapshot, (list, tuple)) or len(snapshot) != 4:
            return None
        trades = state.market_trades.get(product, [])
        if not trades:
            return None

        prev_bid = float(snapshot[0])
        prev_ask = float(snapshot[1])
        prev_mid = float(snapshot[2])
        prev_spread = max(1.0, float(snapshot[3]))
        last_seen = int(store.get("x", {}).get(product, -1))

        fresh_trades = []
        max_seen = last_seen
        for trade in trades:
            trade_ts = int(getattr(trade, "timestamp", state.timestamp))
            if trade_ts > max_seen:
                max_seen = trade_ts
            if trade_ts > last_seen:
                fresh_trades.append(trade)
        store["x"][product] = max_seen
        if not fresh_trades:
            return None

        buy_qty = 0
        sell_qty = 0
        buy_touch_qty = 0
        sell_touch_qty = 0
        ask_touch_price = prev_ask - max(1.0, 0.20 * prev_spread)
        bid_touch_price = prev_bid + max(1.0, 0.20 * prev_spread)

        for trade in fresh_trades:
            price = float(trade.price)
            qty = abs(int(trade.quantity))
            if price >= ask_touch_price or price > prev_mid:
                buy_qty += qty
                if price >= ask_touch_price:
                    buy_touch_qty += qty
            elif price <= bid_touch_price or price < prev_mid:
                sell_qty += qty
                if price <= bid_touch_price:
                    sell_touch_qty += qty

        trigger_side: Optional[str] = None
        touch_bucket: Optional[str] = None
        trigger_qty = 0
        if buy_qty >= int(config["min_qty"]) and buy_qty > sell_qty * 1.2 and buy_touch_qty >= max(1, int(0.5 * buy_qty)):
            trigger_side = "BUY"
            touch_bucket = "ASK_TOUCH"
            trigger_qty = buy_qty
        elif sell_qty >= int(config["min_qty"]) and sell_qty > buy_qty * 1.2 and sell_touch_qty >= max(1, int(0.5 * sell_qty)):
            trigger_side = "SELL"
            touch_bucket = "BID_TOUCH"
            trigger_qty = sell_qty

        if trigger_side != config["trigger_side"] or touch_bucket != config["touch"]:
            return None

        trade_dir = 1 if trigger_side == "BUY" else -1
        target_dir = trade_dir if config["mode"] == "FOLLOW" else -trade_dir
        strength = min(1.4, trigger_qty / max(1.0, float(config["min_qty"])))
        return {
            "mode": config["mode"],
            "trigger_side": trigger_side,
            "touch": touch_bucket,
            "target_dir": target_dir,
            "strength": strength,
            "shift": float(config["shift"]),
            "fresh_qty": trigger_qty,
        }

    def _aggressive_and_passive_orders(
        self,
        product: str,
        depth: OrderDepth,
        fair: float,
        position: int,
        limit: int,
        allow_aggressive: bool,
        cross_edge: float,
        unwind_edge: float,
        quote_edge: float,
        quote_size: int,
        prefer_dir: int = 0,
        only_unwind: bool = False,
        inventory_skew_mult: float = 1.1,
    ) -> list[Order]:
        orders: list[Order] = []
        best_bid, best_ask = self._best_bid_ask(depth)

        projected = position
        allow_buy_entry = prefer_dir >= 0
        allow_sell_entry = prefer_dir <= 0
        if allow_aggressive:
            if (not only_unwind or projected < 0) and (allow_buy_entry or projected < 0):
                for ask_price, ask_volume in sorted(depth.sell_orders.items()):
                    available = abs(int(ask_volume))
                    threshold = fair + unwind_edge if projected < 0 else fair - cross_edge
                    if float(ask_price) > threshold:
                        break
                    qty = min(available, limit - projected)
                    if qty <= 0:
                        break
                    orders.append(Order(product, int(ask_price), int(qty)))
                    projected += qty
                    if only_unwind and projected >= 0:
                        break

            if (not only_unwind or projected > 0) and (allow_sell_entry or projected > 0):
                for bid_price, bid_volume in sorted(depth.buy_orders.items(), reverse=True):
                    available = abs(int(bid_volume))
                    threshold = fair - unwind_edge if projected > 0 else fair + cross_edge
                    if float(bid_price) < threshold:
                        break
                    qty = min(available, limit + projected)
                    if qty <= 0:
                        break
                    orders.append(Order(product, int(bid_price), -int(qty)))
                    projected -= qty
                    if only_unwind and projected <= 0:
                        break

        if best_bid is None or best_ask is None:
            return orders

        inventory_skew = (projected / limit) * quote_edge * inventory_skew_mult
        raw_bid = math.floor(fair - quote_edge - inventory_skew)
        raw_ask = math.ceil(fair + quote_edge - inventory_skew)

        bid_quote = min(raw_bid, best_bid + 1)
        ask_quote = max(raw_ask, best_ask - 1)
        if bid_quote >= best_ask:
            bid_quote = best_ask - 1
        if ask_quote <= best_bid:
            ask_quote = best_bid + 1

        if only_unwind:
            if projected < 0 and bid_quote < best_ask:
                bid_size = min(quote_size, -projected)
                if bid_size > 0:
                    orders.append(Order(product, int(bid_quote), int(bid_size)))
            elif projected > 0 and ask_quote > best_bid:
                ask_size = min(quote_size, projected)
                if ask_size > 0:
                    orders.append(Order(product, int(ask_quote), -int(ask_size)))
            return orders

        if projected < limit and bid_quote < best_ask and (allow_buy_entry or projected < 0):
            bid_size = min(quote_size, limit - projected)
            if abs(projected) >= 8 and projected > 0:
                bid_size = 0
            if bid_size > 0:
                orders.append(Order(product, int(bid_quote), int(bid_size)))

        if projected > -limit and ask_quote > best_bid and (allow_sell_entry or projected > 0):
            ask_size = min(quote_size, limit + projected)
            if abs(projected) >= 8 and projected < 0:
                ask_size = 0
            if ask_size > 0:
                orders.append(Order(product, int(ask_quote), -int(ask_size)))

        return orders

    def _params_for(self, product: str, spread: float, has_observation: bool) -> tuple[float, float, float, int]:
        if product in self.PASSIVE_ONLY_PRODUCTS:
            return max(3.0, 0.95 * spread), max(0.8, 0.20 * spread), max(1.5, 0.38 * spread), 1
        if product in self.BOT_PRODUCTS:
            return max(0.8, 0.22 * spread), max(0.6, 0.12 * spread), max(0.9, 0.18 * spread), 1
        if has_observation:
            return max(1.5, 0.45 * spread), max(0.75, 0.20 * spread), max(1.25, 0.24 * spread), 1
        return max(1.5, 0.55 * spread), max(0.75, 0.24 * spread), max(1.25, 0.30 * spread), 1

    def _position_limit_for(self, product: str) -> int:
        return self.PRODUCT_LIMITS.get(product, 0)

    def _sleeve_gross_position(self, state: TradingState, products: set[str]) -> int:
        return sum(abs(int(state.position.get(product, 0))) for product in products)

    def _open_gate(self, store: dict[str, Any], product: str, timestamp: int, position: int) -> bool:
        if position != 0:
            return True
        if timestamp < self.OPEN_START.get(product, 0):
            return False
        cooldown = self.PRODUCT_COOLDOWN.get(product, 0)
        last_open = int(store.get("c", {}).get(product, -10**9))
        if timestamp - last_open < cooldown:
            return False
        cadence = self.OPEN_CADENCE.get(product)
        if cadence:
            phase = self.OPEN_PHASE.get(product, 0)
            if timestamp % cadence != phase:
                return False
        return True

    def _record_open_attempt(self, store: dict[str, Any], product: str, timestamp: int, position: int, orders: list[Order]) -> None:
        if position == 0 and orders:
            store.setdefault("c", {})[product] = int(timestamp)

    def _early_alpha_used(self, store: dict[str, Any], product: str) -> bool:
        return bool(int(store.get("e", {}).get(product, 0)))

    def _mark_early_alpha_used(self, store: dict[str, Any], product: str) -> None:
        store.setdefault("e", {})[product] = 1

    def _reset_execution_urgency(self, store: dict[str, Any], product: str) -> None:
        store.setdefault("u", {}).pop(product, None)

    def _prime_execution_signal(self, store: dict[str, Any], product: str) -> int:
        cfg = self.EXECUTION_CONFIG.get(product)
        if cfg is None:
            return 0
        prev = int(store.setdefault("u", {}).get(product, 0))
        nxt = min(int(cfg["urgency_cap"]), prev + 1)
        store["u"][product] = nxt
        return nxt

    def _execution_urgency(self, store: dict[str, Any], product: str) -> int:
        return int(store.get("u", {}).get(product, 0))

    def _execution_override_gate(self, store: dict[str, Any], product: str, timestamp: int, position: int) -> bool:
        if position != 0 or product not in self.EXECUTION_OVERRIDE_PRODUCTS:
            return False
        cfg = self.EXECUTION_CONFIG.get(product)
        if cfg is None:
            return False
        used = int(store.get("g", {}).get(product, 0))
        if used >= int(self.EXECUTION_OVERRIDE_LIMITS.get(product, 0)):
            return False
        urgency = self._execution_urgency(store, product)
        return urgency >= int(cfg["aggr_after"]) and timestamp >= int(cfg["aggr_start"])

    def _record_execution_override(self, store: dict[str, Any], product: str) -> None:
        store.setdefault("g", {})[product] = int(store.get("g", {}).get(product, 0)) + 1
        self._reset_execution_urgency(store, product)

    def _execution_tune(
        self,
        store: dict[str, Any],
        product: str,
        position: int,
        cross_edge: float,
        quote_edge: float,
        signal_strength: float,
        visible_qty: int,
        timestamp: int,
        allow_aggressive: bool,
    ) -> tuple[float, float, float, bool]:
        cfg = self.EXECUTION_CONFIG.get(product)
        if cfg is None or position != 0:
            return cross_edge, quote_edge, 1.1, allow_aggressive
        urgency = self._execution_urgency(store, product)
        if urgency <= 0:
            return cross_edge, quote_edge, 1.1, allow_aggressive
        tight_steps = max(1, urgency)
        tuned_cross = max(float(cfg["min_cross"]), cross_edge * (float(cfg["cross_mult"]) ** tight_steps))
        tuned_quote = max(float(cfg["min_quote"]), quote_edge * (float(cfg["quote_mult"]) ** tight_steps))
        can_aggressive = allow_aggressive or (
            urgency >= int(cfg["aggr_after"])
            and timestamp >= int(cfg["aggr_start"])
            and (visible_qty >= int(cfg["visible_trigger"]) or signal_strength >= float(cfg["strong_signal"]))
        )
        return tuned_cross, tuned_quote, float(cfg["skew_mult"]), can_aggressive

    def _stabilizer_prefer_dir(self, product: str, mid: float, fair: float, spread: float) -> int:
        edge = fair - mid
        min_edge = {
            "MICROCHIP_SQUARE": max(4.0, 0.42 * spread),
            "TRANSLATOR_VOID_BLUE": max(3.5, 0.38 * spread),
            "SLEEP_POD_NYLON": max(4.5, 0.45 * spread),
            "ROBOT_IRONING": max(4.0, 0.40 * spread),
        }.get(product, max(3.5, 0.40 * spread))
        if abs(edge) < min_edge:
            return 0
        return 1 if edge > 0 else -1

    def _imbalance_weight_for(self, product: str) -> float:
        if product in self.PASSIVE_ONLY_PRODUCTS:
            return 0.02
        if product in self.BOT_PRODUCTS:
            return 0.04
        return 0.08

    def _group_weight_for(self, product: str) -> float:
        if product in self.BOT_PRODUCTS:
            return 0.06
        if product in self.PASSIVE_ONLY_PRODUCTS:
            return 0.12
        return 0.14

    def _allow_aggressive_for(self, product: str, timestamp: int) -> bool:
        return product in self.BOT_PRODUCTS and timestamp >= 2500

    def _opening_core(self, product: str) -> bool:
        return product in {"SLEEP_POD_COTTON"}

    def _min_spread_to_quote(self, product: str) -> float:
        if product in self.PASSIVE_ONLY_PRODUCTS:
            return 8.0
        if product in self.BOT_PRODUCTS:
            return 6.0
        return 8.0

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)

        mids: dict[str, float] = {}
        regime_info: dict[str, dict[str, float | str | int]] = {}
        for product, depth in state.order_depths.items():
            mid = self._mid_price(depth)
            ema = self._update_mid_ema(store, product, mid)
            if mid is not None:
                mids[product] = mid
                regime_info[product] = self._update_regime_state(store, product, mid, max(2.0, self._spread(depth)))
            elif ema is not None:
                mids[product] = ema

        bot_signals: dict[str, dict[str, Any]] = {}
        for product in self.BOT_PRODUCTS:
            signal = self._extract_bot_signal(state, store, product)
            if signal is not None:
                bot_signals[product] = signal

        result: dict[str, list[Order]] = {}
        conversions = 0
        snack_gross = self._sleeve_gross_position(state, self.SNACK_PRODUCTS)
        stabilizer_gross = self._sleeve_gross_position(state, self.STABILIZER_PRODUCTS)

        for product, depth in state.order_depths.items():
            if product not in self.ACTIVE_PRODUCTS or product in self.DISABLED_PRODUCTS:
                result[product] = []
                continue
            if not depth.buy_orders and not depth.sell_orders:
                result[product] = []
                continue

            position = int(state.position.get(product, 0))
            mid = mids.get(product)
            if mid is None:
                result[product] = []
                continue

            spread = max(2.0, self._spread(depth))
            regime = regime_info.get(product, {"state": "MIXED", "trend_bias": 1, "atr": spread, "range_distance": 0.0})
            regime_state = str(regime.get("state", "MIXED"))
            visible_trades = state.market_trades.get(product, [])
            visible_qty = sum(abs(int(trade.quantity)) for trade in visible_trades)

            if position == 0 and not self._early_alpha_used(store, product):
                early_end = self.EARLY_ALPHA_END.get(product)
                if early_end is not None and state.timestamp <= early_end:
                    strike = self.OPENING_STRIKE[product]
                    fair = self._stabilizer_fair(state, store, product, mid, mids)
                    deviation = fair - mid
                    if visible_qty >= strike["min_visible"] and deviation >= strike["min_edge"] and spread >= strike["min_spread"]:
                        orders = self._aggressive_and_passive_orders(
                            product=product,
                            depth=depth,
                            fair=fair,
                            position=position,
                            limit=int(strike["limit"]),
                            allow_aggressive=True,
                            cross_edge=max(0.7, 0.12 * spread),
                            unwind_edge=max(0.6, 0.12 * spread),
                            quote_edge=max(1.1, 0.22 * spread),
                            quote_size=int(strike["quote_size"]),
                            prefer_dir=1,
                        )
                        if orders:
                            result[product] = orders
                            self._record_open_attempt(store, product, state.timestamp, position, orders)
                            self._mark_early_alpha_used(store, product)
                            continue

            if product in self.BOT_PRODUCTS:
                fair = self._stabilizer_fair(state, store, product, mid, mids)
                signal = bot_signals.get(product)
                if signal is None:
                    if position == 0:
                        self._reset_execution_urgency(store, product)
                        result[product] = []
                        continue
                    cleanup_edge = max(1.0, 0.22 * spread)
                    result[product] = self._aggressive_and_passive_orders(
                        product=product,
                        depth=depth,
                        fair=fair,
                        position=position,
                        limit=max(1, abs(position)),
                        allow_aggressive=state.timestamp >= 4200,
                        cross_edge=cleanup_edge,
                        unwind_edge=max(0.8, 0.14 * spread),
                        quote_edge=cleanup_edge,
                        quote_size=1,
                        prefer_dir=0,
                        only_unwind=True,
                        inventory_skew_mult=1.1,
                    )
                    continue

                base_gate_ok = self._open_gate(store, product, state.timestamp, position)
                if position == 0:
                    self._prime_execution_signal(store, product)
                override_gate_ok = self._execution_override_gate(store, product, state.timestamp, position)
                if not (base_gate_ok or override_gate_ok):
                    result[product] = []
                    continue

                fair += signal["target_dir"] * signal["shift"] * signal["strength"] * spread
                base_allow_aggressive = state.timestamp >= 4200 and signal["strength"] >= 1.15
                cross_edge = max(0.8, 0.18 * spread)
                quote_edge = max(1.3, 0.26 * spread)
                cross_edge, quote_edge, inventory_skew_mult, tuned_allow_aggressive = self._execution_tune(
                    store=store,
                    product=product,
                    position=position,
                    cross_edge=cross_edge,
                    quote_edge=quote_edge,
                    signal_strength=float(signal["strength"]),
                    visible_qty=visible_qty,
                    timestamp=state.timestamp,
                    allow_aggressive=base_allow_aggressive,
                )
                orders = self._aggressive_and_passive_orders(
                    product=product,
                    depth=depth,
                    fair=fair,
                    position=position,
                    limit=1,
                    allow_aggressive=tuned_allow_aggressive,
                    cross_edge=cross_edge,
                    unwind_edge=max(0.6, 0.12 * spread),
                    quote_edge=quote_edge,
                    quote_size=1,
                    prefer_dir=int(signal["target_dir"]),
                    inventory_skew_mult=inventory_skew_mult,
                )
                result[product] = orders
                if position == 0 and orders:
                    if not base_gate_ok and override_gate_ok:
                        self._record_execution_override(store, product)
                    else:
                        self._reset_execution_urgency(store, product)
                self._record_open_attempt(store, product, state.timestamp, position, orders)
                continue

            if product in self.STABILIZER_PRODUCTS:
                fair = self._stabilizer_fair(state, store, product, mid, mids)
                imbalance = self._top_imbalance(depth)
                allowed_states = self.STABILIZER_ALLOWED_STATES.get(product, {"MIXED"})
                prefer_dir = self._stabilizer_prefer_dir(product, mid, fair, spread)
                open_allowed = (
                    self._open_gate(store, product, state.timestamp, position)
                    and stabilizer_gross < self.SLEEVE_GROSS_LIMITS["STABILIZER"]
                )
                if (
                    regime_state not in allowed_states
                    or spread < 10.0
                    or abs(imbalance) > 0.16
                    or (position == 0 and (prefer_dir == 0 or not open_allowed))
                ):
                    if position == 0:
                        self._reset_execution_urgency(store, product)
                        result[product] = []
                        continue
                    cleanup_edge = max(1.0, 0.22 * spread)
                    result[product] = self._aggressive_and_passive_orders(
                        product=product,
                        depth=depth,
                        fair=fair,
                        position=position,
                        limit=max(1, abs(position)),
                        allow_aggressive=state.timestamp >= 4200,
                        cross_edge=cleanup_edge,
                        unwind_edge=max(0.8, 0.14 * spread),
                        quote_edge=cleanup_edge,
                        quote_size=1,
                        prefer_dir=0,
                        only_unwind=True,
                        inventory_skew_mult=1.1,
                    )
                    continue

                signal_strength = abs(fair - mid) / max(1.0, spread)
                cross_edge = max(1.8, 0.30 * spread)
                quote_edge = max(2.1, 0.38 * spread)
                cross_edge, quote_edge, inventory_skew_mult, tuned_allow_aggressive = self._execution_tune(
                    store=store,
                    product=product,
                    position=position,
                    cross_edge=cross_edge,
                    quote_edge=quote_edge,
                    signal_strength=signal_strength,
                    visible_qty=visible_qty,
                    timestamp=state.timestamp,
                    allow_aggressive=False,
                )
                orders = self._aggressive_and_passive_orders(
                    product=product,
                    depth=depth,
                    fair=fair,
                    position=position,
                    limit=1,
                    allow_aggressive=tuned_allow_aggressive,
                    cross_edge=cross_edge,
                    unwind_edge=max(0.8, 0.14 * spread),
                    quote_edge=quote_edge,
                    quote_size=1,
                    prefer_dir=prefer_dir,
                    inventory_skew_mult=inventory_skew_mult,
                )
                result[product] = orders
                if position == 0 and orders:
                    stabilizer_gross += 1
                self._record_open_attempt(store, product, state.timestamp, position, orders)
                continue

            action = self._state_action(product, regime_state)
            limit = self._action_limit(product, action)

            fair = self._baseline_fair(state, store, product, mid, mids, action)
            imbalance = self._top_imbalance(depth)
            cross_edge, unwind_edge, quote_edge, quote_size = self._action_params(action, spread)

            if action in self.RISK_OFF_ACTIONS:
                if position == 0:
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                cleanup_edge = max(1.0, 0.20 * spread)
                result[product] = self._aggressive_and_passive_orders(
                    product=product,
                    depth=depth,
                    fair=fair,
                    position=position,
                    limit=max(1, abs(position)),
                    allow_aggressive=state.timestamp >= 4500,
                    cross_edge=cleanup_edge,
                    unwind_edge=max(0.8, 0.14 * spread),
                    quote_edge=cleanup_edge,
                    quote_size=1,
                    prefer_dir=0,
                    only_unwind=True,
                    inventory_skew_mult=1.1,
                )
                continue

            if limit <= 0:
                self._reset_execution_urgency(store, product)
                result[product] = []
                continue

            allow_aggressive = False
            atr_ref = max(1.0, float(regime.get("atr", spread)))
            range_distance = float(regime.get("range_distance", 0.0))
            prefer_dir = 0
            inventory_skew_mult = 1.1
            base_can_open = self._open_gate(store, product, state.timestamp, position)
            can_open = base_can_open
            override_gate_ok = False
            if position == 0 and snack_gross >= self.SLEEVE_GROSS_LIMITS["SNACK"]:
                can_open = False

            if action in self.FOLLOW_ACTIONS:
                imbalance_abs = abs(imbalance)
                trigger = 0.36 if action == "FOLLOW_READY" else 0.44
                if position == 0 and imbalance_abs >= trigger and spread >= self._min_spread_for_action(action):
                    self._prime_execution_signal(store, product)
                    override_gate_ok = self._execution_override_gate(store, product, state.timestamp, position)
                    can_open = (base_can_open or override_gate_ok) and snack_gross < self.SLEEVE_GROSS_LIMITS["SNACK"]
                if position == 0 and (not can_open or imbalance_abs < trigger):
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                if position == 0 and spread < self._min_spread_for_action(action):
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                target_dir = 1 if imbalance > 0 else -1
                if imbalance_abs < 0.01 and position == 0:
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                if position == 0 and int(regime.get("trend_bias", 1)) * target_dir < 0 and imbalance_abs < 0.70:
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                prefer_dir = target_dir
                fair += target_dir * min(1.4, 1.05 * imbalance_abs + 0.12) * 0.65 * spread
                base_allow_aggressive = (
                    product == "SNACKPACK_CHOCOLATE"
                    and action == "FOLLOW_READY"
                    and state.timestamp >= 4200
                    and imbalance_abs >= 0.68
                )
                cross_edge, quote_edge, inventory_skew_mult, allow_aggressive = self._execution_tune(
                    store=store,
                    product=product,
                    position=position,
                    cross_edge=cross_edge,
                    quote_edge=quote_edge,
                    signal_strength=imbalance_abs,
                    visible_qty=visible_qty,
                    timestamp=state.timestamp,
                    allow_aggressive=base_allow_aggressive,
                )
            else:
                deviation = (mid - fair) / atr_ref
                trigger = 0.95 if action == "REVERT_READY" else 1.20
                if position == 0 and abs(deviation) >= trigger and spread >= self._min_spread_for_action(action):
                    self._prime_execution_signal(store, product)
                    override_gate_ok = self._execution_override_gate(store, product, state.timestamp, position)
                    can_open = (base_can_open or override_gate_ok) and snack_gross < self.SLEEVE_GROSS_LIMITS["SNACK"]
                if position == 0 and (not can_open or abs(deviation) < trigger):
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                if position == 0 and spread < self._min_spread_for_action(action):
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                prefer_dir = 1 if fair > mid else -1
                quote_edge = max(quote_edge, 0.18 * abs(mid - fair))
                base_allow_aggressive = (
                    product == "SNACKPACK_CHOCOLATE"
                    and action == "REVERT_READY"
                    and state.timestamp >= 4400
                    and abs(deviation) >= 2.0
                )
                if range_distance > 1.8 and position == 0:
                    self._reset_execution_urgency(store, product)
                    result[product] = []
                    continue
                cross_edge, quote_edge, inventory_skew_mult, allow_aggressive = self._execution_tune(
                    store=store,
                    product=product,
                    position=position,
                    cross_edge=cross_edge,
                    quote_edge=quote_edge,
                    signal_strength=abs(deviation),
                    visible_qty=visible_qty,
                    timestamp=state.timestamp,
                    allow_aggressive=base_allow_aggressive,
                )

            if product == "SNACKPACK_STRAWBERRY":
                allow_aggressive = False
                quote_edge = max(quote_edge, 1.5)

            if state.timestamp < 2800:
                limit = min(limit, 1)
                quote_size = 1
                allow_aggressive = False

            orders = self._aggressive_and_passive_orders(
                product=product,
                depth=depth,
                fair=fair,
                position=position,
                limit=limit,
                allow_aggressive=allow_aggressive,
                cross_edge=cross_edge,
                unwind_edge=unwind_edge,
                quote_edge=quote_edge,
                quote_size=quote_size,
                prefer_dir=prefer_dir,
                inventory_skew_mult=inventory_skew_mult,
            )
            result[product] = orders
            if position == 0 and orders:
                snack_gross += 1
                if not base_can_open and override_gate_ok:
                    self._record_execution_override(store, product)
                else:
                    self._reset_execution_urgency(store, product)
            self._record_open_attempt(store, product, state.timestamp, position, orders)

        for product, depth in state.order_depths.items():
            self._record_book_snapshot(store, product, depth, mids.get(product))

        store["t"] = state.timestamp
        active_state_summary = {
            product: str(regime_info.get(product, {}).get("state", "NA"))
            for product in self.ACTIVE_PRODUCTS
            if product in regime_info
        }
        logger.print("states", active_state_summary)
        trader_data = self._save_store(store)
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data
