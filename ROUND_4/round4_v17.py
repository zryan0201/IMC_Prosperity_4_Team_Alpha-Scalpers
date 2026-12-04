from __future__ import annotations

import json
import math
from typing import Any

try:
    from datamodel import Order, OrderDepth, TradingState  # type: ignore
except ImportError:
    from prosperitybt.datamodel import Order, OrderDepth, TradingState  # type: ignore


class Trader:
    HYDRO = "HYDROGEL_PACK"
    VE = "VELVETFRUIT_EXTRACT"
    OPTS = ("VEV_4000", "VEV_4500", "VEV_5000")
    LIMITS = {
        HYDRO: 200,
        VE: 200,
        "VEV_4000": 300,
        "VEV_4500": 300,
        "VEV_5000": 300,
    }
    ANCHORS = {
        HYDRO: 10000.0,
        VE: 5250.0,
    }
    OPEN_THRESH = {
        VE: (5260.0, 5278.0),
        HYDRO: (9978.0, 10005.0),
    }
    PHASE_1_END = 42000
    PHASE_2_END = 80000

    VE_CP_BASE = {
        "Mark 01": 1.00,
        "Mark 14": 0.78,
        "Mark 55": -0.95,
    }
    HY_CP_BASE = {
        "Mark 14": 1.05,
        "Mark 38": -1.05,
    }
    OPT4000_CP_BASE = {
        "Mark 14": 1.15,
        "Mark 38": -1.15,
    }

    VE_PAIR_RULES = (
        {"buyer": "Mark 01", "seller": "Mark 55", "score": 1.10},
        {"buyer": "Mark 14", "seller": "Mark 55", "score": 0.92},
        {"buyer": "Mark 55", "seller": "Mark 01", "score": -1.18},
        {"buyer": "Mark 55", "seller": "Mark 14", "score": -0.88},
        {"buyer": "Mark 67", "seller": "Mark 49", "score": 0.48, "max_qty": 6},
        {"buyer": "Mark 67", "seller": "Mark 22", "score": 0.24, "max_qty": 6},
    )
    HY_PAIR_RULES = (
        {"buyer": "Mark 14", "seller": "Mark 38", "score": 1.45},
        {"buyer": "Mark 38", "seller": "Mark 14", "score": -1.45},
    )
    OPT_PAIR_RULES = (
        {"buyer": "Mark 14", "seller": "Mark 38", "score": 1.55},
        {"buyer": "Mark 38", "seller": "Mark 14", "score": -1.55},
    )

    VE_CONF = {
        "unit": 34,
        "maker": 0.82,
        "cross": 0.54,
        "clip": 158,
        "score_scale": 0.46,
        "budget_cap": 220.0,
        "budget_div": 12.0,
        "core_gate": 0.95,
        "core_frac": 0.40,
        "core_cap": 56,
        "direct_edge": 0.65,
        "confirm_gate": 0.45,
        "ret_relief": 1.4,
    }
    HY_CONF = {
        "unit": 18,
        "maker": 3.55,
        "cross": 1.30,
        "clip": 46,
        "score_scale": 0.68,
        "budget_cap": 130.0,
        "budget_div": 12.0,
        "core_gate": 1.05,
        "core_frac": 0.32,
        "core_cap": 12,
        "direct_edge": 1.55,
    }
    OPT_CONF = {
        "VEV_4000": {
            "unit": 10,
            "maker": 0.95,
            "cross": 1.90,
            "clip": 70,
            "score_scale": 0.50,
            "core_gate": 1.00,
            "core_frac": 0.34,
            "core_cap": 16,
            "direct_edge": 2.35,
            "carry": 4.8,
            "phase_fair": 2.1,
            "conv_fair": 2.3,
            "slow_fair": 1.0,
            "ret_fair": 0.18,
            "cp_fair": 1.10,
            "pair_fair": 1.00,
        },
        "VEV_4500": {
            "unit": 12,
            "maker": 0.90,
            "cross": 1.75,
            "clip": 72,
            "score_scale": 0.48,
            "core_gate": 0.95,
            "core_frac": 0.30,
            "core_cap": 14,
            "direct_edge": 2.10,
            "carry": 3.2,
            "phase_fair": 2.3,
            "conv_fair": 2.6,
            "slow_fair": 1.2,
            "ret_fair": 0.22,
            "cp_fair": 0.25,
            "pair_fair": 0.15,
        },
        "VEV_5000": {
            "unit": 14,
            "maker": 0.82,
            "cross": 1.55,
            "clip": 82,
            "score_scale": 0.42,
            "core_gate": 1.05,
            "core_frac": 0.28,
            "core_cap": 14,
            "direct_edge": 1.85,
            "carry": 1.8,
            "phase_fair": 2.8,
            "conv_fair": 2.6,
            "slow_fair": 1.20,
            "ret_fair": 0.28,
            "cp_fair": 0.0,
            "pair_fair": 0.0,
        },
    }

    def _base_store(self) -> dict[str, Any]:
        return {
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

    def _load(self, trader_data: str) -> dict[str, Any]:
        store = self._base_store()
        if not trader_data:
            return store
        try:
            raw = json.loads(trader_data)
        except Exception:
            return store
        if isinstance(raw, dict):
            for key in store:
                if key in raw:
                    store[key] = raw[key]
        return store

    def _dump(self, store: dict[str, Any]) -> str:
        return json.dumps(store, separators=(",", ":"))

    def _reset_if_new_day(self, store: dict[str, Any], timestamp: int) -> None:
        last_t = int(store.get("last_t", -1))
        if last_t >= 0 and timestamp < last_t:
            store.clear()
            store.update(self._base_store())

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
        return float(micro - mid)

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
        out.sort(key=lambda order: (order.symbol, order.price, order.quantity))
        return out

    def _phase_name(self, timestamp: int) -> str:
        if timestamp < self.PHASE_1_END:
            return "open_to_42k"
        if timestamp < self.PHASE_2_END:
            return "42k_to_80k"
        return "80k_to_close"

    def _ve_regime(self, open_avg: float) -> int:
        lo, hi = self.OPEN_THRESH[self.VE]
        if open_avg <= lo:
            return 1
        if open_avg >= hi:
            return -1
        return 0

    def _hydro_regime(self, open_avg: float) -> int:
        lo, hi = self.OPEN_THRESH[self.HYDRO]
        if open_avg <= lo:
            return 1
        if open_avg >= hi:
            return -1
        return 0

    def _phase_bias(self, phase: str, regime: int) -> float:
        if regime == 0:
            if phase == "open_to_42k":
                return -0.58
            if phase == "42k_to_80k":
                return 0.46
            return 0.10
        if phase == "open_to_42k":
            return -0.92
        if phase == "42k_to_80k":
            return 0.76
        return 0.54 * float(regime)

    def _ve_priors(self, regime: int, phase: str) -> dict[str, float]:
        priors = dict(self.VE_CP_BASE)
        if phase == "open_to_42k":
            priors["Mark 67"] = 0.58
            priors["Mark 22"] = -0.05
        elif phase == "42k_to_80k":
            priors["Mark 67"] = 0.42
            priors["Mark 22"] = 0.02
        else:
            priors["Mark 67"] = -0.08 if regime < 0 else 0.18
            priors["Mark 22"] = 0.18 if regime < 0 else -0.04
        return priors

    def _cp_score(self, trades: list[Any], priors: dict[str, float], scale: float = 30.0, cap: float = 3.0) -> float:
        raw = 0.0
        for trade in trades:
            q = abs(int(trade.quantity))
            if q <= 0:
                continue
            raw += priors.get(trade.buyer, 0.0) * q
            raw -= priors.get(trade.seller, 0.0) * q
        return max(-cap, min(cap, raw / scale))

    def _pair_score(
        self,
        trades: list[Any],
        rules: tuple[dict[str, Any], ...],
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
            for rule in rules:
                if trade.buyer != rule["buyer"] or trade.seller != rule["seller"]:
                    continue
                max_qty = int(rule.get("max_qty", q))
                effective = min(q, max_qty)
                if effective > 0:
                    raw += float(rule["score"]) * effective
                break
        val = max(-cap, min(cap, raw / scale))
        return decay * prev + (1.0 - decay) * val

    def _update_feature_store(self, store: dict[str, Any], symbol: str, mid: float, pos_now: int, timestamp: int) -> tuple[float, float]:
        prev_mid = float(store["mid"].get(symbol, mid))
        ret = mid - prev_mid
        store["mid"][symbol] = mid
        store["ret"][symbol] = ret
        if timestamp <= 3000:
            store["open_acc"][symbol] = float(store["open_acc"].get(symbol, 0.0)) + mid
            store["open_n"][symbol] = int(store["open_n"].get(symbol, 0)) + 1
        open_avg = float(store["open_acc"].get(symbol, mid)) / max(1, int(store["open_n"].get(symbol, 1)))
        last_pos = int(store["last_pos"].get(symbol, pos_now))
        store["budget"][symbol] = float(store["budget"].get(symbol, 0.0)) + abs(pos_now - last_pos)
        store["last_pos"][symbol] = pos_now
        return ret, open_avg

    def _update_flow(self, store: dict[str, Any], symbol: str, drive: float, conv_decay: float, slow_decay: float) -> tuple[float, float]:
        prev_conv = float(store["flow"].get(symbol, 0.0))
        prev_slow = float(store["slow"].get(symbol, 0.0))
        conv = conv_decay * prev_conv + (1.0 - conv_decay) * drive
        slow = slow_decay * prev_slow + (1.0 - slow_decay) * conv
        store["flow"][symbol] = conv
        store["slow"][symbol] = slow
        return conv, slow

    def _target_from_score(self, score: float, clip: int, scale: float) -> int:
        return int(round(clip * math.tanh(scale * score)))

    def _intrinsic_fair(self, spot: float, strike: int, carry: float) -> float:
        return max(0.0, spot - float(strike)) + carry

    def _sweep_to_target(
        self,
        symbol: str,
        depth: OrderDepth,
        pos: int,
        target: int,
        buy_limit: float,
        sell_limit: float,
        cap: int,
    ) -> tuple[list[Order], int]:
        orders: list[Order] = []
        if target > pos:
            buy_room = min(self._room_buy(symbol, pos), cap, target - pos)
            for ask in sorted(depth.sell_orders):
                if buy_room <= 0 or ask > buy_limit:
                    break
                available = abs(int(depth.sell_orders[ask]))
                qty = min(available, buy_room)
                if qty > 0:
                    self._append(orders, symbol, ask, qty)
                    pos += qty
                    buy_room -= qty
        elif target < pos:
            sell_room = min(self._room_sell(symbol, pos), cap, pos - target)
            for bid in sorted(depth.buy_orders, reverse=True):
                if sell_room <= 0 or bid < sell_limit:
                    break
                available = max(0, int(depth.buy_orders[bid]))
                qty = min(available, sell_room)
                if qty > 0:
                    self._append(orders, symbol, bid, -qty)
                    pos -= qty
                    sell_room -= qty
        return orders, pos

    def _execute_intent(
        self,
        symbol: str,
        depth: OrderDepth,
        pos: int,
        fair: float,
        target: int,
        *,
        unit: int,
        maker: float,
        cross: float,
        confidence: float,
        core_gate: float,
        core_frac: float,
        core_cap: int,
        direct_edge: float,
    ) -> list[Order]:
        orders: list[Order] = []
        bid, ask = self._best(depth)
        if bid is None or ask is None:
            return orders

        gap = target - pos
        if abs(gap) >= max(3, unit // 2) and confidence >= core_gate:
            core_step = min(abs(gap), core_cap, max(unit, int(round(core_frac * abs(gap)))))
            core_target = pos + (core_step if gap > 0 else -core_step)
            core_orders, pos = self._sweep_to_target(
                symbol,
                depth,
                pos,
                core_target,
                buy_limit=fair - direct_edge,
                sell_limit=fair + direct_edge,
                cap=core_step,
            )
            orders.extend(core_orders)

        gap = target - pos
        if gap > 0 and ask <= fair - cross:
            qty = min(abs(int(depth.sell_orders[ask])), self._room_buy(symbol, pos), unit + max(0, gap))
            if qty > 0:
                self._append(orders, symbol, ask, qty)
                pos += qty
        elif gap < 0 and bid >= fair + cross:
            qty = min(int(depth.buy_orders[bid]), self._room_sell(symbol, pos), unit + max(0, -gap))
            if qty > 0:
                self._append(orders, symbol, bid, -qty)
                pos -= qty

        buy_room = self._room_buy(symbol, pos)
        sell_room = self._room_sell(symbol, pos)
        inside_bid = bid + 1 if ask - bid > 1 else bid
        inside_ask = ask - 1 if ask - bid > 1 else ask
        buy_px = min(inside_bid, int(round(fair - maker)))
        sell_px = max(inside_ask, int(round(fair + maker)))
        if target > pos and buy_room > 0 and buy_px < ask:
            qty = min(buy_room, unit)
            self._append(orders, symbol, buy_px, qty)
        if target < pos and sell_room > 0 and sell_px > bid:
            qty = min(sell_room, unit)
            self._append(orders, symbol, sell_px, -qty)
        return orders

    def run(self, state: TradingState):
        store = self._load(state.traderData)
        self._reset_if_new_day(store, state.timestamp)
        t = state.timestamp
        phase = self._phase_name(t)

        result: dict[str, list[Order]] = {symbol: [] for symbol in state.order_depths}

        ve_depth = state.order_depths.get(self.VE)
        ve_mid = self._mid(ve_depth) if ve_depth is not None else None
        ve_feature: dict[str, float] | None = None
        if ve_depth is not None and ve_mid is not None:
            ve_pos = int(state.position.get(self.VE, 0))
            ve_ret, ve_open_avg = self._update_feature_store(store, self.VE, ve_mid, ve_pos, t)
            ve_regime = self._ve_regime(ve_open_avg)
            ve_phase_bias = self._phase_bias(phase, ve_regime)
            ve_priors = self._ve_priors(ve_regime, phase)
            ve_cp = self._cp_score(state.market_trades.get(self.VE, []), ve_priors, scale=60.0, cap=2.6)
            ve_pair = self._pair_score(
                state.market_trades.get(self.VE, []),
                self.VE_PAIR_RULES,
                float(store["pair"].get(self.VE, 0.0)),
                decay=0.68,
                scale=18.0,
                cap=2.4,
            )
            store["pair"][self.VE] = ve_pair
            ve_imb = self._imb(ve_depth)
            ve_anchor_sig = max(-2.1, min(2.1, (self.ANCHORS[self.VE] - ve_mid) / 17.0))
            ve_drive = ve_phase_bias + 0.68 * ve_cp + 0.54 * ve_pair + 0.72 * ve_imb + 0.18 * ve_ret + 0.18 * ve_regime
            ve_conv, ve_slow = self._update_flow(store, self.VE, ve_drive, conv_decay=0.70, slow_decay=0.94)
            ve_signed_flow = ve_phase_bias + 0.65 * ve_cp + 0.55 * ve_pair + 0.70 * ve_imb
            ve_confirm = 1.0 if (ve_signed_flow * ve_phase_bias > self.VE_CONF["confirm_gate"] and ve_conv * ve_phase_bias > 0.25) else 0.0
            ve_reentry = 1.0 if (ve_phase_bias < 0 and ve_ret >= self.VE_CONF["ret_relief"] and ve_cp < -0.05) or (ve_phase_bias > 0 and ve_ret <= -self.VE_CONF["ret_relief"] and ve_cp > 0.05) else 0.0
            ve_penalty = max(0.0, float(store["budget"].get(self.VE, 0.0)) - self.VE_CONF["budget_cap"]) / self.VE_CONF["budget_div"]
            ve_score = (
                0.82 * ve_phase_bias
                + 1.04 * ve_anchor_sig
                + 0.64 * ve_cp
                + 0.70 * ve_pair
                + 0.58 * ve_imb
                + 0.10 * ve_ret
                + 0.62 * ve_conv
                + 0.22 * ve_slow
                + 0.28 * ve_confirm * (1 if ve_phase_bias >= 0 else -1)
                + 0.18 * ve_reentry * (1 if ve_phase_bias >= 0 else -1)
                - ve_penalty
            )
            ve_fair = (
                ve_mid
                + 2.15 * ve_phase_bias
                + 2.15 * ve_anchor_sig
                + 0.88 * ve_cp
                + 0.92 * ve_pair
                + 1.18 * ve_imb
                + 0.22 * ve_ret
                + 0.52 * ve_conv
                + 0.18 * ve_slow
            )
            ve_target = self._target_from_score(ve_score, self.VE_CONF["clip"], self.VE_CONF["score_scale"])
            ve_confidence = abs(ve_score) + 0.35 * abs(ve_phase_bias)
            result[self.VE] = self._compress(
                self._execute_intent(
                    self.VE,
                    ve_depth,
                    ve_pos,
                    ve_fair,
                    ve_target,
                    unit=self.VE_CONF["unit"],
                    maker=self.VE_CONF["maker"] - 0.02 * ve_confirm,
                    cross=max(0.40, self.VE_CONF["cross"] - 0.03 * ve_confirm),
                    confidence=ve_confidence,
                    core_gate=self.VE_CONF["core_gate"],
                    core_frac=self.VE_CONF["core_frac"] + 0.04 * ve_confirm,
                    core_cap=self.VE_CONF["core_cap"],
                    direct_edge=max(0.45, self.VE_CONF["direct_edge"] - 0.08 * ve_confirm),
                )
            )
            ve_feature = {
                "mid": ve_mid,
                "ret": ve_ret,
                "cp": ve_cp,
                "pair": ve_pair,
                "imb": ve_imb,
                "open_avg": ve_open_avg,
                "regime": float(ve_regime),
                "phase_bias": ve_phase_bias,
                "anchor_sig": ve_anchor_sig,
                "conv": ve_conv,
                "slow": ve_slow,
                "score": ve_score,
            }

        hy_depth = state.order_depths.get(self.HYDRO)
        if hy_depth is not None:
            hy_mid = self._mid(hy_depth)
            if hy_mid is not None:
                hy_pos = int(state.position.get(self.HYDRO, 0))
                hy_ret, hy_open_avg = self._update_feature_store(store, self.HYDRO, hy_mid, hy_pos, t)
                hy_regime = self._hydro_regime(hy_open_avg)
                hy_cp = self._cp_score(state.market_trades.get(self.HYDRO, []), self.HY_CP_BASE, scale=42.0, cap=2.6)
                hy_pair = self._pair_score(
                    state.market_trades.get(self.HYDRO, []),
                    self.HY_PAIR_RULES,
                    float(store["pair"].get(self.HYDRO, 0.0)),
                    decay=0.58,
                    scale=8.0,
                    cap=2.8,
                )
                store["pair"][self.HYDRO] = hy_pair
                hy_imb = self._imb(hy_depth)
                hy_micro = self._micro(hy_depth, hy_mid)
                hy_anchor_sig = max(-2.0, min(2.0, (self.ANCHORS[self.HYDRO] - hy_mid) / 15.0))
                ve_push = 0.0
                active_scale = 1.0
                if ve_feature is not None:
                    main_sign = ve_feature["phase_bias"] + 0.55 * ve_feature["conv"]
                    ve_push = 0.28 * main_sign if hy_anchor_sig * main_sign >= 0 or hy_pair * main_sign >= 0 else -0.10 * abs(main_sign)
                    if abs(main_sign) >= 0.45 and hy_anchor_sig * main_sign < -0.10 and hy_pair * main_sign < -0.05:
                        active_scale = 0.58
                hy_drive = 0.84 * hy_anchor_sig + 0.62 * hy_pair + 0.36 * hy_cp + 0.54 * hy_imb - 0.05 * hy_ret + 0.10 * hy_regime + ve_push
                hy_conv, hy_slow = self._update_flow(store, self.HYDRO, hy_drive, conv_decay=0.76, slow_decay=0.95)
                hy_score = active_scale * (
                    1.08 * hy_anchor_sig
                    + 0.80 * hy_pair
                    + 0.34 * hy_cp
                    + 0.56 * hy_imb
                    - 0.06 * hy_ret
                    + 0.22 * hy_conv
                    + 0.10 * hy_slow
                    + 0.22 * ve_push
                )
                hy_fair = hy_mid + 2.20 * hy_anchor_sig + 0.95 * hy_pair + 0.42 * hy_cp + 0.84 * hy_imb + 0.18 * hy_micro + 0.15 * ve_push
                hy_target = self._target_from_score(hy_score, self.HY_CONF["clip"], self.HY_CONF["score_scale"])
                hy_conf = abs(hy_score) + 0.30 * max(0.0, hy_imb) + 0.30 * abs(hy_pair)
                maker = self.HY_CONF["maker"] + (0.40 if active_scale < 0.8 else 0.0)
                cross = self.HY_CONF["cross"] + (0.18 if active_scale < 0.8 else 0.0)
                result[self.HYDRO] = self._compress(
                    self._execute_intent(
                        self.HYDRO,
                        hy_depth,
                        hy_pos,
                        hy_fair,
                        hy_target,
                        unit=self.HY_CONF["unit"],
                        maker=maker,
                        cross=cross,
                        confidence=hy_conf,
                        core_gate=self.HY_CONF["core_gate"],
                        core_frac=self.HY_CONF["core_frac"],
                        core_cap=self.HY_CONF["core_cap"],
                        direct_edge=self.HY_CONF["direct_edge"],
                    )
                )

        if ve_feature is not None:
            opt_cp = self._cp_score(state.market_trades.get("VEV_4000", []), self.OPT4000_CP_BASE, scale=18.0, cap=3.0)
            opt_pair = self._pair_score(
                state.market_trades.get("VEV_4000", []),
                self.OPT_PAIR_RULES,
                float(store["pair"].get("VEV_4000", 0.0)),
                decay=0.60,
                scale=5.0,
                cap=3.0,
            )
            store["pair"]["VEV_4000"] = opt_pair
            for symbol in self.OPTS:
                depth = state.order_depths.get(symbol)
                if depth is None:
                    continue
                mid = self._mid(depth)
                if mid is None:
                    continue
                strike = int(symbol.split("_", 1)[1])
                params = self.OPT_CONF[symbol]
                pos = int(state.position.get(symbol, 0))
                intrinsic_fair = self._intrinsic_fair(ve_feature["mid"], strike, params["carry"])
                cp_component = params["cp_fair"] * opt_cp
                pair_component = params["pair_fair"] * opt_pair
                fair = (
                    intrinsic_fair
                    + params["phase_fair"] * ve_feature["phase_bias"]
                    + params["conv_fair"] * ve_feature["conv"]
                    + params["slow_fair"] * ve_feature["slow"]
                    + params["ret_fair"] * ve_feature["ret"]
                    + cp_component
                    + pair_component
                )
                edge_sig = max(-2.5, min(2.5, (fair - mid) / (5.5 if symbol == "VEV_5000" else 7.0)))
                phase_weight = 1.00 if symbol == "VEV_4000" else (1.08 if symbol == "VEV_4500" else 1.22)
                option_score = (
                    phase_weight * ve_feature["phase_bias"]
                    + 0.95 * ve_feature["conv"]
                    + 0.42 * ve_feature["slow"]
                    + edge_sig
                    + (0.34 * opt_cp if symbol == "VEV_4000" else 0.0)
                    + (0.28 * opt_pair if symbol == "VEV_4000" else 0.0)
                )
                state_strength = abs(ve_feature["phase_bias"] + 0.75 * ve_feature["conv"] + 0.25 * ve_feature["slow"])
                if symbol == "VEV_5000":
                    if abs(ve_feature["regime"]) < 0.5 or state_strength < 0.95 or phase == "80k_to_close":
                        option_score *= 0.35
                        fair = 0.65 * fair + 0.35 * intrinsic_fair
                elif symbol == "VEV_4500":
                    if state_strength < 0.60:
                        option_score *= 0.65
                target = self._target_from_score(option_score, params["clip"], params["score_scale"])
                confidence = abs(option_score) + 0.35 * abs(edge_sig)
                result[symbol] = self._compress(
                    self._execute_intent(
                        symbol,
                        depth,
                        pos,
                        fair,
                        target,
                        unit=params["unit"],
                        maker=params["maker"],
                        cross=params["cross"],
                        confidence=confidence,
                        core_gate=params["core_gate"],
                        core_frac=params["core_frac"],
                        core_cap=params["core_cap"],
                        direct_edge=params["direct_edge"],
                    )
                )

        store["last_t"] = t
        return result, 0, self._dump(store)
