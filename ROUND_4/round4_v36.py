from __future__ import annotations

import json
import math
from typing import Any

try:
    from datamodel import Order, OrderDepth, TradingState  # type: ignore
except ImportError:
    from prosperitybt.datamodel import Order, OrderDepth, TradingState  # type: ignore


CONFIG = {
    "ve": {
        "open_lower": 5260.0,
        "open_upper": 5278.0,
        "open_center": 5269.0,
        "open_width": 11.0,
        "open_path_width": 18.0,
        "phase_1_end": 42000,
        "phase_2_end": 80000,
        "phase_open": -0.74,
        "phase_mid": 0.56,
        "phase_late": 0.08,
        "conv_decay": 0.69,
        "slow_decay": 0.94,
        "unit": 42,
        "maker": 0.60,
        "cross": 0.38,
        "core_gate": 0.72,
        "core_frac": 0.66,
        "core_cap": 104,
        "direct_edge": 0.40,
        "turn_pen": 0.09,
        "risk_pen": 1.00,
        "flip_pen": 10.0,
        "budget_cap": 320.0,
        "budget_div": 24.0,
        "step": 2,
        "mid_phase_floor": 0.74,
        "mid_phase_flow_gain": 0.20,
        "mid_phase_state_gain": 0.14,
        "mid_phase_align_gain": 0.12,
        "open_conf_floor": 0.58,
        "open_conf_flow_gain": 0.18,
        "open_conf_state_gain": 0.14,
        "open_conf_path_gain": 0.12,
        "target_open_mult": 1.20,
        "target_mid_mult": 1.08,
        "target_late_mult": 0.86,
        "base_target": 54.0,
        "cp_target": 11.0,
        "pair_target": 13.0,
        "imb_target": 10.0,
        "ret_target": 4.0,
        "conv_target": 7.0,
        "slow_target": 2.2,
        "anchor_target": 5.0,
        "confirm_flow": 0.38,
        "confirm_conv": 0.46,
        "confirm_add": 7.0,
        "reentry_ret": 1.20,
        "reentry_flow": 0.24,
        "reentry_add": 3.0,
        "bear_mid_countertrend_scale": 0.56,
        "direct_blend": 0.36,
        "cash_target_open_mult": 1.26,
        "cash_target_mid_mult": 1.00,
        "cash_target_late_mult": 0.78,
        "cash_regime_deadband": 0.22,
        "cash_regime_floor": 0.38,
        "cash_base_target": 74.0,
        "cash_cp_target": 13.0,
        "cash_pair_target": 14.0,
        "cash_imb_target": 13.0,
        "cash_ret_target": 5.0,
        "cash_conv_target": 5.0,
        "cash_confirm_add": 10.0,
        "cash_reentry_add": 5.0,
        "cash_neutral_scale": 0.62,
        "cash_target_blend": 0.44,
        "cash_fair_blend": 0.24,
        "direct_blend_low": 0.22,
        "direct_blend_high": 0.68,
        "regime_live_path_gain_open": 0.34,
        "regime_live_path_gain_mid": 0.18,
        "regime_live_flow_gain": 0.12,
        "regime_live_conv_gain": 0.16,
        "regime_live_slow_gain": 0.10,
        "state_quality_soften": 0.72,
        "state_quality_push": 0.24,
        "core_conf_boost": 0.42,
        "target_clip": 176,
    },
    "hydro": {
        "open_center": 9990.0,
        "open_width": 16.0,
        "conv_decay": 0.76,
        "slow_decay": 0.95,
        "unit": 18,
        "maker": 3.10,
        "cross": 1.05,
        "core_gate": 0.82,
        "core_frac": 0.46,
        "core_cap": 18,
        "direct_edge": 1.20,
        "turn_pen": 0.08,
        "risk_pen": 1.55,
        "flip_pen": 6.0,
        "budget_cap": 160.0,
        "budget_div": 16.0,
        "step": 2,
        "ve_gate": 0.22,
        "ve_conflict": 0.24,
        "ve_amp_gain": 0.34,
        "ve_amp_cap": 1.60,
    },
    "opts": {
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
        "hedge_mid_scale": 0.18,
        "hedge_late_scale": 0.54,
        "hedge_max": 40,
        "hedge_target_blend": 0.72,
        "neutral_balanced_scale": 0.85,
        "late_balanced_scale": 0.74,
        "neutral_leverage_scale": 0.32,
        "late_leverage_scale": 0.28,
        "VEV_4000": {
            "unit": 8,
            "maker": 0.95,
            "cross": 1.60,
            "core_gate": 0.92,
            "core_frac": 0.36,
            "core_cap": 16,
            "direct_edge": 1.60,
            "turn_pen": 0.22,
            "risk_pen": 1.25,
            "flip_pen": 10.0,
            "budget_cap": 140.0,
            "budget_div": 16.0,
            "step": 2,
            "carry": 4.6,
            "role_weight": 1.02,
        },
        "VEV_4500": {
            "unit": 9,
            "maker": 0.88,
            "cross": 1.48,
            "core_gate": 0.94,
            "core_frac": 0.32,
            "core_cap": 16,
            "direct_edge": 1.50,
            "turn_pen": 0.28,
            "risk_pen": 1.45,
            "flip_pen": 9.0,
            "budget_cap": 125.0,
            "budget_div": 14.0,
            "step": 2,
            "carry": 2.8,
            "role_weight": 0.94,
        },
        "VEV_5000": {
            "unit": 8,
            "maker": 0.80,
            "cross": 1.30,
            "core_gate": 0.98,
            "core_frac": 0.26,
            "core_cap": 10,
            "direct_edge": 1.25,
            "turn_pen": 0.40,
            "risk_pen": 2.30,
            "flip_pen": 16.0,
            "budget_cap": 110.0,
            "budget_div": 12.0,
            "step": 2,
            "carry": 1.2,
            "role_weight": 0.86,
        },
        "VEV_5100": {
            "unit": 8,
            "maker": 0.82,
            "cross": 1.34,
            "core_gate": 0.98,
            "core_frac": 0.24,
            "core_cap": 10,
            "direct_edge": 1.28,
            "turn_pen": 0.42,
            "risk_pen": 2.45,
            "flip_pen": 16.0,
            "budget_cap": 110.0,
            "budget_div": 12.0,
            "step": 2,
            "carry": 1.0,
            "role_weight": 0.42,
        },
    },
}


class Trader:
    VE = "VELVETFRUIT_EXTRACT"
    HYDRO = "HYDROGEL_PACK"
    OPTS = ("VEV_4000", "VEV_4500", "VEV_5000", "VEV_5100")
    LIMITS = {
        VE: 200,
        HYDRO: 200,
        "VEV_4000": 300,
        "VEV_4500": 300,
        "VEV_5000": 300,
        "VEV_5100": 300,
    }

    VE_CP_BASE = {"Mark 01": 1.00, "Mark 14": 0.75, "Mark 55": -0.95}
    HY_CP_BASE = {"Mark 14": 1.05, "Mark 38": -1.05}
    OPT_CP_BASE = {"Mark 14": 1.15, "Mark 38": -1.15}

    def _load(self, trader_data: str) -> dict[str, Any]:
        base = {
            "last_t": -1,
            "mid": {},
            "ret": {},
            "open_acc": {},
            "open_n": {},
            "budget": {},
            "last_pos": {},
            "conv": {},
            "slow": {},
            "pair": {},
        }
        if not trader_data:
            return base
        try:
            raw = json.loads(trader_data)
        except Exception:
            return base
        if isinstance(raw, dict):
            base.update(raw)
        return base

    def _dump(self, store: dict[str, Any]) -> str:
        return json.dumps(store, separators=(",", ":"))

    def _reset_if_new_day(self, store: dict[str, Any], timestamp: int) -> None:
        last_t = int(store.get("last_t", -1))
        if last_t >= 0 and timestamp < last_t:
            fresh = self._load("")
            store.clear()
            store.update(fresh)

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

    def _micro(self, depth: OrderDepth, mid: float | None) -> float:
        if mid is None:
            return 0.0
        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return 0.0
        b = max(0, int(depth.buy_orders.get(bid, 0)))
        a = abs(int(depth.sell_orders.get(ask, 0)))
        d = b + a
        if d <= 0:
            return 0.0
        micro = (ask * b + bid * a) / d
        return micro - mid

    def _room_buy(self, symbol: str, pos: int) -> int:
        return max(0, self.LIMITS[symbol] - pos)

    def _room_sell(self, symbol: str, pos: int) -> int:
        return max(0, self.LIMITS[symbol] + pos)

    def _append(self, orders: list[Order], symbol: str, price: int, qty: int) -> None:
        if qty:
            orders.append(Order(symbol, int(price), int(qty)))

    def _compress(self, orders: list[Order]) -> list[Order]:
        bucket: dict[tuple[str, int], int] = {}
        for order in orders:
            key = (order.symbol, int(order.price))
            bucket[key] = bucket.get(key, 0) + int(order.quantity)
        out: list[Order] = []
        for (symbol, price), qty in bucket.items():
            if qty:
                out.append(Order(symbol, price, qty))
        return sorted(out, key=lambda o: (o.symbol, o.price, o.quantity))

    def _phase_name(self, t: int, cfg: dict[str, Any]) -> str:
        if t < cfg["phase_1_end"]:
            return "open"
        if t < cfg["phase_2_end"]:
            return "mid"
        return "late"

    def _phase_bias(self, phase: str, cfg: dict[str, Any]) -> float:
        if phase == "open":
            return cfg["phase_open"]
        if phase == "mid":
            return cfg["phase_mid"]
        return cfg["phase_late"]

    def _cp_score(self, trades: list[Any], priors: dict[str, float], scale: float) -> float:
        raw = 0.0
        for trade in trades:
            q = abs(int(trade.quantity))
            if q <= 0:
                continue
            raw += priors.get(trade.buyer, 0.0) * q
            raw -= priors.get(trade.seller, 0.0) * q
        return max(-3.0, min(3.0, raw / scale))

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
        val = max(-2.4, min(2.4, raw / 18.0))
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
        val = max(-cap, min(cap, raw / scale))
        return decay * prev + (1.0 - decay) * val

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
            flip_cost = 0.0
            if q * pos < 0:
                flip_cost = flip_pen
            utility = edge * q - inv_cost - turn_cost - flip_cost
            if utility > best_u:
                best_u = utility
                best_q = q
        return int(best_q)

    def _sweep_core(
        self,
        symbol: str,
        depth: OrderDepth,
        pos: int,
        target: int,
        fair: float,
        edge: float,
        core_cap: int,
    ) -> tuple[list[Order], int]:
        orders: list[Order] = []
        if target > pos:
            room = min(self._room_buy(symbol, pos), core_cap, target - pos)
            for ask in sorted(depth.sell_orders):
                if room <= 0 or ask > fair - edge:
                    break
                qty = min(room, abs(int(depth.sell_orders[ask])))
                if qty > 0:
                    self._append(orders, symbol, ask, qty)
                    pos += qty
                    room -= qty
        elif target < pos:
            room = min(self._room_sell(symbol, pos), core_cap, pos - target)
            for bid in sorted(depth.buy_orders, reverse=True):
                if room <= 0 or bid < fair + edge:
                    break
                qty = min(room, int(depth.buy_orders[bid]))
                if qty > 0:
                    self._append(orders, symbol, bid, -qty)
                    pos -= qty
                    room -= qty
        return orders, pos

    def _execute(
        self,
        symbol: str,
        depth: OrderDepth,
        pos: int,
        fair: float,
        target: int,
        confidence: float,
        cfg: dict[str, Any],
    ) -> list[Order]:
        orders: list[Order] = []
        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders

        gap = target - pos
        if abs(gap) >= max(2, cfg["unit"] // 2) and confidence >= cfg["core_gate"]:
            core_qty = min(cfg["core_cap"], max(cfg["unit"], int(round(cfg["core_frac"] * abs(gap)))))
            core_target = pos + (core_qty if gap > 0 else -core_qty)
            core_orders, pos = self._sweep_core(symbol, depth, pos, core_target, fair, cfg["direct_edge"], core_qty)
            orders.extend(core_orders)

        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders

        if target > pos and ask <= fair - cfg["cross"]:
            qty = min(abs(int(depth.sell_orders[ask])), self._room_buy(symbol, pos), cfg["unit"] + max(0, target - pos))
            if qty > 0:
                self._append(orders, symbol, ask, qty)
                pos += qty
        elif target < pos and bid >= fair + cfg["cross"]:
            qty = min(int(depth.buy_orders[bid]), self._room_sell(symbol, pos), cfg["unit"] + max(0, pos - target))
            if qty > 0:
                self._append(orders, symbol, bid, -qty)
                pos -= qty

        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders
        inside_bid = bid + 1 if ask - bid > 1 else bid
        inside_ask = ask - 1 if ask - bid > 1 else ask
        buy_px = min(inside_bid, int(round(fair - cfg["maker"])))
        sell_px = max(inside_ask, int(round(fair + cfg["maker"])))
        if target > pos and self._room_buy(symbol, pos) > 0 and buy_px < ask:
            self._append(orders, symbol, buy_px, min(self._room_buy(symbol, pos), cfg["unit"]))
        if target < pos and self._room_sell(symbol, pos) > 0 and sell_px > bid:
            self._append(orders, symbol, sell_px, -min(self._room_sell(symbol, pos), cfg["unit"]))
        return orders

    def _ve_intent(self, state: TradingState, depth: OrderDepth, store: dict[str, Any]) -> tuple[float, int, float, dict[str, float]]:
        cfg = CONFIG["ve"]
        mid = self._mid(depth)
        assert mid is not None
        prev = float(store["mid"].get(self.VE, mid))
        ret = mid - prev
        store["mid"][self.VE] = mid
        store["ret"][self.VE] = ret
        if state.timestamp <= 3000:
            store["open_acc"][self.VE] = float(store["open_acc"].get(self.VE, 0.0)) + mid
            store["open_n"][self.VE] = int(store["open_n"].get(self.VE, 0)) + 1
        open_avg = float(store["open_acc"].get(self.VE, mid)) / max(1, int(store["open_n"].get(self.VE, 1)))
        open_score = max(-1.7, min(1.7, (cfg["open_center"] - open_avg) / cfg["open_width"]))
        open_path = max(-1.6, min(1.6, (mid - open_avg) / cfg["open_path_width"]))
        regime_hard = 1 if open_avg <= cfg["open_lower"] else (-1 if open_avg >= cfg["open_upper"] else 0)
        phase = self._phase_name(state.timestamp, cfg)
        phase_bias = self._phase_bias(phase, cfg)
        phase_conf = 1.0
        pos = int(state.position.get(self.VE, 0))
        budget = self._update_budget(store, self.VE, pos)
        cp = self._cp_score(state.market_trades.get(self.VE, []), self._ve_priors(regime_hard, phase), scale=60.0)
        pair = self._ve_pair_score(state.market_trades.get(self.VE, []), regime_hard, phase, float(store["pair"].get(self.VE, 0.0)))
        store["pair"][self.VE] = pair
        imb = self._imb(depth)
        anchor = max(-2.0, min(2.0, (5250.0 - mid) / 18.0))
        prev_conv = float(store["conv"].get(self.VE, 0.0))
        phase_flow = cp + 0.85 * pair + 0.75 * imb + 0.18 * ret
        if phase == "mid":
            phase_conf = cfg["mid_phase_floor"]
            phase_conf += cfg["mid_phase_flow_gain"] * min(1.5, abs(cp) + abs(pair))
            phase_conf += cfg["mid_phase_state_gain"] * min(1.5, abs(imb) + 0.6 * abs(prev_conv) + 0.25 * abs(open_path))
            if open_score * phase_bias > 0.0:
                phase_conf += cfg["mid_phase_align_gain"]
            phase_conf = max(0.48, min(1.0, phase_conf))
        elif phase == "open":
            phase_conf = cfg["open_conf_floor"]
            phase_conf += cfg["open_conf_flow_gain"] * min(1.4, max(0.0, phase_bias * phase_flow))
            phase_conf += cfg["open_conf_state_gain"] * min(1.4, max(0.0, phase_bias * (0.70 * prev_conv + 0.30 * open_path)))
            phase_conf += cfg["open_conf_path_gain"] * min(1.2, max(0.0, phase_bias * open_path))
            if regime_hard == 0 and phase_flow * open_path > 0.0:
                phase_conf += 0.06
            phase_conf = max(0.44, min(1.0, phase_conf))
        phase_bias_eff = phase_bias * phase_conf
        drive = phase_bias_eff + 0.72 * open_score + 0.74 * cp + 0.68 * pair + 0.78 * imb + 0.16 * ret + 0.38 * anchor + 0.20 * regime_hard
        conv = cfg["conv_decay"] * float(store["conv"].get(self.VE, 0.0)) + (1.0 - cfg["conv_decay"]) * drive
        slow = cfg["slow_decay"] * float(store["slow"].get(self.VE, 0.0)) + (1.0 - cfg["slow_decay"]) * conv
        store["conv"][self.VE] = conv
        store["slow"][self.VE] = slow
        regime_score = 0.74 * regime_hard + 0.26 * max(-1.0, min(1.0, open_score / 1.7))
        regime_live = regime_score
        regime_live += (cfg["regime_live_path_gain_open"] if phase == "open" else cfg["regime_live_path_gain_mid"] if phase == "mid" else 0.10) * open_path
        regime_live += cfg["regime_live_flow_gain"] * phase_flow
        regime_live += cfg["regime_live_conv_gain"] * conv
        regime_live += cfg["regime_live_slow_gain"] * slow
        regime_live = max(-1.6, min(1.6, regime_live))
        confirm = 1.0 if (regime_live * phase_flow >= cfg["confirm_flow"] and abs(conv) >= cfg["confirm_conv"]) else 0.0
        reentry = 1.0 if (regime_live * ret <= -cfg["reentry_ret"] and regime_live * (cp + 0.85 * pair) >= cfg["reentry_flow"]) else 0.0
        fair = mid + 2.25 * phase_bias_eff + 1.25 * open_score + 0.92 * cp + 1.05 * pair + 0.85 * imb + 1.55 * anchor + 0.58 * conv + 0.20 * slow + 0.18 * ret
        state_axis = 0.42 * regime_live + 0.28 * phase_flow + 0.20 * (0.75 * conv + 0.25 * slow) + (0.16 if phase == "open" else 0.08) * open_path + 0.10 * phase_bias_eff
        state_sign = 1.0 if state_axis >= 0.0 else -1.0
        state_quality = max(0.0, min(1.8, state_sign * state_axis))
        cash_regime = regime_live
        if abs(cash_regime) < cfg["cash_regime_deadband"]:
            if state_quality >= 0.55 and abs(conv) >= 0.30:
                cash_regime = math.copysign(
                    cfg["cash_regime_floor"],
                    state_axis if abs(state_axis) > 1e-9 else (conv if abs(conv) > 1e-9 else (open_score if abs(open_score) > 1e-9 else 1.0)),
                )
            else:
                cash_regime = 0.0
        else:
            cash_regime = math.copysign(max(cfg["cash_regime_floor"], min(1.0, abs(cash_regime))), cash_regime)
        cash_fair = mid + 2.55 * cash_regime + 1.05 * cp + 0.95 * pair + 0.98 * imb + 0.52 * ret + 0.26 * conv + 0.14 * anchor
        fair = (1.0 - cfg["cash_fair_blend"]) * fair + cfg["cash_fair_blend"] * cash_fair
        edge = fair - mid + 0.35 * confirm * (1 if fair >= mid else -1) + 0.15 * reentry * (1 if fair >= mid else -1)
        utility_target = self._utility_target(
            edge=edge,
            pos=pos,
            limit=self.LIMITS[self.VE],
            step=cfg["step"],
            risk_pen=cfg["risk_pen"] * max(0.8, 1.0 - 0.12 * min(2.0, abs(conv))) * (1.0 + 0.30 * (1.0 - phase_conf)),
            turn_pen=cfg["turn_pen"],
            flip_pen=cfg["flip_pen"],
            budget=budget,
            budget_cap=cfg["budget_cap"],
            budget_div=cfg["budget_div"],
        )
        phase_mult = cfg["target_open_mult"] if phase == "open" else cfg["target_mid_mult"] if phase == "mid" else cfg["target_late_mult"]
        if phase == "mid":
            phase_mult *= 0.92 + 0.14 * phase_conf
        bias_sign = 1.0 if abs(regime_live) < 0.12 and conv >= 0 else (-1.0 if abs(regime_live) < 0.12 else math.copysign(1.0, regime_live))
        target_signal = (
            cfg["base_target"] * regime_live
            + cfg["cp_target"] * cp
            + cfg["pair_target"] * pair
            + cfg["imb_target"] * imb
            + cfg["ret_target"] * ret
            + cfg["conv_target"] * conv
            + cfg["slow_target"] * slow
            + cfg["anchor_target"] * anchor
            + cfg["confirm_add"] * confirm * bias_sign
            + cfg["reentry_add"] * reentry * bias_sign
        )
        target_signal *= cfg["state_quality_soften"] + cfg["state_quality_push"] * min(1.5, state_quality)
        if phase == "mid" and regime_hard < 0 and target_signal > 0:
            target_signal *= max(cfg["bear_mid_countertrend_scale"], phase_conf)
        budget_penalty = 1.05 * max(0.0, budget - cfg["budget_cap"]) / cfg["budget_div"]
        target_direct = int(round(max(-cfg["target_clip"], min(cfg["target_clip"], phase_mult * target_signal - budget_penalty))))
        cash_phase_mult = (
            cfg["cash_target_open_mult"]
            if phase == "open"
            else cfg["cash_target_mid_mult"]
            if phase == "mid"
            else cfg["cash_target_late_mult"]
        )
        cash_signal = (
            cfg["cash_base_target"] * cash_regime
            + cfg["cash_cp_target"] * cp
            + cfg["cash_pair_target"] * pair
            + cfg["cash_imb_target"] * imb
            + cfg["cash_ret_target"] * ret
            + cfg["cash_conv_target"] * conv
            + cfg["cash_confirm_add"] * confirm * (1.0 if cash_regime >= 0 else -1.0)
            + cfg["cash_reentry_add"] * reentry * (1.0 if cash_regime >= 0 else -1.0)
        )
        if cash_regime == 0.0:
            cash_signal *= cfg["cash_neutral_scale"]
        if phase == "mid" and cash_regime < 0 and cash_signal > 0:
            cash_signal *= max(cfg["bear_mid_countertrend_scale"], phase_conf)
        cash_target = int(
            round(
                max(
                    -cfg["target_clip"],
                    min(cfg["target_clip"], cash_phase_mult * cash_signal - budget_penalty),
                )
            )
        )
        target_direct = int(round((1.0 - cfg["cash_target_blend"]) * target_direct + cfg["cash_target_blend"] * cash_target))
        direct_blend = cfg["direct_blend_low"] + (cfg["direct_blend_high"] - cfg["direct_blend_low"]) * min(1.0, state_quality / 1.2)
        target = int(round(direct_blend * target_direct + (1.0 - direct_blend) * utility_target))
        target = max(-cfg["target_clip"], min(cfg["target_clip"], target))
        confidence = (abs(edge) + 0.40 * abs(pair) + 0.25 * abs(conv) + 0.20 * confirm) * (0.84 + 0.18 * min(1.0, state_quality))
        confidence += cfg["core_conf_boost"] * state_quality
        info = {
            "mid": mid,
            "ret": ret,
            "cp": cp,
            "pair": pair,
            "imb": imb,
            "anchor": anchor,
            "open_score": open_score,
            "open_path": open_path,
            "regime_hard": float(regime_hard),
            "regime_score": regime_score,
            "regime_live": regime_live,
            "cash_regime": cash_regime,
            "conv": conv,
            "slow": slow,
            "phase_bias": phase_bias_eff,
            "phase_conf": phase_conf,
            "phase_name": phase,
            "phase_flow": phase_flow,
            "state_quality": state_quality,
            "edge": edge,
            "target_signal": target_signal,
        }
        return fair, target, confidence, info

    def _hydro_intent(self, state: TradingState, depth: OrderDepth, store: dict[str, Any], ve_info: dict[str, float] | None) -> tuple[float, int, float]:
        cfg = CONFIG["hydro"]
        mid = self._mid(depth)
        assert mid is not None
        prev = float(store["mid"].get(self.HYDRO, mid))
        ret = mid - prev
        store["mid"][self.HYDRO] = mid
        if state.timestamp <= 3000:
            store["open_acc"][self.HYDRO] = float(store["open_acc"].get(self.HYDRO, 0.0)) + mid
            store["open_n"][self.HYDRO] = int(store["open_n"].get(self.HYDRO, 0)) + 1
        open_avg = float(store["open_acc"].get(self.HYDRO, mid)) / max(1, int(store["open_n"].get(self.HYDRO, 1)))
        open_score = max(-1.7, min(1.7, (cfg["open_center"] - open_avg) / cfg["open_width"]))
        pos = int(state.position.get(self.HYDRO, 0))
        budget = self._update_budget(store, self.HYDRO, pos)
        cp = self._cp_score(state.market_trades.get(self.HYDRO, []), self.HY_CP_BASE, scale=42.0)
        pair = self._simple_pair_score(
            state.market_trades.get(self.HYDRO, []),
            (("Mark 14", "Mark 38", 1.35), ("Mark 38", "Mark 14", -1.35)),
            float(store["pair"].get(self.HYDRO, 0.0)),
            decay=0.58,
            scale=8.0,
            cap=2.8,
        )
        store["pair"][self.HYDRO] = pair
        imb = self._imb(depth)
        micro = self._micro(depth, mid)
        anchor = max(-2.0, min(2.0, (10000.0 - mid) / 15.0))
        ve_push = 0.0
        active = 1.0
        amp = 1.0
        if ve_info is not None and abs(ve_info["edge"]) >= cfg["ve_gate"]:
            same_side = anchor * ve_info["edge"] >= -cfg["ve_conflict"] and pair * ve_info["edge"] >= -0.05
            active = 1.0 if same_side else 0.55
            ve_push = 0.24 * ve_info["edge"] if same_side else -0.12 * abs(ve_info["edge"])
            if same_side:
                amp = min(cfg["ve_amp_cap"], 1.0 + cfg["ve_amp_gain"] * max(0.0, abs(ve_info.get("regime_live", ve_info.get("regime_score", 0.0))) + 0.7 * abs(ve_info["conv"]) - 0.55))
        drive = 0.88 * anchor + 0.80 * pair + 0.34 * cp + 0.58 * imb + 0.18 * micro + 0.08 * ret + 0.12 * open_score + ve_push
        conv = cfg["conv_decay"] * float(store["conv"].get(self.HYDRO, 0.0)) + (1.0 - cfg["conv_decay"]) * drive
        slow = cfg["slow_decay"] * float(store["slow"].get(self.HYDRO, 0.0)) + (1.0 - cfg["slow_decay"]) * conv
        store["conv"][self.HYDRO] = conv
        store["slow"][self.HYDRO] = slow
        fair = mid + 2.10 * anchor + 0.92 * pair + 0.45 * cp + 0.78 * imb + 0.22 * micro + 0.12 * conv + 0.16 * ve_push
        edge = active * amp * (fair - mid)
        target = self._utility_target(
            edge=edge,
            pos=pos,
            limit=self.LIMITS[self.HYDRO],
            step=cfg["step"],
            risk_pen=cfg["risk_pen"],
            turn_pen=cfg["turn_pen"],
            flip_pen=cfg["flip_pen"],
            budget=budget,
            budget_cap=cfg["budget_cap"],
            budget_div=cfg["budget_div"],
        )
        confidence = abs(edge) + 0.35 * abs(pair)
        return fair, target, confidence

    def _option_signal(
        self,
        symbol: str,
        state: TradingState,
        depth: OrderDepth,
        ve_info: dict[str, float],
        opt_cp: float,
        opt_pair: float,
    ) -> dict[str, float]:
        base = CONFIG["opts"][symbol]
        global_cfg = CONFIG["opts"]
        mid = self._mid(depth)
        assert mid is not None
        strike = int(symbol.split("_", 1)[1])
        intrinsic = max(0.0, ve_info["mid"] - strike)
        strong_mid = False
        fair = intrinsic + base["carry"] + (2.25 if symbol == "VEV_4000" else 2.55 if symbol == "VEV_4500" else 2.95) * ve_info["phase_bias"]
        fair += (2.35 if symbol == "VEV_4000" else 2.55 if symbol == "VEV_4500" else 2.80) * ve_info["conv"]
        fair += (1.00 if symbol == "VEV_4000" else 1.10 if symbol == "VEV_4500" else 1.30) * ve_info["slow"]
        fair += (0.18 if symbol == "VEV_4000" else 0.22 if symbol == "VEV_4500" else 0.28) * ve_info["ret"]
        if symbol == "VEV_4000":
            fair += 0.95 * opt_cp + 0.80 * opt_pair
        edge = fair - mid
        score = edge
        if symbol == "VEV_4000":
            score += 1.95 * ve_info["conv"] + 0.65 * opt_pair + 0.25 * ve_info.get("state_quality", 0.0)
        elif symbol == "VEV_4500":
            score += 1.85 * ve_info["conv"] + 0.55 * ve_info["phase_bias"] + 0.20 * ve_info.get("state_quality", 0.0)
        elif symbol == "VEV_5000":
            score += 2.20 * ve_info["conv"] + 0.80 * ve_info["phase_bias"] + 0.18 * ve_info.get("state_quality", 0.0)
            strong_mid = (
                abs(ve_info.get("regime_live", 0.0)) > 0.38
                and abs(ve_info["edge"]) >= global_cfg["phase_gate"]
                and abs(ve_info["conv"]) >= global_cfg["state_gate"]
                and ve_info["phase_bias"] > 0.0
                and ve_info.get("state_quality", 0.0) >= 0.90
            )
            if not strong_mid:
                score *= 0.08
                fair = 0.60 * fair + 0.40 * intrinsic
        else:
            score += 1.42 * ve_info["conv"] + 0.42 * ve_info["phase_bias"] + 0.08 * ve_info.get("state_quality", 0.0)
            strong_mid = (
                abs(ve_info.get("regime_live", 0.0)) > 0.62
                and abs(ve_info["edge"]) >= global_cfg["phase_gate"] * 1.10
                and abs(ve_info["conv"]) >= global_cfg["state_gate"] * 1.05
                and ve_info["phase_bias"] > 0.0
                and ve_info.get("state_quality", 0.0) >= 1.05
            )
            if not strong_mid:
                score *= 0.03
                fair = 0.48 * fair + 0.52 * intrinsic
        if symbol == "VEV_4500" and ve_info.get("state_quality", 0.0) < 0.48:
            score *= 0.42
        if symbol == "VEV_4000" and ve_info.get("state_quality", 0.0) < 0.32:
            score *= 0.72
        if abs(ve_info.get("regime_live", 0.0)) < 0.22:
            score *= global_cfg["neutral_scale"]
        compete = abs(score) * base["role_weight"]
        if symbol == "VEV_4000":
            compete *= 1.05 + 0.08 * abs(opt_pair)
        elif symbol == "VEV_4500":
            compete *= 0.96 + (0.18 if ve_info["phase_bias"] > 0.0 else -0.04) + 0.06 * abs(ve_info["slow"])
        elif symbol == "VEV_5000":
            compete *= 0.76 + 0.56 * float(strong_mid) + 0.20 * max(0.0, ve_info["phase_bias"])
        else:
            compete *= 0.30 + 0.28 * float(strong_mid) + 0.10 * max(0.0, ve_info["phase_bias"])
        if score * ve_info["edge"] < -0.10:
            compete *= 0.38
        return {
            "mid": mid,
            "fair": fair,
            "score": score,
            "compete": max(0.0, compete),
            "strong_mid": float(strong_mid),
        }

    def _option_scales(self, signals: dict[str, dict[str, float]], ve_info: dict[str, float]) -> dict[str, float]:
        cfg = CONFIG["opts"]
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
            elif (
                idx == 2
                and comp >= top_compete * 0.92
                and abs(ve_info["edge"]) > 2.6
                and ve_info["phase_bias"] > 0.0
                and abs(ve_info["regime_hard"]) > 0
            ):
                scale = cfg["third_scale"]
            else:
                scale = 0.0

            if symbol == "VEV_4500":
                if abs(ve_info.get("regime_live", 0.0)) < 0.22:
                    scale *= cfg["neutral_balanced_scale"]
                if ve_info["phase_bias"] <= 0.0:
                    scale *= cfg["late_balanced_scale"]
            elif symbol == "VEV_5000":
                if abs(ve_info.get("regime_live", 0.0)) < 0.22:
                    scale *= cfg["neutral_leverage_scale"]
                if ve_info["phase_bias"] <= 0.0:
                    scale *= cfg["late_leverage_scale"]
                if signal["strong_mid"] < 0.5:
                    scale *= 0.32
            elif symbol == "VEV_5100":
                if abs(ve_info.get("regime_live", 0.0)) < 0.32:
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

        if (
            top_symbol in {"VEV_4500", "VEV_5000"}
            and "VEV_4000" in signals
            and scales["VEV_4000"] < 0.15
            and abs(signals["VEV_4000"]["score"]) > 0.9
            and signals["VEV_4000"]["score"] * top_signal["score"] > 0.0
        ):
            scales["VEV_4000"] = max(scales["VEV_4000"], 0.18)
        return scales

    def _attack_5000_target(self, ve_info: dict[str, float], signal: dict[str, float]) -> int:
        cfg = CONFIG["opts"]
        phase_name = ve_info.get("phase_name", "mid")
        phase_scale = (
            cfg["attack_open_scale"]
            if phase_name == "open"
            else cfg["attack_mid_scale"]
            if phase_name == "mid"
            else cfg["attack_late_scale"]
        )
        state_quality = float(ve_info.get("state_quality", 0.0))
        if state_quality < cfg["attack_state_gate"]:
            return 0
        base_state = float(ve_info.get("cash_regime", ve_info.get("regime_live", 0.0)))
        dir_score = (
            base_state
            + 0.82 * float(ve_info.get("conv", 0.0))
            + 0.22 * float(ve_info.get("ret", 0.0))
            + 0.18 * float(ve_info.get("phase_bias", 0.0))
            + 0.08 * max(-2.0, min(2.0, float(signal.get("score", 0.0))))
        )
        if abs(dir_score) < cfg["attack_gate"]:
            return 0
        if phase_name == "mid" and float(ve_info.get("phase_bias", 0.0)) * dir_score <= 0.0:
            return 0
        qty = int(
            round(
                phase_scale
                * (22.0 + 26.0 * min(1.2, state_quality) + 6.0 * min(1.8, abs(float(signal.get("score", 0.0)))))
                * (1.0 if dir_score > 0 else -1.0)
            )
        )
        return max(-cfg["attack_max"], min(cfg["attack_max"], qty))

    def _hedge_5100_target(self, ve_info: dict[str, float], attack_target: int, signal: dict[str, float]) -> int:
        cfg = CONFIG["opts"]
        if attack_target == 0:
            return 0
        phase_name = ve_info.get("phase_name", "mid")
        phase_scale = (
            cfg["hedge_open_scale"]
            if phase_name == "open"
            else cfg["hedge_mid_scale"]
            if phase_name == "mid"
            else cfg["hedge_late_scale"]
        )
        if phase_scale <= 0.0:
            return 0
        state_quality = float(ve_info.get("state_quality", 0.0))
        soften = max(0.0, cfg["hedge_state_soft"] - state_quality)
        phase_bias = float(ve_info.get("phase_bias", 0.0))
        state_dir = 1.0 if attack_target > 0 else -1.0
        regime_live = float(ve_info.get("regime_live", 0.0))
        overheat = max(0.0, abs(regime_live) + 0.65 * abs(float(ve_info.get("conv", 0.0))) - 1.12)
        adverse = 1.0 if phase_bias * state_dir <= 0.0 or float(signal.get("score", 0.0)) * attack_target <= 0.0 else 0.0
        hedge_need = max(soften, overheat, adverse * 0.85)
        if hedge_need <= 0.06:
            return 0
        qty = int(round(min(cfg["hedge_max"], phase_scale * hedge_need * abs(attack_target))))
        if qty <= 0:
            return 0
        return -qty if attack_target > 0 else qty

    def _option_intent(
        self,
        symbol: str,
        state: TradingState,
        store: dict[str, Any],
        signal: dict[str, float],
        expr_scale: float,
        family_heat: float,
    ) -> tuple[float, int, float]:
        base = CONFIG["opts"][symbol]
        mid = signal["mid"]
        fair = signal["fair"]
        score = signal["score"] * expr_scale
        pos = int(state.position.get(symbol, 0))
        budget = self._update_budget(store, symbol, pos)
        fair = mid + (fair - mid) * max(0.25, expr_scale)
        risk_mult = 1.0 + 0.95 * (1.0 - expr_scale) + 0.18 * family_heat
        turn_mult = 1.0 + 0.80 * (1.0 - expr_scale) + 0.10 * family_heat
        if expr_scale <= 0.15 and abs(pos) <= base["unit"]:
            target = 0
        else:
            target = self._utility_target(
                edge=score,
            pos=pos,
            limit=self.LIMITS[symbol],
            step=base["step"],
            risk_pen=base["risk_pen"] * risk_mult,
            turn_pen=base["turn_pen"] * turn_mult,
            flip_pen=base["flip_pen"],
            budget=budget,
            budget_cap=base["budget_cap"],
            budget_div=base["budget_div"],
        )
        confidence = abs(score) + 0.12 * expr_scale
        return fair, target, confidence

    def run(self, state: TradingState):
        store = self._load(state.traderData)
        self._reset_if_new_day(store, state.timestamp)
        result: dict[str, list[Order]] = {symbol: [] for symbol in state.order_depths}

        ve_info: dict[str, float] | None = None
        ve_depth = state.order_depths.get(self.VE)
        if ve_depth is not None and self._mid(ve_depth) is not None:
            fair, target, confidence, ve_info = self._ve_intent(state, ve_depth, store)
            result[self.VE] = self._compress(
                self._execute(
                    self.VE,
                    ve_depth,
                    int(state.position.get(self.VE, 0)),
                    fair,
                    target,
                    confidence,
                    CONFIG["ve"],
                )
            )

        hydro_depth = state.order_depths.get(self.HYDRO)
        if hydro_depth is not None and self._mid(hydro_depth) is not None:
            fair, target, confidence = self._hydro_intent(state, hydro_depth, store, ve_info)
            result[self.HYDRO] = self._compress(
                self._execute(
                    self.HYDRO,
                    hydro_depth,
                    int(state.position.get(self.HYDRO, 0)),
                    fair,
                    target,
                    confidence,
                    CONFIG["hydro"],
                )
            )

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
                signals[symbol] = self._option_signal(symbol, state, depth, ve_info, opt_cp, opt_pair)
            scales = self._option_scales(signals, ve_info)
            attack_5000 = 0
            hedge_5100 = 0
            if "VEV_5000" in signals:
                attack_5000 = self._attack_5000_target(ve_info, signals["VEV_5000"])
            if "VEV_5100" in signals and attack_5000 != 0:
                hedge_5100 = self._hedge_5100_target(ve_info, attack_5000, signals["VEV_5100"])
            family_heat = sum(abs(int(state.position.get(symbol, 0))) for symbol in signals) / 300.0
            for symbol, signal in signals.items():
                fair, target, confidence = self._option_intent(symbol, state, store, signal, scales.get(symbol, 0.0), family_heat)
                if symbol == "VEV_5000" and attack_5000 != 0:
                    target = int(
                        round(
                            (1.0 - CONFIG["opts"]["attack_target_blend"]) * target
                            + CONFIG["opts"]["attack_target_blend"] * attack_5000
                        )
                    )
                elif symbol == "VEV_5100":
                    if hedge_5100 != 0:
                        target = int(
                            round(
                                (1.0 - CONFIG["opts"]["hedge_target_blend"]) * target
                                + CONFIG["opts"]["hedge_target_blend"] * hedge_5100
                            )
                        )
                    elif abs(int(state.position.get(symbol, 0))) <= CONFIG["opts"][symbol]["unit"]:
                        target = 0
                depth = state.order_depths.get(symbol)
                assert depth is not None
                result[symbol] = self._compress(
                    self._execute(
                        symbol,
                        depth,
                        int(state.position.get(symbol, 0)),
                        fair,
                        target,
                        confidence,
                        CONFIG["opts"][symbol],
                    )
                )

        store["last_t"] = int(state.timestamp)
        return result, 0, self._dump(store)
