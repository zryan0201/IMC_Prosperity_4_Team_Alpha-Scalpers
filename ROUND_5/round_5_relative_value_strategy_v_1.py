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
    AGGRESSIVE_Z = 2.35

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
    # Class-scope comprehensions in Python cannot reliably see sibling class attributes
    # like DEFAULT_LIMIT from the expression body, so keep the value literal here.
    POSITION_LIMITS: Dict[str, int] = {p: 10 for ps in GROUPS.values() for p in ps}

    # Relation tuple:
    # name, relation_type, A, B, mean, std, entry_z, exit_z, unit, weight, hedge_group
    # relation_type = "diff": value = A - B. If z high => A rich / B cheap => short A, long B.
    # relation_type = "sum":  value = A + B. If z high => pair rich => short A and B, long group peers.
    RELATIONS: List[Tuple[str, str, str, str, float, float, float, float, float, float, bool]] = [
        # Tier 1: best after adding position-limit and cost constraints.
        ("PEBBLES_M_minus_XL", "diff", "PEBBLES_M", "PEBBLES_XL", -2962.346133, 1665.143071, 1.35, 0.55, 2.8, 1.00, False),
        ("PEBBLES_M_plus_S", "sum", "PEBBLES_M", "PEBBLES_S", 19195.599917, 679.458698, 1.45, 0.60, 2.0, 0.85, True),
        ("PEBBLES_XL_plus_XS", "sum", "PEBBLES_XL", "PEBBLES_XS", 20630.229083, 997.501373, 1.45, 0.60, 2.0, 0.85, True),

        ("ROBOT_DISHES_plus_VACUUMING", "sum", "ROBOT_DISHES", "ROBOT_VACUUMING", 19185.090683, 432.753510, 1.35, 0.55, 2.4, 1.00, True),
        ("ROBOT_IRONING_minus_VACUUMING", "diff", "ROBOT_IRONING", "ROBOT_VACUUMING", -465.205517, 483.401247, 1.35, 0.55, 2.2, 0.95, False),
        ("ROBOT_IRONING_minus_LAUNDRY", "diff", "ROBOT_IRONING", "ROBOT_LAUNDRY", -1121.191433, 523.038135, 1.45, 0.60, 1.8, 0.75, False),
        ("ROBOT_LAUNDRY_plus_MOPPING", "sum", "ROBOT_LAUNDRY", "ROBOT_MOPPING", 20922.974933, 541.690364, 1.55, 0.65, 1.6, 0.65, True),

        ("OXYGEN_CHOC_minus_GARLIC", "diff", "OXYGEN_SHAKE_CHOCOLATE", "OXYGEN_SHAKE_GARLIC", -2368.760633, 729.966842, 1.35, 0.55, 2.4, 1.00, False),

        # Tier 2: useful but more fee/spread sensitive.
        ("SNACK_CHOC_minus_PIST", "diff", "SNACKPACK_CHOCOLATE", "SNACKPACK_PISTACHIO", 347.527733, 200.092469, 1.60, 0.65, 1.5, 0.60, False),
        ("SNACK_PIST_plus_VAN", "sum", "SNACKPACK_PISTACHIO", "SNACKPACK_VANILLA", 19593.146383, 214.615450, 1.70, 0.70, 1.2, 0.45, True),
        ("SNACK_RASP_minus_VAN", "diff", "SNACKPACK_RASPBERRY", "SNACKPACK_VANILLA", -19.490400, 243.667174, 1.70, 0.70, 1.2, 0.45, False),

        ("PANEL_1X4_minus_2X2", "diff", "PANEL_1X4", "PANEL_2X2", -179.017817, 652.490679, 1.55, 0.65, 1.5, 0.60, False),
        ("PANEL_1X4_plus_2X4", "sum", "PANEL_1X4", "PANEL_2X4", 20662.953600, 675.978066, 1.60, 0.70, 1.2, 0.45, True),

        ("SLEEP_POLY_minus_SUEDE", "diff", "SLEEP_POD_POLYESTER", "SLEEP_POD_SUEDE", 443.140517, 503.011424, 1.60, 0.65, 1.2, 0.45, False),
        ("SLEEP_LAMB_minus_NYLON", "diff", "SLEEP_POD_LAMB_WOOL", "SLEEP_POD_NYLON", 1064.969150, 471.372930, 1.65, 0.70, 1.0, 0.35, False),

        # Tier 3: only trade when very extreme, mainly for diversification.
        ("TRAN_ASTRO_plus_VOID", "sum", "TRANSLATOR_ASTRO_BLACK", "TRANSLATOR_VOID_BLUE", 20243.798500, 444.803646, 1.75, 0.75, 0.9, 0.30, True),
        ("GAL_DARK_minus_FLAMES", "diff", "GALAXY_SOUNDS_DARK_MATTER", "GALAXY_SOUNDS_SOLAR_FLAMES", -865.909883, 564.541538, 1.85, 0.80, 0.8, 0.25, False),
    ]

    # Leader-lag overlay.
    # mode = "same": leader up => follower likely up next.
    # mode = "opposite": leader up => follower likely down next, common for stable pair-sum relationships.
    # This layer is intentionally small because the cleanest edge is still the pair/basket value signal.
    LAG_RULES = [
        ("SNACK_CHOC_to_VAN", "SNACKPACK_CHOCOLATE", "SNACKPACK_VANILLA", "opposite", 5, 18.0, 1.0),
        ("SNACK_STRAW_to_RASP", "SNACKPACK_STRAWBERRY", "SNACKPACK_RASPBERRY", "opposite", 5, 22.0, 0.8),
        ("SNACK_PIST_to_STRAW", "SNACKPACK_PISTACHIO", "SNACKPACK_STRAWBERRY", "same", 5, 15.0, 0.8),
        ("PEBBLES_XL_to_M", "PEBBLES_XL", "PEBBLES_M", "opposite", 5, 60.0, 0.8),
        ("ROBOT_MOP_to_IRON", "ROBOT_MOPPING", "ROBOT_IRONING", "same", 8, 25.0, 0.8),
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
            raw_dev = value - mean
            z = raw_dev / std

            if abs(z) < entry_z:
                continue

            # Spread/slippage filter: no explicit algo fee, but crossing wide markets still hurts.
            relation_cost = spreads[a] + spreads[b] + self.EXTRA_COST_BUFFER
            if abs(raw_dev) < 1.05 * relation_cost:
                continue

            strength = min(1.0, max(0.0, (abs(z) - entry_z) / max(0.01, 3.0 - entry_z)))
            score = math.copysign(unit * weight * (0.35 + 0.65 * strength), z)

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
            target = int(round(self._clip(target_float, -cap, cap)))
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
