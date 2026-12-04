from datamodel import OrderDepth, TradingState, Order
from typing import Dict, List, Any
import math
import json


class Trader:
    """
    Round 5 relative-value strategy v2.4: precision scaling.

    Main idea:
    - Do NOT permanently delete weak groups.
    - Instead classify relations into:
        CORE:        can build meaningful position; may cross 1 lot only at very high z.
        CONFIRMED:   useful but smaller; passive-first, rarely cross.
        SCOUT:       experimental; passive-only, max tiny exposure.
    - v2.2 failed because it expanded weak/rolling/lag signals too aggressively.
    - v2.4 keeps exploration, but only at better bid/ask and with strict caps.
    """

    DEFAULT_LIMIT = 10
    PASSIVE_SIZE = 1
    MAX_TAKE_SIZE = 1
    AGGRESSIVE_Z = 2.65
    EXTRA_COST_BUFFER = 1.0

    # Convert signal to target only if there is enough conviction.
    MIN_TARGET_SIGNAL = {
        "CORE": 0.45,
        "CONFIRMED": 0.65,
        "SCOUT": 0.85,
    }

    PRODUCT_CAP_BY_TIER = {
        "CORE": 6,
        "CONFIRMED": 3,
        "SCOUT": 1,
    }

    GROUP_CAPS = {
        "PEBBLES": 10,          # hard structural group; allow more total gross
        "ROBOT": 8,             # survived both runs relatively well
        "MICROCHIP": 5,         # profitable in v2.2 but still volatile
        "PANEL": 4,             # profitable in v2.2 but local only
        "OXYGEN_SHAKE": 2,      # scout only
        "SNACKPACK": 2,         # scout only after heavy loss
        "GALAXY_SOUNDS": 2,     # scout only after heavy loss
        "SLEEP_POD": 2,
        "UV_VISOR": 1,
        "TRANSLATOR": 1,
    }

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
    POSITION_LIMITS: Dict[str, int] = {p: 10 for ps in GROUPS.values() for p in ps}

    # Relation config fields:
    # name, type, a, b, mean, std, entry_z, exit_z, unit, weight, hedge_group, tier
    RELATIONS: List[Dict[str, Any]] = [
        # CORE: only relations that made money previously or are structurally best.
        {"name": "PEBBLES_M_minus_XL", "type": "diff", "a": "PEBBLES_M", "b": "PEBBLES_XL", "mean": -2962.346133, "std": 1665.143071, "entry_z": 1.45, "exit_z": 0.75, "unit": 2.2, "weight": 1.00, "hedge": False, "tier": "CORE"},
        {"name": "PEBBLES_M_plus_S", "type": "sum", "a": "PEBBLES_M", "b": "PEBBLES_S", "mean": 19195.599917, "std": 679.458698, "entry_z": 1.60, "exit_z": 0.85, "unit": 1.6, "weight": 0.90, "hedge": True, "tier": "CORE"},
        {"name": "PEBBLES_XL_plus_XS", "type": "sum", "a": "PEBBLES_XL", "b": "PEBBLES_XS", "mean": 20630.229083, "std": 997.501373, "entry_z": 1.60, "exit_z": 0.85, "unit": 1.6, "weight": 0.90, "hedge": True, "tier": "CORE"},

        {"name": "ROBOT_IRONING_minus_LAUNDRY", "type": "diff", "a": "ROBOT_IRONING", "b": "ROBOT_LAUNDRY", "mean": -1121.191433, "std": 523.038135, "entry_z": 1.45, "exit_z": 0.75, "unit": 1.8, "weight": 1.00, "hedge": False, "tier": "CORE"},
        {"name": "ROBOT_IRONING_minus_VACUUMING", "type": "diff", "a": "ROBOT_IRONING", "b": "ROBOT_VACUUMING", "mean": -465.205517, "std": 483.401247, "entry_z": 1.55, "exit_z": 0.80, "unit": 1.5, "weight": 0.85, "hedge": False, "tier": "CORE"},
        {"name": "ROBOT_DISHES_plus_VACUUMING", "type": "sum", "a": "ROBOT_DISHES", "b": "ROBOT_VACUUMING", "mean": 19185.090683, "std": 432.753510, "entry_z": 1.75, "exit_z": 0.95, "unit": 1.2, "weight": 0.65, "hedge": False, "tier": "CORE"},

        # CONFIRMED: profitable in v2.2, but not robust enough for large active sizing.
        {"name": "MICRO_CIRCLE_plus_SQUARE", "type": "sum", "a": "MICROCHIP_CIRCLE", "b": "MICROCHIP_SQUARE", "mean": 22809.633583, "std": 1857.567132, "entry_z": 1.85, "exit_z": 1.00, "unit": 1.3, "weight": 0.70, "hedge": False, "tier": "CONFIRMED"},
        {"name": "MICRO_RECTANGLE_plus_SQUARE", "type": "sum", "a": "MICROCHIP_RECTANGLE", "b": "MICROCHIP_SQUARE", "mean": 22327.187650, "std": 1219.258859, "entry_z": 1.90, "exit_z": 1.05, "unit": 1.2, "weight": 0.65, "hedge": False, "tier": "CONFIRMED"},
        {"name": "PANEL_1X2_minus_1X4", "type": "diff", "a": "PANEL_1X2", "b": "PANEL_1X4", "mean": -474.851600, "std": 1160.502863, "entry_z": 1.75, "exit_z": 0.95, "unit": 1.2, "weight": 0.70, "hedge": False, "tier": "CONFIRMED"},

        # SCOUT: not deleted, but passive-only and tiny. These were bad when aggressively scaled.
        {"name": "OXYGEN_CHOC_minus_GARLIC", "type": "diff", "a": "OXYGEN_SHAKE_CHOCOLATE", "b": "OXYGEN_SHAKE_GARLIC", "mean": -2368.760633, "std": 729.966842, "entry_z": 2.05, "exit_z": 1.10, "unit": 1.0, "weight": 0.55, "hedge": False, "tier": "SCOUT"},
        {"name": "OXY_EVENING_minus_MINT", "type": "diff", "a": "OXYGEN_SHAKE_EVENING_BREATH", "b": "OXYGEN_SHAKE_MINT", "mean": -566.499083, "std": 736.275330, "entry_z": 2.15, "exit_z": 1.15, "unit": 1.0, "weight": 0.45, "hedge": False, "tier": "SCOUT"},

        {"name": "SNACK_CHOC_plus_RASP", "type": "sum", "a": "SNACKPACK_CHOCOLATE", "b": "SNACKPACK_RASPBERRY", "mean": 19921.183717, "std": 268.834812, "entry_z": 2.20, "exit_z": 1.20, "unit": 1.0, "weight": 0.45, "hedge": False, "tier": "SCOUT"},
        {"name": "SNACK_PIST_plus_VAN", "type": "sum", "a": "SNACKPACK_PISTACHIO", "b": "SNACKPACK_VANILLA", "mean": 19593.146383, "std": 214.615450, "entry_z": 2.20, "exit_z": 1.20, "unit": 1.0, "weight": 0.45, "hedge": False, "tier": "SCOUT"},

        {"name": "GAL_BLACK_plus_RINGS", "type": "sum", "a": "GALAXY_SOUNDS_BLACK_HOLES", "b": "GALAXY_SOUNDS_PLANETARY_RINGS", "mean": 22233.545267, "std": 1270.510537, "entry_z": 2.15, "exit_z": 1.20, "unit": 1.0, "weight": 0.45, "hedge": False, "tier": "SCOUT"},
        {"name": "GAL_FLAMES_minus_WINDS", "type": "diff", "a": "GALAXY_SOUNDS_SOLAR_FLAMES", "b": "GALAXY_SOUNDS_SOLAR_WINDS", "mean": 655.027733, "std": 811.629713, "entry_z": 2.15, "exit_z": 1.20, "unit": 1.0, "weight": 0.45, "hedge": False, "tier": "SCOUT"},
    ]

    def run(self, state: TradingState):
        result: Dict[str, List[Order]] = {p: [] for p in state.order_depths.keys()}
        conversions = 0

        mids = self._collect_mids(state.order_depths)
        spreads = self._collect_spreads(state.order_depths)

        memory = self._load_memory(getattr(state, "traderData", ""))
        rel_state = memory.setdefault("rel_state", {})

        desired: Dict[str, float] = {p: 0.0 for p in state.order_depths.keys()}
        urgency: Dict[str, float] = {p: 0.0 for p in state.order_depths.keys()}
        allow_take: Dict[str, bool] = {p: False for p in state.order_depths.keys()}
        tier_seen: Dict[str, str] = {}

        for cfg in self.RELATIONS:
            name = cfg["name"]
            typ = cfg["type"]
            a = cfg["a"]
            b = cfg["b"]
            mean = cfg["mean"]
            std = cfg["std"]
            entry_z = cfg["entry_z"]
            exit_z = cfg["exit_z"]
            unit = cfg["unit"]
            weight = cfg["weight"]
            hedge_group = cfg["hedge"]
            tier = cfg["tier"]

            if a not in mids or b not in mids or a not in spreads or b not in spreads or std <= 1e-9:
                rel_state[name] = 0
                continue

            value = (mids[a] - mids[b]) if typ == "diff" else (mids[a] + mids[b])
            raw_dev = value - mean
            z = raw_dev / std
            sign = 1 if z > 0 else -1 if z < 0 else 0

            # Require enough edge versus spread. Scout needs much larger edge because it is exploratory.
            relation_cost = spreads[a] + spreads[b] + self.EXTRA_COST_BUFFER
            cost_mult = 1.05 if tier == "CORE" else 1.20 if tier == "CONFIRMED" else 1.50

            prev = int(rel_state.get(name, 0) or 0)
            active = False
            active_sign = 0

            if prev != 0 and sign == prev and abs(z) >= exit_z:
                active = True
                active_sign = prev
            elif abs(z) >= entry_z and abs(raw_dev) >= cost_mult * relation_cost:
                active = True
                active_sign = sign

            if not active or active_sign == 0:
                rel_state[name] = 0
                continue

            rel_state[name] = active_sign

            strength = min(1.0, max(0.0, (abs(z) - entry_z) / max(0.01, 3.0 - entry_z)))
            magnitude = unit * weight * (0.55 + 0.45 * strength)
            score = math.copysign(magnitude, active_sign)

            if typ == "diff":
                # high z: A rich / B cheap
                desired[a] -= score
                desired[b] += score
                urgency[a] = max(urgency[a], abs(z))
                urgency[b] = max(urgency[b], abs(z))
                tier_seen[a] = self._max_tier(tier_seen.get(a), tier)
                tier_seen[b] = self._max_tier(tier_seen.get(b), tier)
            else:
                # high z: A+B rich
                desired[a] -= score
                desired[b] -= score
                urgency[a] = max(urgency[a], abs(z))
                urgency[b] = max(urgency[b], abs(z))
                tier_seen[a] = self._max_tier(tier_seen.get(a), tier)
                tier_seen[b] = self._max_tier(tier_seen.get(b), tier)

                # Only PEBBLES gets hedge peers. In other groups, hedge legs caused unwanted exposure.
                if hedge_group and self.PRODUCT_TO_GROUP.get(a) == "PEBBLES":
                    peers = [p for p in self.GROUPS["PEBBLES"] if p not in (a, b) and p in desired]
                    if peers:
                        peer_add = score * 2.0 / len(peers)
                        for p in peers:
                            desired[p] += peer_add
                            urgency[p] = max(urgency[p], abs(z) * 0.50)
                            tier_seen[p] = self._max_tier(tier_seen.get(p), tier)

            # Allow taking only for CORE, and only when z is very strong.
            if tier == "CORE" and abs(z) >= self.AGGRESSIVE_Z:
                allow_take[a] = True
                allow_take[b] = True

        self._apply_group_caps(desired)
        self._apply_product_tier_caps(desired, tier_seen)

        for product, target_float in desired.items():
            if product not in state.order_depths:
                continue
            tier = tier_seen.get(product, "SCOUT")
            cap = min(self.POSITION_LIMITS.get(product, self.DEFAULT_LIMIT), self.PRODUCT_CAP_BY_TIER.get(tier, 1))
            target = self._target_from_signal(target_float, cap, tier)
            current_pos = state.position.get(product, 0)
            delta = target - current_pos
            if delta == 0:
                continue

            orders = self._orders_to_target(
                product=product,
                depth=state.order_depths[product],
                current_pos=current_pos,
                delta=delta,
                limit=self.POSITION_LIMITS.get(product, self.DEFAULT_LIMIT),
                urgency=urgency.get(product, 0.0),
                allow_take=allow_take.get(product, False),
            )
            result[product].extend(orders)

        trader_data = json.dumps(memory, separators=(",", ":"))
        return result, conversions, trader_data

    def _max_tier(self, old, new):
        rank = {"SCOUT": 0, "CONFIRMED": 1, "CORE": 2}
        if old is None:
            return new
        return new if rank.get(new, 0) > rank.get(old, 0) else old

    def _apply_group_caps(self, desired: Dict[str, float]) -> None:
        for group, products in self.GROUPS.items():
            cap = self.GROUP_CAPS.get(group, 2)
            gross = sum(abs(desired.get(p, 0.0)) for p in products)
            if gross > cap and gross > 1e-9:
                scale = cap / gross
                for p in products:
                    if p in desired:
                        desired[p] *= scale

    def _apply_product_tier_caps(self, desired: Dict[str, float], tier_seen: Dict[str, str]) -> None:
        for p, x in list(desired.items()):
            tier = tier_seen.get(p, "SCOUT")
            cap = self.PRODUCT_CAP_BY_TIER.get(tier, 1)
            desired[p] = self._clip(x, -cap, cap)

    def _target_from_signal(self, target_float: float, cap: int, tier: str) -> int:
        threshold = self.MIN_TARGET_SIGNAL.get(tier, 0.85)
        if abs(target_float) < threshold:
            return 0
        rounded = int(round(abs(target_float)))
        if rounded == 0:
            rounded = 1
        return int(math.copysign(min(cap, rounded), target_float))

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
            return {"rel_state": {}}
        try:
            memory = json.loads(trader_data)
            if not isinstance(memory, dict):
                return {"rel_state": {}}
            if "rel_state" not in memory or not isinstance(memory["rel_state"], dict):
                memory["rel_state"] = {}
            return memory
        except Exception:
            return {"rel_state": {}}

    def _orders_to_target(
        self,
        product: str,
        depth: OrderDepth,
        current_pos: int,
        delta: int,
        limit: int,
        urgency: float,
        allow_take: bool,
    ) -> List[Order]:
        orders: List[Order] = []
        if not depth.buy_orders or not depth.sell_orders:
            return orders

        best_bid = max(depth.buy_orders.keys())
        best_ask = min(depth.sell_orders.keys())
        spread = best_ask - best_bid

        if delta > 0:
            capacity = limit - current_pos
            qty_needed = min(delta, capacity)
            if qty_needed <= 0:
                return orders

            # Only CORE/strong signals can cross, and only 1 lot.
            if allow_take and urgency >= self.AGGRESSIVE_Z:
                ask_volume = abs(depth.sell_orders.get(best_ask, 0))
                take_qty = min(qty_needed, ask_volume, self.MAX_TAKE_SIZE)
                if take_qty > 0:
                    orders.append(Order(product, best_ask, take_qty))
                    qty_needed -= take_qty

            # Default: quote better than best bid, not at market.
            if qty_needed > 0:
                passive_qty = min(qty_needed, self.PASSIVE_SIZE)
                price = best_bid + 1 if spread > 1 else best_bid
                orders.append(Order(product, price, passive_qty))

        elif delta < 0:
            capacity = limit + current_pos
            qty_needed = min(-delta, capacity)
            if qty_needed <= 0:
                return orders

            if allow_take and urgency >= self.AGGRESSIVE_Z:
                bid_volume = abs(depth.buy_orders.get(best_bid, 0))
                take_qty = min(qty_needed, bid_volume, self.MAX_TAKE_SIZE)
                if take_qty > 0:
                    orders.append(Order(product, best_bid, -take_qty))
                    qty_needed -= take_qty

            # Default: quote better than best ask, not at market.
            if qty_needed > 0:
                passive_qty = min(qty_needed, self.PASSIVE_SIZE)
                price = best_ask - 1 if spread > 1 else best_ask
                orders.append(Order(product, price, -passive_qty))

        return orders

    def _clip(self, x: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, x))
