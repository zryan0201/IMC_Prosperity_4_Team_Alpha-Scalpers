import sys
from pathlib import Path

MODEL_ROOT = Path(__file__).resolve().parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from datamodel import Order, TradingState
from trader_veopt_hydro_model_g1_fill_ve_hydro_long4000 import logger
from trader_veopt_hydro_model_g1_walkforward_day01 import Trader as BaseTrader


class Trader(BaseTrader):
    """Ablation variant: remove VEV_4000 fair residual by treating option mid as fair."""

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)

        hydro_depth = state.order_depths.get(self.HYDRO)
        ve_depth = state.order_depths.get(self.VE)
        opt_depth = state.order_depths.get(self.VEV_4000)

        hydro_mid = self._mid_price(hydro_depth)
        ve_mid = self._mid_price(ve_depth)
        opt_mid = self._mid_price(opt_depth)

        if hydro_mid is not None and store.get("hm") is not None:
            hydro_ret = hydro_mid - float(store.get("hm", hydro_mid))
            store["hr"] = (1.0 - self.RET_ALPHA) * float(store.get("hr", 0.0)) + self.RET_ALPHA * hydro_ret
        if ve_mid is not None and store.get("vm") is not None:
            ve_ret = ve_mid - float(store.get("vm", ve_mid))
            store["vr"] = (1.0 - self.RET_ALPHA) * float(store.get("vr", 0.0)) + self.RET_ALPHA * ve_ret

        hydro_imb = self._weighted_imbalance(hydro_depth)
        ve_imb = self._weighted_imbalance(ve_depth)
        hydro_fair = self._cash_fair(self.HYDRO, hydro_mid, hydro_imb, float(store.get("hr", 0.0)))
        ve_fair = self._cash_fair(self.VE, ve_mid, ve_imb, float(store.get("vr", 0.0)))
        ve_micro = self._top_level_micro_dev(ve_depth, ve_mid) if ve_mid is not None else 0.0
        ve_imb_l1 = self._top_level_imbalance(ve_depth)
        ve_imb_l3 = self._top3_imbalance(ve_depth)
        ve_trade_imb, ve_trade_count, ve_trade_volume = self._trade_imbalance_now(state.market_trades.get(self.VE, []), ve_depth)
        ve_state_score, ve_state = self._ve_state_score(ve_mid, ve_micro, ve_imb_l1, ve_imb_l3, float(store.get("vr", 0.0)), ve_trade_imb)

        start_tte_days = self._start_tte_days(store)
        t_now = max(0.0001, (start_tte_days - state.timestamp / 1_000_000.0) / 365.0)

        sigma_obs: list[float] = []
        if ve_mid is not None:
            prev_sigma = float(store.get("sv", self.STATIC_SIGMA))
            for strike in self.OPTION_STRIP:
                symbol = f"VEV_{strike}"
                depth = state.order_depths.get(symbol)
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                raw_iv = self._implied_vol(mid, ve_mid, strike, t_now, prev_sigma)
                base_iv = raw_iv - self.STRIKE_SIGMA_OFFSET.get(strike, 0.0)
                if 0.10 <= base_iv <= 0.60:
                    sigma_obs.append(base_iv)
        obs_sigma = float(store.get("sv", self.STATIC_SIGMA))
        if sigma_obs:
            sigma_obs.sort()
            obs_sigma = sigma_obs[len(sigma_obs) // 2]
        sigma_base = self._clamp(
            (1.0 - self.SIGMA_ALPHA) * float(store.get("sv", self.STATIC_SIGMA)) + self.SIGMA_ALPHA * obs_sigma,
            0.12,
            0.60,
        )
        store["sv"] = sigma_base

        fair_4000 = None
        delta_4000 = 0.0
        if ve_mid is not None:
            raw_4000 = self._bs_call(ve_mid, 4000, t_now, sigma_base)
            if opt_mid is not None:
                bias = (1.0 - self.BIAS_ALPHA) * float(store.get("b4", 0.0)) + self.BIAS_ALPHA * (opt_mid - raw_4000)
                store["b4"] = self._clamp(bias, -8.0, 8.0)
            fair_4000 = opt_mid if opt_mid is not None else raw_4000
            delta_4000 = self._bs_delta(ve_mid, 4000, t_now, sigma_base)

        shrink = self._shrink_factor(state.timestamp)
        delta_limit = self.DELTA_LIMIT * (0.70 + 0.30 * shrink)
        tte_bucket = self._tte_bucket(start_tte_days, state.timestamp)

        result: dict[str, list[Order]] = {symbol: [] for symbol in self.ALL_PRODUCTS}

        hydro_position = int(state.position.get(self.HYDRO, 0))
        hydro_orders: list[Order] = []
        hydro_model_score = 0.0
        hydro_model_raw = 0.0
        hydro_model_persist = 0
        if hydro_depth is not None and hydro_mid is not None:
            hydro_micro = self._top_level_micro_dev(hydro_depth, hydro_mid)
            hydro_imb_l1 = self._top_level_imbalance(hydro_depth)
            hydro_imb_l3 = self._top3_imbalance(hydro_depth)
            hydro_anchor_dev = hydro_mid - self.ANCHORS[self.HYDRO]
            hydro_anchor_abs = abs(hydro_anchor_dev)
            hydro_favored_side = self._sign(-hydro_anchor_dev)
            if hydro_anchor_abs >= 65.0:
                hydro_regime = 3
            elif hydro_anchor_abs >= 49.0:
                hydro_regime = 2
            elif hydro_anchor_abs >= 35.0:
                hydro_regime = 1
            else:
                hydro_regime = 0
            hydro_fair = hydro_mid + self.HYDRO_FAIR_PULL * (self.ANCHORS[self.HYDRO] - hydro_mid) + self.HYDRO_MICRO_COEF * hydro_micro + 0.15 * hydro_imb_l1
            hydro_model_raw, hydro_model_score, hydro_model_persist, hydro_ret_boost = self._hydro_model_signal(
                store, hydro_micro, hydro_imb_l1, hydro_imb_l3, hydro_anchor_dev
            )

            buy_mult = 1.0
            sell_mult = 1.0
            buy_edge = self.CASH_QUOTE_EDGE[self.HYDRO]
            sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO]

            if hydro_anchor_dev <= -self.HYDRO_SKEW_THRESHOLD:
                buy_mult, sell_mult = 1.40, 0.66
                buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] - 0.55, self.CASH_QUOTE_EDGE[self.HYDRO] + 0.55
                if hydro_micro > 0:
                    buy_mult, sell_mult = 1.62, 0.46
                    buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] - 0.85, self.CASH_QUOTE_EDGE[self.HYDRO] + 0.85
            elif hydro_anchor_dev >= self.HYDRO_SKEW_THRESHOLD:
                buy_mult, sell_mult = 0.66, 1.40
                buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] + 0.55, self.CASH_QUOTE_EDGE[self.HYDRO] - 0.55
                if hydro_micro < 0:
                    buy_mult, sell_mult = 0.46, 1.62
                    buy_edge, sell_edge = self.CASH_QUOTE_EDGE[self.HYDRO] + 0.85, self.CASH_QUOTE_EDGE[self.HYDRO] - 0.85

            model_side = self._sign(hydro_model_score)
            side_votes = 0
            if model_side != 0 and model_side == self._sign(-hydro_anchor_dev):
                side_votes += 1
            if model_side != 0 and model_side == self._sign(hydro_micro + 0.20 * hydro_imb_l1):
                side_votes += 1
            if model_side != 0 and model_side == self._sign(float(store.get("hr", 0.0))):
                side_votes += 1
            alignment = 0.55 + 0.18 * side_votes
            model_bias = self._clamp(abs(hydro_model_score) - 0.55, 0.0, 2.1)
            model_conf = self._clamp(model_bias * alignment * (1.0 + 0.08 * hydro_model_persist), 0.0, 2.6)
            broad_carry_state = hydro_regime >= 2 and hydro_favored_side != 0 and model_side == hydro_favored_side

            if model_side > 0:
                buy_mult *= 1.0 + 0.14 * model_conf + 0.03 * hydro_model_persist
                sell_mult *= max(0.18, 1.0 - 0.14 * model_conf - 0.05 * hydro_model_persist)
                buy_edge -= min(0.95, 0.22 * model_conf + 0.04 * hydro_model_persist)
                sell_edge += min(1.20, 0.26 * model_conf + 0.08 * hydro_model_persist)
                if broad_carry_state:
                    buy_mult *= 1.10 if hydro_regime == 2 else 1.18
                    sell_mult *= 0.72 if hydro_regime == 2 else 0.60
                    buy_edge -= 0.20 if hydro_regime == 2 else 0.35
                    sell_edge += 0.35 if hydro_regime == 2 else 0.55
            elif model_side < 0:
                sell_mult *= 1.0 + 0.14 * model_conf + 0.03 * hydro_model_persist
                buy_mult *= max(0.18, 1.0 - 0.14 * model_conf - 0.05 * hydro_model_persist)
                sell_edge -= min(0.95, 0.22 * model_conf + 0.04 * hydro_model_persist)
                buy_edge += min(1.20, 0.26 * model_conf + 0.08 * hydro_model_persist)
                if broad_carry_state:
                    sell_mult *= 1.10 if hydro_regime == 2 else 1.18
                    buy_mult *= 0.72 if hydro_regime == 2 else 0.60
                    sell_edge -= 0.20 if hydro_regime == 2 else 0.35
                    buy_edge += 0.35 if hydro_regime == 2 else 0.55

            hydro_force_fill = broad_carry_state and (model_conf >= 0.95 or hydro_model_persist >= 2)
            hydro_base_size = max(6, int(round(self.CASH_BASE_SIZE[self.HYDRO] * shrink * (1.0 + 0.05 * model_conf + 0.02 * hydro_model_persist + [0.00, 0.03, 0.14, 0.24][hydro_regime]))))
            target_anchor_coef = [7.2, 7.75, 10.20, 11.80][hydro_regime]
            target_score_coef = [6.8, 7.75, 11.10, 13.00][hydro_regime]
            if broad_carry_state:
                target_anchor_coef += 0.35 if hydro_regime == 2 else 0.65
                target_score_coef += 0.55 if hydro_regime == 2 else 0.85
            if hydro_force_fill:
                target_anchor_coef += 0.45 if hydro_regime == 2 else 0.95
                target_score_coef += 0.65 if hydro_regime == 2 else 1.30
                hydro_base_size = int(round(hydro_base_size * (1.15 if hydro_regime == 2 else 1.25)))
                if model_side > 0:
                    buy_mult *= 1.08 if hydro_regime == 2 else 1.14
                    sell_mult *= 0.92 if hydro_regime == 2 else 0.86
                elif model_side < 0:
                    sell_mult *= 1.08 if hydro_regime == 2 else 1.14
                    buy_mult *= 0.92 if hydro_regime == 2 else 0.86
            hydro_target_cap = min(
                self.POSITION_LIMITS[self.HYDRO],
                112 + [0, 10, 36, 62][hydro_regime] + int(round(3.0 * hydro_model_persist + 8.0 * max(0.0, model_conf - 0.9))),
            )
            if hydro_force_fill:
                hydro_target_cap = min(
                    self.POSITION_LIMITS[self.HYDRO],
                    hydro_target_cap + (24 if hydro_regime == 2 else 48) + int(round(10.0 * max(0.0, model_conf - 0.8))),
                )
                if hydro_regime == 3 and model_conf >= 1.05:
                    hydro_target_cap = self.POSITION_LIMITS[self.HYDRO]
            hydro_target = self._round_target(
                (hydro_fair - hydro_mid) * (target_anchor_coef + 0.20 * model_conf) * shrink
                + target_score_coef * hydro_model_score * alignment * shrink,
                hydro_target_cap,
            )
            hydro_band_live = min(self.POSITION_LIMITS[self.HYDRO] + 30, self.HYDRO_INVENTORY_BAND + [0, 8, 14, 20][hydro_regime] + int(round(6.0 * hydro_model_persist + 8.0 * max(0.0, model_conf - 1.0))))
            if hydro_position > hydro_target + hydro_band_live:
                buy_mult = 0.0
                sell_mult = max(sell_mult, 1.3)
            elif hydro_position < hydro_target - hydro_band_live:
                sell_mult = 0.0
                buy_mult = max(buy_mult, 1.3)

            if hydro_force_fill and abs(hydro_target - hydro_position) >= max(16, hydro_target_cap // 6):
                crossed_hydro, hydro_position, _, _ = self._cross_toward_target(
                    self.HYDRO,
                    hydro_depth,
                    hydro_position,
                    hydro_target,
                    hydro_fair,
                    max_step=max(10, int(round(self.HYDRO_FILL_CROSS_STEP.get(hydro_regime, 14) * shrink))),
                    cross_edge=self.HYDRO_FILL_CROSS_EDGE.get(hydro_regime, 4.8) + 0.6 * max(0.0, model_conf - 0.9),
                )
                hydro_orders.extend(crossed_hydro)

            passive, _, _ = self._passive_quotes(
                self.HYDRO,
                hydro_depth,
                hydro_position,
                hydro_target,
                hydro_fair - buy_edge,
                hydro_fair + sell_edge,
                hydro_base_size,
                enable_bid=buy_mult > 0.0,
                enable_ask=sell_mult > 0.0,
            )

            if passive:
                scaled: list[Order] = []
                for order in passive:
                    if order.quantity > 0:
                        qty = min(self._allowable_buy(self.HYDRO, hydro_position), int(round(order.quantity * buy_mult)))
                        if qty > 0:
                            scaled.append(Order(order.symbol, order.price, qty))
                    else:
                        qty = min(self._allowable_sell(self.HYDRO, hydro_position), int(round((-order.quantity) * sell_mult)))
                        if qty > 0:
                            scaled.append(Order(order.symbol, order.price, -qty))
                hydro_orders.extend(scaled)
        result[self.HYDRO] = self._compress_orders(hydro_orders)

        opt_position = int(state.position.get(self.VEV_4000, 0))
        net_option_delta = opt_position * delta_4000
        current_net_delta = float(state.position.get(self.VE, 0)) + net_option_delta
        option_edge_signal = 0.0
        ve_cash_bias_mult = 1.0

        opt_orders: list[Order] = []
        if opt_depth is not None and opt_mid is not None and fair_4000 is not None:
            spread_4000 = self._spread(opt_depth)
            spread_bucket = self._spread_bucket(spread_4000)
            option_edge_signal = self._option_state_edge(tte_bucket, ve_state, spread_bucket)
            option_budget_mult = self._option_budget_multiplier(option_edge_signal)
            ve_cash_bias_mult = self._ve_cash_bias_multiplier(option_edge_signal)
            delta_limit_live = delta_limit * (1.0 + 0.18 * (option_budget_mult - 1.0))
            opt_cap = max(20, int(round(self.OPTION4000_SOFT_CAP * shrink * option_budget_mult)))
            option_long_signal = (fair_4000 - opt_mid) + 2.4 * option_edge_signal + 0.35 * max(0.0, ve_state_score) + 0.18 * max(0.0, float(store.get("vr", 0.0)))
            if ve_state == "strong_up":
                option_long_signal += 0.25
            elif ve_state == "strong_down":
                option_long_signal -= 0.15

            desired_opt_target = 0
            if option_long_signal >= self.OPTION4000_LONG_FULL_SIGNAL:
                desired_opt_target = opt_cap
            elif option_long_signal >= self.OPTION4000_LONG_ADD_SIGNAL:
                desired_opt_target = int(round(0.55 * opt_cap))
            elif option_long_signal < self.OPTION4000_NEGATIVE_CUTOFF:
                desired_opt_target = 0
            if state.timestamp >= 92000:
                desired_opt_target = min(desired_opt_target, int(round(self.OPTION4000_LATE_TARGET_FRAC * opt_cap)))

            delta_pressure = self._clamp(current_net_delta / max(1.0, delta_limit_live), -1.0, 1.0)
            inv_pressure = self._clamp(opt_position / max(1.0, float(opt_cap)), -1.5, 1.5)
            ve_state_dir = 1.0 if ve_state == "strong_up" else -1.0 if ve_state == "strong_down" else 0.0
            center = fair_4000 - 2.8 * inv_pressure - 3.5 * delta_pressure + 0.45 * ve_state_dir
            edge = self.OPTION4000_EDGE + 0.10 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
            if option_edge_signal > 0.20:
                edge = max(4.5, edge - 0.30)
            elif option_edge_signal < -0.10:
                edge += 0.35

            buy_ref = center - edge
            sell_ref = center + edge
            base_size = max(6, int(round(self.OPTION4000_BASE_SIZE * shrink * option_budget_mult)))

            buy_room_delta = max(0, int((delta_limit_live - current_net_delta) / max(0.05, delta_4000)))
            sell_room_delta = max(0, int((delta_limit_live + current_net_delta) / max(0.05, delta_4000)))

            if desired_opt_target > opt_position and option_long_signal >= self.OPTION4000_LONG_ADD_SIGNAL:
                cross_edge = 2.4 + 0.10 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
                crossed, opt_position_after, bought, sold = self._cross_toward_target(
                    self.VEV_4000,
                    opt_depth,
                    opt_position,
                    desired_opt_target,
                    fair_4000,
                    max_step=max(10, int(round(1.4 * base_size))),
                    cross_edge=cross_edge,
                )
                if crossed:
                    opt_orders.extend(crossed)
                    opt_position = opt_position_after
                    current_net_delta += (bought - sold) * delta_4000
                    buy_room_delta = max(0, int((delta_limit_live - current_net_delta) / max(0.05, delta_4000)))
                    sell_room_delta = max(0, int((delta_limit_live + current_net_delta) / max(0.05, delta_4000)))

            enable_bid = spread_4000 >= self.OPTION4000_MIN_SPREAD and opt_position < opt_cap and current_net_delta < delta_limit_live - 5.0 and option_long_signal > self.OPTION4000_NEGATIVE_CUTOFF
            enable_ask = spread_4000 >= self.OPTION4000_MIN_SPREAD and opt_position > 0 and current_net_delta > -delta_limit_live + 5.0
            if desired_opt_target >= max(20, opt_cap // 2) and opt_position < desired_opt_target - max(12, base_size):
                enable_ask = False
            if option_long_signal <= self.OPTION4000_NEGATIVE_CUTOFF:
                enable_bid = False

            passive, _, _ = self._passive_quotes(
                self.VEV_4000,
                opt_depth,
                opt_position,
                desired_opt_target,
                buy_ref,
                sell_ref,
                base_size,
                enable_bid=enable_bid,
                enable_ask=enable_ask,
            )

            used_buy = 0
            used_sell = 0
            filtered: list[Order] = []
            for order in passive:
                if order.quantity > 0:
                    qty_cap = min(self._allowable_buy(self.VEV_4000, opt_position), buy_room_delta - used_buy, opt_cap - opt_position)
                    qty = min(order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, qty))
                        used_buy += qty
                else:
                    qty_cap = min(self._allowable_sell(self.VEV_4000, opt_position), sell_room_delta - used_sell, max(0, opt_position))
                    qty = min(-order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, -qty))
                        used_sell += qty
            opt_orders.extend(filtered)

            if state.timestamp >= 95000 and abs(opt_position - desired_opt_target) > max(8, opt_cap // 5):
                cross_edge = 2.6 + 0.12 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
                if option_long_signal < self.OPTION4000_NEGATIVE_CUTOFF:
                    cross_edge += 0.25
                crossed, opt_position_after, bought, sold = self._cross_toward_target(
                    self.VEV_4000,
                    opt_depth,
                    opt_position,
                    desired_opt_target,
                    fair_4000,
                    max_step=max(6, base_size),
                    cross_edge=cross_edge,
                )
                if crossed:
                    opt_orders = crossed + opt_orders
                    opt_position = opt_position_after
                    current_net_delta += (bought - sold) * delta_4000
        result[self.VEV_4000] = self._compress_orders(opt_orders)

        projected_opt_position = opt_position
        if result[self.VEV_4000]:
            for order in result[self.VEV_4000]:
                projected_opt_position += int(order.quantity)
        projected_option_delta = projected_opt_position * delta_4000

        ve_position = int(state.position.get(self.VE, 0))
        ve_strong_alpha = abs(ve_micro) >= 1.0 and abs(ve_imb_l1) >= 0.35 and self._sign(ve_micro) == self._sign(ve_imb_l1)
        ve_force_fill = ve_state != "mixed" and (abs(ve_state_score) >= 0.28 or ve_strong_alpha)
        ve_alpha_target = 0
        if ve_mid is not None:
            ve_target_coef = self.CASH_TARGET_COEF[self.VE]
            ve_target_cap_live = int(round(self.CASH_TARGET_CAP[self.VE] * shrink * ve_cash_bias_mult))
            if ve_force_fill:
                ve_target_coef = max(ve_target_coef, self.VE_STRONG_TARGET_COEF)
                ve_target_cap_live = max(ve_target_cap_live, int(round(self.VE_STRONG_TARGET_CAP * shrink * ve_cash_bias_mult)))
                if ve_strong_alpha:
                    ve_target_coef *= 1.12
                    ve_target_cap_live = max(ve_target_cap_live, int(round(min(self.POSITION_LIMITS[self.VE], self.VE_STRONG_TARGET_CAP + 35) * shrink * ve_cash_bias_mult)))
            if abs(ve_state_score) >= 0.55:
                ve_target_cap_live = max(ve_target_cap_live, int(round(min(self.POSITION_LIMITS[self.VE], 180) * shrink * ve_cash_bias_mult)))
            ve_alpha_target = self._round_target(
                (ve_fair - ve_mid) * ve_target_coef * shrink * ve_cash_bias_mult,
                min(self.POSITION_LIMITS[self.VE], ve_target_cap_live),
            )
        ve_target = int(self._clamp(ve_alpha_target - self.VE_FILL_HEDGE_WEIGHT * projected_option_delta, -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE]))

        ve_orders: list[Order] = []
        if ve_depth is not None and ve_mid is not None:
            ve_buy_mult = 1.0
            ve_sell_mult = 1.0
            ve_buy_edge = self.CASH_QUOTE_EDGE[self.VE]
            ve_sell_edge = self.CASH_QUOTE_EDGE[self.VE]
            ve_strong = ve_strong_alpha

            if ve_state == "strong_up":
                ve_buy_mult, ve_sell_mult = 1.20, 0.88
                ve_buy_edge, ve_sell_edge = 1.05, 1.55
                if ve_strong and ve_micro > 0:
                    ve_buy_mult, ve_sell_mult = 1.42, 0.72
                    ve_buy_edge, ve_sell_edge = 0.90, 1.70
            elif ve_state == "strong_down":
                ve_buy_mult, ve_sell_mult = 0.88, 1.20
                ve_buy_edge, ve_sell_edge = 1.55, 1.05
                if ve_strong and ve_micro < 0:
                    ve_buy_mult, ve_sell_mult = 0.72, 1.42
                    ve_buy_edge, ve_sell_edge = 1.70, 0.90

            if option_edge_signal > 0.20:
                ve_buy_mult *= 0.92
                ve_sell_mult *= 0.92

            if ve_force_fill:
                if ve_target > ve_position:
                    ve_buy_mult *= 1.18 if ve_state == "strong_up" else 1.10
                    ve_sell_mult *= 0.84
                    ve_buy_edge = max(0.85, ve_buy_edge - 0.10)
                elif ve_target < ve_position:
                    ve_sell_mult *= 1.18 if ve_state == "strong_down" else 1.10
                    ve_buy_mult *= 0.84
                    ve_sell_edge = max(0.85, ve_sell_edge - 0.10)

            if abs(ve_position - ve_target) >= 14 or state.timestamp >= 90000:
                ve_cross_step = 22
                ve_cross_edge = self.CASH_CROSS_EDGE[self.VE]
                if ve_force_fill:
                    ve_cross_step = 34 if ve_strong else 28
                    ve_cross_edge = max(0.75, self.CASH_CROSS_EDGE[self.VE] - 0.10)
                crossed, ve_position, _, _ = self._cross_toward_target(
                    self.VE,
                    ve_depth,
                    ve_position,
                    ve_target,
                    ve_fair,
                    max_step=max(10, int(round(ve_cross_step * shrink))),
                    cross_edge=ve_cross_edge,
                )
                ve_orders.extend(crossed)
            passive, _, _ = self._passive_quotes(
                self.VE,
                ve_depth,
                ve_position,
                ve_target,
                ve_fair - ve_buy_edge,
                ve_fair + ve_sell_edge,
                max(8, int(round(self.CASH_BASE_SIZE[self.VE] * shrink * (1.25 if ve_force_fill else 1.0)))),
            )
            if passive:
                scaled_ve: list[Order] = []
                for order in passive:
                    if order.quantity > 0:
                        qty = min(self._allowable_buy(self.VE, ve_position), int(round(order.quantity * ve_buy_mult)))
                        if qty > 0:
                            scaled_ve.append(Order(order.symbol, order.price, qty))
                    else:
                        qty = min(self._allowable_sell(self.VE, ve_position), int(round((-order.quantity) * ve_sell_mult)))
                        if qty > 0:
                            scaled_ve.append(Order(order.symbol, order.price, -qty))
                ve_orders.extend(scaled_ve)
        result[self.VE] = self._compress_orders(ve_orders)

        store["t"] = int(state.timestamp)
        if hydro_mid is not None:
            store["hm"] = round(hydro_mid, 4)
        if ve_mid is not None:
            store["vm"] = round(ve_mid, 4)

        trader_data = self._save_store(store)
        conversions = 0

        logger.print(
            f"sig={sigma_base:.4f} hydro_s={hydro_model_score:.3f} hydro_raw={hydro_model_raw:.3f} hydro_p={hydro_model_persist} "
            f"ve_mid={ve_mid if ve_mid is not None else 'na'} ve_fair={ve_fair:.2f} "
            f"ve_state={ve_state} ve_score={ve_state_score:.3f} opt_sig={option_edge_signal:.3f} "
            f"ve_tgt={ve_target} v4000_fair={round(fair_4000, 2) if fair_4000 is not None else 'na'} "
            f"delta={projected_option_delta + ve_position:.1f} shrink={shrink:.2f}"
        )
        logger.flush(state, result, conversions, trader_data)
        return result, conversions, trader_data
