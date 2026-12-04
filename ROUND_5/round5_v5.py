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

    BOT_CONFIG = {
        "MICROCHIP_OVAL": {"mode": "FOLLOW", "trigger_side": "BUY", "touch": "ASK_TOUCH", "min_qty": 4, "shift": 0.80, "limit": 2},
        "TRANSLATOR_ECLIPSE_CHARCOAL": {
            "mode": "FOLLOW",
            "trigger_side": "BUY",
            "touch": "ASK_TOUCH",
            "min_qty": 4,
            "shift": 0.65,
            "limit": 2,
        },
    }

    BOT_PRODUCTS = set(BOT_CONFIG)
    HYBRID_BOT_PRODUCTS = {"TRANSLATOR_ECLIPSE_CHARCOAL"}
    HANDOFF_FILTER_CONFIG = {
        "MICROCHIP_SQUARE": {
            "mode": "REVERSE",
            "trigger_side": "BUY",
            "touch": "ASK_TOUCH",
            "min_qty": 2,
            "shift": 0.0,
            "hold_steps": 10,
            "suppress_side": "BID",
            "spread_floor": 12.0,
        },
        "TRANSLATOR_VOID_BLUE": {
            "mode": "FOLLOW",
            "trigger_side": "BUY",
            "touch": "ASK_TOUCH",
            "min_qty": 2,
            "shift": 0.0,
            "hold_steps": 5,
            "suppress_side": "ASK",
            "spread_floor": 10.0,
        },
    }
    HANDOFF_FILTER_PRODUCTS = set(HANDOFF_FILTER_CONFIG)
    PASSIVE_CORE_PRODUCTS = {
        "MICROCHIP_SQUARE",
        "ROBOT_IRONING",
        "SLEEP_POD_COTTON",
        "SLEEP_POD_NYLON",
        "SNACKPACK_STRAWBERRY",
        "TRANSLATOR_VOID_BLUE",
    }
    ACTIVE_PRODUCTS = BOT_PRODUCTS | PASSIVE_CORE_PRODUCTS
    HIGH_CONVICTION_PRODUCTS = set(BOT_PRODUCTS)
    PASSIVE_ONLY_PRODUCTS = set(PASSIVE_CORE_PRODUCTS)

    PRODUCT_LIMITS = {product: int(cfg["limit"]) for product, cfg in BOT_CONFIG.items()} | {
        "MICROCHIP_SQUARE": 1,
        "ROBOT_IRONING": 1,
        "SLEEP_POD_COTTON": 1,
        "SLEEP_POD_NYLON": 1,
        "SNACKPACK_STRAWBERRY": 1,
        "TRANSLATOR_VOID_BLUE": 1,
    }

    FAST_PRODUCTS = set(BOT_PRODUCTS)
    DISABLED_PRODUCTS = set(PRODUCT_TO_GROUP) - ACTIVE_PRODUCTS

    def _default_store(self) -> dict[str, Any]:
        return {"t": -1, "m": {}, "b": {}, "q": {}, "x": {}, "h": {}}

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
            if isinstance(loaded.get("h"), dict):
                store["h"] = loaded["h"]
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
        handoff = {}
        for product, payload in store.get("h", {}).items():
            if not isinstance(payload, dict):
                continue
            try:
                handoff[product] = {
                    "until": int(payload["until"]),
                    "dir": int(payload["dir"]),
                    "strength": round(float(payload["strength"]), 3),
                    "shift": round(float(payload["shift"]), 3),
                    "suppress": str(payload.get("suppress", "")),
                }
            except Exception:
                continue
        payload = {"t": int(store.get("t", -1)), "m": mids, "b": bias, "q": quotes, "x": seen, "h": handoff}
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

    def _fresh_trade_stats(self, state: TradingState, store: dict[str, Any], product: str) -> Optional[dict[str, Any]]:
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

        return {
            "buy_qty": buy_qty,
            "sell_qty": sell_qty,
            "buy_touch_qty": buy_touch_qty,
            "sell_touch_qty": sell_touch_qty,
            "prev_spread": prev_spread,
            "prev_mid": prev_mid,
        }

    def _match_trade_signal(self, config: Optional[dict[str, Any]], trade_stats: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if config is None or trade_stats is None:
            return None
        prev_spread = float(trade_stats["prev_spread"])
        if prev_spread < float(config.get("spread_floor", 0.0)):
            return None

        buy_qty = int(trade_stats["buy_qty"])
        sell_qty = int(trade_stats["sell_qty"])
        buy_touch_qty = int(trade_stats["buy_touch_qty"])
        sell_touch_qty = int(trade_stats["sell_touch_qty"])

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
            "hold_steps": int(config.get("hold_steps", 1)),
            "suppress_side": str(config.get("suppress_side", "")),
        }

    def _extract_bot_signal(self, trade_stats: Optional[dict[str, Any]], product: str) -> Optional[dict[str, Any]]:
        return self._match_trade_signal(self.BOT_CONFIG.get(product), trade_stats)

    def _update_handoff_filter(
        self,
        store: dict[str, Any],
        product: str,
        signal: Optional[dict[str, Any]],
        timestamp: int,
    ) -> Optional[dict[str, Any]]:
        active = store.get("h", {}).get(product)
        if signal is not None:
            active = {
                "until": int(timestamp + 100 * max(1, int(signal["hold_steps"]))),
                "dir": int(signal["target_dir"]),
                "strength": float(signal["strength"]),
                "shift": float(signal["shift"]),
                "suppress": str(signal.get("suppress_side", "")),
            }
            store["h"][product] = active
            return active
        if isinstance(active, dict):
            try:
                if int(active.get("until", -1)) > timestamp:
                    return active
            except Exception:
                pass
        store.get("h", {}).pop(product, None)
        return None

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
        only_unwind: bool = False,
        suppress_bid: bool = False,
        suppress_ask: bool = False,
    ) -> list[Order]:
        orders: list[Order] = []
        best_bid, best_ask = self._best_bid_ask(depth)

        projected = position
        if allow_aggressive:
            if not only_unwind or projected < 0:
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

            if not only_unwind or projected > 0:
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

        inventory_skew = (projected / limit) * quote_edge * 1.1
        raw_bid = math.floor(fair - quote_edge - inventory_skew)
        raw_ask = math.ceil(fair + quote_edge - inventory_skew)

        bid_quote = min(raw_bid, best_bid + 1)
        ask_quote = max(raw_ask, best_ask - 1)
        if bid_quote >= best_ask:
            bid_quote = best_ask - 1
        if ask_quote <= best_bid:
            ask_quote = best_bid + 1

        if only_unwind:
            if projected < 0 and bid_quote < best_ask and not suppress_bid:
                bid_size = min(quote_size, -projected)
                if bid_size > 0:
                    orders.append(Order(product, int(bid_quote), int(bid_size)))
            elif projected > 0 and ask_quote > best_bid and not suppress_ask:
                ask_size = min(quote_size, projected)
                if ask_size > 0:
                    orders.append(Order(product, int(ask_quote), -int(ask_size)))
            return orders

        if projected < limit and bid_quote < best_ask and not suppress_bid:
            bid_size = min(quote_size, limit - projected)
            if abs(projected) >= 8 and projected > 0:
                bid_size = 0
            if bid_size > 0:
                orders.append(Order(product, int(bid_quote), int(bid_size)))

        if projected > -limit and ask_quote > best_bid and not suppress_ask:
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
        for product, depth in state.order_depths.items():
            mid = self._mid_price(depth)
            ema = self._update_mid_ema(store, product, mid)
            if mid is not None:
                mids[product] = mid
            elif ema is not None:
                mids[product] = ema

        bot_signals: dict[str, dict[str, Any]] = {}
        handoff_filters: dict[str, dict[str, Any]] = {}
        event_products = self.BOT_PRODUCTS | self.HANDOFF_FILTER_PRODUCTS
        for product in event_products:
            trade_stats = self._fresh_trade_stats(state, store, product)
            signal = self._extract_bot_signal(trade_stats, product)
            if signal is not None:
                bot_signals[product] = signal
            handoff_signal = self._match_trade_signal(self.HANDOFF_FILTER_CONFIG.get(product), trade_stats)
            handoff_filter = self._update_handoff_filter(store, product, handoff_signal, state.timestamp)
            if handoff_filter is not None:
                handoff_filters[product] = handoff_filter

        result: dict[str, list[Order]] = {}
        conversions = 0

        for product, depth in state.order_depths.items():
            if product not in self.ACTIVE_PRODUCTS or product in self.DISABLED_PRODUCTS:
                result[product] = []
                continue
            if not depth.buy_orders and not depth.sell_orders:
                result[product] = []
                continue

            is_bot = product in self.BOT_PRODUCTS
            position = int(state.position.get(product, 0))
            mid = mids.get(product)
            if mid is None:
                result[product] = []
                continue

            spread = max(2.0, self._spread(depth))
            fair = float(store["m"].get(product, mid))
            fair += self._imbalance_weight_for(product) * spread * self._top_imbalance(depth)

            group_fair = self._group_fair(product, mids)
            if group_fair is not None:
                group_weight = self._group_weight_for(product)
                fair = (1.0 - group_weight) * fair + group_weight * group_fair

            if product in self.SNACK_PAIR_CONST:
                snack_pair_fair, raw_pair_fair = self._snack_pair_fair(store, product, mids)
                if snack_pair_fair is not None and raw_pair_fair is not None:
                    fair = 0.70 * fair + 0.30 * snack_pair_fair
                    self._update_pair_bias(store, product, raw_pair_fair, mid)

            observation_fair = self._observation_fair(state, product)
            if observation_fair is not None:
                fair = 0.6 * fair + 0.4 * observation_fair

            signal = bot_signals.get(product)
            handoff_filter = handoff_filters.get(product)
            cross_edge, unwind_edge, quote_edge, quote_size = self._params_for(
                product,
                spread,
                observation_fair is not None,
            )
            limit = self._position_limit_for(product)
            suppress_bid = False
            suppress_ask = False
            if limit <= 0:
                result[product] = []
                continue

            if handoff_filter is not None:
                fair += float(handoff_filter["dir"]) * float(handoff_filter["shift"]) * float(handoff_filter["strength"]) * spread
                suppress_side = str(handoff_filter.get("suppress", ""))
                if suppress_side == "BID":
                    suppress_bid = True
                elif suppress_side == "ASK":
                    suppress_ask = True

            if is_bot:
                if signal is None:
                    if product in self.HYBRID_BOT_PRODUCTS:
                        if spread < self._min_spread_to_quote(product) and position == 0:
                            result[product] = []
                            continue
                        result[product] = self._aggressive_and_passive_orders(
                            product=product,
                            depth=depth,
                            fair=fair,
                            position=position,
                            limit=limit,
                            allow_aggressive=False,
                            cross_edge=cross_edge,
                            unwind_edge=unwind_edge,
                            quote_edge=max(1.1, 0.24 * spread),
                            quote_size=1,
                            suppress_bid=suppress_bid,
                            suppress_ask=suppress_ask,
                        )
                        continue
                    if position == 0:
                        result[product] = []
                        continue
                    cleanup_edge = max(0.8, 0.18 * spread)
                    result[product] = self._aggressive_and_passive_orders(
                        product=product,
                        depth=depth,
                        fair=mid,
                        position=position,
                        limit=max(1, abs(position)),
                        allow_aggressive=state.timestamp >= 3000,
                        cross_edge=cleanup_edge,
                        unwind_edge=max(0.6, 0.12 * spread),
                        quote_edge=cleanup_edge,
                        quote_size=1,
                        only_unwind=True,
                        suppress_bid=suppress_bid,
                        suppress_ask=suppress_ask,
                    )
                    continue

                fair += signal["target_dir"] * signal["shift"] * signal["strength"] * spread
                cross_edge = min(cross_edge, max(0.6, 0.16 * spread))
                unwind_edge = min(unwind_edge, max(0.5, 0.10 * spread))
                quote_edge = min(quote_edge, max(0.8, 0.16 * spread))
                quote_size = 2 if signal["strength"] >= 1.1 else 1
                allow_aggressive = self._allow_aggressive_for(product, state.timestamp) and signal["strength"] >= 0.95
            else:
                allow_aggressive = False
                if spread < self._min_spread_to_quote(product) and position == 0:
                    result[product] = []
                    continue

            if state.timestamp < 3000:
                limit = min(limit, 1 if not self._opening_core(product) else limit)
                quote_size = 1
                allow_aggressive = False

            result[product] = self._aggressive_and_passive_orders(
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
                suppress_bid=suppress_bid,
                suppress_ask=suppress_ask,
            )

        for product, depth in state.order_depths.items():
            self._record_book_snapshot(store, product, depth, mids.get(product))

        store["t"] = state.timestamp
        trader_data = self._save_store(store)
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data
