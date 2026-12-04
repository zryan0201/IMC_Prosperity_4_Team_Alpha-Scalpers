from datamodel import OrderDepth, TradingState, Order
from typing import Dict, List, Tuple, Any
import math
import json


class Trader:
    """
    Round 5 relative-value strategy v2: cost-aware, limit-aware, and lag-aware.

    Main changes versus v1:
    1. Position limit is 10, not 50. All units are therefore much smaller.
    2. Relation signals must clear a spread/slippage hurdle before we trade.
    3. Strong pair/basket signals remain the core alpha.
    4. Leader-lag signals are added only as a small timing overlay, not as the main strategy.
    5. High-spread / unstable groups are given lower weight or ignored unless deviation is extreme.

    Strategy layers:
    - Layer 1: structural pair / basket relative value.
    - Layer 2: spread/slippage filter: do not trade if edge is too small versus the book.
    - Layer 3: leader-lag timing overlay: if leader moved and follower has not caught up, lean into follower.
    - Layer 4: passive-first execution; cross only on very strong signals.
    """

    DEFAULT_LIMIT = 10
    MAX_TARGET_FRAC = 0.80           # normally cap target at +/-8 when limit is 10
    PASSIVE_SIZE = 2
    MAX_TAKE_SIZE = 3
    AGGRESSIVE_Z = 1.75
    MIN_ACTIVE_SCORE = 1.0          # avoid active signals being rounded down to zero
    MIN_TARGET_SIGNAL = 0.55        # if abs(target) is below this, ignore it
    ROLLING_WINDOW = 60
    ROLLING_MIN_OBS = 25
    ROLLING_ENTRY_Z = 2.50

    # Algo round has no explicit transaction fee.
    # Still keep a small spread/slippage buffer because crossing the book is not free.
    FEE_PER_UNIT = 0.0
    EXTRA_COST_BUFFER = 1.0

    GROUPS: Dict[str, List[str]] = {
        "PEBBLES": ["PEBBLES_XS", "PEBBLES_S", "PEBBLES_M", "PEBBLES_L", "PEBBLES_XL"],
        "ROBOT": ["ROBOT_DISHES", "ROBOT_IRONING", "ROBOT_LAUNDRY", "ROBOT_MOPPING", "ROBOT_VACUUMING"],
        "OXYGEN_SHAKE": ["OXYGEN_SHAKE_CHOCOLATE", "OXYGEN_SHAKE_EVENING_BREATH", "OXYGEN_SHAKE_GARLIC", "OXYGEN_SHAKE_MINT", "OXYGEN_SHAKE_MORNING_BREATH"],
        "SNACKPACK": ["SNACKPACK_CHOCOLATE", "SNACKPACK_PISTACHIO", "SNACKPACK_RASPBERRY", "SNACKPACK_STRAWBERRY", "SNACKPACK_VANILLA"],
        "PANEL": ["PANEL_1X2", "PANEL_1X4", "PANEL_2X2", "PANEL_2X4", "PANEL_4X4"],
        "SLEEP_POD": ["SLEEP_POD_COTTON", "SLEEP_POD_LAMB_WOOL", "SLEEP_POD_NYLON", "SLEEP_POD_POLYESTER", "SLEEP_POD_SUEDE"],
        "TRANSLATOR": ["TRANSLATOR_ASTRO_BLACK", "TRANSLATOR_ECLIPSE_CHARCOAL", "TRANSLATOR_GRAPHITE_MIST", "TRANSLATOR_SPACE_GRAY", "TRANSLATOR_VOID_BLUE"],
        "UV_VISOR": ["UV_VISOR_AMBER", "UV_VISOR_MAGENTA", "UV_VISOR_ORANGE", "UV_VISOR_RED", "UV_VISOR_YELLOW"],
        "GALAXY_SOUNDS": ["GALAXY_SOUNDS_BLACK_HOLES", "GALAXY_SOUNDS_DARK_MATTER", "GALAXY_SOUNDS_PLANETARY_RINGS", "GALAXY_SOUNDS_SOLAR_FLAMES", "GALAXY_SOUNDS_SOLAR_WINDS"],
        "MICROCHIP": ["MICROCHIP_CIRCLE", "MICROCHIP_OVAL", "MICROCHIP_RECTANGLE", "MICROCHIP_SQUARE", "MICROCHIP_TRIANGLE"],
    }
    PRODUCT_TO_GROUP: Dict[str, str] = {p: g for g, ps in GROUPS.items() for p in ps}
    POSITION_LIMITS: Dict[str, int] = dict.fromkeys([p for ps in GROUPS.values() for p in ps], DEFAULT_LIMIT)

    # Relation tuple:
    # name, relation_type, A, B, mean, std, entry_z, exit_z, unit, weight, hedge_group
    # relation_type = "diff": value = A - B. If z high => A rich / B cheap => short A, long B.
    # relation_type = "sum":  value = A + B. If z high => pair rich => short A and B, long group peers.
    RELATIONS: List[Tuple[str, str, str, str, float, float, float, float, float, float, bool]] = [
        # Tier 1: actually contributed or had strong day-4 confirmation.
        ("PEBBLES_XL_plus_XS", "sum", "PEBBLES_XL", "PEBBLES_XS", 20630.229083, 997.501373, 1.35, 0.60, 2.8, 1.00, True),
        ("PEBBLES_M_plus_S", "sum", "PEBBLES_M", "PEBBLES_S", 19195.599917, 679.458698, 1.45, 0.60, 2.0, 0.85, True),
        ("PEBBLES_XS_minus_M", "diff", "PEBBLES_XS", "PEBBLES_M", -2858.603417, 1989.547072, 1.45, 0.60, 2.2, 0.80, False),

        ("ROBOT_IRONING_minus_LAUNDRY", "diff", "ROBOT_IRONING", "ROBOT_LAUNDRY", -1121.191433, 523.038135, 1.35, 0.55, 2.4, 1.00, False),
        ("ROBOT_IRONING_minus_VACUUMING", "diff", "ROBOT_IRONING", "ROBOT_VACUUMING", -465.205517, 483.401247, 1.35, 0.55, 2.0, 0.85, False),
        ("ROBOT_MOPPING_minus_VACUUMING", "diff", "ROBOT_MOPPING", "ROBOT_VACUUMING", 1933.437450, 1233.103369, 1.45, 0.60, 2.2, 0.95, False),
        ("ROBOT_DISHES_plus_IRONING", "sum", "ROBOT_DISHES", "ROBOT_IRONING", 18719.885167, 589.718669, 1.50, 0.65, 1.8, 0.75, True),

        # Keep the original oxygen special pair, but add pairs that were more alive in the submitted log.
        ("OXYGEN_CHOC_minus_GARLIC", "diff", "OXYGEN_SHAKE_CHOCOLATE", "OXYGEN_SHAKE_GARLIC", -2368.760633, 729.966842, 1.35, 0.55, 2.0, 0.80, False),
        ("OXY_EVENING_minus_MINT", "diff", "OXYGEN_SHAKE_EVENING_BREATH", "OXYGEN_SHAKE_MINT", -566.499083, 736.275330, 1.45, 0.60, 1.2, 0.55, False),
        ("OXY_EVENING_plus_GARLIC", "sum", "OXYGEN_SHAKE_EVENING_BREATH", "OXYGEN_SHAKE_GARLIC", 21197.534767, 982.453834, 1.55, 0.65, 1.2, 0.45, True),

        # Tier 2: added because the submitted log showed we were leaving these groups untouched.
        ("MICRO_CIRCLE_plus_SQUARE", "sum", "MICROCHIP_CIRCLE", "MICROCHIP_SQUARE", 22809.633583, 1857.567132, 1.45, 0.60, 1.8, 0.80, True),
        ("MICRO_RECTANGLE_plus_SQUARE", "sum", "MICROCHIP_RECTANGLE", "MICROCHIP_SQUARE", 22327.187650, 1219.258859, 1.55, 0.65, 1.5, 0.70, True),

        ("GAL_BLACK_plus_RINGS", "sum", "GALAXY_SOUNDS_BLACK_HOLES", "GALAXY_SOUNDS_PLANETARY_RINGS", 22233.545267, 1270.510537, 1.35, 0.60, 1.6, 0.70, True),
        ("GAL_FLAMES_minus_WINDS", "diff", "GALAXY_SOUNDS_SOLAR_FLAMES", "GALAXY_SOUNDS_SOLAR_WINDS", 655.027733, 811.629713, 1.45, 0.60, 1.4, 0.65, False),

        ("SNACK_CHOC_plus_RASP", "sum", "SNACKPACK_CHOCOLATE", "SNACKPACK_RASPBERRY", 19921.183717, 268.834812, 1.45, 0.60, 1.4, 0.60, True),
        ("SNACK_PIST_plus_VAN", "sum", "SNACKPACK_PISTACHIO", "SNACKPACK_VANILLA", 19593.146383, 214.615450, 1.50, 0.65, 1.3, 0.55, True),
        ("SNACK_PIST_minus_RASP", "diff", "SNACKPACK_PISTACHIO", "SNACKPACK_RASPBERRY", -581.968150, 309.293308, 1.55, 0.65, 1.2, 0.50, False),

        ("PANEL_1X2_minus_1X4", "diff", "PANEL_1X2", "PANEL_1X4", -474.851600, 1160.502863, 1.35, 0.60, 1.4, 0.65, False),

        ("SLEEP_LAMB_minus_SUEDE", "diff", "SLEEP_POD_LAMB_WOOL", "SLEEP_POD_SUEDE", -695.978717, 1012.703785, 1.45, 0.60, 1.2, 0.55, False),
        ("SLEEP_LAMB_plus_SUEDE", "sum", "SLEEP_POD_LAMB_WOOL", "SLEEP_POD_SUEDE", 22098.862150, 967.292963, 1.55, 0.65, 1.1, 0.45, True),

        ("UV_ORANGE_minus_YELLOW", "diff", "UV_VISOR_ORANGE", "UV_VISOR_YELLOW", -530.954533, 883.848641, 1.50, 0.65, 1.0, 0.35, False),
    ]

    # Rolling z-score is useful when a relation has a stable local shape but its global mean shifts.
    # Keep this selective; otherwise it turns into noisy overtrading across all 50 products.
    ROLLING_RELATIONS = {
        "MICRO_CIRCLE_plus_SQUARE", "MICRO_RECTANGLE_plus_SQUARE",
        "GAL_BLACK_plus_RINGS", "GAL_FLAMES_minus_WINDS",
        "SNACK_CHOC_plus_RASP", "SNACK_PIST_plus_VAN", "SNACK_PIST_minus_RASP",
        "PANEL_1X2_minus_1X4", "SLEEP_LAMB_minus_SUEDE", "SLEEP_LAMB_plus_SUEDE",
        "OXY_EVENING_minus_MINT", "OXY_EVENING_plus_GARLIC", "UV_ORANGE_minus_YELLOW",
    }

    # Leader-lag overlay.
    # mode = "same": leader up => follower likely up next.
    # mode = "opposite": leader up => follower likely down next, common for stable pair-sum relationships.
    # This layer is intentionally small because the cleanest edge is still the pair/basket value signal.
    LAG_RULES = [
        # Same/opposite here is about the follower's expected short-horizon move after the leader jumps.
        ("SNACK_CHOC_to_VAN", "SNACKPACK_CHOCOLATE", "SNACKPACK_VANILLA", "opposite", 5, 18.0, 1.0),
        ("SNACK_STRAW_to_RASP", "SNACKPACK_STRAWBERRY", "SNACKPACK_RASPBERRY", "opposite", 5, 22.0, 0.8),
        ("SNACK_PIST_to_STRAW", "SNACKPACK_PISTACHIO", "SNACKPACK_STRAWBERRY", "same", 5, 15.0, 0.8),
        ("PEBBLES_XL_to_XS", "PEBBLES_XL", "PEBBLES_XS", "opposite", 5, 45.0, 1.0),
        ("PEBBLES_XL_to_M", "PEBBLES_XL", "PEBBLES_M", "opposite", 5, 60.0, 0.8),
        ("ROBOT_MOP_to_VAC", "ROBOT_MOPPING", "ROBOT_VACUUMING", "same", 8, 20.0, 1.0),
        ("ROBOT_MOP_to_IRON", "ROBOT_MOPPING", "ROBOT_IRONING", "same", 8, 25.0, 0.8),
        ("GAL_FLAMES_to_WINDS", "GALAXY_SOUNDS_SOLAR_FLAMES", "GALAXY_SOUNDS_SOLAR_WINDS", "same", 8, 20.0, 0.8),
        ("PANEL_1X2_to_1X4", "PANEL_1X2", "PANEL_1X4", "same", 8, 25.0, 0.8),
    ]
    MAX_HISTORY = 60

    FOLLOW_PRODUCTS = {
        "PEBBLES_M", "PANEL_1X2", "SLEEP_POD_LAMB_WOOL", "UV_VISOR_MAGENTA",
        "ROBOT_MOPPING", "OXYGEN_SHAKE_MINT",
    }
    REVERSE_PRODUCTS = {
        "PEBBLES_XL", "TRANSLATOR_GRAPHITE_MIST", "SLEEP_POD_COTTON", "OXYGEN_SHAKE_EVENING_BREATH",
        "SLEEP_POD_SUEDE", "UV_VISOR_AMBER",
    }

    def run(self, state: TradingState):
        result: Dict[str, List[Order]] = {p: [] for p in state.order_depths.keys()}
        conversions = 0

        mids = self._collect_mids(state.order_depths)
        spreads = self._collect_spreads(state.order_depths)
        memory = self._load_memory(getattr(state, "traderData", ""))
        self._update_history(memory, mids)

        desired: Dict[str, float] = {p: 0.0 for p in state.order_depths.keys()}
        urgency: Dict[str, float] = {p: 0.0 for p in state.order_depths.keys()}

        # 1) Main relation signals.
        for cfg in self.RELATIONS:
            name, typ, a, b, mean, std, entry_z, exit_z, unit, weight, hedge_group = cfg
            if a not in mids or b not in mids or a not in spreads or b not in spreads or std <= 1e-9:
                continue

            value = (mids[a] - mids[b]) if typ == "diff" else (mids[a] + mids[b])
            relation_cost = spreads[a] + spreads[b] + self.EXTRA_COST_BUFFER

            raw_static = value - mean
            z_static = raw_static / std
            chosen_z = None
            chosen_raw = None

            if abs(z_static) >= entry_z and abs(raw_static) >= 1.05 * relation_cost:
                chosen_z = z_static
                chosen_raw = raw_static

            # Rolling z catches local leader/lag or shifting relationships that a fixed global mean misses.
            if name in self.ROLLING_RELATIONS:
                rolling = self._rolling_relation_signal(memory, typ, a, b, value)
                if rolling is not None:
                    z_roll, raw_roll = rolling
                    if abs(z_roll) >= self.ROLLING_ENTRY_Z and abs(raw_roll) >= 1.05 * relation_cost:
                        if chosen_z is None or abs(z_roll) > abs(chosen_z):
                            chosen_z = z_roll
                            chosen_raw = raw_roll

            if chosen_z is None:
                continue

            z = chosen_z
            raw_dev = chosen_raw
            trigger_z = min(entry_z, self.ROLLING_ENTRY_Z)
            strength = min(1.0, max(0.0, (abs(z) - trigger_z) / max(0.01, 3.0 - trigger_z)))
            magnitude = unit * weight * (0.35 + 0.65 * strength)
            if magnitude < self.MIN_ACTIVE_SCORE:
                magnitude = self.MIN_ACTIVE_SCORE
            score = math.copysign(magnitude, z)

            if typ == "diff":
                # high z: A rich, B cheap
                desired[a] -= score
                desired[b] += score
                urgency[a] = max(urgency[a], abs(z))
                urgency[b] = max(urgency[b], abs(z))
            else:
                # high z: A+B rich
                desired[a] -= score
                desired[b] -= score
                urgency[a] = max(urgency[a], abs(z))
                urgency[b] = max(urgency[b], abs(z))

                if hedge_group:
                    group = self.PRODUCT_TO_GROUP.get(a)
                    peers = [p for p in self.GROUPS.get(group, []) if p not in (a, b) and p in desired]
                    if peers:
                        peer_add = score * 2.0 / len(peers)
                        for p in peers:
                            desired[p] += peer_add
                            urgency[p] = max(urgency[p], abs(z) * 0.65)

        # 2) PEBBLES hard basket guard.
        pebbles = self.GROUPS["PEBBLES"]
        if all(p in mids for p in pebbles):
            basket_dev = sum(mids[p] for p in pebbles) - 50000.0
            # Direct 5-leg crossing is usually too expensive, so only use as tiny tilt at extremes.
            if abs(basket_dev) > 10.0:
                tilt = -math.copysign(0.8, basket_dev)
                for p in pebbles:
                    desired[p] += tilt
                    urgency[p] = max(urgency[p], 1.85)

        # 3) Leader-lag timing overlay.
        # Only add if follower has not already caught up in the predicted direction.
        hist = memory.get("mid_history", {})
        for _, leader, follower, mode, lookback, move_threshold, unit in self.LAG_RULES:
            if leader not in hist or follower not in hist or follower not in desired:
                continue
            if len(hist[leader]) <= lookback or len(hist[follower]) <= lookback:
                continue

            leader_move = hist[leader][-1] - hist[leader][-1 - lookback]
            follower_move = hist[follower][-1] - hist[follower][-1 - lookback]
            if abs(leader_move) < move_threshold:
                continue

            predicted_sign = 1.0 if leader_move > 0 else -1.0
            if mode == "opposite":
                predicted_sign *= -1.0

            # If follower has already moved enough in that direction, do not chase.
            if predicted_sign * follower_move > 0.35 * abs(leader_move):
                continue

            # Spread guard for the follower alone.
            if follower in spreads and abs(leader_move) < spreads[follower] + self.EXTRA_COST_BUFFER:
                continue

            desired[follower] += predicted_sign * unit
            urgency[follower] = max(urgency[follower], 1.80)

        # 4) Convert desired inventory into orders.
        for product, target_float in desired.items():
            if product not in state.order_depths:
                continue
            limit = self.POSITION_LIMITS.get(product, self.DEFAULT_LIMIT)
            cap = int(limit * self.MAX_TARGET_FRAC)
            target = self._target_from_signal(target_float, cap)
            current_pos = state.position.get(product, 0)
            delta = target - current_pos
            if delta == 0:
                continue

            orders = self._orders_to_target(
                product=product,
                depth=state.order_depths[product],
                current_pos=current_pos,
                delta=delta,
                limit=limit,
                urgency=urgency.get(product, 0.0),
            )
            result[product].extend(orders)

        trader_data = json.dumps(memory, separators=(",", ":"))
        return result, conversions, trader_data

    def _collect_mids(self, order_depths: Dict[str, OrderDepth]) -> Dict[str, float]:
        mids: Dict[str, float] = {}
        for product, depth in order_depths.items():
            if not depth.buy_orders or not depth.sell_orders:
                continue
            best_bid = max(depth.buy_orders.keys())
            best_ask = min(depth.sell_orders.keys())
            mids[product] = (best_bid + best_ask) / 2.0
        return mids

    def _collect_spreads(self, order_depths: Dict[str, OrderDepth]) -> Dict[str, float]:
        spreads: Dict[str, float] = {}
        for product, depth in order_depths.items():
            if not depth.buy_orders or not depth.sell_orders:
                continue
            spreads[product] = min(depth.sell_orders.keys()) - max(depth.buy_orders.keys())
        return spreads

    def _load_memory(self, trader_data: str) -> Dict[str, Any]:
        if not trader_data:
            return {"mid_history": {}}
        try:
            memory = json.loads(trader_data)
            if "mid_history" not in memory or not isinstance(memory["mid_history"], dict):
                memory["mid_history"] = {}
            return memory
        except Exception:
            return {"mid_history": {}}

    def _update_history(self, memory: Dict[str, Any], mids: Dict[str, float]) -> None:
        hist = memory.setdefault("mid_history", {})
        for p, mid in mids.items():
            arr = hist.setdefault(p, [])
            arr.append(float(mid))
            if len(arr) > self.MAX_HISTORY:
                del arr[:-self.MAX_HISTORY]

    def _target_from_signal(self, target_float: float, cap: int) -> int:
        """Convert a fractional signal into a real target without rounding small active signals to zero."""
        if abs(target_float) < self.MIN_TARGET_SIGNAL:
            return 0
        rounded = int(round(abs(target_float)))
        if rounded == 0:
            rounded = 1
        return int(math.copysign(min(cap, rounded), target_float))

    def _rolling_relation_signal(self, memory: Dict[str, Any], typ: str, a: str, b: str, current_value: float):
        hist = memory.get("mid_history", {})
        ha = hist.get(a, [])
        hb = hist.get(b, [])
        if len(ha) < self.ROLLING_MIN_OBS or len(hb) < self.ROLLING_MIN_OBS:
            return None
        n = min(len(ha), len(hb), self.ROLLING_WINDOW)
        vals = []
        for i in range(-n, 0):
            vals.append((ha[i] - hb[i]) if typ == "diff" else (ha[i] + hb[i]))
        mean = sum(vals) / len(vals)
        if len(vals) < 2:
            return None
        var = sum((x - mean) ** 2 for x in vals) / (len(vals) - 1)
        std = math.sqrt(var)
        if std <= 1e-9:
            return None
        raw = current_value - mean
        return raw / std, raw

    def _orders_to_target(
        self,
        product: str,
        depth: OrderDepth,
        current_pos: int,
        delta: int,
        limit: int,
        urgency: float,
    ) -> List[Order]:
        orders: List[Order] = []
        if not depth.buy_orders or not depth.sell_orders:
            return orders

        best_bid = max(depth.buy_orders.keys())
        best_ask = min(depth.sell_orders.keys())
        spread = best_ask - best_bid

        effective_urgency = urgency
        if product in self.REVERSE_PRODUCTS:
            effective_urgency -= 0.30
        if product in self.FOLLOW_PRODUCTS:
            effective_urgency += 0.10

        aggressive = effective_urgency >= self.AGGRESSIVE_Z

        if delta > 0:
            capacity = limit - current_pos
            qty_needed = min(delta, capacity)
            if qty_needed <= 0:
                return orders

            if aggressive:
                ask_volume = abs(depth.sell_orders.get(best_ask, 0))
                take_qty = min(qty_needed, ask_volume, self.MAX_TAKE_SIZE)
                if take_qty > 0:
                    orders.append(Order(product, best_ask, take_qty))
                    qty_needed -= take_qty

            if qty_needed > 0:
                passive_qty = min(qty_needed, self.PASSIVE_SIZE)
                price = best_bid + 1 if spread > 1 else best_bid
                orders.append(Order(product, price, passive_qty))

        elif delta < 0:
            capacity = limit + current_pos
            qty_needed = min(-delta, capacity)
            if qty_needed <= 0:
                return orders

            if aggressive:
                bid_volume = abs(depth.buy_orders.get(best_bid, 0))
                take_qty = min(qty_needed, bid_volume, self.MAX_TAKE_SIZE)
                if take_qty > 0:
                    orders.append(Order(product, best_bid, -take_qty))
                    qty_needed -= take_qty

            if qty_needed > 0:
                passive_qty = min(qty_needed, self.PASSIVE_SIZE)
                price = best_ask - 1 if spread > 1 else best_ask
                orders.append(Order(product, price, -passive_qty))

        return orders

    def _clip(self, x: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, x))
