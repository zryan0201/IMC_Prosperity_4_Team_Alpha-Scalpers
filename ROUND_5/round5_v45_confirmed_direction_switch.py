from datamodel import OrderDepth, TradingState, Order
from typing import Dict, List, Any, Tuple
import math
import json


class PassiveLiquidityTrader:
    """
    Round 5 relative-value strategy v3.2: fill-aware full sizing for proven winners.

    Core change versus v2.7:
    - z-score is no longer the only trigger.
    - z-score measures "how far from historical fair"; regime decides whether to fade it.
    - Different product families get different mechanisms:

        STRUCTURAL_MR: PEBBLES / ROBOT core
            Static relation z-score remains useful, but if the spread is still widening,
            we reduce size and wait for better passive fills.

        RAW_EDGE_MR: MICRO / PANEL
            These have high historical volatility, so z-score can understate large raw edges.
            Trigger can fire on raw deviation as well as z-score.

        SCOUT_RANGE: SNACK / OXYGEN / GALAXY / SLEEP
            Passive-only 1-lot scouting, but only when the relation is not trending away.
            This prevents v2.2-style "fade every move" overtrading.

    Execution:
    - CORE can cross 1 lot only at very high z and only when regime is not hostile.
    - CONFIRMED is passive-first with slightly better inside-spread quotes.
    - SCOUT is always passive-only and max 1 lot.
    """

    DEFAULT_LIMIT = 10
    PASSIVE_SIZE = 1
    MAX_TAKE_SIZE = 1
    AGGRESSIVE_Z = 2.70
    EXTRA_COST_BUFFER = 1.0

    MAX_HISTORY = 80
    SHORT_LOOKBACK = 6
    LONG_LOOKBACK = 30

    MAX_PASSIVE_OFFSET = {
        "CORE": 4,
        "CONFIRMED": 3,
        "SCOUT": 1,
    }

    MIN_TARGET_SIGNAL = {
        "CORE": 0.45,
        "CONFIRMED": 0.55,
        "SCOUT": 0.25,
    }

    PRODUCT_CAP_BY_TIER = {
        "CORE": 10,
        "CONFIRMED": 6,
        "SCOUT": 2,
    }

    GROUP_CAPS = {
        "PEBBLES": 20,
        "ROBOT": 16,
        "MICROCHIP": 12,
        "PANEL": 3,
        "OXYGEN_SHAKE": 3,
        "SNACKPACK": 3,
        "GALAXY_SOUNDS": 6,
        "SLEEP_POD": 3,
        "UV_VISOR": 2,
        "TRANSLATOR": 2,
    }

    # Product-level caps let us scale proven alpha legs while suppressing hedge/noise legs.
    # This is safer than lifting every product in a profitable group.
    PRODUCT_CAP_OVERRIDES = {
        "PEBBLES_XL": 10,
        "PEBBLES_M": 9,
        "PEBBLES_S": 6,
        "PEBBLES_XS": 1,
        "PEBBLES_L": 0,

        "ROBOT_IRONING": 9,
        "ROBOT_LAUNDRY": 4,
        "ROBOT_MOPPING": 5,
        "ROBOT_VACUUMING": 1,
        "ROBOT_DISHES": 1,

        "MICROCHIP_SQUARE": 7,
        "MICROCHIP_RECTANGLE": 4,
        "MICROCHIP_CIRCLE": 4,
        "MICROCHIP_TRIANGLE": 0,
        "MICROCHIP_OVAL": 0,

        "GALAXY_SOUNDS_SOLAR_FLAMES": 5,
        "GALAXY_SOUNDS_PLANETARY_RINGS": 5,
        "GALAXY_SOUNDS_DARK_MATTER": 1,
        "GALAXY_SOUNDS_SOLAR_WINDS": 0,

        "SNACKPACK_VANILLA": 3,
        "SNACKPACK_PISTACHIO": 1,

        "SLEEP_POD_POLYESTER": 4,
        "SLEEP_POD_SUEDE": 1,
        "SLEEP_POD_COTTON": 0,
        "SLEEP_POD_LAMB_WOOL": 0,

        "OXYGEN_SHAKE_CHOCOLATE": 1,
        "OXYGEN_SHAKE_MORNING_BREATH": 1,
    }

    # Raising caps alone did not increase inventory; the desired target was still too small.
    # These multipliers enlarge the actual desired target only for legs that repeatedly made money.
    TARGET_MULTIPLIERS = {
        "PEBBLES_XL": 3.4,
        "PEBBLES_M": 3.0,
        "PEBBLES_S": 2.0,
        "ROBOT_IRONING": 3.2,
        "ROBOT_LAUNDRY": 2.0,
        "ROBOT_MOPPING": 1.8,
        "MICROCHIP_SQUARE": 3.3,
        "MICROCHIP_RECTANGLE": 2.0,
        "MICROCHIP_CIRCLE": 2.0,
        "PANEL_1X2": 1.6,
        "GALAXY_SOUNDS_SOLAR_FLAMES": 2.6,
        "GALAXY_SOUNDS_PLANETARY_RINGS": 2.6,
        "SLEEP_POD_POLYESTER": 2.5,
        "SNACKPACK_VANILLA": 1.5,
    }

    # More size per quote for proven legs; scouts remain 1-lot.
    PASSIVE_SIZE_OVERRIDES = {
        # Full-size proven winners: large passive quantity because fills were still the bottleneck.
        "PEBBLES_XL": 6,
        "PEBBLES_M": 5,
        "MICROCHIP_SQUARE": 5,
        "ROBOT_IRONING": 5,

        # Strong but still underfilled winners.
        "PEBBLES_S": 5,
        "MICROCHIP_RECTANGLE": 5,
        "MICROCHIP_CIRCLE": 5,
        "ROBOT_LAUNDRY": 4,
        "ROBOT_MOPPING": 5,

        # Low-fill positive contributors: give them enough displayed size to matter,
        # but keep them below core winners.
        "PANEL_1X2": 4,
        "GALAXY_SOUNDS_SOLAR_FLAMES": 5,
        "GALAXY_SOUNDS_PLANETARY_RINGS": 5,
        "SLEEP_POD_POLYESTER": 4,
        "SNACKPACK_VANILLA": 3,
    }

    # Quote deeper inside the spread for proven legs to improve fill probability without crossing.
    PASSIVE_OFFSET_OVERRIDES = {
        # More competitive passive quotes for products with proven positive PnL and low fill rate.
        "PEBBLES_XL": 6,
        "PEBBLES_M": 5,
        "MICROCHIP_SQUARE": 5,
        "ROBOT_IRONING": 5,

        "PEBBLES_S": 5,
        "MICROCHIP_RECTANGLE": 4,
        "MICROCHIP_CIRCLE": 4,
        "ROBOT_LAUNDRY": 4,
        "ROBOT_MOPPING": 5,
        "PANEL_1X2": 4,

        "GALAXY_SOUNDS_SOLAR_FLAMES": 5,
        "GALAXY_SOUNDS_PLANETARY_RINGS": 5,
        "SLEEP_POD_POLYESTER": 4,
        "SNACKPACK_VANILLA": 3,
    }

    # For products that are profitable but still underfilled, place a second passive layer
    # if target inventory is still not reached. This increases displayed quantity while
    # keeping everything non-crossing.
    STACKED_PASSIVE_PRODUCTS = {
        "PEBBLES_XL",
        "PEBBLES_M",
        "PEBBLES_S",
        "ROBOT_IRONING",
        "ROBOT_LAUNDRY",
        "ROBOT_MOPPING",
        "MICROCHIP_SQUARE",
        "MICROCHIP_RECTANGLE",
        "MICROCHIP_CIRCLE",
        "PANEL_1X2",
        "GALAXY_SOUNDS_SOLAR_FLAMES",
        "GALAXY_SOUNDS_PLANETARY_RINGS",
        "SLEEP_POD_POLYESTER",
        "SNACKPACK_VANILLA",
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

    # Relation fields:
    # name, type, a, b, mean, std, entry_z, exit_z, unit, weight, hedge, tier, style, raw_entry
    RELATIONS: List[Dict[str, Any]] = [
        # STRUCTURAL_MR: allow size; reduce if relation is trending away but do not delete.
        {"name": "PEBBLES_M_minus_XL", "type": "diff", "a": "PEBBLES_M", "b": "PEBBLES_XL", "mean": -2962.346133, "std": 1665.143071, "entry_z": 1.25, "exit_z": 0.70, "unit": 2.6, "weight": 1.00, "hedge": False, "tier": "CORE", "style": "STRUCTURAL_MR"},
        {"name": "PEBBLES_M_plus_S", "type": "sum", "a": "PEBBLES_M", "b": "PEBBLES_S", "mean": 19195.599917, "std": 679.458698, "entry_z": 1.35, "exit_z": 0.75, "unit": 2.0, "weight": 0.95, "hedge": True, "tier": "CORE", "style": "STRUCTURAL_MR"},
        {"name": "PEBBLES_XL_plus_XS", "type": "sum", "a": "PEBBLES_XL", "b": "PEBBLES_XS", "mean": 20630.229083, "std": 997.501373, "entry_z": 1.35, "exit_z": 0.75, "unit": 2.2, "weight": 1.05, "hedge": True, "tier": "CORE", "style": "STRUCTURAL_MR"},

        {"name": "ROBOT_IRONING_minus_LAUNDRY", "type": "diff", "a": "ROBOT_IRONING", "b": "ROBOT_LAUNDRY", "mean": -1121.191433, "std": 523.038135, "entry_z": 1.45, "exit_z": 0.75, "unit": 2.1, "weight": 1.05, "hedge": False, "tier": "CORE", "style": "STRUCTURAL_MR"},
        {"name": "ROBOT_IRONING_minus_VACUUMING", "type": "diff", "a": "ROBOT_IRONING", "b": "ROBOT_VACUUMING", "mean": -465.205517, "std": 483.401247, "entry_z": 1.45, "exit_z": 0.75, "unit": 2.1, "weight": 1.00, "hedge": False, "tier": "CORE", "style": "STRUCTURAL_MR", "leg_mode": "A_ONLY"},
        {"name": "ROBOT_MOPPING_minus_VACUUMING", "type": "diff", "a": "ROBOT_MOPPING", "b": "ROBOT_VACUUMING", "mean": 1339.199725, "std": 1088.442564, "entry_z": 1.60, "exit_z": 0.90, "unit": 1.4, "weight": 0.70, "hedge": False, "tier": "CONFIRMED", "style": "STRUCTURAL_MR"},

        # RAW_EDGE_MR: z-score is compressed by huge volatility, so allow raw-deviation trigger.
        {"name": "MICRO_CIRCLE_plus_SQUARE", "type": "sum", "a": "MICROCHIP_CIRCLE", "b": "MICROCHIP_SQUARE", "mean": 22809.633583, "std": 1857.567132, "entry_z": 0.95, "exit_z": 0.65, "unit": 1.8, "weight": 0.90, "hedge": False, "tier": "CONFIRMED", "style": "RAW_EDGE_MR", "raw_entry": 1250.0},
        {"name": "MICRO_RECTANGLE_plus_SQUARE", "type": "sum", "a": "MICROCHIP_RECTANGLE", "b": "MICROCHIP_SQUARE", "mean": 22327.187650, "std": 1219.258859, "entry_z": 1.25, "exit_z": 0.80, "unit": 1.6, "weight": 0.85, "hedge": False, "tier": "CONFIRMED", "style": "RAW_EDGE_MR", "raw_entry": 950.0},
        {"name": "PANEL_1X2_minus_1X4", "type": "diff", "a": "PANEL_1X2", "b": "PANEL_1X4", "mean": -474.851600, "std": 1160.502863, "entry_z": 0.70, "exit_z": 0.50, "unit": 1.3, "weight": 0.75, "hedge": False, "tier": "CONFIRMED", "style": "RAW_EDGE_MR", "raw_entry": 650.0, "leg_mode": "A_ONLY"},

        # SCOUT_RANGE: do not force trade all day. Only scout when the relation is not strongly trending away.
        {"name": "OXYGEN_CHOC_minus_GARLIC", "type": "diff", "a": "OXYGEN_SHAKE_CHOCOLATE", "b": "OXYGEN_SHAKE_GARLIC", "mean": -2368.760633, "std": 729.966842, "entry_z": 1.75, "exit_z": 1.00, "unit": 1.0, "weight": 0.55, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},
        {"name": "OXY_EVENING_minus_MINT", "type": "diff", "a": "OXYGEN_SHAKE_EVENING_BREATH", "b": "OXYGEN_SHAKE_MINT", "mean": -566.499083, "std": 736.275330, "entry_z": 1.55, "exit_z": 0.90, "unit": 1.0, "weight": 0.55, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},

        {"name": "SNACK_CHOC_plus_RASP", "type": "sum", "a": "SNACKPACK_CHOCOLATE", "b": "SNACKPACK_RASPBERRY", "mean": 19921.183717, "std": 268.834812, "entry_z": 1.55, "exit_z": 0.95, "unit": 1.0, "weight": 0.55, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},
        {"name": "SNACK_PIST_plus_VAN", "type": "sum", "a": "SNACKPACK_PISTACHIO", "b": "SNACKPACK_VANILLA", "mean": 19593.146383, "std": 214.615450, "entry_z": 1.55, "exit_z": 0.95, "unit": 1.0, "weight": 0.55, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},

        {"name": "GAL_FLAMES_minus_WINDS", "type": "diff", "a": "GALAXY_SOUNDS_SOLAR_FLAMES", "b": "GALAXY_SOUNDS_SOLAR_WINDS", "mean": 655.027733, "std": 811.629713, "entry_z": 1.55, "exit_z": 0.95, "unit": 1.0, "weight": 0.55, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},
        {"name": "SLEEP_LAMB_minus_SUEDE", "type": "diff", "a": "SLEEP_POD_LAMB_WOOL", "b": "SLEEP_POD_SUEDE", "mean": -695.978717, "std": 1012.703785, "entry_z": 1.35, "exit_z": 0.85, "unit": 1.0, "weight": 0.50, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE", "leg_mode": "B_ONLY"},

        # OPPORTUNITY_SCOUT: relations that looked good in the missed-opportunity audit.
        # They are intentionally SCOUT/CONFIRMED with passive-only execution unless proven by future logs.
        {"name": "ROBOT_DISHES_plus_IRONING", "type": "sum", "a": "ROBOT_DISHES", "b": "ROBOT_IRONING", "mean": 18831.836775, "std": 656.946446, "entry_z": 1.35, "exit_z": 0.80, "unit": 1.2, "weight": 0.65, "hedge": False, "tier": "CONFIRMED", "style": "STRUCTURAL_MR"},

        {"name": "MICRO_SQUARE_plus_TRIANGLE", "type": "sum", "a": "MICROCHIP_SQUARE", "b": "MICROCHIP_TRIANGLE", "mean": 23149.139275, "std": 1887.900115, "entry_z": 1.20, "exit_z": 0.80, "unit": 1.0, "weight": 0.50, "hedge": False, "tier": "SCOUT", "style": "RAW_EDGE_MR", "raw_entry": 1400.0, "leg_mode": "A_ONLY"},

        {"name": "SLEEP_COTTON_minus_POLY", "type": "diff", "a": "SLEEP_POD_COTTON", "b": "SLEEP_POD_POLYESTER", "mean": -313.487050, "std": 513.997819, "entry_z": 1.25, "exit_z": 0.80, "unit": 1.2, "weight": 0.70, "hedge": False, "tier": "CONFIRMED", "style": "SCOUT_RANGE", "leg_mode": "B_ONLY"},

        {"name": "OXY_CHOC_plus_MORNING", "type": "sum", "a": "OXYGEN_SHAKE_CHOCOLATE", "b": "OXYGEN_SHAKE_MORNING_BREATH", "mean": 19547.387525, "std": 741.756135, "entry_z": 1.35, "exit_z": 0.85, "unit": 1.0, "weight": 0.50, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},
        {"name": "OXY_MINT_minus_MORNING", "type": "diff", "a": "OXYGEN_SHAKE_MINT", "b": "OXYGEN_SHAKE_MORNING_BREATH", "mean": -168.206650, "std": 775.127933, "entry_z": 1.35, "exit_z": 0.85, "unit": 1.0, "weight": 0.50, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},

        {"name": "GAL_RING_minus_FLAMES", "type": "diff", "a": "GALAXY_SOUNDS_PLANETARY_RINGS", "b": "GALAXY_SOUNDS_SOLAR_FLAMES", "mean": -363.558275, "std": 1043.933619, "entry_z": 1.20, "exit_z": 0.80, "unit": 1.8, "weight": 0.80, "hedge": False, "tier": "CONFIRMED", "style": "SCOUT_RANGE"},
        {"name": "GAL_DARK_plus_FLAMES", "type": "sum", "a": "GALAXY_SOUNDS_DARK_MATTER", "b": "GALAXY_SOUNDS_SOLAR_FLAMES", "mean": 21444.753425, "std": 606.223599, "entry_z": 1.35, "exit_z": 0.85, "unit": 1.0, "weight": 0.50, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},

        {"name": "TRAN_ECLIPSE_plus_VOID", "type": "sum", "a": "TRANSLATOR_ECLIPSE_CHARCOAL", "b": "TRANSLATOR_VOID_BLUE", "mean": 20492.757550, "std": 909.899160, "entry_z": 1.25, "exit_z": 0.85, "unit": 1.0, "weight": 0.45, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},
        {"name": "TRAN_ASTRO_minus_VOID", "type": "diff", "a": "TRANSLATOR_ASTRO_BLACK", "b": "TRANSLATOR_VOID_BLUE", "mean": -1186.721025, "std": 1051.665191, "entry_z": 1.30, "exit_z": 0.85, "unit": 1.0, "weight": 0.45, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},

        {"name": "UV_MAGENTA_minus_RED", "type": "diff", "a": "UV_VISOR_MAGENTA", "b": "UV_VISOR_RED", "mean": 177.783825, "std": 774.525282, "entry_z": 1.35, "exit_z": 0.90, "unit": 1.0, "weight": 0.40, "hedge": False, "tier": "SCOUT", "style": "SCOUT_RANGE"},
    ]

    def run(self, state: TradingState):
        result: Dict[str, List[Order]] = {p: [] for p in state.order_depths.keys()}
        conversions = 0

        mids = self._collect_mids(state.order_depths)
        spreads = self._collect_spreads(state.order_depths)

        memory = self._load_memory(getattr(state, "traderData", ""))
        self._update_history(memory, mids)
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
            style = cfg.get("style", "STRUCTURAL_MR")
            raw_entry = cfg.get("raw_entry")
            leg_mode = cfg.get("leg_mode", "BOTH")

            if a not in mids or b not in mids or a not in spreads or b not in spreads or std <= 1e-9:
                rel_state[name] = 0
                continue

            value = (mids[a] - mids[b]) if typ == "diff" else (mids[a] + mids[b])
            raw_dev = value - mean
            z = raw_dev / std
            sign = 1 if z > 0 else -1 if z < 0 else 0

            relation_cost = spreads[a] + spreads[b] + self.EXTRA_COST_BUFFER
            cost_mult = 1.05 if tier == "CORE" else 1.20 if tier == "CONFIRMED" else 1.50

            # Regime layer: decides whether this relation should be faded now.
            regime_factor, regime_label = self._relation_regime_factor(memory, typ, a, b, value, z, tier, style)

            prev = int(rel_state.get(name, 0) or 0)
            active = False
            active_sign = 0

            z_trigger = abs(z) >= entry_z
            raw_trigger = raw_entry is not None and abs(raw_dev) >= raw_entry
            exit_hold = abs(z) >= exit_z or (raw_entry is not None and abs(raw_dev) >= 0.55 * raw_entry)

            if prev != 0 and sign == prev and exit_hold and regime_factor > 0:
                active = True
                active_sign = prev
            elif (z_trigger or raw_trigger) and abs(raw_dev) >= cost_mult * relation_cost and regime_factor > 0:
                active = True
                active_sign = sign

            if not active or active_sign == 0:
                rel_state[name] = 0
                continue

            rel_state[name] = active_sign

            # z strength and raw strength both matter. This lets MICRO/PANEL work without forcing low-quality z trades.
            z_strength = max(0.0, (abs(z) - entry_z) / max(0.01, 3.0 - entry_z))
            raw_strength = 0.0
            if raw_entry is not None:
                raw_strength = max(0.0, (abs(raw_dev) - raw_entry) / max(1.0, raw_entry))
            strength = min(1.0, max(z_strength, raw_strength))

            magnitude = unit * weight * (0.55 + 0.45 * strength) * regime_factor
            score = math.copysign(magnitude, active_sign)

            if typ == "diff":
                # high z: A rich / B cheap.
                # Some relations have one alpha leg and one unreliable hedge leg.
                if leg_mode in ("BOTH", "A_ONLY"):
                    desired[a] -= score
                    urgency[a] = max(urgency[a], abs(z))
                    tier_seen[a] = self._max_tier(tier_seen.get(a), tier)
                if leg_mode in ("BOTH", "B_ONLY"):
                    desired[b] += score
                    urgency[b] = max(urgency[b], abs(z))
                    tier_seen[b] = self._max_tier(tier_seen.get(b), tier)
            else:
                # high z: A+B rich.
                # leg_mode can turn a pair-sum relation into a one-leg alpha signal.
                if leg_mode in ("BOTH", "A_ONLY"):
                    desired[a] -= score
                    urgency[a] = max(urgency[a], abs(z))
                    tier_seen[a] = self._max_tier(tier_seen.get(a), tier)
                if leg_mode in ("BOTH", "B_ONLY"):
                    desired[b] -= score
                    urgency[b] = max(urgency[b], abs(z))
                    tier_seen[b] = self._max_tier(tier_seen.get(b), tier)

                # Only PEBBLES gets hedge peers. In other groups, hedge legs caused unwanted exposure.
                if hedge_group and self.PRODUCT_TO_GROUP.get(a) == "PEBBLES":
                    peers = [p for p in self.GROUPS["PEBBLES"] if p not in (a, b) and p != "PEBBLES_L" and p in desired]
                    if peers:
                        peer_add = score * 1.0 / len(peers)
                        for p in peers:
                            desired[p] += peer_add
                            urgency[p] = max(urgency[p], abs(z) * 0.50)
                            tier_seen[p] = self._max_tier(tier_seen.get(p), tier)

            # Allow taking only for CORE, only at extreme z, and not when relation is trending away.
            if tier == "CORE" and abs(z) >= self.AGGRESSIVE_Z and regime_factor >= 0.9:
                allow_take[a] = True
                allow_take[b] = True

        self._apply_target_multipliers(desired)
        self._apply_late_session_risk(desired, getattr(state, "timestamp", 0))
        self._apply_group_caps(desired)
        self._apply_product_tier_caps(desired, tier_seen)

        for product, target_float in desired.items():
            if product not in state.order_depths:
                continue
            tier = tier_seen.get(product, "SCOUT")
            cap = min(self.POSITION_LIMITS.get(product, self.DEFAULT_LIMIT), self._product_cap(product, tier))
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
                tier=tier,
            )
            result[product].extend(orders)

        trader_data = json.dumps(memory, separators=(",", ":"))
        return result, conversions, trader_data

    def _relation_regime_factor(
        self,
        memory: Dict[str, Any],
        typ: str,
        a: str,
        b: str,
        current_value: float,
        z: float,
        tier: str,
        style: str,
    ) -> Tuple[float, str]:
        """Return multiplicative sizing factor and label for the current relation regime."""
        hist = memory.get("mid_history", {})
        ha = hist.get(a, [])
        hb = hist.get(b, [])
        if len(ha) < self.SHORT_LOOKBACK + 2 or len(hb) < self.SHORT_LOOKBACK + 2:
            return 1.0, "NO_HISTORY"

        n = min(len(ha), len(hb), self.LONG_LOOKBACK + 1)
        vals = []
        for i in range(-n, 0):
            vals.append((ha[i] - hb[i]) if typ == "diff" else (ha[i] + hb[i]))

        if len(vals) < self.SHORT_LOOKBACK + 2:
            return 1.0, "NO_HISTORY"

        diffs = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
        if not diffs:
            return 1.0, "NO_HISTORY"

        recent_move = vals[-1] - vals[-1 - min(self.SHORT_LOOKBACK, len(vals) - 1)]
        long_move = vals[-1] - vals[0]
        vol = self._std(diffs)
        denom = vol * math.sqrt(max(1, len(diffs))) + 1e-9
        trend_score = abs(long_move) / denom

        # Positive means relation is moving further away from fair in the same direction as z.
        widening = (z * recent_move) > 0
        reverting = (z * recent_move) < 0

        if style == "STRUCTURAL_MR":
            # Structural relations can be faded, but size down if still widening.
            if widening and trend_score > 1.15 and abs(z) < 2.10:
                return 0.65, "STRUCTURAL_WIDENING"
            if reverting:
                return 1.15, "STRUCTURAL_REVERTING"
            return 1.0, "STRUCTURAL_NEUTRAL"

        if style == "RAW_EDGE_MR":
            # High-vol raw-edge trades should not fade strong runaway moves too aggressively.
            if widening and trend_score > 1.50 and abs(z) < 1.50:
                return 0.35, "RAW_EDGE_TREND_AWAY"
            if reverting:
                return 1.10, "RAW_EDGE_REVERTING"
            if trend_score < 0.95:
                return 1.0, "RAW_EDGE_RANGE"
            return 0.75, "RAW_EDGE_MIXED"

        # SCOUT_RANGE: if it is trending away, do not scout. We only want cheap optionality.
        if widening and trend_score > 1.00:
            return 0.0, "SCOUT_TREND_AWAY"
        if reverting:
            return 1.0, "SCOUT_REVERTING"
        if trend_score < 0.75:
            return 0.75, "SCOUT_RANGE"
        return 0.40, "SCOUT_MIXED"

    def _update_history(self, memory: Dict[str, Any], mids: Dict[str, float]) -> None:
        hist = memory.setdefault("mid_history", {})
        for product, mid in mids.items():
            arr = hist.setdefault(product, [])
            arr.append(float(mid))
            if len(arr) > self.MAX_HISTORY:
                del arr[:-self.MAX_HISTORY]

    def _max_tier(self, old, new):
        rank = {"SCOUT": 0, "CONFIRMED": 1, "CORE": 2}
        if old is None:
            return new
        return new if rank.get(new, 0) > rank.get(old, 0) else old

    def _apply_target_multipliers(self, desired: Dict[str, float]) -> None:
        for p in list(desired.keys()):
            desired[p] *= self.TARGET_MULTIPLIERS.get(p, 1.0)

    def _apply_late_session_risk(self, desired: Dict[str, float], timestamp: int) -> None:
        """
        Trim weaker inventory targets into the close while preserving core alpha.

        This helper was referenced by the strategy but missing from the file.
        Keep the behavior intentionally mild so we do not materially change the
        strategy's earlier-session edge just to make the file runnable.
        """
        if timestamp < 90000:
            return

        if timestamp < 97000:
            scout_scale = 0.75
            confirmed_scale = 0.90
        else:
            scout_scale = 0.50
            confirmed_scale = 0.75

        for product in list(desired.keys()):
            cap = self.PRODUCT_CAP_OVERRIDES.get(product, self.DEFAULT_LIMIT)
            if cap <= 2:
                desired[product] *= scout_scale
            elif cap <= 6:
                desired[product] *= confirmed_scale

    def _apply_group_caps(self, desired: Dict[str, float]) -> None:
        for group, products in self.GROUPS.items():
            cap = self.GROUP_CAPS.get(group, 2)
            gross = sum(abs(desired.get(p, 0.0)) for p in products)
            if gross > cap and gross > 1e-9:
                scale = cap / gross
                for p in products:
                    if p in desired:
                        desired[p] *= scale

    def _product_cap(self, product: str, tier: str) -> int:
        return self.PRODUCT_CAP_OVERRIDES.get(product, self.PRODUCT_CAP_BY_TIER.get(tier, 1))

    def _apply_product_tier_caps(self, desired: Dict[str, float], tier_seen: Dict[str, str]) -> None:
        for p, x in list(desired.items()):
            tier = tier_seen.get(p, "SCOUT")
            cap = self._product_cap(p, tier)
            desired[p] = self._clip(x, -cap, cap)

    def _target_from_signal(self, target_float: float, cap: int, tier: str) -> int:
        threshold = self.MIN_TARGET_SIGNAL.get(tier, 0.25)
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
            return {"rel_state": {}, "mid_history": {}}
        try:
            memory = json.loads(trader_data)
            if not isinstance(memory, dict):
                return {"rel_state": {}, "mid_history": {}}
            if "rel_state" not in memory or not isinstance(memory["rel_state"], dict):
                memory["rel_state"] = {}
            if "mid_history" not in memory or not isinstance(memory["mid_history"], dict):
                memory["mid_history"] = {}
            return memory
        except Exception:
            return {"rel_state": {}, "mid_history": {}}

    def _orders_to_target(
        self,
        product: str,
        depth: OrderDepth,
        current_pos: int,
        delta: int,
        limit: int,
        urgency: float,
        allow_take: bool,
        tier: str,
    ) -> List[Order]:
        orders: List[Order] = []
        if not depth.buy_orders or not depth.sell_orders:
            return orders

        best_bid = max(depth.buy_orders.keys())
        best_ask = min(depth.sell_orders.keys())
        spread = best_ask - best_bid
        passive_offset = self._passive_offset(product, spread, urgency, tier)

        if delta > 0:
            capacity = limit - current_pos
            qty_needed = min(delta, capacity)
            if qty_needed <= 0:
                return orders

            if allow_take and urgency >= self.AGGRESSIVE_Z:
                ask_volume = abs(depth.sell_orders.get(best_ask, 0))
                take_qty = min(qty_needed, ask_volume, self.MAX_TAKE_SIZE)
                if take_qty > 0:
                    orders.append(Order(product, best_ask, take_qty))
                    qty_needed -= take_qty

            if qty_needed > 0:
                passive_qty = min(qty_needed, self._passive_size(product, tier, urgency))
                price = min(best_bid + passive_offset, best_ask - 1) if spread > 1 else best_bid
                orders.append(Order(product, price, passive_qty))
                qty_needed -= passive_qty

            # Second passive layer for underfilled winners. This is still non-crossing.
            if qty_needed > 0 and product in self.STACKED_PASSIVE_PRODUCTS and spread > 2:
                second_offset = max(1, passive_offset // 2)
                second_price = min(best_bid + second_offset, best_ask - 1)
                if second_price != price:
                    second_qty = min(qty_needed, max(1, self._passive_size(product, tier, urgency) // 2))
                    orders.append(Order(product, second_price, second_qty))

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

            if qty_needed > 0:
                passive_qty = min(qty_needed, self._passive_size(product, tier, urgency))
                price = max(best_ask - passive_offset, best_bid + 1) if spread > 1 else best_ask
                orders.append(Order(product, price, -passive_qty))
                qty_needed -= passive_qty

            # Second passive layer for underfilled winners. This is still non-crossing.
            if qty_needed > 0 and product in self.STACKED_PASSIVE_PRODUCTS and spread > 2:
                second_offset = max(1, passive_offset // 2)
                second_price = max(best_ask - second_offset, best_bid + 1)
                if second_price != price:
                    second_qty = min(qty_needed, max(1, self._passive_size(product, tier, urgency) // 2))
                    orders.append(Order(product, second_price, -second_qty))

        return orders

    def _passive_size(self, product: str, tier: str, urgency: float) -> int:
        if product in self.PASSIVE_SIZE_OVERRIDES:
            return self.PASSIVE_SIZE_OVERRIDES[product]
        if tier == "CORE" and urgency >= 2.0:
            return 2
        return self.PASSIVE_SIZE

    def _passive_offset(self, product: str, spread: int, urgency: float, tier: str) -> int:
        if spread <= 1:
            return 0
        max_offset = self.PASSIVE_OFFSET_OVERRIDES.get(product, self.MAX_PASSIVE_OFFSET.get(tier, 1))
        if product in self.PASSIVE_OFFSET_OVERRIDES:
            # For proven winners, quote more competitively whenever the relation is active.
            raw = self.PASSIVE_OFFSET_OVERRIDES[product]
        elif tier == "CORE":
            raw = 4 if urgency >= 2.30 else 3 if urgency >= 1.55 else 1
        elif tier == "CONFIRMED":
            raw = 3 if urgency >= 1.70 else 1
        else:
            raw = 1
        return max(1, min(raw, max_offset, spread - 1))

    def _std(self, xs: List[float]) -> float:
        if len(xs) < 2:
            return 0.0
        mean = sum(xs) / len(xs)
        var = sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)
        return math.sqrt(max(0.0, var))

    def _clip(self, x: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, x))


HYBRID_GROUPS = {
    "PEBBLES": ["PEBBLES_XS", "PEBBLES_S", "PEBBLES_M", "PEBBLES_L", "PEBBLES_XL"],
    "MICROCHIP": [
        "MICROCHIP_CIRCLE",
        "MICROCHIP_OVAL",
        "MICROCHIP_SQUARE",
        "MICROCHIP_RECTANGLE",
        "MICROCHIP_TRIANGLE",
    ],
    "SLEEP_POD": [
        "SLEEP_POD_SUEDE",
        "SLEEP_POD_LAMB_WOOL",
        "SLEEP_POD_POLYESTER",
        "SLEEP_POD_NYLON",
        "SLEEP_POD_COTTON",
    ],
    "OXYGEN_SHAKE": [
        "OXYGEN_SHAKE_MORNING_BREATH",
        "OXYGEN_SHAKE_EVENING_BREATH",
        "OXYGEN_SHAKE_MINT",
        "OXYGEN_SHAKE_CHOCOLATE",
        "OXYGEN_SHAKE_GARLIC",
    ],
    "GALAXY_SOUNDS": [
        "GALAXY_SOUNDS_DARK_MATTER",
        "GALAXY_SOUNDS_BLACK_HOLES",
        "GALAXY_SOUNDS_PLANETARY_RINGS",
        "GALAXY_SOUNDS_SOLAR_WINDS",
        "GALAXY_SOUNDS_SOLAR_FLAMES",
    ],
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
}

HYBRID_LIMIT = 10

HYBRID_SHORT_FOCUS = (
    "MICROCHIP_SQUARE",
    "PEBBLES_XL",
    "SLEEP_POD_POLYESTER",
    "SLEEP_POD_COTTON",
    "SLEEP_POD_SUEDE",
    "OXYGEN_SHAKE_GARLIC",
    "GALAXY_SOUNDS_BLACK_HOLES",
    "UV_VISOR_YELLOW",
    "ROBOT_MOPPING",
    "UV_VISOR_RED",
    "TRANSLATOR_GRAPHITE_MIST",
    "PANEL_2X4",
    "PANEL_4X4",
    "PEBBLES_XS",
    "UV_VISOR_AMBER",
    "MICROCHIP_OVAL",
    "MICROCHIP_RECTANGLE",
    "ROBOT_IRONING",
    "PANEL_1X4",
    "PANEL_1X2",
    "PEBBLES_S",
    "MICROCHIP_CIRCLE",
)


def hybrid_best_bid_ask(depth: OrderDepth) -> Tuple[int | None, int | None]:
    best_bid = max(depth.buy_orders) if depth.buy_orders else None
    best_ask = min(depth.sell_orders) if depth.sell_orders else None
    return best_bid, best_ask


def hybrid_mid_price(depth: OrderDepth) -> float | None:
    bid, ask = hybrid_best_bid_ask(depth)
    if bid is not None and ask is not None:
        return (bid + ask) / 2.0
    if bid is not None:
        return float(bid)
    if ask is not None:
        return float(ask)
    return None


def hybrid_ema(prev: float, value: float, alpha: float) -> float:
    return alpha * value + (1.0 - alpha) * prev


class DirectionalVariantConfig:
    def __init__(
        self,
        name: str,
        directional: Dict[str, float],
        active_groups: Tuple[str, ...],
        directional_weight: float,
        residual_weight: float,
        momentum_weight: float,
        group_mean_weight: float,
        quote_edge: float,
        cross_edge: float,
        target_scale: float,
        target_cap: int,
        group_rank_tilt: float,
        open_bias_weight: float,
        active_products: Tuple[str, ...] = (),
    ) -> None:
        self.name = name
        self.directional = directional
        self.active_groups = active_groups
        self.directional_weight = directional_weight
        self.residual_weight = residual_weight
        self.momentum_weight = momentum_weight
        self.group_mean_weight = group_mean_weight
        self.quote_edge = quote_edge
        self.cross_edge = cross_edge
        self.target_scale = target_scale
        self.target_cap = target_cap
        self.group_rank_tilt = group_rank_tilt
        self.open_bias_weight = open_bias_weight
        self.active_products = active_products


class DirectionalOwnershipTrader:
    def __init__(self, cfg: DirectionalVariantConfig):
        self.cfg = cfg

    def _load_state(self, trader_data: str) -> Dict[str, Any]:
        if trader_data:
            try:
                return json.loads(trader_data)
            except json.JSONDecodeError:
                return {}
        return {}

    def _score_product(
        self,
        product: str,
        mids: Dict[str, float],
        ema_fast: Dict[str, float],
        ema_slow: Dict[str, float],
        open_mid: Dict[str, float],
    ) -> float:
        if self.cfg.active_products and product not in self.cfg.active_products:
            return 0.0
        mid = mids[product]
        score = self.cfg.directional_weight * self.cfg.directional.get(product, 0.0)
        score += self.cfg.momentum_weight * (ema_fast[product] - ema_slow[product])
        score += self.cfg.open_bias_weight * (mid - open_mid[product])
        for group_name in self.cfg.active_groups:
            members = HYBRID_GROUPS[group_name]
            if product not in members:
                continue
            group_mean = sum(mids[p] for p in members) / len(members)
            score += self.cfg.group_mean_weight * (group_mean - mid)
            rank = sorted(members, key=lambda p: mids[p]).index(product)
            centered_rank = rank - (len(members) - 1) / 2.0
            score += self.cfg.group_rank_tilt * centered_rank
            group_ema_fast = sum(ema_fast[p] for p in members) / len(members)
            score += self.cfg.residual_weight * ((mid - group_mean) - (ema_fast[product] - group_ema_fast))
        return score

    def _trade_product(
        self,
        product: str,
        depth: OrderDepth,
        position: int,
        target: int,
        fair_shift: float,
    ) -> List[Order]:
        orders: List[Order] = []
        best_bid, best_ask = hybrid_best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return orders
        fair = (best_bid + best_ask) / 2.0 + fair_shift
        buy_capacity = max(0, HYBRID_LIMIT - position)
        sell_capacity = max(0, HYBRID_LIMIT + position)
        if target > position:
            qty = min(target - position, buy_capacity)
            if qty > 0:
                if best_ask <= fair - self.cfg.cross_edge:
                    orders.append(Order(product, int(best_ask), int(qty)))
                elif best_bid + 1 < best_ask:
                    orders.append(Order(product, int(best_bid + 1), int(min(qty, 4))))
        if target < position:
            qty = min(position - target, sell_capacity)
            if qty > 0:
                if best_bid >= fair + self.cfg.cross_edge:
                    orders.append(Order(product, int(best_bid), int(-qty)))
                elif best_ask - 1 > best_bid:
                    orders.append(Order(product, int(best_ask - 1), int(-min(qty, 4))))

        if position <= target and buy_capacity > 0:
            px = min(int(fair - self.cfg.quote_edge), best_ask - 1)
            if px > best_bid:
                orders.append(Order(product, int(px), int(min(2, buy_capacity))))
        if position >= target and sell_capacity > 0:
            px = max(int(fair + self.cfg.quote_edge), best_bid + 1)
            if px < best_ask:
                orders.append(Order(product, int(px), int(-min(2, sell_capacity))))
        return orders

    def run(self, state: TradingState):
        cache = self._load_state(state.traderData)
        ema_fast = cache.get("ema_fast", {})
        ema_slow = cache.get("ema_slow", {})
        open_mid = cache.get("open_mid", {})

        mids: Dict[str, float] = {}
        for product, depth in state.order_depths.items():
            mid = hybrid_mid_price(depth)
            if mid is None:
                continue
            mids[product] = mid
            if product not in open_mid:
                open_mid[product] = mid
            ema_fast[product] = hybrid_ema(float(ema_fast.get(product, mid)), mid, 0.22)
            ema_slow[product] = hybrid_ema(float(ema_slow.get(product, mid)), mid, 0.06)

        scores = {
            product: self._score_product(product, mids, ema_fast, ema_slow, open_mid)
            for product in mids
        }

        orders: Dict[str, List[Order]] = {}
        for product, depth in state.order_depths.items():
            if product not in mids:
                continue
            if self.cfg.active_products and product not in self.cfg.active_products:
                continue
            score = scores[product]
            clipped = max(-self.cfg.target_cap, min(self.cfg.target_cap, round(score * self.cfg.target_scale)))
            target = int(clipped)
            fair_shift = score * 0.8
            product_orders = self._trade_product(
                product,
                depth,
                int(state.position.get(product, 0)),
                target,
                fair_shift,
            )
            if product_orders:
                orders[product] = product_orders

        next_state = {
            "ema_fast": ema_fast,
            "ema_slow": ema_slow,
            "open_mid": open_mid,
        }
        return orders, 0, json.dumps(next_state, separators=(",", ":"))


def make_directional_cfg(name: str, **overrides) -> DirectionalVariantConfig:
    base = dict(
        name=name,
        directional={
            "MICROCHIP_SQUARE": 3.0,
            "PEBBLES_XL": 2.2,
            "SLEEP_POD_POLYESTER": 1.8,
            "SLEEP_POD_COTTON": 1.7,
            "SLEEP_POD_SUEDE": 1.3,
            "OXYGEN_SHAKE_GARLIC": 1.5,
            "GALAXY_SOUNDS_BLACK_HOLES": 1.4,
            "UV_VISOR_YELLOW": 1.2,
            "ROBOT_MOPPING": 1.1,
            "UV_VISOR_RED": 0.9,
            "TRANSLATOR_GRAPHITE_MIST": 0.9,
            "PANEL_2X4": 0.8,
            "PANEL_4X4": 0.8,
            "PEBBLES_XS": -2.4,
            "UV_VISOR_AMBER": -2.2,
            "MICROCHIP_OVAL": -2.1,
            "MICROCHIP_RECTANGLE": -1.6,
            "ROBOT_IRONING": -1.4,
            "PANEL_1X4": -1.3,
            "PANEL_1X2": -1.2,
            "PEBBLES_S": -1.0,
            "MICROCHIP_CIRCLE": -1.0,
        },
        active_groups=(),
        directional_weight=1.55,
        residual_weight=0.0,
        momentum_weight=0.05,
        group_mean_weight=0.0,
        quote_edge=2.0,
        cross_edge=4.0,
        target_scale=1.25,
        target_cap=9,
        group_rank_tilt=0.0,
        open_bias_weight=0.003,
        active_products=HYBRID_SHORT_FOCUS,
    )
    base.update(overrides)
    return DirectionalVariantConfig(**base)


class Trader:
    """
    Safe directional-switch hybrid.

    - v35 is the base engine.
    - Only a small set of directional winners can override the base.
    - Directional override must pass product-specific gates.
    - If directional and base disagree on direction, base wins.
    """

    BASE_PRODUCTS = set(PassiveLiquidityTrader.POSITION_LIMITS.keys())

    SAFE_DIRECTIONAL_PRODUCTS = {
        "GALAXY_SOUNDS_BLACK_HOLES",
        "UV_VISOR_YELLOW",
    }

    SAFE_DIRECTIONAL_RULES: Dict[str, Dict[str, float]] = {
        "GALAXY_SOUNDS_BLACK_HOLES": {"min_abs_score": 2.25, "min_align": 2, "start_ts": 18000, "min_confirm": 3},
        "UV_VISOR_YELLOW": {"min_abs_score": 2.00, "min_align": 2, "start_ts": 15000, "min_confirm": 3},
    }
    SWITCH_POSITION_LIMITS = {
        "GALAXY_SOUNDS_BLACK_HOLES": 3,
        "UV_VISOR_YELLOW": 3,
    }

    def __init__(self) -> None:
        self.v35 = PassiveLiquidityTrader()
        self.directional = DirectionalOwnershipTrader(make_directional_cfg("ownership_split"))

    def _substate(self, state: TradingState, trader_data: str) -> TradingState:
        return TradingState(
            traderData=trader_data,
            timestamp=state.timestamp,
            listings=state.listings,
            order_depths=state.order_depths,
            own_trades=state.own_trades,
            market_trades=state.market_trades,
            position=state.position,
            observations=state.observations,
        )

    def _filter_orders(
        self,
        orders: Dict[str, List[Order]],
        allowed_products: set[str],
    ) -> Dict[str, List[Order]]:
        filtered: Dict[str, List[Order]] = {}
        for product, product_orders in orders.items():
            if product in allowed_products and product_orders:
                filtered[product] = product_orders
        return filtered

    def _sanitize_orders(
        self,
        orders: Dict[str, List[Order]],
        positions: Dict[str, int],
        limit: int = 10,
    ) -> Dict[str, List[Order]]:
        sanitized: Dict[str, List[Order]] = {}
        for product, product_orders in orders.items():
            pos = int(positions.get(product, 0))
            product_limit = self.SWITCH_POSITION_LIMITS.get(product, limit)
            buy_capacity = max(0, product_limit - pos)
            sell_capacity = max(0, product_limit + pos)
            cleaned: List[Order] = []
            for order in product_orders:
                qty = int(order.quantity)
                if qty > 0:
                    allowed = min(qty, buy_capacity)
                    if allowed > 0:
                        cleaned.append(Order(order.symbol, int(order.price), allowed))
                        buy_capacity -= allowed
                elif qty < 0:
                    allowed = min(-qty, sell_capacity)
                    if allowed > 0:
                        cleaned.append(Order(order.symbol, int(order.price), -allowed))
                        sell_capacity -= allowed
            if cleaned:
                sanitized[product] = cleaned
        return sanitized

    def _net_order_sign(self, product_orders: List[Order]) -> int:
        net = sum(int(order.quantity) for order in product_orders)
        if net > 0:
            return 1
        if net < 0:
            return -1
        return 0

    def _directional_switch_decisions(
        self,
        state: TradingState,
        dir_memory: Dict[str, Any],
        switch_state: Dict[str, Any],
    ) -> Dict[str, bool]:
        mids: Dict[str, float] = {}
        for product, depth in state.order_depths.items():
            mid = hybrid_mid_price(depth)
            if mid is not None:
                mids[product] = mid

        ema_fast = dir_memory.get("ema_fast", {})
        ema_slow = dir_memory.get("ema_slow", {})
        open_mid = dir_memory.get("open_mid", {})

        decisions: Dict[str, bool] = {}
        counts = switch_state.setdefault("confirm_counts", {})
        for product, rule in self.SAFE_DIRECTIONAL_RULES.items():
            if product not in mids:
                decisions[product] = False
                counts[product] = 0
                continue
            bias = float(self.directional.cfg.directional.get(product, 0.0))
            if bias == 0.0:
                decisions[product] = False
                counts[product] = 0
                continue

            score = self.directional._score_product(product, mids, ema_fast, ema_slow, open_mid)
            momentum = float(ema_fast.get(product, mids[product])) - float(ema_slow.get(product, mids[product]))
            open_delta = mids[product] - float(open_mid.get(product, mids[product]))

            aligned = 0
            if bias * momentum > 0:
                aligned += 1
            if bias * open_delta > 0:
                aligned += 1

            gate_now = (
                state.timestamp >= int(rule["start_ts"])
                and abs(score) >= float(rule["min_abs_score"])
                and aligned >= int(rule["min_align"])
            )
            counts[product] = counts.get(product, 0) + 1 if gate_now else 0
            decisions[product] = gate_now and counts[product] >= int(rule["min_confirm"])
        return decisions

    def run(self, state: TradingState):
        memory: Dict[str, Any]
        if state.traderData:
            try:
                memory = json.loads(state.traderData)
            except Exception:
                memory = {}
        else:
            memory = {}
        switch_state = memory.get("switch_state", {})
        if not isinstance(switch_state, dict):
            switch_state = {}

        v35_state = self._substate(state, memory.get("v35", ""))
        dir_state = self._substate(state, memory.get("directional", ""))

        v35_orders, _v35_conv, v35_data = self.v35.run(v35_state)
        dir_orders, _dir_conv, dir_data = self.directional.run(dir_state)
        dir_memory = self.directional._load_state(dir_data)
        switch_on = self._directional_switch_decisions(state, dir_memory, switch_state)

        result: Dict[str, List[Order]] = {}
        result.update(self._filter_orders(v35_orders, self.BASE_PRODUCTS))

        filtered_dir = self._filter_orders(dir_orders, self.SAFE_DIRECTIONAL_PRODUCTS)
        for product in self.SAFE_DIRECTIONAL_PRODUCTS:
            if not switch_on.get(product, False):
                continue
            dir_product_orders = filtered_dir.get(product, [])
            if not dir_product_orders:
                continue
            base_product_orders = result.get(product, [])
            dir_sign = self._net_order_sign(dir_product_orders)
            base_sign = self._net_order_sign(base_product_orders)
            # Directional can reinforce the base or take over when the base is flat.
            if dir_sign == 0:
                continue
            if base_sign != 0 and base_sign != dir_sign:
                continue
            result[product] = dir_product_orders

        result = self._sanitize_orders(result, state.position, limit=10)

        next_memory = {
            "v35": v35_data,
            "directional": dir_data,
            "switch_state": switch_state,
        }
        return result, 0, json.dumps(next_memory, separators=(",", ":"))
