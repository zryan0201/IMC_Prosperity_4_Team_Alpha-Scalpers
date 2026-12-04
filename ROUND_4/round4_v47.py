from __future__ import annotations

import json
from typing import Any

try:
    from datamodel import Order, OrderDepth, TradingState  # type: ignore
except ImportError:
    from prosperitybt.datamodel import Order, OrderDepth, TradingState  # type: ignore


class Trader:
    VE = "VELVETFRUIT_EXTRACT"
    HYDRO = "HYDROGEL_PACK"
    OPTS = ("VEV_4000", "VEV_4500", "VEV_5000", "VEV_5100", "VEV_5200", "VEV_5300", "VEV_5400", "VEV_5500", "VEV_6000", "VEV_6500")
    LIMITS = {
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

    VE_CP_BASE = {"Mark 01": 1.0, "Mark 14": 0.7, "Mark 67": 0.5, "Mark 55": -0.9, "Mark 22": -0.4}
    HY_CP_BASE = {"Mark 14": 1.0, "Mark 01": 0.4, "Mark 38": -1.0}
    OPT_CP_BASE = {"Mark 14": 1.15, "Mark 38": -1.15}
    OPT_MARK_BASE = {
        "VEV_5000": {"Mark 01": 1.0, "Mark 14": 1.0, "Mark 22": 0.85, "Mark 55": -0.65},
        "VEV_5100": {"Mark 01": 1.0, "Mark 14": 1.0, "Mark 22": 0.85, "Mark 55": -0.65},
    }

    OPT_CFG = {
        "global": {
            "phase_gate": 0.55,
            "state_gate": 0.80,
            "neutral_scale": 0.70,
            "join_ratio": 0.62,
            "top_scale": 0.92,
            "second_scale": 0.72,
            "third_scale": 0.25,
            "family_cap": 1.55,
            "attack_gate": 0.42,
            "attack_state_gate": 0.70,
            "attack_open_scale": 0.82,
            "attack_mid_scale": 1.18,
            "attack_late_scale": 0.54,
            "attack_max": 94,
            "attack_target_blend": 0.88,
            "hedge_state_soft": 0.86,
            "hedge_open_scale": 0.00,
            "hedge_mid_scale": 0.08,
            "hedge_late_scale": 0.28,
            "hedge_max": 24,
            "hedge_target_blend": 0.55,
            "neutral_balanced_scale": 0.85,
            "late_balanced_scale": 0.74,
            "neutral_leverage_scale": 0.32,
            "late_leverage_scale": 0.28,
        },
        "VEV_4000": {
            "unit": 8,
            "maker": 0.95,
            "cross": 1.60,
            "step": 2,
            "carry": 4.6,
            "role_weight": 1.02,
            "risk_pen": 1.25,
            "turn_pen": 0.22,
            "flip_pen": 10.0,
            "budget_cap": 140.0,
            "budget_div": 16.0,
        },
        "VEV_4500": {
            "unit": 9,
            "maker": 0.88,
            "cross": 1.48,
            "step": 2,
            "carry": 2.8,
            "role_weight": 0.94,
            "risk_pen": 1.45,
            "turn_pen": 0.28,
            "flip_pen": 9.0,
            "budget_cap": 125.0,
            "budget_div": 14.0,
        },
        "VEV_5000": {
            "unit": 8,
            "maker": 0.80,
            "cross": 1.30,
            "step": 2,
            "carry": 1.2,
            "clip": 300,
            "role_weight": 0.86,
            "risk_pen": 2.30,
            "turn_pen": 0.40,
            "flip_pen": 16.0,
            "budget_cap": 110.0,
            "budget_div": 12.0,
            "carry_bias": 1.25,
            "ret_fair": 0.36,
            "conv_fair": 3.65,
            "cp_fair": 1.18,
            "imb_fair": 0.88,
            "flow_gate": 0.42,
            "confirm_flow": 0.26,
            "confirm_edge": 0.96,
            "press_edge": 2.85,
            "confirm_size": 80,
            "press_size": 180,
            "under_edge": 4.3,
            "over_edge": 4.1,
            "under_size": 50,
            "over_size": 40,
            "start_ts": 0,
        },
        "VEV_5100": {
            "unit": 8,
            "maker": 0.82,
            "cross": 1.34,
            "step": 2,
            "carry": 1.0,
            "clip": 300,
            "role_weight": 0.42,
            "risk_pen": 2.45,
            "turn_pen": 0.42,
            "flip_pen": 16.0,
            "budget_cap": 110.0,
            "budget_div": 12.0,
            "carry_bias": 1.0,
            "ret_fair": 0.30,
            "conv_fair": 3.10,
            "cp_fair": 1.00,
            "imb_fair": 0.78,
            "flow_gate": 0.18,
            "confirm_flow": 0.06,
            "confirm_edge": 0.50,
            "press_edge": 1.35,
            "confirm_size": 75,
            "press_size": 170,
            "under_edge": 2.9,
            "over_edge": 2.8,
            "under_size": 45,
            "over_size": 35,
            "start_ts": 0,
        },
        "VEV_5200": {
            "unit": 8,
            "maker": 0.86,
            "cross": 1.34,
            "step": 2,
            "carry": 0.60,
            "clip": 300,
            "role_weight": 0.52,
            "risk_pen": 2.10,
            "turn_pen": 0.34,
            "flip_pen": 14.0,
            "budget_cap": 96.0,
            "budget_div": 11.0,
        },
        "VEV_5300": {
            "unit": 6,
            "maker": 0.92,
            "cross": 1.42,
            "step": 2,
            "carry": 0.28,
            "clip": 300,
            "role_weight": 0.24,
            "risk_pen": 1.75,
            "turn_pen": 0.26,
            "flip_pen": 10.0,
            "budget_cap": 80.0,
            "budget_div": 10.0,
        },
        "VEV_5400": {
            "unit": 5,
            "maker": 0.94,
            "cross": 1.44,
            "step": 2,
            "carry": 0.20,
            "clip": 300,
            "role_weight": 0.18,
            "risk_pen": 1.65,
            "turn_pen": 0.24,
            "flip_pen": 9.0,
            "budget_cap": 72.0,
            "budget_div": 9.0,
        },
        "VEV_5500": {
            "unit": 4,
            "maker": 0.96,
            "cross": 1.46,
            "step": 2,
            "carry": 0.12,
            "clip": 300,
            "role_weight": 0.14,
            "risk_pen": 1.55,
            "turn_pen": 0.22,
            "flip_pen": 8.0,
            "budget_cap": 64.0,
            "budget_div": 8.0,
        },
        "VEV_6000": {
            "unit": 3,
            "maker": 0.98,
            "cross": 1.48,
            "step": 2,
            "carry": 0.06,
            "clip": 300,
            "role_weight": 0.10,
            "risk_pen": 1.45,
            "turn_pen": 0.20,
            "flip_pen": 7.0,
            "budget_cap": 56.0,
            "budget_div": 8.0,
        },
        "VEV_6500": {
            "unit": 3,
            "maker": 1.00,
            "cross": 1.50,
            "step": 2,
            "carry": 0.04,
            "clip": 300,
            "role_weight": 0.08,
            "risk_pen": 1.35,
            "turn_pen": 0.18,
            "flip_pen": 6.0,
            "budget_cap": 48.0,
            "budget_div": 7.0,
        },
    }

    def _load(self, trader_data: str) -> dict[str, Any]:
        base = {
            "last_t": -1,
            "mid": {},
            "ret": {},
            "open_acc": {},
            "open_n": {},
            "last_pos": {},
            "budget": {},
            "flow": {},
            "slow": {},
            "pair": {},
            "cash_flow": {},
            "option_flow": {},
        }
        if not trader_data:
            return base
        try:
            raw = json.loads(trader_data)
            if isinstance(raw, dict):
                for k, v in raw.items():
                    base[k] = v
        except Exception:
            pass
        return base

    def _dump(self, store: dict[str, Any]) -> str:
        return json.dumps(store, separators=(",", ":"))

    def _reset_if_new_day(self, store: dict[str, Any], timestamp: int) -> None:
        last_t = int(store.get("last_t", -1))
        if last_t >= 0 and timestamp < last_t:
            fresh = self._load("")
            store.clear()
            store.update(fresh)

    def _clip(self, x: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, x))

    def _sign(self, x: float) -> float:
        if x > 0:
            return 1.0
        if x < 0:
            return -1.0
        return 0.0

    def _best(self, depth: OrderDepth) -> tuple[int | None, int | None]:
        return (max(depth.buy_orders) if depth.buy_orders else None, min(depth.sell_orders) if depth.sell_orders else None)

    def _mid(self, depth: OrderDepth) -> float | None:
        bid, ask = self._best(depth)
        if bid is not None and ask is not None:
            return (bid + ask) / 2.0
        if bid is not None:
            return float(bid)
        if ask is not None:
            return float(ask)
        return None

    def _imb(self, depth: OrderDepth) -> float:
        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return 0.0
        b = max(0, int(depth.buy_orders.get(bid, 0)))
        a = abs(int(depth.sell_orders.get(ask, 0)))
        d = b + a
        return 0.0 if d <= 0 else (b - a) / d

    def _cp_score(self, trades: list[Any], priors: dict[str, float], scale: float) -> float:
        raw = 0.0
        for trade in trades:
            q = abs(int(trade.quantity))
            if q <= 0:
                continue
            raw += priors.get(trade.buyer, 0.0) * q
            raw -= priors.get(trade.seller, 0.0) * q
        return self._clip(raw / scale, -3.0, 3.0)

    def _ve_priors(self, regime_hard: int, phase: str) -> dict[str, float]:
        priors = dict(self.VE_CP_BASE)
        if phase == "open":
            priors["Mark 67"] = 0.58 if regime_hard >= 0 else 0.22
            priors["Mark 22"] = -0.04
        elif phase == "mid":
            priors["Mark 67"] = 0.42 if regime_hard >= 0 else 0.18
            priors["Mark 22"] = 0.00
        else:
            priors["Mark 67"] = -0.08 if regime_hard < 0 else 0.10
            priors["Mark 22"] = 0.16 if regime_hard < 0 else -0.02
        return priors

    def _ve_pair_score(self, trades: list[Any], regime_hard: int, phase: str, prev: float) -> float:
        raw = 0.0
        for trade in trades:
            q = abs(int(trade.quantity))
            if q <= 0:
                continue
            buyer = trade.buyer
            seller = trade.seller
            if buyer == "Mark 01" and seller == "Mark 55":
                raw += (1.10 if phase != "late" else 0.90) * q
            elif buyer == "Mark 14" and seller == "Mark 55":
                raw += (0.95 if phase == "mid" else 0.82) * q
            elif buyer == "Mark 55" and seller == "Mark 01":
                raw -= (1.12 if phase != "late" else 0.92) * q
            elif buyer == "Mark 55" and seller == "Mark 14":
                raw -= (0.88 if phase != "late" else 0.74) * q
            elif buyer == "Mark 67" and seller in {"Mark 49", "Mark 22"} and q <= 6:
                if phase != "late" and regime_hard >= 0:
                    raw += (0.42 if seller == "Mark 49" else 0.22) * q
                elif phase == "late" and regime_hard < 0:
                    raw -= 0.10 * q
        val = self._clip(raw / 18.0, -2.4, 2.4)
        return 0.68 * prev + 0.32 * val

    def _simple_pair_score(
        self,
        trades: list[Any],
        rules: tuple[tuple[str, str, float], ...],
        prev: float,
        decay: float,
        scale: float,
        cap: float,
    ) -> float:
        raw = 0.0
        for trade in trades:
            q = abs(int(trade.quantity))
            if q <= 0:
                continue
            for buyer, seller, score in rules:
                if trade.buyer == buyer and trade.seller == seller:
                    raw += score * q
                    break
        val = self._clip(raw / scale, -cap, cap)
        return decay * prev + (1.0 - decay) * val

    def _phase_name(self, t: int) -> str:
        if t < 42000:
            return "open"
        if t < 80000:
            return "mid"
        return "late"

    def _room_buy(self, symbol: str, pos: int) -> int:
        return max(0, self.LIMITS[symbol] - pos)

    def _room_sell(self, symbol: str, pos: int) -> int:
        return max(0, self.LIMITS[symbol] + pos)

    def _append(self, orders: list[Order], symbol: str, price: int, qty: int) -> None:
        if qty:
            orders.append(Order(symbol, int(price), int(qty)))

    def _trade(self, symbol: str, depth: OrderDepth, pos: int, fair: float, target: int, unit: int, maker: float, cross: float) -> list[Order]:
        orders: list[Order] = []
        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders
        buy_room = self._room_buy(symbol, pos)
        sell_room = self._room_sell(symbol, pos)
        if ask <= fair - cross and buy_room > 0:
            qty = min(abs(int(depth.sell_orders[ask])), buy_room, unit + max(0, target - pos))
            self._append(orders, symbol, ask, qty)
            pos += qty
            buy_room -= qty
        if bid >= fair + cross and sell_room > 0:
            qty = min(int(depth.buy_orders[bid]), sell_room, unit + max(0, pos - target))
            self._append(orders, symbol, bid, -qty)
            pos -= qty
            sell_room -= qty
        inside_bid = bid + 1 if ask - bid > 1 else bid
        inside_ask = ask - 1 if ask - bid > 1 else ask
        buy_px = min(inside_bid, int(round(fair - maker)))
        sell_px = max(inside_ask, int(round(fair + maker)))
        if pos < target and buy_room > 0 and buy_px < ask:
            self._append(orders, symbol, buy_px, min(buy_room, unit))
        if pos > target and sell_room > 0 and sell_px > bid:
            self._append(orders, symbol, sell_px, -min(sell_room, unit))
        return orders

    def _mark_flow(self, symbol: str, trades: list[Any]) -> float:
        priors = self.OPT_MARK_BASE.get(symbol)
        if not priors:
            return 0.0
        score = 0.0
        total_qty = 0
        for trade in trades:
            qty = abs(int(trade.quantity))
            if qty <= 0:
                continue
            total_qty += qty
            score += priors.get(trade.buyer, 0.0) * qty
            score -= priors.get(trade.seller, 0.0) * qty
        if total_qty <= 0:
            return 0.0
        return self._clip(score / 20.0, -3.0, 3.0)

    def _update_budget(self, store: dict[str, Any], symbol: str, pos: int) -> float:
        last_pos = int(store["last_pos"].get(symbol, pos))
        budget = float(store["budget"].get(symbol, 0.0)) + abs(pos - last_pos)
        store["budget"][symbol] = budget
        store["last_pos"][symbol] = pos
        return budget

    def _utility_target(
        self,
        edge: float,
        pos: int,
        limit: int,
        step: int,
        risk_pen: float,
        turn_pen: float,
        flip_pen: float,
        budget: float,
        budget_cap: float,
        budget_div: float,
    ) -> int:
        adj_turn = turn_pen * (1.0 + max(0.0, budget - budget_cap) / budget_div)
        best_q = pos
        best_u = -1e18
        candidates = list(range(-limit, limit + 1, step))
        if candidates[-1] != limit:
            candidates.append(limit)
        if candidates[0] != -limit:
            candidates.insert(0, -limit)
        if 0 not in candidates:
            candidates.append(0)
        for q in candidates:
            inv_cost = risk_pen * (q * q) / max(1.0, limit)
            turn_cost = adj_turn * abs(q - pos)
            flip_cost = flip_pen if q * pos < 0 else 0.0
            utility = edge * q - inv_cost - turn_cost - flip_cost
            if utility > best_u:
                best_u = utility
                best_q = q
        return int(best_q)

    def _option_signal(
        self,
        symbol: str,
        depth: OrderDepth,
        ve_info: dict[str, float],
        opt_cp: float,
        opt_pair: float,
    ) -> dict[str, float]:
        base = self.OPT_CFG[symbol]
        global_cfg = self.OPT_CFG["global"]
        mid = self._mid(depth)
        assert mid is not None
        strike = int(symbol.split("_", 1)[1])
        intrinsic = max(0.0, ve_info["mid"] - strike)
        fair = intrinsic + base["carry"]
        fair += (2.35 if symbol == "VEV_4000" else 2.55 if symbol == "VEV_4500" else 2.80 if symbol == "VEV_5000" else 2.45 if symbol == "VEV_5200" else 2.20) * ve_info["conv"]
        fair += (1.00 if symbol == "VEV_4000" else 1.10 if symbol == "VEV_4500" else 1.30 if symbol == "VEV_5000" else 1.10 if symbol == "VEV_5200" else 1.00) * ve_info["slow"]
        fair += (0.18 if symbol == "VEV_4000" else 0.22 if symbol == "VEV_4500" else 0.28 if symbol == "VEV_5000" else 0.22 if symbol == "VEV_5200" else 0.16) * ve_info["ret"]
        fair += (1.20 if symbol == "VEV_4000" else 0.80 if symbol == "VEV_4500" else 0.55 if symbol == "VEV_5000" else 0.48 if symbol == "VEV_5200" else 0.42) * ve_info["phase_bias"]
        if symbol == "VEV_4000":
            fair += 0.95 * opt_cp + 0.80 * opt_pair
        edge = fair - mid
        score = edge
        strong_mid = 0.0
        if symbol == "VEV_4000":
            score += 1.95 * ve_info["conv"] + 0.65 * opt_pair + 0.25 * ve_info["state_quality"]
        elif symbol == "VEV_4500":
            score += 1.85 * ve_info["conv"] + 0.55 * ve_info["phase_bias"] + 0.20 * ve_info["state_quality"]
        elif symbol == "VEV_5000":
            score += 2.20 * ve_info["conv"] + 0.80 * ve_info["phase_bias"] + 0.18 * ve_info["state_quality"]
            strong_mid = float(
                abs(ve_info["regime_live"]) > 0.38
                and abs(ve_info["edge"]) >= global_cfg["phase_gate"]
                and abs(ve_info["conv"]) >= global_cfg["state_gate"]
                and ve_info["phase_bias"] > 0.0
                and ve_info["state_quality"] >= 0.90
            )
            if strong_mid < 0.5:
                score *= 0.08
                fair = 0.60 * fair + 0.40 * intrinsic
        elif symbol == "VEV_5200":
            score += 1.78 * ve_info["conv"] + 0.58 * ve_info["phase_bias"] + 0.15 * ve_info["state_quality"]
            strong_mid = float(
                abs(ve_info["regime_live"]) > 0.24
                and abs(ve_info["edge"]) >= global_cfg["phase_gate"] * 0.82
                and abs(ve_info["conv"]) >= global_cfg["state_gate"] * 0.72
                and ve_info["phase_bias"] >= 0.0
                and ve_info["state_quality"] >= 0.56
            )
            if strong_mid < 0.5:
                score *= 0.18
                fair = 0.56 * fair + 0.44 * intrinsic
        else:
            score += 1.42 * ve_info["conv"] + 0.42 * ve_info["phase_bias"] + 0.08 * ve_info["state_quality"]
            strong_mid = float(
                abs(ve_info["regime_live"]) > 0.62
                and abs(ve_info["edge"]) >= global_cfg["phase_gate"] * 1.10
                and abs(ve_info["conv"]) >= global_cfg["state_gate"] * 1.05
                and ve_info["phase_bias"] > 0.0
                and ve_info["state_quality"] >= 1.05
            )
            if strong_mid < 0.5:
                score *= 0.03
                fair = 0.48 * fair + 0.52 * intrinsic
        if symbol == "VEV_4500" and ve_info["state_quality"] < 0.48:
            score *= 0.42
        if symbol == "VEV_4000" and ve_info["state_quality"] < 0.32:
            score *= 0.72
        if abs(ve_info["regime_live"]) < 0.22:
            score *= global_cfg["neutral_scale"]
        compete = abs(score) * base["role_weight"]
        if symbol == "VEV_4000":
            compete *= 1.05 + 0.08 * abs(opt_pair)
        elif symbol == "VEV_4500":
            compete *= 0.96 + (0.18 if ve_info["phase_bias"] > 0.0 else -0.04) + 0.06 * abs(ve_info["slow"])
        elif symbol == "VEV_5000":
            compete *= 0.76 + 0.56 * strong_mid + 0.20 * max(0.0, ve_info["phase_bias"])
        elif symbol == "VEV_5200":
            compete *= 0.52 + 0.40 * strong_mid + 0.16 * max(0.0, ve_info["phase_bias"])
        else:
            compete *= 0.30 + 0.28 * strong_mid + 0.10 * max(0.0, ve_info["phase_bias"])
        if score * ve_info["edge"] < -0.10:
            compete *= 0.38
        return {"mid": mid, "fair": fair, "score": score, "compete": max(0.0, compete), "strong_mid": strong_mid}

    def _option_scales(self, signals: dict[str, dict[str, float]], ve_info: dict[str, float]) -> dict[str, float]:
        cfg = self.OPT_CFG["global"]
        ranked = sorted(signals.items(), key=lambda kv: kv[1]["compete"], reverse=True)
        scales = {symbol: 0.0 for symbol in signals}
        if not ranked or ranked[0][1]["compete"] <= 0.08:
            return scales
        top_symbol, top_signal = ranked[0]
        top_compete = top_signal["compete"]
        for idx, (symbol, signal) in enumerate(ranked):
            comp = signal["compete"]
            if comp <= 0.08:
                continue
            if idx == 0:
                scale = cfg["top_scale"]
            elif idx == 1 and comp >= top_compete * cfg["join_ratio"]:
                scale = cfg["second_scale"]
            elif idx == 1 and symbol == "VEV_4000" and signal["score"] * top_signal["score"] > 0.0:
                scale = 0.22
            elif idx == 2 and comp >= top_compete * 0.92 and abs(ve_info["edge"]) > 2.6 and ve_info["phase_bias"] > 0.0 and abs(ve_info["regime_hard"]) > 0:
                scale = cfg["third_scale"]
            else:
                scale = 0.0

            if symbol == "VEV_4500":
                if abs(ve_info["regime_live"]) < 0.22:
                    scale *= cfg["neutral_balanced_scale"]
                if ve_info["phase_bias"] <= 0.0:
                    scale *= cfg["late_balanced_scale"]
            elif symbol == "VEV_5000":
                if abs(ve_info["regime_live"]) < 0.22:
                    scale *= cfg["neutral_leverage_scale"]
                if ve_info["phase_bias"] <= 0.0:
                    scale *= cfg["late_leverage_scale"]
                if signal["strong_mid"] < 0.5:
                    scale *= 0.32
            elif symbol == "VEV_5100":
                if abs(ve_info["regime_live"]) < 0.32:
                    scale *= 0.22
                if ve_info["phase_bias"] <= 0.0:
                    scale *= 0.16
                if signal["strong_mid"] < 0.5:
                    scale *= 0.10
            scales[symbol] = scale

        total = sum(scales.values())
        if total > cfg["family_cap"]:
            tail_total = total - scales[top_symbol]
            if tail_total > 0:
                shrink = (cfg["family_cap"] - scales[top_symbol]) / tail_total
                for symbol in scales:
                    if symbol != top_symbol:
                        scales[symbol] *= max(0.0, min(1.0, shrink))

        if top_symbol in {"VEV_4500", "VEV_5000"} and "VEV_4000" in signals and scales.get("VEV_4000", 0.0) < 0.15 and abs(signals["VEV_4000"]["score"]) > 0.9 and signals["VEV_4000"]["score"] * top_signal["score"] > 0.0:
            scales["VEV_4000"] = max(scales.get("VEV_4000", 0.0), 0.18)
        return scales

    def _attack_5000_target(self, ve_info: dict[str, float], signal: dict[str, float]) -> int:
        cfg = self.OPT_CFG["global"]
        phase_name = ve_info["phase_name"]
        phase_scale = cfg["attack_open_scale"] if phase_name == "open" else cfg["attack_mid_scale"] if phase_name == "mid" else cfg["attack_late_scale"]
        state_quality = ve_info["state_quality"]
        if state_quality < cfg["attack_state_gate"]:
            return 0
        dir_score = ve_info["regime_live"] + 0.82 * ve_info["conv"] + 0.22 * ve_info["ret"] + 0.18 * ve_info["phase_bias"] + 0.08 * self._clip(signal["score"], -2.0, 2.0)
        if abs(dir_score) < cfg["attack_gate"]:
            return 0
        if phase_name == "mid" and ve_info["phase_bias"] * dir_score <= 0.0:
            return 0
        qty = int(round(phase_scale * (22.0 + 26.0 * min(1.2, state_quality) + 6.0 * min(1.8, abs(signal["score"]))) * (1.0 if dir_score > 0 else -1.0)))
        return int(self._clip(qty, -cfg["attack_max"], cfg["attack_max"]))

    def _hedge_5100_target(self, ve_info: dict[str, float], attack_target: int, signal: dict[str, float]) -> int:
        cfg = self.OPT_CFG["global"]
        if attack_target == 0:
            return 0
        phase_name = ve_info["phase_name"]
        phase_scale = cfg["hedge_open_scale"] if phase_name == "open" else cfg["hedge_mid_scale"] if phase_name == "mid" else cfg["hedge_late_scale"]
        if phase_scale <= 0.0:
            return 0
        if abs(attack_target) < 80:
            return 0
        soften = max(0.0, cfg["hedge_state_soft"] - ve_info["state_quality"])
        state_dir = 1.0 if attack_target > 0 else -1.0
        overheat = max(0.0, abs(ve_info["regime_live"]) + 0.65 * abs(ve_info["conv"]) - 1.12)
        adverse = 1.0 if ve_info["phase_bias"] * state_dir <= 0.0 or signal["score"] * attack_target <= 0.0 else 0.0
        hedge_need = max(0.55 * soften, 0.80 * overheat, adverse * 0.60)
        if hedge_need <= 0.10:
            return 0
        qty = int(round(min(cfg["hedge_max"], phase_scale * hedge_need * abs(attack_target))))
        if qty <= 0:
            return 0
        return -qty if attack_target > 0 else qty

    def _attack_5200_target(self, ve_info: dict[str, float], signal: dict[str, float]) -> int:
        phase = ve_info["phase_name"]
        if phase == "late":
            return 0
        if ve_info["regime_live"] <= 0.12 or ve_info["phase_bias"] < 0.0:
            return 0
        if ve_info["state_quality"] < 0.48 or signal["score"] <= 0.18:
            return 0
        phase_scale = 1.00 if phase == "open" else 0.84
        qty = phase_scale * (18.0 + 18.0 * min(1.25, ve_info["state_quality"]) + 10.0 * min(2.0, max(0.0, signal["score"])))
        return int(self._clip(round(qty), 0.0, 84.0))

    def _hedge_5300_target(self, ve_info: dict[str, float], attack_5200: int, signal: dict[str, float]) -> int:
        if attack_5200 <= 0:
            return 0
        if ve_info["phase_name"] == "late":
            hedge_need = 0.42
        else:
            hedge_need = max(0.18, 0.58 - 0.30 * ve_info["state_quality"])
        if signal["score"] > 0.35 and ve_info["state_quality"] > 1.05:
            hedge_need *= 0.45
        qty = min(48.0, hedge_need * attack_5200)
        return -int(round(qty))

    def _premium_short_target(self, symbol: str, ve_info: dict[str, float], signal: dict[str, float]) -> int:
        if symbol == "VEV_5200":
            return 0
        if ve_info["phase_name"] == "late":
            late_relief = 0.18
        else:
            late_relief = 0.0
        if ve_info["regime_live"] > 0.85 and ve_info["phase_bias"] > 0.0 and ve_info["state_quality"] > 1.05:
            return 0
        premium = signal["mid"] - signal["fair"]
        if premium <= 0.20 - late_relief:
            return 0
        base_map = {
            "VEV_5300": 26.0,
            "VEV_5400": 20.0,
            "VEV_5500": 16.0,
            "VEV_6000": 12.0,
            "VEV_6500": 10.0,
        }
        base = base_map[symbol]
        heat = max(0.0, min(2.0, premium))
        regime_drag = max(0.0, ve_info["regime_live"]) * (0.45 if ve_info["phase_bias"] > 0.0 else 0.18)
        qty = base * (0.55 + 0.35 * heat - regime_drag)
        if qty <= 0:
            return 0
        return -int(self._clip(round(qty), 0.0, 72.0))

    def _exact_mark_option_target(
        self,
        symbol: str,
        option_mid: float,
        ve_info: dict[str, float],
        option_mark: float,
        t: int,
    ) -> tuple[float, int, bool]:
        params = self.OPT_CFG[symbol]
        regime = 1 if ve_info.get("regime_cash", 1.0) >= 0 else -1
        intrinsic = max(0.0, ve_info["mid"] - int(symbol.split("_", 1)[1]))
        fair = (
            intrinsic
            + params.get("carry_bias", params.get("carry", 0.0))
            + params.get("ret_fair", 0.0) * ve_info["ret"]
            + params.get("conv_fair", 0.0) * ve_info["conv"]
            + params.get("cp_fair", 0.0) * ve_info.get("cp_cash", ve_info["cp"])
            + params.get("imb_fair", 0.0) * ve_info["imb"]
        )
        if t < params.get("start_ts", 0) or t > params.get("end_ts", 999999):
            return fair, 0, False

        signed_flow = regime * (ve_info.get("cp_cash", ve_info["cp"]) + ve_info["imb"])
        signed_edge = regime * (fair - option_mid)
        target = 0
        if abs(ve_info["conv"]) >= params.get("flow_gate", 0.0) and signed_flow >= params.get("confirm_flow", -99.0):
            if signed_edge >= params.get("confirm_edge", 999.0):
                target += int(regime * params.get("confirm_size", 0))
            if signed_edge >= params.get("press_edge", 999.0):
                target += int(regime * params.get("press_size", 0))
        if fair - option_mid >= params.get("under_edge", 999.0):
            target += int(params.get("under_size", 0))
        if fair - option_mid <= -params.get("over_edge", 999.0):
            target -= int(params.get("over_size", 0))

        clip = int(params.get("clip", 0))
        strong_mark = abs(option_mark) >= 0.35
        confirmed_mark = abs(option_mark) >= 0.18 and signed_flow >= 0.02
        if strong_mark or confirmed_mark:
            target = int(regime * clip)
        elif abs(ve_info["conv"]) >= params.get("flow_gate", 0.0) and signed_flow >= params.get("confirm_flow", -99.0):
            target = int(self._clip(target * 1.45, -clip, clip))
        target = int(self._clip(target, -clip, clip))
        return fair, target, (strong_mark or confirmed_mark)

    def run(self, state: TradingState):
        store = self._load(state.traderData)
        self._reset_if_new_day(store, state.timestamp)
        result: dict[str, list[Order]] = {symbol: [] for symbol in state.order_depths}
        t = state.timestamp

        ve_info: dict[str, float] | None = None
        ve_depth = state.order_depths.get(self.VE)
        if ve_depth is not None:
            ve_mid = self._mid(ve_depth)
            if ve_mid is not None:
                prev = float(store["mid"].get(self.VE, ve_mid))
                ret = ve_mid - prev
                store["mid"][self.VE] = ve_mid
                store["ret"][self.VE] = ret
                if t <= 3000:
                    store["open_acc"][self.VE] = float(store["open_acc"].get(self.VE, 0.0)) + ve_mid
                    store["open_n"][self.VE] = int(store["open_n"].get(self.VE, 0)) + 1
                open_avg = float(store["open_acc"].get(self.VE, ve_mid)) / max(1, int(store["open_n"].get(self.VE, 1)))
                pos_now = int(state.position.get(self.VE, 0))
                last_pos = int(store["last_pos"].get(self.VE, pos_now))
                store["budget"][self.VE] = float(store["budget"].get(self.VE, 0.0)) + abs(pos_now - last_pos)
                store["last_pos"][self.VE] = pos_now
                regime_cash = -1 if open_avg >= 5278.0 else 1
                regime_hard = -1 if open_avg >= 5278.0 else (1 if open_avg <= 5260.0 else 0)
                phase = self._phase_name(t)
                cp_cash = self._cp_score(state.market_trades.get(self.VE, []), self.VE_CP_BASE, scale=30.0)
                cp_mode = self._cp_score(state.market_trades.get(self.VE, []), self._ve_priors(regime_hard, phase), scale=60.0)
                pair = self._ve_pair_score(state.market_trades.get(self.VE, []), regime_hard, phase, float(store["pair"].get(self.VE, 0.0)))
                store["pair"][self.VE] = pair
                imb = self._imb(ve_depth)
                open_score = self._clip((5269.0 - open_avg) / 11.0, -1.7, 1.7)
                phase_scale = 0.82 if phase == "open" else 1.10 if phase == "mid" else 0.38
                regime_soft = float(regime_hard if regime_hard != 0 else regime_cash)
                drive = regime_soft + 0.55 * open_score + 0.72 * cp_mode + 0.68 * pair + 0.74 * imb + 0.16 * ret
                conv = 0.68 * float(store["flow"].get(self.VE, 0.0)) + 0.32 * drive
                slow = 0.94 * float(store["slow"].get(self.VE, 0.0)) + 0.06 * conv
                store["flow"][self.VE] = conv
                store["slow"][self.VE] = slow
                regime_live = self._clip(0.72 * regime_soft + 0.18 * cp_mode + 0.12 * pair + 0.16 * imb + 0.12 * conv + 0.08 * open_score, -1.6, 1.6)
                phase_bias = phase_scale * self._sign(regime_live if abs(regime_live) > 0.05 else (conv if abs(conv) > 0.05 else regime_cash))
                state_quality = self._clip(abs(regime_live) + 0.45 * abs(conv) + 0.25 * abs(pair), 0.0, 1.6)
                edge_mode = 2.10 * regime_live + 0.85 * cp_mode + 0.75 * pair + 0.82 * imb + 0.40 * ret + 0.55 * conv + 0.18 * slow
                signed_flow = regime_cash * (cp_cash + imb + 0.45 * pair)
                confirm = 1.0 if (signed_flow >= 0.45 and regime_cash * conv >= 0.35) else 0.0
                reentry = 1.0 if (regime_cash * ret <= -1.30 and signed_flow >= 0.25) else 0.0
                cash_drive = regime_cash * (1.0 + 0.75 * cp_cash + 0.75 * imb + 0.18 * ret)
                cash_conv = 0.68 * float(store["cash_flow"].get(self.VE, 0.0)) + 0.32 * cash_drive
                store["cash_flow"][self.VE] = cash_conv
                penalty = max(0.0, float(store["budget"].get(self.VE, 0.0)) - 260.0) / 18.0
                phase_mult = 1.28 if t < 42000 else (1.0 if t < 80000 else 0.75)
                fair_base = 0.18 * 5248.0 + 0.82 * ve_mid + 0.5 * ret + 0.88 * cp_cash + 0.84 * imb + 2.4 * regime_cash
                fair_simple = fair_base + 0.12 * cash_conv
                fair_struct = fair_base + 0.18 * conv + 0.06 * slow + 0.10 * pair
                fair = 0.55 * fair_struct + 0.45 * fair_simple
                target_simple = 80.0 * regime_cash + 16.0 * cp_cash + 15.0 * imb + 6.0 * ret + 1.8 * cash_conv
                target_struct = 80.0 * regime_cash + 16.0 * cp_cash + 15.0 * imb + 6.0 * ret
                target_struct += 8.0 * confirm * regime_cash + 4.0 * reentry * regime_cash
                target_struct += 3.0 * pair + 3.0 * conv
                target_signal = 0.55 * target_struct + 0.45 * target_simple
                target = int(self._clip(phase_mult * target_signal - penalty, -170.0, 170.0))
                result[self.VE] = self._trade(self.VE, ve_depth, pos_now, fair, target, 34, 0.80, 0.55)
                ve_info = {
                    "mid": ve_mid,
                    "ret": ret,
                    "cp": cp_mode,
                    "pair": pair,
                    "imb": imb,
                    "regime_hard": float(regime_hard),
                    "regime_live": regime_live,
                    "conv": conv,
                    "slow": slow,
                    "phase_bias": phase_bias,
                    "phase_name": phase,
                    "state_quality": state_quality,
                    "edge": edge_mode,
                }

        hy_depth = state.order_depths.get(self.HYDRO)
        if hy_depth is not None:
            hy_mid = self._mid(hy_depth)
            if hy_mid is not None:
                prev = float(store["mid"].get(self.HYDRO, hy_mid))
                ret = hy_mid - prev
                store["mid"][self.HYDRO] = hy_mid
                if t <= 3000:
                    store["open_acc"][self.HYDRO] = float(store["open_acc"].get(self.HYDRO, 0.0)) + hy_mid
                    store["open_n"][self.HYDRO] = int(store["open_n"].get(self.HYDRO, 0)) + 1
                open_avg = float(store["open_acc"].get(self.HYDRO, hy_mid)) / max(1, int(store["open_n"].get(self.HYDRO, 1)))
                pos_now = int(state.position.get(self.HYDRO, 0))
                cp = self._cp_score(state.market_trades.get(self.HYDRO, []), self.HY_CP_BASE, scale=30.0)
                pair = self._simple_pair_score(
                    state.market_trades.get(self.HYDRO, []),
                    (("Mark 14", "Mark 38", 1.35), ("Mark 38", "Mark 14", -1.35)),
                    float(store["pair"].get(self.HYDRO, 0.0)),
                    decay=0.58,
                    scale=8.0,
                    cap=2.8,
                )
                store["pair"][self.HYDRO] = pair
                imb = self._imb(hy_depth)
                anchor = self._clip((10000.0 - hy_mid) / 15.0, -2.0, 2.0)
                open_score = self._clip((9990.0 - open_avg) / 16.0, -1.7, 1.7)
                fair = 0.34 * 9999.0 + 0.66 * hy_mid + 0.42 * ret + 0.64 * cp + 1.12 * imb + 0.82 * pair + 0.74 * anchor
                target = 7.0 * cp + 8.5 * imb + 6.0 * pair + 3.0 * ret + 2.0 * anchor + 0.8 * open_score
                if ve_info is not None:
                    phase = ve_info["phase_name"]
                    ve_axis = ve_info["conv"] if abs(ve_info["conv"]) >= 0.08 else ve_info["regime_live"]
                    hydro_axis = 0.95 * cp + 1.10 * imb + 0.90 * pair + 0.35 * ret + 0.55 * anchor
                    strong_ve = abs(ve_info["regime_live"]) + 0.55 * abs(ve_info["conv"])
                    same_side = hydro_axis * ve_axis >= -0.10
                    active = 1.0
                    release = 0.0

                    if phase == "mid":
                        if strong_ve >= 0.70 and not same_side:
                            active = 0.12
                            release = -0.85 * pos_now if pos_now * ve_axis < 0 else -0.45 * pos_now
                        elif strong_ve >= 0.70 and same_side:
                            active = 0.78 + 0.18 * min(1.0, strong_ve)
                        else:
                            active = 0.48
                    elif phase == "late":
                        if not same_side:
                            active = 0.40
                            release = -0.30 * pos_now
                        else:
                            active = 0.82
                    else:
                        if strong_ve >= 0.70 and not same_side:
                            active = 0.35
                            release = -0.25 * pos_now
                        else:
                            active = 0.90 if same_side else 0.55

                    fair += active * (0.10 * ve_info["conv"] + 0.05 * ve_info["edge"] + 0.08 * ve_info["pair"])
                    target = active * target + active * (1.2 * ve_info["conv"] + 0.6 * ve_info["pair"]) + release
                    maker = 3.58 + 0.28 * (1.0 - active)
                    cross = 1.34 + 0.16 * (1.0 - active)
                else:
                    maker = 3.58
                    cross = 1.34
                result[self.HYDRO] = self._trade(self.HYDRO, hy_depth, pos_now, fair, int(self._clip(target, -30.0, 30.0)), 18, maker, cross)

        if ve_info is not None:
            opt_cp = self._cp_score(state.market_trades.get("VEV_4000", []), self.OPT_CP_BASE, scale=18.0)
            opt_pair = self._simple_pair_score(
                state.market_trades.get("VEV_4000", []),
                (("Mark 14", "Mark 38", 1.55), ("Mark 38", "Mark 14", -1.55)),
                float(store["pair"].get("VEV_4000", 0.0)),
                decay=0.60,
                scale=5.0,
                cap=3.0,
            )
            store["pair"]["VEV_4000"] = opt_pair
            signals: dict[str, dict[str, float]] = {}
            for symbol in self.OPTS:
                depth = state.order_depths.get(symbol)
                if depth is None or self._mid(depth) is None:
                    continue
                signals[symbol] = self._option_signal(symbol, depth, ve_info, opt_cp, opt_pair)
            scales = self._option_scales(signals, ve_info)
            attack_5000 = self._attack_5000_target(ve_info, signals["VEV_5000"]) if "VEV_5000" in signals else 0
            hedge_5100 = self._hedge_5100_target(ve_info, attack_5000, signals["VEV_5100"]) if "VEV_5100" in signals and attack_5000 != 0 else 0
            attack_5200 = self._attack_5200_target(ve_info, signals["VEV_5200"]) if "VEV_5200" in signals else 0
            hedge_5300 = self._hedge_5300_target(ve_info, attack_5200, signals["VEV_5300"]) if "VEV_5300" in signals and attack_5200 > 0 else 0
            for symbol, signal in signals.items():
                depth = state.order_depths.get(symbol)
                assert depth is not None
                cfg = self.OPT_CFG[symbol]
                pos = int(state.position.get(symbol, 0))
                budget = self._update_budget(store, symbol, pos)
                expr_scale = scales.get(symbol, 0.0)
                fair = signal["mid"] + (signal["fair"] - signal["mid"]) * max(0.25, expr_scale)
                risk_mult = 1.0 + 0.95 * (1.0 - expr_scale)
                turn_mult = 1.0 + 0.80 * (1.0 - expr_scale)
                if expr_scale <= 0.15 and abs(pos) <= cfg["unit"]:
                    target = 0
                else:
                    target = self._utility_target(
                        edge=signal["score"] * expr_scale,
                        pos=pos,
                        limit=self.LIMITS[symbol],
                        step=cfg["step"],
                        risk_pen=cfg["risk_pen"] * risk_mult,
                        turn_pen=cfg["turn_pen"] * turn_mult,
                        flip_pen=cfg["flip_pen"],
                        budget=budget,
                        budget_cap=cfg["budget_cap"],
                        budget_div=cfg["budget_div"],
                    )
                trades = state.market_trades.get(symbol, [])
                raw_mark = self._mark_flow(symbol, trades)
                prev_mark = float(store["option_flow"].get(symbol, 0.0))
                option_mark = 0.62 * prev_mark + 0.38 * raw_mark
                store["option_flow"][symbol] = option_mark

                if symbol == "VEV_5000":
                    exact_fair, exact_target, mark_fired = self._exact_mark_option_target(symbol, signal["mid"], ve_info, option_mark, t)
                    fair = exact_fair
                    if exact_target != 0:
                        target = exact_target
                    elif attack_5000 != 0:
                        blend = self.OPT_CFG["global"]["attack_target_blend"]
                        target = int(round((1.0 - blend) * target + blend * attack_5000))
                    if exact_target == 0 and ve_info["phase_bias"] <= 0.0:
                        target = int(round(0.35 * target))
                    unit = cfg["unit"]
                    cross = cfg["cross"]
                    if mark_fired:
                        unit = max(unit, 120)
                        cross = max(0.90, cross - 0.18)
                    elif abs(option_mark) >= 0.18:
                        unit = max(unit, 84)
                        cross = max(0.95, cross - 0.14)
                    result[symbol] = self._trade(symbol, depth, pos, fair, int(self._clip(target, -300.0, 300.0)), unit, cfg["maker"], cross)
                    continue

                if symbol == "VEV_5100":
                    exact_fair, exact_target, mark_fired = self._exact_mark_option_target(symbol, signal["mid"], ve_info, option_mark, t)
                    fair = exact_fair
                    if exact_target != 0:
                        target = exact_target
                    elif hedge_5100 != 0:
                        blend = self.OPT_CFG["global"]["hedge_target_blend"]
                        target = int(round((1.0 - blend) * target + blend * hedge_5100))
                    elif abs(pos) <= cfg["unit"]:
                        target = 0
                    unit = cfg["unit"]
                    cross = cfg["cross"]
                    if mark_fired:
                        unit = max(unit, 120)
                        cross = max(0.90, cross - 0.18)
                    elif abs(option_mark) >= 0.18 and target != 0:
                        unit = max(unit, 54)
                        cross = max(1.0, cross - 0.10)
                    result[symbol] = self._trade(symbol, depth, pos, fair, int(self._clip(target, -160.0, 160.0)), unit, cfg["maker"], cross)
                    continue

                if symbol == "VEV_5200":
                    if attack_5200 > 0:
                        target = attack_5200
                        unit = max(cfg["unit"], 42)
                        cross = max(1.06, cfg["cross"] - 0.10)
                    else:
                        target = 0 if abs(pos) <= cfg["unit"] else min(0, target)
                        unit = cfg["unit"]
                        cross = cfg["cross"]
                    result[symbol] = self._trade(symbol, depth, pos, fair, int(self._clip(target, -120.0, 120.0)), unit, cfg["maker"], cross)
                    continue

                if symbol == "VEV_5300":
                    premium_target = self._premium_short_target(symbol, ve_info, signal)
                    if hedge_5300 != 0:
                        target = hedge_5300 if premium_target == 0 else int(round(0.65 * hedge_5300 + 0.35 * premium_target))
                    else:
                        target = premium_target
                    unit = cfg["unit"]
                    cross = cfg["cross"]
                    result[symbol] = self._trade(symbol, depth, pos, fair, int(self._clip(target, -90.0, 30.0)), unit, cfg["maker"], cross)
                    continue

                if symbol in {"VEV_5400", "VEV_5500", "VEV_6000", "VEV_6500"}:
                    target = self._premium_short_target(symbol, ve_info, signal)
                    result[symbol] = self._trade(symbol, depth, pos, fair, int(self._clip(target, -72.0, 18.0)), cfg["unit"], cfg["maker"], cfg["cross"])
                    continue

                result[symbol] = self._trade(symbol, depth, pos, fair, target, cfg["unit"], cfg["maker"], cfg["cross"])
        store["last_t"] = int(t)
        return result, 0, self._dump(store)
