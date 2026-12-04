from __future__ import annotations

import json
from typing import Any

try:
    from datamodel import Order, OrderDepth, TradingState  # type: ignore
except ImportError:
    from prosperitybt.datamodel import Order, OrderDepth, TradingState  # type: ignore


CONFIG = {
    "ve_unit": 34,
    "ve_maker": 0.80,
    "ve_cross": 0.55,
    "ve_clip": 170,
    "ve_open_upper": 5278.0,
    "ve_open_lower": 5260.0,
    "ve_open_center": 5269.0,
    "ve_open_width": 11.0,
    "ve_budget_cap": 245.0,
    "ve_budget_div": 18.0,
    "ve_phase_1": 1.18,
    "ve_phase_2": 1.00,
    "ve_phase_3": 0.78,
    "ve_phase_1_end": 42000,
    "ve_phase_2_end": 80000,
    "ve_phase_bias_open": -0.22,
    "ve_phase_bias_mid": 0.12,
    "ve_phase_bias_late": 0.02,
    "ve_sig_regime": 1.0,
    "ve_sig_cp": 0.75,
    "ve_sig_pair": 0.26,
    "ve_sig_imb": 0.75,
    "ve_sig_ret": 0.18,
    "ve_sig_open": 0.34,
    "ve_conv_decay": 0.68,
    "ve_slow_decay": 0.94,
    "ve_regime_fair": 2.30,
    "ve_open_fair": 0.60,
    "ve_pair_fair": 0.55,
    "ve_conv_fair": 0.62,
    "ve_slow_fair": 0.22,
    "ve_phase_fair": 0.90,
    "ve_base_target": 78.0,
    "ve_open_target": 9.0,
    "ve_cp_target": 14.0,
    "ve_pair_target": 10.0,
    "ve_imb_target": 14.0,
    "ve_ret_target": 5.0,
    "ve_conv_target": 7.5,
    "ve_slow_target": 2.6,
    "ve_phase_target": 10.0,
    "ve_confirm_flow": 0.42,
    "ve_confirm_conv": 0.55,
    "ve_confirm_pair": 0.45,
    "ve_confirm_add": 8.0,
    "ve_reentry_ret": 1.35,
    "ve_reentry_flow": 0.28,
    "ve_reentry_add": 4.0,
    "ve_core_gate": 1.05,
    "ve_core_frac": 0.40,
    "ve_core_cap": 56,
    "ve_direct_edge": 0.60,
    "ve_flip_gate": 0.92,
    "ve_maker_tighten": 0.03,
    "ve_cross_tighten": 0.03,

    "hydro_unit": 15,
    "hydro_maker": 3.60,
    "hydro_cross": 1.38,
    "hydro_clip": 16,
    "hydro_open_upper": 10005.0,
    "hydro_open_lower": 9975.0,
    "hydro_anchor_target": 8.0,
    "hydro_pair_target": 6.0,
    "hydro_cp_target": 4.0,
    "hydro_imb_target": 6.0,
    "hydro_micro_target": 1.4,
    "hydro_conv_target": 1.2,
    "hydro_anchor_fair": 2.0,
    "hydro_pair_fair": 0.90,
    "hydro_cp_fair": 0.55,
    "hydro_imb_fair": 0.95,
    "hydro_micro_fair": 0.22,
    "hydro_conv_decay": 0.76,
    "hydro_slow_decay": 0.95,
    "hydro_ve_gate": 0.35,
    "hydro_misalignment_tol": 0.18,
    "hydro_widen": 0.32,
    "hydro_core_gate": 1.12,
    "hydro_core_frac": 0.28,
    "hydro_core_cap": 8,
    "hydro_direct_edge": 1.55,
    "hydro_flip_gate": 0.96,

    "options": {
        "VEV_4000": {"unit": 8, "maker": 1.0, "cross": 2.0, "clip": 60, "carry_bias": 5.0, "ret_fair": 0.18, "conv_fair": 2.3, "slow_fair": 1.0, "cp_fair": 0.9, "pair_fair": 0.8, "under_edge": 6.5, "score_scale": 0.52, "core_gate": 1.00, "core_frac": 0.34, "core_cap": 12, "direct_edge": 2.2, "flip_gate": 0.92},
        "VEV_4500": {"unit": 9, "maker": 0.9, "cross": 1.8, "clip": 72, "carry_bias": 3.5, "ret_fair": 0.22, "conv_fair": 2.5, "slow_fair": 1.1, "cp_fair": 0.0, "pair_fair": 0.0, "under_edge": 5.5, "score_scale": 0.50, "core_gate": 0.94, "core_frac": 0.32, "core_cap": 14, "direct_edge": 2.0, "flip_gate": 0.88},
        "VEV_5000": {"unit": 10, "maker": 0.8, "cross": 1.6, "clip": 84, "carry_bias": 2.0, "ret_fair": 0.28, "conv_fair": 2.9, "slow_fair": 1.3, "cp_fair": 0.0, "pair_fair": 0.0, "under_edge": 4.3, "score_scale": 0.40, "core_gate": 1.08, "core_frac": 0.26, "core_cap": 10, "direct_edge": 1.7, "flip_gate": 0.98},
    },
}


class Trader:
    CASH_LIMITS = {"HYDROGEL_PACK": 200, "VELVETFRUIT_EXTRACT": 200}
    OPTION_LIMIT = 300
    HYDRO = "HYDROGEL_PACK"
    VE = "VELVETFRUIT_EXTRACT"

    VE_CP_BASE = {"Mark 01": 1.0, "Mark 14": 0.7, "Mark 55": -0.9}
    HY_CP_BASE = {"Mark 14": 1.0, "Mark 01": 0.4, "Mark 38": -1.0}
    OPT_CP_BASE = {"Mark 14": 1.15, "Mark 38": -1.15}

    def __init__(self) -> None:
        self.config = CONFIG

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
        }
        if not trader_data:
            return base
        try:
            raw = json.loads(trader_data)
            if isinstance(raw, dict):
                base.update(raw)
        except Exception:
            pass
        return base

    def _dump(self, store: dict[str, Any]) -> str:
        return json.dumps(store, separators=(",", ":"))

    def _reset_if_new_day(self, store: dict[str, Any], t: int) -> None:
        if int(store.get("last_t", -1)) >= 0 and t < int(store.get("last_t", -1)):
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
        return ((ask * b + bid * a) / d) - mid

    def _room_buy(self, symbol: str, pos: int) -> int:
        limit = self.CASH_LIMITS.get(symbol, self.OPTION_LIMIT)
        return max(0, limit - pos)

    def _room_sell(self, symbol: str, pos: int) -> int:
        limit = self.CASH_LIMITS.get(symbol, self.OPTION_LIMIT)
        return max(0, limit + pos)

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
        return sorted(out, key=lambda x: (x.symbol, x.price, x.quantity))

    def _phase(self, t: int, p1: float, p2: float, p3: float, t1: int, t2: int) -> float:
        if t < t1:
            return p1
        if t < t2:
            return p2
        return p3

    def _phase_name(self, t: int) -> str:
        if t < self.config["ve_phase_1_end"]:
            return "open"
        if t < self.config["ve_phase_2_end"]:
            return "mid"
        return "late"

    def _open_score(self, open_avg: float, center: float, width: float) -> float:
        return max(-1.7, min(1.7, (center - open_avg) / width))

    def _cp(self, trades: list[Any], priors: dict[str, float], scale: float = 30.0) -> float:
        raw = 0.0
        for trade in trades:
            q = abs(int(trade.quantity))
            if q <= 0:
                continue
            if trade.buyer in priors:
                raw += priors[trade.buyer] * q
            if trade.seller in priors:
                raw -= priors[trade.seller] * q
        return max(-3.0, min(3.0, raw / scale))

    def _ve_priors(self, regime: int, phase: str) -> dict[str, float]:
        priors = dict(self.VE_CP_BASE)
        if phase == "open":
            priors["Mark 67"] = 0.55 if regime >= 0 else 0.20
            priors["Mark 22"] = -0.05
        elif phase == "mid":
            priors["Mark 67"] = 0.40 if regime >= 0 else 0.15
            priors["Mark 22"] = 0.02
        else:
            priors["Mark 67"] = -0.05 if regime < 0 else 0.10
            priors["Mark 22"] = 0.16 if regime < 0 else -0.02
        return priors

    def _ve_pair(self, trades: list[Any], regime: int, phase: str, prev: float) -> float:
        raw = 0.0
        for trade in trades:
            q = abs(int(trade.quantity))
            if q <= 0:
                continue
            if trade.buyer == "Mark 01" and trade.seller == "Mark 55":
                raw += (1.10 if phase != "late" else 0.90) * q
            elif trade.buyer == "Mark 14" and trade.seller == "Mark 55":
                raw += (0.92 if phase == "mid" else 0.80) * q
            elif trade.buyer == "Mark 55" and trade.seller == "Mark 01":
                raw -= (1.12 if phase != "late" else 0.92) * q
            elif trade.buyer == "Mark 55" and trade.seller == "Mark 14":
                raw -= (0.88 if phase != "late" else 0.72) * q
            elif trade.buyer == "Mark 67" and trade.seller in {"Mark 49", "Mark 22"} and q <= 6:
                if phase != "late" and regime >= 0:
                    raw += (0.42 if trade.seller == "Mark 49" else 0.22) * q
                elif phase == "late" and regime < 0:
                    raw -= 0.10 * q
        val = max(-2.4, min(2.4, raw / 18.0))
        return 0.68 * prev + 0.32 * val

    def _simple_pair(self, trades: list[Any], rules: tuple[tuple[str, str, float], ...], prev: float, decay: float, scale: float, cap: float) -> float:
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

    def _sweep_core(
        self,
        symbol: str,
        depth: OrderDepth,
        pos: int,
        core_target: int,
        fair: float,
        edge: float,
        cap: int,
    ) -> tuple[list[Order], int]:
        orders: list[Order] = []
        if core_target > pos:
            room = min(self._room_buy(symbol, pos), cap, core_target - pos)
            for ask in sorted(depth.sell_orders):
                if room <= 0 or ask > fair - edge:
                    break
                qty = min(room, abs(int(depth.sell_orders[ask])))
                if qty > 0:
                    self._append(orders, symbol, ask, qty)
                    pos += qty
                    room -= qty
        elif core_target < pos:
            room = min(self._room_sell(symbol, pos), cap, pos - core_target)
            for bid in sorted(depth.buy_orders, reverse=True):
                if room <= 0 or bid < fair + edge:
                    break
                qty = min(room, int(depth.buy_orders[bid]))
                if qty > 0:
                    self._append(orders, symbol, bid, -qty)
                    pos -= qty
                    room -= qty
        return orders, pos

    def _trade_intent(
        self,
        symbol: str,
        depth: OrderDepth,
        pos: int,
        fair: float,
        target: int,
        confidence: float,
        unit: int,
        maker: float,
        cross: float,
        core_gate: float,
        core_frac: float,
        core_cap: int,
        direct_edge: float,
        flip_gate: float,
    ) -> list[Order]:
        orders: list[Order] = []
        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders

        if pos * target < 0 and confidence < flip_gate:
            target = 0

        gap = target - pos
        if abs(gap) >= max(3, unit // 2) and confidence >= core_gate:
            core_qty = min(core_cap, max(unit, int(round(core_frac * abs(gap)))))
            core_target = pos + (core_qty if gap > 0 else -core_qty)
            core_orders, pos = self._sweep_core(symbol, depth, pos, core_target, fair, direct_edge, core_qty)
            orders.extend(core_orders)

        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders
        buy_room = self._room_buy(symbol, pos)
        sell_room = self._room_sell(symbol, pos)
        if ask <= fair - cross and buy_room > 0 and target > pos:
            qty = min(abs(int(depth.sell_orders[ask])), buy_room, unit + max(0, target - pos))
            self._append(orders, symbol, ask, qty)
            pos += qty
            buy_room -= qty
        if bid >= fair + cross and sell_room > 0 and target < pos:
            qty = min(int(depth.buy_orders[bid]), sell_room, unit + max(0, pos - target))
            self._append(orders, symbol, bid, -qty)
            pos -= qty
            sell_room -= qty

        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders
        inside_bid = bid + 1 if ask - bid > 1 else bid
        inside_ask = ask - 1 if ask - bid > 1 else ask
        buy_px = min(inside_bid, int(round(fair - maker)))
        sell_px = max(inside_ask, int(round(fair + maker)))
        if pos < target and self._room_buy(symbol, pos) > 0 and buy_px < ask:
            self._append(orders, symbol, buy_px, min(self._room_buy(symbol, pos), unit))
        if pos > target and self._room_sell(symbol, pos) > 0 and sell_px > bid:
            self._append(orders, symbol, sell_px, -min(self._room_sell(symbol, pos), unit))
        return orders

    def _parse_strike(self, symbol: str) -> int:
        return int(symbol.split("_", 1)[1])

    def _option_signal(self, symbol: str, option_mid: float, ve_data: dict[str, float], opt_cp: float, opt_pair: float, phase_name: str, params: dict[str, Any]) -> tuple[float, int, float]:
        strike = self._parse_strike(symbol)
        intrinsic = max(0.0, ve_data["mid"] - strike)
        fair = intrinsic + params["carry_bias"] + params["ret_fair"] * ve_data["ret"] + params["conv_fair"] * ve_data["conv"] + params["slow_fair"] * ve_data["slow"]
        fair += params["cp_fair"] * opt_cp + params["pair_fair"] * opt_pair
        edge = fair - option_mid
        score = ve_data["state"] + edge / params["under_edge"]
        if symbol == "VEV_4000":
            score += 0.32 * opt_cp + 0.24 * opt_pair
        if symbol == "VEV_5000":
            strong_mid = phase_name == "mid" and abs(ve_data["state"]) >= 0.85 and abs(ve_data["regime_hard"]) > 0
            if not strong_mid:
                score *= 0.22
                fair = 0.60 * fair + 0.40 * intrinsic
        elif symbol == "VEV_4500":
            if abs(ve_data["state"]) < 0.45:
                score *= 0.55
        if abs(ve_data["regime_hard"]) == 0:
            score *= 0.60
        target = int(round(params["clip"] * __import__("math").tanh(params["score_scale"] * score)))
        return fair, target, abs(score)

    def run(self, state: TradingState):
        cfg = self.config
        store = self._load(state.traderData)
        self._reset_if_new_day(store, state.timestamp)
        t = state.timestamp
        result: dict[str, list[Order]] = {symbol: [] for symbol in state.order_depths}

        features: dict[str, dict[str, float]] = {}
        phase_name = self._phase_name(t)

        # VE mainline
        depth = state.order_depths.get(self.VE)
        if depth is not None:
            mid = self._mid(depth)
            if mid is not None:
                prev = float(store["mid"].get(self.VE, mid))
                ret = mid - prev
                store["mid"][self.VE] = mid
                store["ret"][self.VE] = ret
                if t <= 3000:
                    store["open_acc"][self.VE] = float(store["open_acc"].get(self.VE, 0.0)) + mid
                    store["open_n"][self.VE] = int(store["open_n"].get(self.VE, 0)) + 1
                open_avg = float(store["open_acc"].get(self.VE, mid)) / max(1, int(store["open_n"].get(self.VE, 1)))
                pos = int(state.position.get(self.VE, 0))
                last_pos = int(store["last_pos"].get(self.VE, pos))
                store["budget"][self.VE] = float(store["budget"].get(self.VE, 0.0)) + abs(pos - last_pos)
                store["last_pos"][self.VE] = pos
                regime_hard = -1 if open_avg >= cfg["ve_open_upper"] else (1 if open_avg <= cfg["ve_open_lower"] else 0)
                open_score = self._open_score(open_avg, cfg["ve_open_center"], cfg["ve_open_width"])
                phase_scale = self._phase(t, cfg["ve_phase_1"], cfg["ve_phase_2"], cfg["ve_phase_3"], cfg["ve_phase_1_end"], cfg["ve_phase_2_end"])
                phase_bias = self._phase(t, cfg["ve_phase_bias_open"], cfg["ve_phase_bias_mid"], cfg["ve_phase_bias_late"], cfg["ve_phase_1_end"], cfg["ve_phase_2_end"])
                cp = self._cp(state.market_trades.get(self.VE, []), self._ve_priors(regime_hard, phase_name), scale=30.0)
                pair = self._ve_pair(state.market_trades.get(self.VE, []), regime_hard, phase_name, float(store["pair"].get(self.VE, 0.0)))
                store["pair"][self.VE] = pair
                imb = self._imb(depth)
                drive = (
                    regime_hard * (cfg["ve_sig_regime"] + cfg["ve_sig_cp"] * cp + cfg["ve_sig_imb"] * imb + cfg["ve_sig_ret"] * ret)
                    + cfg["ve_sig_open"] * open_score
                    + cfg["ve_sig_pair"] * pair
                    + phase_bias
                )
                conv = cfg["ve_conv_decay"] * float(store["flow"].get(self.VE, 0.0)) + (1.0 - cfg["ve_conv_decay"]) * drive
                slow = cfg["ve_slow_decay"] * float(store["slow"].get(self.VE, 0.0)) + (1.0 - cfg["ve_slow_decay"]) * conv
                store["flow"][self.VE] = conv
                store["slow"][self.VE] = slow
                budget_penalty = max(0.0, float(store["budget"].get(self.VE, 0.0)) - cfg["ve_budget_cap"]) / cfg["ve_budget_div"]
                signed_flow = regime_hard * (cp + imb) + 0.55 * pair + 0.35 * open_score
                signed_ret = regime_hard * ret
                confirm = 1.0 if (signed_flow >= cfg["ve_confirm_flow"] and conv >= cfg["ve_confirm_conv"]) or abs(pair) >= cfg["ve_confirm_pair"] else 0.0
                reentry = 1.0 if (signed_ret <= -cfg["ve_reentry_ret"] and signed_flow >= cfg["ve_reentry_flow"]) else 0.0
                fair = (
                    0.18 * 5248.0
                    + 0.82 * mid
                    + 0.48 * ret
                    + 0.86 * cp
                    + 0.80 * imb
                    + cfg["ve_regime_fair"] * regime_hard
                    + cfg["ve_open_fair"] * open_score
                    + cfg["ve_pair_fair"] * pair
                    + cfg["ve_conv_fair"] * conv
                    + cfg["ve_slow_fair"] * slow
                    + cfg["ve_phase_fair"] * phase_bias
                )
                target_signal = (
                    cfg["ve_base_target"] * regime_hard
                    + cfg["ve_open_target"] * open_score
                    + cfg["ve_cp_target"] * cp
                    + cfg["ve_pair_target"] * pair
                    + cfg["ve_imb_target"] * imb
                    + cfg["ve_ret_target"] * ret
                    + cfg["ve_conv_target"] * conv
                    + cfg["ve_slow_target"] * slow
                    + cfg["ve_phase_target"] * phase_bias
                    + cfg["ve_confirm_add"] * confirm * (1 if regime_hard != 0 else (1 if open_score > 0 else -1 if open_score < 0 else 0))
                    + cfg["ve_reentry_add"] * reentry * (1 if regime_hard != 0 else (1 if open_score > 0 else -1 if open_score < 0 else 0))
                )
                target = int(max(-cfg["ve_clip"], min(cfg["ve_clip"], phase_scale * target_signal - budget_penalty)))
                state_score = regime_hard + 0.40 * open_score + 0.60 * conv + 0.25 * slow + 0.35 * pair
                confidence = abs(state_score) + 0.25 * confirm
                result[self.VE] = self._compress(
                    self._trade_intent(
                        self.VE,
                        depth,
                        pos,
                        fair,
                        target,
                        confidence,
                        cfg["ve_unit"],
                        cfg["ve_maker"] - cfg["ve_maker_tighten"] * confirm,
                        cfg["ve_cross"] - cfg["ve_cross_tighten"] * confirm,
                        cfg["ve_core_gate"],
                        cfg["ve_core_frac"] + 0.04 * confirm,
                        cfg["ve_core_cap"],
                        cfg["ve_direct_edge"],
                        cfg["ve_flip_gate"],
                    )
                )
                features[self.VE] = {
                    "mid": mid,
                    "ret": ret,
                    "cp": cp,
                    "pair": pair,
                    "imb": imb,
                    "regime_hard": float(regime_hard),
                    "open_score": open_score,
                    "conv": conv,
                    "slow": slow,
                    "state": state_score,
                }

        # HYDRO gated sidecar
        depth = state.order_depths.get(self.HYDRO)
        if depth is not None:
            mid = self._mid(depth)
            if mid is not None:
                prev = float(store["mid"].get(self.HYDRO, mid))
                ret = mid - prev
                store["mid"][self.HYDRO] = mid
                if t <= 3000:
                    store["open_acc"][self.HYDRO] = float(store["open_acc"].get(self.HYDRO, 0.0)) + mid
                    store["open_n"][self.HYDRO] = int(store["open_n"].get(self.HYDRO, 0)) + 1
                open_avg = float(store["open_acc"].get(self.HYDRO, mid)) / max(1, int(store["open_n"].get(self.HYDRO, 1)))
                pos = int(state.position.get(self.HYDRO, 0))
                last_pos = int(store["last_pos"].get(self.HYDRO, pos))
                store["budget"][self.HYDRO] = float(store["budget"].get(self.HYDRO, 0.0)) + abs(pos - last_pos)
                store["last_pos"][self.HYDRO] = pos
                cp = self._cp(state.market_trades.get(self.HYDRO, []), self.HY_CP_BASE, scale=30.0)
                pair = self._simple_pair(state.market_trades.get(self.HYDRO, []), (("Mark 14", "Mark 38", 1.35), ("Mark 38", "Mark 14", -1.35)), float(store["pair"].get(self.HYDRO, 0.0)), 0.58, 8.0, 2.8)
                store["pair"][self.HYDRO] = pair
                imb = self._imb(depth)
                micro = self._micro(depth, mid)
                anchor_sig = max(-2.0, min(2.0, (10000.0 - mid) / 16.0))
                drive = 0.80 * pair + 0.36 * cp + 0.58 * imb + 0.18 * micro + 0.10 * ret + 0.42 * anchor_sig
                conv = cfg["hydro_conv_decay"] * float(store["flow"].get(self.HYDRO, 0.0)) + (1.0 - cfg["hydro_conv_decay"]) * drive
                slow = cfg["hydro_slow_decay"] * float(store["slow"].get(self.HYDRO, 0.0)) + (1.0 - cfg["hydro_slow_decay"]) * conv
                store["flow"][self.HYDRO] = conv
                store["slow"][self.HYDRO] = slow
                ve_state = features.get(self.VE, {}).get("state", 0.0)
                gate = 1.0 if abs(ve_state) >= cfg["hydro_ve_gate"] else 0.0
                align = 1.0 if anchor_sig * ve_state >= -cfg["hydro_misalignment_tol"] and pair * ve_state >= -0.05 else 0.0
                active = gate * align if gate > 0 else 1.0
                fair = 0.34 * 9999.0 + 0.66 * mid + cfg["hydro_anchor_fair"] * anchor_sig + cfg["hydro_pair_fair"] * pair + cfg["hydro_cp_fair"] * cp + cfg["hydro_imb_fair"] * imb + cfg["hydro_micro_fair"] * micro
                target_signal = active * (
                    cfg["hydro_anchor_target"] * anchor_sig
                    + cfg["hydro_pair_target"] * pair
                    + cfg["hydro_cp_target"] * cp
                    + cfg["hydro_imb_target"] * imb
                    + cfg["hydro_micro_target"] * micro
                    + cfg["hydro_conv_target"] * conv
                )
                target = int(max(-cfg["hydro_clip"], min(cfg["hydro_clip"], target_signal)))
                confidence = abs(anchor_sig) + 0.45 * abs(pair) + 0.15 * max(0.0, active)
                result[self.HYDRO] = self._compress(
                    self._trade_intent(
                        self.HYDRO,
                        depth,
                        pos,
                        fair,
                        target,
                        confidence,
                        cfg["hydro_unit"],
                        cfg["hydro_maker"] + cfg["hydro_widen"] * (1.0 - active),
                        cfg["hydro_cross"] + 0.20 * cfg["hydro_widen"] * (1.0 - active),
                        cfg["hydro_core_gate"],
                        cfg["hydro_core_frac"],
                        cfg["hydro_core_cap"],
                        cfg["hydro_direct_edge"],
                        cfg["hydro_flip_gate"],
                    )
                )

        # Options: stable 4000/4500, conditional 5000
        if self.VE in features:
            opt_cp = self._cp(state.market_trades.get("VEV_4000", []), self.OPT_CP_BASE, scale=18.0)
            opt_pair = self._simple_pair(state.market_trades.get("VEV_4000", []), (("Mark 14", "Mark 38", 1.55), ("Mark 38", "Mark 14", -1.55)), float(store["pair"].get("VEV_4000", 0.0)), 0.60, 5.0, 3.0)
            store["pair"]["VEV_4000"] = opt_pair
            for symbol, params in cfg["options"].items():
                depth = state.order_depths.get(symbol)
                if depth is None:
                    continue
                mid = self._mid(depth)
                if mid is None:
                    continue
                fair, target, confidence = self._option_signal(symbol, mid, features[self.VE], opt_cp, opt_pair, phase_name, params)
                pos = int(state.position.get(symbol, 0))
                result[symbol] = self._compress(
                    self._trade_intent(
                        symbol,
                        depth,
                        pos,
                        fair,
                        target,
                        confidence,
                        params["unit"],
                        params["maker"],
                        params["cross"],
                        params["core_gate"],
                        params["core_frac"],
                        params["core_cap"],
                        params["direct_edge"],
                        params["flip_gate"],
                    )
                )

        store["last_t"] = t
        return result, 0, self._dump(store)
