import json
import math
from typing import Any, Optional
try:
    from datamodel import Order, OrderDepth, ProsperityEncoder, TradingState
except ImportError:
    from prosperity3bt.datamodel import Order, OrderDepth, ProsperityEncoder, TradingState

class Logger:

    def __init__(self) -> None:
        self.logs = ''
        self.max_log_length = 3750

    def print(self, *objects: Any, sep: str=' ', end: str='\n') -> None:
        self.logs += sep.join(map(str, objects)) + end

    def flush(self, state: TradingState, orders: dict[str, list[Order]], conversions: int, trader_data: str) -> None:
        base_length = len(self.to_json([self.compress_state(state, ''), self.compress_orders(orders), conversions, '', '']))
        max_item_length = max(0, (self.max_log_length - base_length) // 3)
        print(self.to_json([self.compress_state(state, self.truncate(state.traderData, max_item_length)), self.compress_orders(orders), conversions, self.truncate(trader_data, max_item_length), self.truncate(self.logs, max_item_length)]))
        self.logs = ''

    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        return [state.timestamp, trader_data, self.compress_listings(state.listings), self.compress_order_depths(state.order_depths), self.compress_trades(state.own_trades), self.compress_trades(state.market_trades), state.position, self.compress_observations(state.observations)]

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
            conversion_observations[product] = [observation.bidPrice, observation.askPrice, observation.transportFees, observation.exportTariff, observation.importTariff, observation.sugarPrice, observation.sunlightIndex]
        return [observations.plainValueObservations, conversion_observations]

    def compress_orders(self, orders: dict[str, list[Order]]) -> list[list[Any]]:
        compressed: list[list[Any]] = []
        for arr in orders.values():
            for order in arr:
                compressed.append([order.symbol, order.price, order.quantity])
        return compressed

    def to_json(self, value: Any) -> str:
        return json.dumps(value, cls=ProsperityEncoder, separators=(',', ':'))

    def truncate(self, value: str, max_length: int) -> str:
        if len(value) <= max_length:
            return value
        if max_length <= 3:
            return value[:max_length]
        return value[:max_length - 3] + '...'
logger = Logger()

class Trader:
    HYDRO = 'HYDROGEL_PACK'
    VE = 'VELVETFRUIT_EXTRACT'
    ACTIVE_STRIKES = []
    EXTRA_STRIKES = [4000, 4500, 5000, 5100, 5200, 5300, 5400, 5500, 6000, 6500]
    ALL_STRIKES = EXTRA_STRIKES.copy()
    OPTION_PRIORITY = []
    RESPONSIVE_STRIKES: set[int] = set()
    STICKY_STRIKES: set[int] = set()
    POSITION_LIMITS = {HYDRO: 200, VE: 200, 'VEV_4000': 300, 'VEV_4500': 0, 'VEV_5000': 0, 'VEV_5100': 0, 'VEV_5200': 0, 'VEV_5300': 0, 'VEV_5400': 0, 'VEV_5500': 0, 'VEV_6000': 0, 'VEV_6500': 0}
    HYDRO_SIMPLE_ANCHOR = 9991.0
    HYDRO_SIMPLE_EMA_ALPHA = 0.18
    HYDRO_SIMPLE_TAKE_EDGE = 2.0
    HYDRO_SIMPLE_QUOTE_EDGE = 3.0
    HYDRO_SIMPLE_PASSIVE_SIZE = 24
    HYDRO_TREND_TAKE_EDGE = 2.6
    HYDRO_TREND_QUOTE_EDGE = 4.2
    HYDRO_TREND_PASSIVE_SIZE = 18
    HYDRO_TREND_SIGNAL_COEF_RET = 0.95
    HYDRO_TREND_SIGNAL_COEF_IMB = 2.8
    HYDRO_TREND_SIGNAL_COEF_GAP = 0.18
    HYDRO_TREND_FAIR_SHIFT = 1.6
    HYDRO_TREND_STRONG = 1.25
    HYDRO_CONFIRM_RET = 0.95
    HYDRO_CONFIRM_SOFT = 0.3
    HYDRO_CONFIRM_HARD = 0.72
    HYDRO_CONFIRM_SIZE_CUT = 0.78
    HYDRO_CONFIRM_QUOTE_ADD = 1.1
    HYDRO_UNCONFIRM_RET = 0.85
    HYDRO_UNCONFIRM_GAP = 0.12
    HYDRO_UNCONFIRM_QUOTE_CUT = 0.45
    HYDRO_UNCONFIRM_CHASE_SIZE_CUT = 0.45
    HYDRO_UNCONFIRM_REVERT_SIZE_BOOST = 1.2
    VE_CONFIRM_RET = 0.8
    VE_CONFIRM_SOFT = 0.08
    VE_CONFIRM_HARD = 0.18
    VE_CONFIRM_QUOTE_ADD = 0.45
    VE_CONFIRM_SIZE_CUT = 0.32
    VE_CONFIRM_CROSS_EDGE = 0.55
    VE_CONFIRM_CROSS_STEP_CUT = 0.4
    VE_UNCONFIRM_RET = 0.75
    VE_UNCONFIRM_IMB = 0.03
    VE_UNCONFIRM_QUOTE_CUT = 0.22
    VE_UNCONFIRM_CHASE_SIZE_CUT = 0.32
    VE_UNCONFIRM_REVERT_SIZE_BOOST = 1.1
    VE_UNCONFIRM_CROSS_EDGE = 0.2
    VE_UNCONFIRM_CROSS_STEP_CUT = 0.18
    VE_CONFIRM_TARGET_EXPAND = 1.14
    VE_UNCONFIRM_TARGET_SHRINK = 1.35
    VE_VOL_TARGET_SHRINK = 0.28
    VE_SAME_SIDE_TARGET_SHRINK = 0.65
    VE_CONFIRM_FOLLOW_BOOST = 1.1
    VE_CONFIRM_REVERSE_SHRINK = 0.55
    VE_UNCONFIRM_FOLLOW_SHRINK = 0.42
    VE_UNCONFIRM_REVERT_BOOST = 0.92
    VE_TARGET_SAME_SIDE_SOFT = 0.26
    VE_TARGET_SAME_SIDE_HARD = 0.48
    VE_CONFIRM_UNWIND_BAND = 10
    VE_UNCONFIRM_UNWIND_BAND = 18
    VE_CONFIRM_UNWIND_HARD_BAND = 20
    VE_CONFIRM_RESERVATION_BOOST = 0.1
    VE_UNCONFIRM_RESERVATION_BOOST = 0.18
    VE_TARGET_STATE_BLEND = 0.58
    VE_TARGET_SIGN_FLIP_BLEND = 0.38
    VE_TARGET_EXPAND_BLEND = 0.7
    VE_TARGET_REDUCE_BLEND = 0.22
    VE_TARGET_SWITCH_BUFFER = 8
    OPTION_ALPHA_SHRINK = 0.72
    OPTION_BUFFER_SHRINK = 1.55
    OPTION_BUFFER_HARD_SHRINK = 2.4
    OPTION_BUFFER_POS_SOFT = 0.22
    OPTION_BUFFER_POS_HARD = 0.42
    OPTION_EXTREME_STATE_SHRINK = 1.4
    ANCHORS = {HYDRO: 10000.0, VE: 5250.0}
    STATIC_SIGMA = 0.193
    SIGMA_ALPHA = 0.1
    BIAS_ALPHA = 0.035
    RET_ALPHA = 0.35
    DELTA_LIMIT = 220.0
    OPTION_WARMUP_END = 500
    CASH_ADAPTIVE_ALPHA = {HYDRO: 0.025, VE: 0.04}
    CASH_REGIME_SCALE = {HYDRO: 22.0, VE: 18.0}
    CASH_ADVERSE_DEV = {HYDRO: 14.0, VE: 11.0}
    CASH_ADVERSE_RET = {HYDRO: 1.2, VE: 1.0}
    CASH_ESCAPE_SIZE = {HYDRO: 36, VE: 24}
    HIST_DELTA = {5000: 0.6535, 5100: 0.5773, 5200: 0.4367, 5300: 0.2727, 5400: 0.1289, 5500: 0.0549}
    MICRO_SIGNAL_COEF = {5000: 0.3, 5100: 0.35, 5200: 0.45, 5300: 0.95, 5400: 1.35, 5500: 1.75}
    MICRO_SIGNAL_CAP = {5000: 1.2, 5100: 1.2, 5200: 1.0, 5300: 0.9, 5400: 0.75, 5500: 0.6}
    MICRO_TAKE_ADJUST = {5000: 0.2, 5100: 0.2, 5200: 0.22, 5300: 0.28, 5400: 0.3, 5500: 0.25}
    MICRO_QUOTE_SKEW = {5000: 0.18, 5100: 0.2, 5200: 0.22, 5300: 0.38, 5400: 0.42, 5500: 0.36}
    STRIKE_SIGMA_OFFSET = {5000: 0.0, 5100: 0.0, 5200: 0.0, 5300: 0.0, 5400: 0.0005, 5500: 0.001, 4000: 0.0, 4500: 0.0, 6000: 0.0, 6500: 0.0}
    OPTION_BASE_SIZE = {5000: 0, 5100: 0, 5200: 0, 5300: 0, 5400: 0, 5500: 0}
    OPTION_TARGET_COEF = {5000: 8.0, 5100: 12.0, 5200: 0.0, 5300: 0.0, 5400: 0.0, 5500: 0.0}
    OPTION_TARGET_CAP = {5000: 0, 5100: 0, 5200: 0, 5300: 0, 5400: 0, 5500: 0}
    OPTION_TAKE_EDGE = {5000: 1.6, 5100: 1.2, 5200: 1.1, 5300: 0.9, 5400: 0.95, 5500: 0.75}
    OPTION_PASSIVE_EDGE = {5000: 1.65, 5100: 1.2, 5200: 1.05, 5300: 0.8, 5400: 0.75, 5500: 0.6}
    OPTION_LONG_BONUS = {5000: 0.0, 5100: 0.0, 5200: 0.01, 5300: 0.08, 5400: 0.0, 5500: 0.0}
    BID_FIRST_STRIKES = {5300}
    CASH_BASE_SIZE = {HYDRO: 6, VE: 24}
    CASH_TAKE_EDGE = {HYDRO: 1.6, VE: 1.0}
    CASH_QUOTE_EDGE = {HYDRO: 4.8, VE: 1.5}
    CASH_TARGET_COEF = {HYDRO: 2.2, VE: 6.5}
    CASH_TARGET_CAP = {HYDRO: 28, VE: 100}
    CASH_PULL_COEF = {HYDRO: 0.42, VE: 0.48}
    CASH_PULL_CAP = {HYDRO: 7.5, VE: 8.0}
    CASH_IMBALANCE_COEF = {HYDRO: 0.2, VE: 2.35}
    CASH_RET_COEF = {HYDRO: 0.55, VE: 0.35}
    VE_DISLOC_COEF = 0.0
    VE_DISLOC_CAP = 2.4
    VE_GAP_COEF = 0.32
    VE_DQP_COEF = 0.03
    VE_WING_COEF = 0.0
    VE_IMB_EXTREME_BONUS = 0.85
    VE_FLOW_COEF_POS = 0.95
    VE_FLOW_COEF_NEG = 0.7
    VE_FLOW_CONFIRM_BONUS = 0.4
    VE_TREND_SIGNAL_COEF_RET = 0.55
    VE_TREND_SIGNAL_COEF_FLOW = 1.0
    VE_TREND_SIGNAL_COEF_IMB = 0.75
    VE_TREND_STRONG = 1.05
    VE_TREND_TARGET_COEF = 10.0
    VE_TREND_TARGET_CAP = 36
    VE_TREND_HOLD_BAND = 22
    VE_TARGET_STEP = 20
    HYDRO_GAP_COEF = 0.28
    HYDRO_DQP_COEF = 0.085
    HYDRO_IMB_EXTRA_COEF = 0.55
    HYDRO_FAIR_DEADBAND = 0.6
    HYDRO_CAP_IMB_WEIGHT = 1.2
    HYDRO_CAP_TREND_WEIGHT = 0.9
    HYDRO_CAP_CONFIRM_BONUS = 0.8
    HYDRO_RETREAT_PERSIST_SOFT = 5
    HYDRO_RETREAT_PERSIST_HARD = 8
    HYDRO_RETREAT_STEP = 8
    HYDRO_RETREAT_EDGE = 1.65
    HYDRO_RETREAT_CAP_SOFT = 180
    HYDRO_RETREAT_CAP_HARD = 160
    HYDRO_RETREAT_LATE_TS = 93000
    OPTION_BOOK_IMB_COEF = {5000: 0.1, 5100: 0.12, 5200: 0.16, 5300: 0.22, 5400: 0.18, 5500: 0.16}
    OPTION_BOOK_GAP_COEF = {5000: 0.04, 5100: 0.05, 5200: 0.06, 5300: 0.1, 5400: 0.08, 5500: 0.07}
    OPTION_BOOK_DQP_COEF = {5000: 0.004, 5100: 0.005, 5200: 0.007, 5300: 0.011, 5400: 0.009, 5500: 0.008}
    OPTION_FLOW_WING_PENALTY = {5000: 0.02, 5100: 0.03, 5200: 0.05, 5300: 0.08, 5400: 0.11, 5500: 0.13}
    OPTION_BOOK_ALPHA_CAP = {5000: 0.35, 5100: 0.4, 5200: 0.45, 5300: 0.6, 5400: 0.5, 5500: 0.45}
    OPTION_EXTRA_QUOTE_SKEW = {5000: 0.06, 5100: 0.08, 5200: 0.1, 5300: 0.16, 5400: 0.13, 5500: 0.11}
    OPTION_SURFACE_RV_COEF = {5200: 0.72, 5300: 0.8, 5400: 0.9, 5500: 0.86}
    OPTION_MIN_EDGE = {5200: 1.1, 5300: 1.4, 5400: 1.6, 5500: 1.55}
    OPTION_EDGE_SCALE = {5200: 0.95, 5300: 0.9, 5400: 0.8, 5500: 0.82}
    CENTRAL_SIGMA_STRIKES = (5100, 5200, 5300)
    SIGMA_FIT_STRIKES = (5000, 5100, 5200, 5300)
    VE_RET_HISTORY_LEN = 6
    GRANGER_ACTIVE_STRIKES: set[int] = set()
    GRANGER_COEFS = {5000: [-0.1327, -0.099538, -0.060083, 0.097636, -0.096748], 5100: [-0.292644, 0.02764, -0.128923, 0.043132, -0.039106], 5200: [-0.327789, -0.039778, -0.078294, 0.089165, -0.061189], 5300: [-0.155759, -0.233668, -0.093058, -0.087213, 0.449868]}
    GRANGER_PRICE_CAP = {5000: 0.9, 5100: 0.9, 5200: 1.1, 5300: 1.2}
    GRANGER_SCORE_COEF = {5000: 0.55, 5100: 0.7, 5200: 0.8, 5300: 0.95}
    GRANGER_TAKE_ADJUST = {5000: 0.12, 5100: 0.15, 5200: 0.18, 5300: 0.22}
    GRANGER_QUOTE_SKEW = {5000: 0.1, 5100: 0.12, 5200: 0.15, 5300: 0.18}
    OPTION_RESERVATION_SHIFT = {5200: 0.24, 5300: 0.32, 5400: 0.28, 5500: 0.2}
    OPTION_TOXICITY_QUOTE = {5200: 0.18, 5300: 0.22, 5400: 0.24, 5500: 0.2}
    OPTION_TOXICITY_SIZE_CUT = {5200: 0.45, 5300: 0.55, 5400: 0.6, 5500: 0.5}
    OPTION_TOXICITY_DISABLE = {5200: 1.45, 5300: 1.55, 5400: 1.55, 5500: 1.45}
    VE_RESERVATION_SHIFT = 0.34
    VE_TOXICITY_QUOTE = 0.28
    VE_TOXICITY_SIZE_CUT = 0.45
    VE_TOXICITY_DISABLE = 1.6
    VE_CROSS_TOXICITY_SOFT = 0.85
    VE_CROSS_TOXICITY_HARD = 1.2
    VE_CROSS_TOXICITY_EDGE = 0.55
    VE_CROSS_TOXICITY_STEP_CUT = 0.55
    VE_CROSS_VOL_SOFT = 1.22
    VE_CROSS_VOL_HARD = 1.42
    VE_CROSS_VOL_EDGE = 0.65
    VE_CROSS_VOL_STEP_CUT = 0.95
    VE_CROSS_WING_HARD = 1.6
    VE_SHOCK_CROSS_RET = 1.35
    VE_SHOCK_CROSS_EDGE = 0.28
    VE_SHOCK_CROSS_STEP_CUT = 0.22
    VE_SHOCK_CROSS_TOX = 0.9
    PAIR_COORD_SOFT = 0.42
    PAIR_COORD_HARD = 0.72
    PAIR_TARGET_SHRINK = 0.45
    PAIR_RESERVATION_SHIFT = 0.22
    PAIR_CROSS_EDGE = 0.3
    PAIR_CROSS_STEP_CUT = 0.35
    PAIR_GOV_SOFT = 0.44
    PAIR_GOV_HARD = 0.58
    PAIR_CONFIRM_RELIEF = 0.6
    HYDRO_PAIR_QUOTE_ADD = 0.2
    HYDRO_PAIR_SIZE_CUT = 0.1
    HYDRO_PAIR_UNWIND_BOOST = 0.12
    HYDRO_PAIR_TAKE_DISABLE = 0.5
    VE_PAIR_PASSIVE_SIZE_CUT = 0.0
    VE_PAIR_ADD_DISABLE = 0.62
    HYDRO_WRONGWAY_POS = 0.75
    HYDRO_WRONGWAY_QUOTE_CUT = 0.55
    HYDRO_WRONGWAY_UNWIND_BOOST = 0.2
    HYDRO_GROSS_OPPOSITE_SOFT = 1.82
    EARLY_PAIR_WINDOW = 8000
    EARLY_VE_HEAVY = 0.68
    HYDRO_LATE_NOADD_START = 88000
    HYDRO_LATE_NOADD_HARD = 93000
    HYDRO_LATE_NOADD_POS = 0.85
    HYDRO_LATE_NOADD_CAP = 180
    HYDRO_LATE_NOADD_EDGE = 0.35
    HYDRO_LATE_NOADD_EDGE_HARD = -0.4
    HYDRO_LATE_UNLOAD_QUOTE_CUT = 0.12
    HYDRO_LATE_UNLOAD_MULT = 1.18
    HYDRO_LATE_RETREAT_START = 90000
    HYDRO_LATE_RETREAT_HARD = 95000
    HYDRO_LATE_RETREAT_POS = 0.9
    HYDRO_LATE_RETREAT_EDGE = 0.1
    HYDRO_LATE_RETREAT_EDGE_HARD = -0.5
    HYDRO_LATE_RETREAT_CAP_SOFT = 180
    HYDRO_LATE_RETREAT_CAP_HARD = 150
    HYDRO_LATE_RETREAT_STEP = 6
    HYDRO_LATE_RETREAT_UNWIND_EDGE = 1.5
    HYDRO_HARVEST_START = 36000
    HYDRO_HARVEST_END = 86000
    HYDRO_HARVEST_POS = 0.72
    HYDRO_HARVEST_EDGE_SOFT = 0.75
    HYDRO_HARVEST_EDGE_HARD = 0.1
    HYDRO_HARVEST_PERSIST_SOFT = 3
    HYDRO_HARVEST_PERSIST_HARD = 6
    HYDRO_HARVEST_CAP_SOFT = 160
    HYDRO_HARVEST_CAP_HARD = 140
    HYDRO_HARVEST_QUOTE_CUT = 0.14
    HYDRO_HARVEST_UNLOAD_MULT = 1.15
    HYDRO_HARVEST_STEP = 4
    HYDRO_HARVEST_UNWIND_EDGE = 1.6
    HYDRO_TOXICITY_TAKE = 0.4
    HYDRO_TOXICITY_QUOTE = 0.9
    HYDRO_TOXICITY_SIZE_CUT = 0.55
    HYDRO_TOXICITY_DISABLE = 1.75
    RV_ALPHA = 0.18
    HYDRO_RV_BASE = 0.0002
    VE_RV_BASE = 0.0002
    HYDRO_RV_QUOTE = 1.4
    VE_RV_QUOTE = 0.9
    OPTION_RV_QUOTE = 0.22
    HYDRO_RV_SIZE_CUT = 0.45
    VE_RV_SIZE_CUT = 0.35
    OPTION_RV_SIZE_CUT = 0.22
    VE_RV_CROSS_SOFT = 1.12
    VE_RV_CROSS_HARD = 1.35
    OPTION_TOXICITY_TARGET_SOFT = {5200: 0.8, 5300: 0.75, 5400: 0.85, 5500: 0.9}
    OPTION_TOXICITY_TARGET_HARD = {5200: 1.18, 5300: 1.12, 5400: 1.22, 5500: 1.25}
    OPTION_EXTRA_TAKE_SCORE = {5200: 0.08, 5300: 0.12, 5400: 0.04, 5500: 0.05}
    OPTION_PASSIVE_TOXICITY_EDGE = {5200: 0.1, 5300: 0.14, 5400: 0.08, 5500: 0.06}
    OPTION_PASSIVE_MIN_EDGE_MULT = {5200: 0.55, 5300: 0.65, 5400: 0.45, 5500: 0.45}
    OPTION_VOL_TARGET_SOFT = {5200: 1.1, 5300: 1.05, 5400: 1.15, 5500: 1.2}
    OPTION_VOL_TARGET_HARD = {5200: 1.32, 5300: 1.25, 5400: 1.38, 5500: 1.42}
    OPTION_SMALL_LEG_DISABLE = {5200: 1.1, 5300: 1.0, 5400: 1.18}
    OPTION_TAIL_RESIDUAL_SOFT = {5400: 1.6, 5500: 1.35}
    OPTION_TAIL_RESIDUAL_HARD = {5400: 2.8, 5500: 2.3}
    OPTION_TAIL_TARGET_SHRINK = {5400: 0.6, 5500: 0.78}
    OPTION_TAIL_TARGET_HARD_SHRINK = {5400: 0.95, 5500: 1.2}
    OPTION_TAIL_TAKE_EDGE = {5400: 0.35, 5500: 0.45}
    OPTION_TAIL_PASSIVE_EDGE = {5400: 0.45, 5500: 0.55}
    OPTION_TAIL_SIZE_CUT = {5400: 0.4, 5500: 0.55}
    OPTION_TAIL_DISABLE = {5400: 1.75, 5500: 1.55}
    OPTION4000_EDGE = 4.8
    OPTION4000_MIN_SPREAD = 10
    OPTION4000_BASE_SIZE = 28
    OPTION4000_SOFT_CAP = 300
    OPTION4000_BIAS_CLAMP = 8.0
    OPTION4000_BIAS_WEIGHT = 0.25
    CASH_DEPTH_BEST_FRAC = 0.9
    CASH_DEPTH_TOP2_FRAC = 0.45
    OPTION_DEPTH_BEST_FRAC = 0.7
    OPTION_DEPTH_TOP2_FRAC = 0.3
    CASH_OPEN_SOFT_LIMITS = {
        HYDRO: ((3000, 100), (8000, 140), (18000, 180)),
        VE: ((3000, 80), (8000, 120), (18000, 160)),
    }

    def _default_store(self) -> dict[str, Any]:
        queue_symbols = [self.HYDRO, self.VE] + [self._option_symbol(strike) for strike in self.ALL_STRIKES]
        return {'d': 0, 't': -1, 'he': None, 'hm': None, 'vm': None, 'ha': None, 'va': None, 'vt': 0, 'vs': 'flat', 'hr': 0.0, 'vr': 0.0, 'hc': 0, 'sv': self.STATIC_SIGMA, 'hvr': self.HYDRO_RV_BASE ** 2, 'vvr': self.VE_RV_BASE ** 2, 'wf': 0.0, 'vf': 0.0, 'gv': [], 'b': {str(strike): 0.0 for strike in self.ALL_STRIKES}, 'm': {str(strike): None for strike in self.ACTIVE_STRIKES}, 'q': {symbol: [None, None] for symbol in queue_symbols}}

    def _load_store(self, trader_data: str) -> dict[str, Any]:
        if not trader_data:
            return self._default_store()
        try:
            loaded = json.loads(trader_data)
        except Exception:
            return self._default_store()
        store = self._default_store()
        if isinstance(loaded, dict):
            store.update({k: v for k, v in loaded.items() if k in store and k not in {'b', 'm', 'q', 'gv'}})
            if isinstance(loaded.get('gv'), list):
                cleaned_hist = []
                for value in loaded['gv'][-self.VE_RET_HISTORY_LEN:]:
                    try:
                        cleaned_hist.append(float(value))
                    except Exception:
                        pass
                store['gv'] = cleaned_hist
            if isinstance(loaded.get('b'), dict):
                for strike in self.ALL_STRIKES:
                    key = str(strike)
                    try:
                        store['b'][key] = float(loaded['b'].get(key, store['b'][key]))
                    except Exception:
                        pass
            if isinstance(loaded.get('m'), dict):
                for strike in self.ACTIVE_STRIKES:
                    key = str(strike)
                    value = loaded['m'].get(key, store['m'][key])
                    try:
                        store['m'][key] = None if value is None else float(value)
                    except Exception:
                        pass
            if isinstance(loaded.get('q'), dict):
                for symbol in store['q']:
                    value = loaded['q'].get(symbol, store['q'][symbol])
                    if isinstance(value, list) and len(value) == 2:
                        b1, a1 = value
                        try:
                            b1 = None if b1 is None else int(b1)
                        except Exception:
                            b1 = None
                        try:
                            a1 = None if a1 is None else int(a1)
                        except Exception:
                            a1 = None
                        store['q'][symbol] = [b1, a1]
        return store

    def _save_store(self, store: dict[str, Any]) -> str:
        payload = {'d': int(store.get('d', 0)), 't': int(store.get('t', -1)), 'he': store.get('he'), 'hm': store.get('hm'), 'vm': store.get('vm'), 'ha': store.get('ha'), 'va': store.get('va'), 'vt': int(store.get('vt', 0)), 'vs': str(store.get('vs', 'flat')), 'hr': round(float(store.get('hr', 0.0)), 4), 'vr': round(float(store.get('vr', 0.0)), 4), 'hc': int(store.get('hc', 0)), 'sv': round(float(store.get('sv', self.STATIC_SIGMA)), 6), 'hvr': round(float(store.get('hvr', self.HYDRO_RV_BASE ** 2)), 10), 'vvr': round(float(store.get('vvr', self.VE_RV_BASE ** 2)), 10), 'wf': round(float(store.get('wf', 0.0)), 4), 'vf': round(float(store.get('vf', 0.0)), 4), 'gv': [round(float(v), 6) for v in store.get('gv', [])[-self.VE_RET_HISTORY_LEN:]], 'b': {k: round(float(v), 4) for k, v in store.get('b', {}).items()}, 'm': {k: None if v is None else round(float(v), 4) for k, v in store.get('m', {}).items()}, 'q': {k: v for k, v in store.get('q', {}).items()}}
        return json.dumps(payload, separators=(',', ':'))

    def _reset_if_new_day(self, store: dict[str, Any], timestamp: int) -> None:
        last_timestamp = int(store.get('t', -1))
        if last_timestamp >= 0 and timestamp < last_timestamp:
            next_day = int(store.get('d', 0)) + 1
            fresh = self._default_store()
            fresh['d'] = next_day
            store.clear()
            store.update(fresh)

    def _clamp(self, value: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, value))

    def _best_bid_ask(self, depth: Optional[OrderDepth]) -> tuple[Optional[int], Optional[int]]:
        if depth is None:
            return (None, None)
        best_bid = max(depth.buy_orders) if depth.buy_orders else None
        best_ask = min(depth.sell_orders) if depth.sell_orders else None
        return (best_bid, best_ask)

    def _mid_price(self, depth: Optional[OrderDepth]) -> Optional[float]:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None and best_ask is None:
            return None
        if best_bid is None:
            return float(best_ask)
        if best_ask is None:
            return float(best_bid)
        return (best_bid + best_ask) / 2.0

    def _spread(self, depth: Optional[OrderDepth]) -> float:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return 0.0
        return float(best_ask - best_bid)

    def _weighted_imbalance(self, depth: Optional[OrderDepth]) -> float:
        if depth is None:
            return 0.0
        weights = [1.0, 0.65, 0.4]
        bid_levels = sorted(depth.buy_orders.items(), reverse=True)[:len(weights)]
        ask_levels = sorted(depth.sell_orders.items())[:len(weights)]
        signed = 0.0
        total = 0.0
        for idx, (_, qty) in enumerate(bid_levels):
            weight = weights[idx]
            size = max(0, int(qty))
            signed += weight * size
            total += weight * size
        for idx, (_, qty) in enumerate(ask_levels):
            weight = weights[idx]
            size = abs(int(qty))
            signed -= weight * size
            total += weight * size
        if total <= 0:
            return 0.0
        return signed / total

    def _best_sizes(self, depth: Optional[OrderDepth]) -> tuple[int, int]:
        best_bid, best_ask = self._best_bid_ask(depth)
        bid_size = 0 if depth is None or best_bid is None else max(0, int(depth.buy_orders.get(best_bid, 0)))
        ask_size = 0 if depth is None or best_ask is None else abs(int(depth.sell_orders.get(best_ask, 0)))
        return (bid_size, ask_size)

    def _depth_scaled_size(self, symbol: str, depth: Optional[OrderDepth], base_size: int) -> int:
        if depth is None or base_size <= 0:
            return 0
        bid_levels = sorted(depth.buy_orders.items(), reverse=True)[:2]
        ask_levels = sorted(depth.sell_orders.items())[:2]
        bid_1 = max(0, int(bid_levels[0][1])) if bid_levels else 0
        ask_1 = abs(int(ask_levels[0][1])) if ask_levels else 0
        bid_top2 = sum((max(0, int(qty)) for _, qty in bid_levels))
        ask_top2 = sum((abs(int(qty)) for _, qty in ask_levels))
        thin_best = min(bid_1, ask_1) if bid_1 > 0 and ask_1 > 0 else max(bid_1, ask_1)
        thin_top2 = min(bid_top2, ask_top2) if bid_top2 > 0 and ask_top2 > 0 else max(bid_top2, ask_top2)
        if symbol in {self.HYDRO, self.VE}:
            min_size = 4 if symbol == self.HYDRO else 6
            best_frac = self.CASH_DEPTH_BEST_FRAC
            top2_frac = self.CASH_DEPTH_TOP2_FRAC
        else:
            min_size = 1
            best_frac = self.OPTION_DEPTH_BEST_FRAC
            top2_frac = self.OPTION_DEPTH_TOP2_FRAC
        best_cap = int(round(best_frac * thin_best)) if thin_best > 0 else 0
        top2_cap = int(round(top2_frac * thin_top2)) if thin_top2 > 0 else 0
        depth_cap = max(min_size, min(best_cap, top2_cap)) if best_cap > 0 and top2_cap > 0 else max(min_size, best_cap, top2_cap)
        return max(0, min(base_size, depth_cap))

    def _soft_position_limit(self, product: str, timestamp: int) -> int:
        limit = self.POSITION_LIMITS[product]
        schedule = self.CASH_OPEN_SOFT_LIMITS.get(product)
        if not schedule:
            return limit
        for ts, soft_limit in schedule:
            if timestamp < ts:
                return min(limit, int(soft_limit))
        return limit

    def _gap_asym(self, depth: Optional[OrderDepth]) -> float:
        if depth is None or not depth.buy_orders or (not depth.sell_orders):
            return 0.0
        bid_prices = sorted(depth.buy_orders, reverse=True)
        ask_prices = sorted(depth.sell_orders)
        if len(bid_prices) < 2 or len(ask_prices) < 2:
            return 0.0
        return float(ask_prices[1] - ask_prices[0] - (bid_prices[0] - bid_prices[1]))

    def _queue_pressure(self, symbol: str, depth: Optional[OrderDepth], store: dict[str, Any]) -> float:
        bid_size, ask_size = self._best_sizes(depth)
        prev_bid, prev_ask = store.get('q', {}).get(symbol, [None, None])
        if prev_bid is None or prev_ask is None:
            return 0.0
        return float(bid_size - int(prev_bid) - (ask_size - int(prev_ask)))

    def _side_toxicity(self, depth: Optional[OrderDepth], queue_pressure: float) -> tuple[float, float]:
        imbalance = self._weighted_imbalance(depth)
        bid_size, ask_size = self._best_sizes(depth)
        spread = self._spread(depth)
        total = bid_size + ask_size
        top_skew = 0.0 if total <= 0 else (bid_size - ask_size) / float(total)
        buy_toxicity = self._clamp(0.9 * max(0.0, -imbalance) + 0.65 * max(0.0, -top_skew) + 0.018 * max(0.0, -queue_pressure) + 0.12 * max(0.0, spread - 1.0), 0.0, 2.5)
        sell_toxicity = self._clamp(0.9 * max(0.0, imbalance) + 0.65 * max(0.0, top_skew) + 0.018 * max(0.0, queue_pressure) + 0.12 * max(0.0, spread - 1.0), 0.0, 2.5)
        return (buy_toxicity, sell_toxicity)

    def _wing_flow_signal(self, state: TradingState, store: dict[str, Any]) -> float:
        prev = float(store.get('wf', 0.0))
        raw = 0.0
        for strike in (6000, 6500):
            symbol = self._option_symbol(strike)
            depth = state.order_depths.get(symbol)
            best_bid, best_ask = self._best_bid_ask(depth)
            if best_bid is None or best_ask is None:
                continue
            for trade in state.market_trades.get(symbol, []):
                qty = abs(int(trade.quantity))
                if trade.price <= best_bid:
                    raw -= qty
                elif trade.price >= best_ask:
                    raw += qty
        wing_flow = 0.82 * prev + 0.18 * raw
        store['wf'] = wing_flow
        return wing_flow

    def _trade_flow_signal(self, symbol: str, state: TradingState, store: dict[str, Any], key: str) -> float:
        prev = float(store.get(key, 0.0))
        depth = state.order_depths.get(symbol)
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            store[key] = 0.78 * prev
            return float(store[key])
        bid_size, ask_size = self._best_sizes(depth)
        denom = max(12.0, 0.6 * (bid_size + ask_size))
        raw = 0.0
        mid = (best_bid + best_ask) / 2.0
        for trade in state.market_trades.get(symbol, []):
            qty = abs(int(trade.quantity))
            if qty <= 0:
                continue
            if trade.price >= best_ask:
                raw += qty
            elif trade.price <= best_bid:
                raw -= qty
            elif trade.price > mid:
                raw += 0.35 * qty
            elif trade.price < mid:
                raw -= 0.35 * qty
        normalized = self._clamp(raw / denom, -4.0, 4.0)
        flow = 0.74 * prev + 0.26 * normalized
        store[key] = flow
        return flow

    def _option_book_alpha(self, strike: int, depth: Optional[OrderDepth], store: dict[str, Any]) -> float:
        imbalance = self._weighted_imbalance(depth)
        gap = self._clamp(self._gap_asym(depth), -2.0, 2.0)
        dqp = self._clamp(self._queue_pressure(self._option_symbol(strike), depth, store), -20.0, 20.0)
        alpha = self.OPTION_BOOK_IMB_COEF[strike] * imbalance + self.OPTION_BOOK_GAP_COEF[strike] * gap + self.OPTION_BOOK_DQP_COEF[strike] * dqp
        return self._clamp(alpha, -self.OPTION_BOOK_ALPHA_CAP[strike], self.OPTION_BOOK_ALPHA_CAP[strike])

    def _allowable_buy(self, symbol: str, position: int) -> int:
        return max(0, self.POSITION_LIMITS[symbol] - position)

    def _allowable_sell(self, symbol: str, position: int) -> int:
        return max(0, self.POSITION_LIMITS[symbol] + position)

    def _compress_orders(self, orders: list[Order]) -> list[Order]:
        bucket: dict[tuple[str, int], int] = {}
        for order in orders:
            key = (order.symbol, int(order.price))
            bucket[key] = bucket.get(key, 0) + int(order.quantity)
        compressed: list[Order] = []
        for (symbol, price), qty in bucket.items():
            if qty != 0:
                compressed.append(Order(symbol, price, qty))
        compressed.sort(key=lambda order: (order.symbol, order.price, order.quantity))
        return compressed

    def _append_order(self, orders: list[Order], symbol: str, price: int, quantity: int) -> None:
        if quantity == 0:
            return
        orders.append(Order(symbol, int(price), int(quantity)))

    def _take_book(self, symbol: str, depth: OrderDepth, position: int, buy_limit_price: Optional[float], sell_limit_price: Optional[float], buy_cap: Optional[int]=None, sell_cap: Optional[int]=None) -> tuple[list[Order], int, int, int]:
        orders: list[Order] = []
        bought = 0
        sold = 0
        buy_room = self._allowable_buy(symbol, position)
        if buy_cap is not None:
            buy_room = min(buy_room, max(0, buy_cap))
        if buy_limit_price is not None and buy_room > 0:
            for ask_price in sorted(depth.sell_orders):
                if ask_price > buy_limit_price or buy_room <= 0:
                    break
                available = abs(int(depth.sell_orders[ask_price]))
                qty = min(available, buy_room)
                if qty > 0:
                    self._append_order(orders, symbol, ask_price, qty)
                    position += qty
                    bought += qty
                    buy_room -= qty
        sell_room = self._allowable_sell(symbol, position)
        if sell_cap is not None:
            sell_room = min(sell_room, max(0, sell_cap))
        if sell_limit_price is not None and sell_room > 0:
            for bid_price in sorted(depth.buy_orders, reverse=True):
                if bid_price < sell_limit_price or sell_room <= 0:
                    break
                available = max(0, int(depth.buy_orders[bid_price]))
                qty = min(available, sell_room)
                if qty > 0:
                    self._append_order(orders, symbol, bid_price, -qty)
                    position -= qty
                    sold += qty
                    sell_room -= qty
        return (orders, position, bought, sold)

    def _cross_toward_target(self, symbol: str, depth: OrderDepth, position: int, target: int, fair_value: float, max_step: int, cross_edge: float) -> tuple[list[Order], int, int, int]:
        best_bid, best_ask = self._best_bid_ask(depth)
        orders: list[Order] = []
        bought = 0
        sold = 0
        if target > position and best_ask is not None and (best_ask <= fair_value + cross_edge):
            available = abs(int(depth.sell_orders.get(best_ask, 0)))
            qty = min(target - position, max_step, self._allowable_buy(symbol, position), available)
            if qty > 0:
                self._append_order(orders, symbol, best_ask, qty)
                position += qty
                bought = qty
        elif target < position and best_bid is not None and (best_bid >= fair_value - cross_edge):
            available = max(0, int(depth.buy_orders.get(best_bid, 0)))
            qty = min(position - target, max_step, self._allowable_sell(symbol, position), available)
            if qty > 0:
                self._append_order(orders, symbol, best_bid, -qty)
                position -= qty
                sold = qty
        return (orders, position, bought, sold)

    def _passive_quotes(self, symbol: str, depth: OrderDepth, position: int, target: int, buy_ref: float, sell_ref: float, base_size: int, enable_bid: bool=True, enable_ask: bool=True, bid_size_mult: float=1.0, ask_size_mult: float=1.0) -> tuple[list[Order], int, int]:
        best_bid, best_ask = self._best_bid_ask(depth)
        if best_bid is None or best_ask is None:
            return ([], 0, 0)
        base_size = self._depth_scaled_size(symbol, depth, base_size)
        if base_size <= 0:
            return ([], 0, 0)
        spread = best_ask - best_bid
        inside_bid = best_bid + 1 if spread > 1 else best_bid
        inside_ask = best_ask - 1 if spread > 1 else best_ask
        buy_quote = max(0, min(inside_bid, int(math.floor(buy_ref))))
        sell_quote = max(inside_ask, int(math.ceil(sell_ref)))
        if buy_quote >= best_ask:
            buy_quote = best_bid
        if sell_quote <= best_bid:
            sell_quote = best_ask
        if buy_quote >= sell_quote:
            buy_quote = min(buy_quote, sell_quote - 1)
        limit = self.POSITION_LIMITS[symbol]
        soft_band = max(1.0, 0.55 * limit)
        residual = position - target
        buy_scale = self._clamp(1.0 - residual / soft_band, 0.0, 2.0)
        sell_scale = self._clamp(1.0 + residual / soft_band, 0.0, 2.0)
        buy_size = min(self._allowable_buy(symbol, position), int(round(base_size * buy_scale * max(0.0, bid_size_mult))))
        sell_size = min(self._allowable_sell(symbol, position), int(round(base_size * sell_scale * max(0.0, ask_size_mult))))
        if abs(residual) > 0.85 * limit:
            if residual > 0:
                buy_size = 0
            else:
                sell_size = 0
        if not enable_bid or buy_ref < best_bid - 4:
            buy_size = 0
        if not enable_ask or sell_ref > best_ask + 8:
            sell_size = 0
        orders: list[Order] = []
        if buy_size > 0 and buy_quote >= 0:
            self._append_order(orders, symbol, buy_quote, buy_size)
        if sell_size > 0 and sell_quote > buy_quote:
            self._append_order(orders, symbol, sell_quote, -sell_size)
        return (orders, buy_size, sell_size)

    def _normal_cdf(self, x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    def _bs_call(self, spot: float, strike: int, t: float, sigma: float) -> float:
        intrinsic = max(0.0, spot - float(strike))
        if t <= 0.0 or sigma <= 1e-09:
            return intrinsic
        spot = max(1.0, spot)
        sigma = max(1e-06, sigma)
        root_t = math.sqrt(t)
        d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
        d2 = d1 - sigma * root_t
        return spot * self._normal_cdf(d1) - float(strike) * self._normal_cdf(d2)

    def _bs_delta(self, spot: float, strike: int, t: float, sigma: float) -> float:
        if t <= 0.0:
            return 1.0 if spot > strike else 0.0
        spot = max(1.0, spot)
        sigma = max(1e-06, sigma)
        root_t = math.sqrt(t)
        d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
        return self._normal_cdf(d1)

    def _bs_vega(self, spot: float, strike: int, t: float, sigma: float) -> float:
        if t <= 0.0:
            return 0.0
        spot = max(1.0, spot)
        sigma = max(1e-06, sigma)
        root_t = math.sqrt(t)
        d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
        density = math.exp(-0.5 * d1 * d1) / math.sqrt(2.0 * math.pi)
        return spot * density * root_t

    def _implied_vol(self, price: float, spot: float, strike: int, t: float, fallback: float) -> float:
        if t <= 0.0:
            return fallback
        intrinsic = max(0.0, spot - float(strike))
        if price <= intrinsic + 1e-09:
            return fallback
        lo = 0.0001
        hi = 2.5
        for _ in range(35):
            mid = (lo + hi) / 2.0
            model = self._bs_call(spot, strike, t, mid)
            if model < price:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2.0

    def _start_tte_days(self, store: dict[str, Any]) -> float:
        day_idx = max(0, int(store.get('d', 0)))
        return self._clamp(8.0 - float(day_idx), 5.0, 8.0)

    def _option_symbol(self, strike: int) -> str:
        return f'VEV_{strike}'

    def _simple_book(self, depth: Optional[OrderDepth]) -> dict[str, Optional[float]]:
        if depth is None:
            return {'depth': None, 'best_bid': None, 'best_ask': None, 'mid': None, 'micro': None, 'spread': None, 'imbalance': None, 'micro_dev': None}
        best_bid = max(depth.buy_orders) if depth.buy_orders else None
        best_ask = min(depth.sell_orders) if depth.sell_orders else None
        mid = None
        micro = None
        spread = None
        imbalance = None
        micro_dev = None
        if best_bid is not None and best_ask is not None:
            mid = (best_bid + best_ask) / 2.0
            spread = float(best_ask - best_bid)
            bid_size = abs(int(depth.buy_orders[best_bid]))
            ask_size = abs(int(depth.sell_orders[best_ask]))
            denom = bid_size + ask_size
            if denom > 0:
                micro = (best_ask * bid_size + best_bid * ask_size) / denom
                imbalance = (bid_size - ask_size) / denom
            else:
                micro = mid
                imbalance = 0.0
            micro_dev = micro - mid
        elif best_bid is not None:
            mid = float(best_bid)
            micro = float(best_bid)
        elif best_ask is not None:
            mid = float(best_ask)
            micro = float(best_ask)
        return {'depth': depth, 'best_bid': best_bid, 'best_ask': best_ask, 'mid': mid, 'micro': micro, 'spread': spread, 'imbalance': imbalance, 'micro_dev': micro_dev}

    def _hydro_fair_simple(self, book: dict[str, Optional[float]], store: dict[str, Any]) -> float:
        micro = book['micro'] if book['micro'] is not None else book['mid']
        if micro is None:
            micro = self.HYDRO_SIMPLE_ANCHOR
        prev = store.get('he')
        ema = micro if prev is None else self.HYDRO_SIMPLE_EMA_ALPHA * micro + (1.0 - self.HYDRO_SIMPLE_EMA_ALPHA) * float(prev)
        store['he'] = ema
        return 0.55 * ema + 0.45 * self.HYDRO_SIMPLE_ANCHOR

    def _inventory_capped_size(self, base_size: int, position: int, limit: int, side: int) -> int:
        if base_size <= 0:
            return 0
        same_side = side * position
        if same_side >= int(limit * 0.85):
            return 0
        if same_side >= int(limit * 0.65):
            return max(2, base_size // 4)
        if same_side >= int(limit * 0.45):
            return max(2, base_size // 2)
        if same_side <= -int(limit * 0.85):
            return max(base_size, int(round(base_size * 1.35)))
        if same_side <= -int(limit * 0.65):
            return max(base_size, int(round(base_size * 1.15)))
        return base_size

    def _trade_delta_one(self, product: str, fair: float, book: dict[str, Optional[float]], position: int, take_edge: float, quote_edge: float, passive_size: int, buy_take_adjust: float=0.0, sell_take_adjust: float=0.0, buy_quote_adjust: float=0.0, sell_quote_adjust: float=0.0, enable_bid: bool=True, enable_ask: bool=True, bid_size_mult: float=1.0, ask_size_mult: float=1.0, enable_buy_take: bool=True, enable_sell_take: bool=True, target: Optional[int]=None, unwind_step: int=0, unwind_edge: Optional[float]=None, soft_limit: Optional[int]=None) -> list[Order]:
        orders: list[Order] = []
        depth = book['depth']
        if depth is None:
            return orders
        limit = self.POSITION_LIMITS[product] if soft_limit is None else min(self.POSITION_LIMITS[product], int(soft_limit))
        buy_capacity = limit - position
        sell_capacity = limit + position
        passive_size = self._depth_scaled_size(product, depth, passive_size)
        if enable_buy_take:
            for ask, ask_volume in sorted(depth.sell_orders.items()):
                size = min(-int(ask_volume), buy_capacity)
                if size <= 0:
                    break
                if ask <= fair - (take_edge + max(0.0, buy_take_adjust)):
                    orders.append(Order(product, ask, size))
                    buy_capacity -= size
                    position += size
        if enable_sell_take:
            for bid, bid_volume in sorted(depth.buy_orders.items(), reverse=True):
                size = min(int(bid_volume), sell_capacity)
                if size <= 0:
                    break
                if bid >= fair + (take_edge + max(0.0, sell_take_adjust)):
                    orders.append(Order(product, bid, -size))
                    sell_capacity -= size
                    position -= size
        if target is not None and unwind_step > 0 and abs(target - position) >= max(4, unwind_step // 2):
            crossed, position, _, _ = self._cross_toward_target(product, depth, position, target, fair, max_step=unwind_step, cross_edge=quote_edge if unwind_edge is None else unwind_edge)
            orders.extend(crossed)
        inventory_shift = position / max(limit, 1) * 4.0
        bid_quote = math.floor(fair - quote_edge - max(0.0, buy_quote_adjust) - inventory_shift)
        ask_quote = math.ceil(fair + quote_edge + max(0.0, sell_quote_adjust) - inventory_shift)
        best_bid = book['best_bid']
        best_ask = book['best_ask']
        if best_bid is not None:
            bid_quote = min(int(best_bid) + 1, bid_quote)
        if best_ask is not None:
            ask_quote = max(int(best_ask) - 1, ask_quote)
        if bid_quote < ask_quote:
            if enable_bid and buy_capacity > 0:
                sized_passive = max(0, int(round(passive_size * max(0.0, bid_size_mult))))
                size = min(buy_capacity, self._inventory_capped_size(sized_passive, position, limit, 1))
                if size > 0 and bid_quote > 0:
                    orders.append(Order(product, bid_quote, size))
            if enable_ask and sell_capacity > 0:
                sized_passive = max(0, int(round(passive_size * max(0.0, ask_size_mult))))
                size = min(sell_capacity, self._inventory_capped_size(sized_passive, position, limit, -1))
                if size > 0:
                    orders.append(Order(product, ask_quote, -size))
        return self._compress_orders(orders)

    def _adaptive_anchor(self, product: str, mid: Optional[float], store: dict[str, Any]) -> float:
        key = 'ha' if product == self.HYDRO else 'va'
        prev = store.get(key)
        if mid is None:
            return self.ANCHORS[product] if prev is None else float(prev)
        alpha = self.CASH_ADAPTIVE_ALPHA[product]
        anchor = float(mid if prev is None else (1.0 - alpha) * float(prev) + alpha * mid)
        store[key] = anchor
        return anchor

    def _cash_regime(self, product: str, mid: Optional[float], ret_ema: float) -> float:
        if mid is None:
            return 0.0
        static_anchor = self.ANCHORS[product]
        trend_away = max(0.0, (mid - static_anchor) * ret_ema)
        stretched = max(0.0, abs(mid - static_anchor) - 6.0)
        scale = self.CASH_REGIME_SCALE[product]
        return self._clamp((trend_away + 0.4 * stretched) / scale, 0.0, 1.0)

    def _cash_fair(self, product: str, mid: Optional[float], imbalance: float, ret_ema: float, anchor_override: Optional[float]=None, pull_scale: float=1.0, signal_scale: float=1.0) -> float:
        anchor = self.ANCHORS[product] if anchor_override is None else anchor_override
        if mid is None:
            return anchor
        pull = self._clamp(pull_scale * self.CASH_PULL_COEF[product] * (anchor - mid), -self.CASH_PULL_CAP[product], self.CASH_PULL_CAP[product])
        signal = signal_scale * (self.CASH_IMBALANCE_COEF[product] * imbalance + self.CASH_RET_COEF[product] * ret_ema)
        return mid + pull + signal

    def _option_micro_signal(self, strike: int, mid: float, ve_mid: Optional[float], store: dict[str, Any]) -> float:
        if ve_mid is None:
            return 0.0
        last_ve = store.get('vm')
        last_mid = store.get('m', {}).get(str(strike))
        if last_ve is None or last_mid is None:
            return 0.0
        spot_move = ve_mid - float(last_ve)
        if abs(spot_move) < 0.5:
            return 0.0
        opt_move = mid - float(last_mid)
        expected_move = self.HIST_DELTA[strike] * spot_move
        lag = expected_move - opt_move
        return self._clamp(lag, -self.MICRO_SIGNAL_CAP[strike], self.MICRO_SIGNAL_CAP[strike])

    def _update_ve_return_history(self, ve_mid: Optional[float], store: dict[str, Any]) -> None:
        if ve_mid is None or ve_mid <= 0:
            return
        prev_mid = store.get('vm')
        history = list(store.get('gv', []))
        if prev_mid is not None:
            prev_mid = float(prev_mid)
            if prev_mid > 0:
                history.append(math.log(ve_mid / prev_mid))
                if len(history) > self.VE_RET_HISTORY_LEN:
                    history = history[-self.VE_RET_HISTORY_LEN:]
        store['gv'] = history

    def _granger_option_alpha(self, strike: int, option_mid: float, store: dict[str, Any]) -> float:
        if strike not in self.GRANGER_ACTIVE_STRIKES:
            return 0.0
        coeffs = self.GRANGER_COEFS.get(strike)
        history = list(store.get('gv', []))
        if coeffs is None or len(history) < len(coeffs):
            return 0.0
        ordered_lags = list(reversed(history[-len(coeffs):]))
        predicted_ret = sum((c * r for c, r in zip(coeffs, ordered_lags)))
        expected_price_move = option_mid * predicted_ret
        return self._clamp(expected_price_move, -self.GRANGER_PRICE_CAP[strike], self.GRANGER_PRICE_CAP[strike])

    def _round_target(self, value: float, cap: int) -> int:
        return int(round(self._clamp(value, -float(cap), float(cap))))

    def _quantize_target(self, value: int, step: int, cap: int) -> int:
        if step <= 1:
            return int(self._clamp(value, -cap, cap))
        quantized = int(step * round(value / step))
        return int(self._clamp(quantized, -cap, cap))

    def _update_realized_vol(self, prev_mid: Optional[float], mid: Optional[float], prev_var: float, base_vol: float) -> tuple[float, float]:
        base_var = base_vol * base_vol
        if prev_mid is None or mid is None or prev_mid <= 0 or (mid <= 0):
            var = max(base_var, prev_var)
        else:
            ret = math.log(mid / prev_mid)
            var = (1.0 - self.RV_ALPHA) * prev_var + self.RV_ALPHA * (ret * ret)
            var = max(base_var * 0.25, var)
        vol = math.sqrt(var)
        regime = self._clamp(vol / max(1e-09, base_vol), 0.75, 2.2)
        return (var, regime)

    def _hydro_inventory_cap(self, hydro_mid: Optional[float], hydro_trade_fair: float, hydro_imbalance: float, hydro_trend_signal: float, hydro_confirm: float) -> int:
        if hydro_mid is None:
            return self.POSITION_LIMITS[self.HYDRO]
        edge = max(0.0, abs(hydro_trade_fair - hydro_mid) - self.HYDRO_FAIR_DEADBAND)
        signal_strength = edge + self.HYDRO_CAP_IMB_WEIGHT * abs(hydro_imbalance) + self.HYDRO_CAP_TREND_WEIGHT * max(0.0, abs(hydro_trend_signal) - 0.35)
        if abs(hydro_confirm) > self.HYDRO_CONFIRM_SOFT:
            signal_strength += self.HYDRO_CAP_CONFIRM_BONUS * min(1.0, abs(hydro_confirm))
        if signal_strength < 0.9:
            return 40
        if signal_strength < 1.6:
            return 80
        if signal_strength < 2.4:
            return 120
        if signal_strength < 3.3:
            return 160
        return self.POSITION_LIMITS[self.HYDRO]

    def run(self, state: TradingState):
        store = self._load_store(state.traderData)
        self._reset_if_new_day(store, state.timestamp)
        hydro_depth = state.order_depths.get(self.HYDRO)
        ve_depth = state.order_depths.get(self.VE)
        hydro_book = self._simple_book(hydro_depth)
        ve_book = self._simple_book(ve_depth)
        hydro_mid = self._mid_price(hydro_depth)
        ve_mid = self._mid_price(ve_depth)
        if hydro_mid is not None and store.get('hm') is not None:
            hydro_ret = hydro_mid - float(store.get('hm', hydro_mid))
            store['hr'] = (1.0 - self.RET_ALPHA) * float(store.get('hr', 0.0)) + self.RET_ALPHA * hydro_ret
        if ve_mid is not None and store.get('vm') is not None:
            ve_ret = ve_mid - float(store.get('vm', ve_mid))
            store['vr'] = (1.0 - self.RET_ALPHA) * float(store.get('vr', 0.0)) + self.RET_ALPHA * ve_ret
        self._update_ve_return_history(ve_mid, store)
        hydro_ret_ema = float(store.get('hr', 0.0))
        ve_ret_ema = float(store.get('vr', 0.0))
        hydro_lag1_ret = 0.0
        if hydro_mid is not None and store.get('hm') is not None:
            hydro_lag1_ret = hydro_mid - float(store.get('hm', hydro_mid))
        ve_lag1_ret = 0.0
        if ve_mid is not None and store.get('vm') is not None:
            ve_lag1_ret = ve_mid - float(store.get('vm', ve_mid))
        hydro_rv_var, hydro_vol_regime = self._update_realized_vol(None if store.get('hm') is None else float(store.get('hm')), hydro_mid, float(store.get('hvr', self.HYDRO_RV_BASE ** 2)), self.HYDRO_RV_BASE)
        ve_rv_var, ve_vol_regime = self._update_realized_vol(None if store.get('vm') is None else float(store.get('vm')), ve_mid, float(store.get('vvr', self.VE_RV_BASE ** 2)), self.VE_RV_BASE)
        store['hvr'] = hydro_rv_var
        store['vvr'] = ve_rv_var
        hydro_imbalance = self._weighted_imbalance(hydro_depth)
        ve_imbalance = self._weighted_imbalance(ve_depth)
        hydro_gap = self._clamp(self._gap_asym(hydro_depth), -3.0, 3.0)
        ve_gap = self._clamp(self._gap_asym(ve_depth), -3.0, 3.0)
        hydro_dqp = self._clamp(self._queue_pressure(self.HYDRO, hydro_depth, store), -40.0, 40.0)
        ve_dqp = self._clamp(self._queue_pressure(self.VE, ve_depth, store), -40.0, 40.0)
        hydro_anchor_ema = self._adaptive_anchor(self.HYDRO, hydro_mid, store)
        ve_anchor_ema = self._adaptive_anchor(self.VE, ve_mid, store)
        hydro_regime = self._cash_regime(self.HYDRO, hydro_mid, hydro_ret_ema)
        ve_regime = self._cash_regime(self.VE, ve_mid, ve_ret_ema)
        hydro_anchor = (1.0 - hydro_regime) * self.ANCHORS[self.HYDRO] + hydro_regime * hydro_anchor_ema
        ve_anchor = (1.0 - 0.5 * ve_regime) * self.ANCHORS[self.VE] + 0.5 * ve_regime * ve_anchor_ema
        wing_flow = self._wing_flow_signal(state, store)
        wing_bearish = self._clamp(-wing_flow / 18.0, 0.0, 2.5)
        ve_trade_flow = self._trade_flow_signal(self.VE, state, store, 'vf')
        disloc_4500 = 0.0
        depth_4500 = state.order_depths.get(self._option_symbol(4500))
        mid_4500 = self._mid_price(depth_4500)
        depth_4000 = state.order_depths.get(self._option_symbol(4000))
        mid_4000 = self._mid_price(depth_4000)
        if ve_mid is not None:
            if mid_4500 is not None:
                disloc_4500 += mid_4500 + 4500.0 - ve_mid
            if mid_4000 is not None:
                disloc_4500 = 0.75 * disloc_4500 + 0.25 * (mid_4000 + 4000.0 - ve_mid)
        disloc_4500 = self._clamp(disloc_4500, -4.0, 4.0)
        ve_disloc_adj = self._clamp(self.VE_DISLOC_COEF * disloc_4500, -self.VE_DISLOC_CAP, self.VE_DISLOC_CAP)
        ve_flow_alpha = self.VE_FLOW_COEF_POS * max(0.0, ve_trade_flow) - self.VE_FLOW_COEF_NEG * max(0.0, -ve_trade_flow)
        if ve_trade_flow > 0.85 and ve_imbalance > 0.08:
            ve_flow_alpha += self.VE_FLOW_CONFIRM_BONUS
        elif ve_trade_flow < -0.85 and ve_imbalance < -0.08:
            ve_flow_alpha -= 0.8 * self.VE_FLOW_CONFIRM_BONUS
        ve_book_alpha = self._clamp(self.VE_GAP_COEF * ve_gap + self.VE_DQP_COEF * ve_dqp + 0.55 * ve_imbalance + ve_flow_alpha, -2.4, 2.8)
        if ve_imbalance >= 0.2:
            ve_book_alpha += self.VE_IMB_EXTREME_BONUS
        elif ve_imbalance <= -0.2:
            ve_book_alpha -= 0.75 * self.VE_IMB_EXTREME_BONUS
        ve_book_alpha -= self.VE_WING_COEF * wing_bearish
        ve_book_alpha = self._clamp(ve_book_alpha, -3.2, 3.2)
        ve_trend_signal = self._clamp(self.VE_TREND_SIGNAL_COEF_RET * ve_ret_ema + self.VE_TREND_SIGNAL_COEF_FLOW * ve_trade_flow + self.VE_TREND_SIGNAL_COEF_IMB * ve_imbalance - 0.1 * wing_bearish, -3.0, 3.0)
        ve_confirm = 0.0
        if abs(ve_lag1_ret) > self.VE_CONFIRM_RET:
            ve_confirm = math.copysign(1.0, ve_lag1_ret) * ve_imbalance
        ve_confirm_up = ve_confirm > self.VE_CONFIRM_SOFT
        ve_confirm_down = ve_confirm < -self.VE_CONFIRM_SOFT
        ve_hard_up = ve_confirm > self.VE_CONFIRM_HARD
        ve_hard_down = ve_confirm < -self.VE_CONFIRM_HARD
        ve_unconfirm_up = ve_lag1_ret > self.VE_UNCONFIRM_RET and ve_imbalance < self.VE_UNCONFIRM_IMB and (not ve_confirm_up)
        ve_unconfirm_down = ve_lag1_ret < -self.VE_UNCONFIRM_RET and ve_imbalance > -self.VE_UNCONFIRM_IMB and (not ve_confirm_down)
        hydro_book_alpha = self._clamp(self.HYDRO_GAP_COEF * hydro_gap + self.HYDRO_DQP_COEF * hydro_dqp + self.HYDRO_IMB_EXTRA_COEF * hydro_imbalance, -7.0, 7.0)
        hydro_fair = self._cash_fair(self.HYDRO, hydro_mid, hydro_imbalance, hydro_ret_ema, anchor_override=hydro_anchor, pull_scale=1.0 - 0.85 * hydro_regime, signal_scale=1.0 - 0.25 * hydro_regime) + hydro_book_alpha
        ve_fair = self._cash_fair(self.VE, ve_mid, ve_imbalance, ve_ret_ema, anchor_override=ve_anchor, pull_scale=1.0 - 0.3 * ve_regime, signal_scale=1.0 - 0.1 * ve_regime) + ve_disloc_adj + ve_book_alpha
        ve_signal_spot = ve_mid if ve_mid is None else ve_mid + 0.75 * ve_disloc_adj + 0.35 * ve_book_alpha + 0.2 * ve_flow_alpha
        start_tte_days = self._start_tte_days(store)
        t_now = max(0.0001, (start_tte_days - state.timestamp / 1000000.0) / 365.0)
        t_end = max(0.0001, (start_tte_days - 1.0) / 365.0)
        sigma_obs: list[float] = []
        if ve_mid is not None:
            prev_sigma = float(store.get('sv', self.STATIC_SIGMA))
            for strike in self.CENTRAL_SIGMA_STRIKES:
                depth = state.order_depths.get(self._option_symbol(strike))
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                raw_iv = self._implied_vol(mid, ve_mid, strike, t_now, prev_sigma)
                base_iv = raw_iv - self.STRIKE_SIGMA_OFFSET.get(strike, 0.0)
                if 0.12 <= base_iv <= 0.3:
                    sigma_obs.append(base_iv)
        if sigma_obs:
            sigma_obs.sort()
            obs_sigma = 0.65 * sigma_obs[len(sigma_obs) // 2] + 0.35 * self.STATIC_SIGMA
        else:
            obs_sigma = float(store.get('sv', self.STATIC_SIGMA))
        sigma_base = self._clamp((1.0 - self.SIGMA_ALPHA) * float(store.get('sv', self.STATIC_SIGMA)) + self.SIGMA_ALPHA * obs_sigma, 0.16, 0.24)
        store['sv'] = sigma_base
        fair_4000 = None
        delta_4000 = 0.0
        if ve_mid is not None:
            raw_4000 = self._bs_call(ve_mid, 4000, t_now, sigma_base)
            if mid_4000 is not None:
                old_bias_4000 = float(store['b'].get('4000', 0.0))
                new_bias_4000 = (1.0 - self.BIAS_ALPHA) * old_bias_4000 + self.BIAS_ALPHA * (mid_4000 - raw_4000)
                store['b']['4000'] = self._clamp(new_bias_4000, -self.OPTION4000_BIAS_CLAMP, self.OPTION4000_BIAS_CLAMP)
            fair_4000 = raw_4000 + self.OPTION4000_BIAS_WEIGHT * float(store['b'].get('4000', 0.0))
            delta_4000 = self._bs_delta(ve_mid, 4000, t_now, sigma_base)
        option_surface_residual: dict[int, float] = {strike: 0.0 for strike in self.ACTIVE_STRIKES}
        raw_option_residuals: dict[int, float] = {}
        if ve_mid is not None:
            for strike in self.SIGMA_FIT_STRIKES:
                depth = state.order_depths.get(self._option_symbol(strike))
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.1, 0.7)
                raw_model = self._bs_call(ve_signal_spot, strike, t_now, sigma_k)
                raw_option_residuals[strike] = mid - raw_model
            if raw_option_residuals:
                center = sorted(raw_option_residuals.values())[len(raw_option_residuals) // 2]
                for strike in self.ACTIVE_STRIKES:
                    if strike in raw_option_residuals:
                        option_surface_residual[strike] = self._clamp(raw_option_residuals[strike] - center, -6.0, 6.0)
            for strike in self.ACTIVE_STRIKES:
                depth = state.order_depths.get(self._option_symbol(strike))
                mid = self._mid_price(depth)
                if mid is None:
                    continue
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.1, 0.7)
                raw_model = self._bs_call(ve_signal_spot, strike, t_now, sigma_k)
                key = str(strike)
                old_bias = float(store['b'].get(key, 0.0))
                new_bias = (1.0 - self.BIAS_ALPHA) * old_bias + self.BIAS_ALPHA * (mid - raw_model)
                store['b'][key] = self._clamp(new_bias, -4.0, 4.0)
        option_delta_now = 0.0
        option_deltas: dict[int, float] = {}
        projected_positions: dict[str, int] = dict(state.position)
        if ve_mid is not None:
            for strike in self.ACTIVE_STRIKES:
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.1, 0.7)
                delta = self._bs_delta(ve_mid, strike, t_now, sigma_k)
                option_deltas[strike] = delta
                option_delta_now += delta * float(state.position.get(self._option_symbol(strike), 0))
        if delta_4000 > 0.0:
            option_delta_now += delta_4000 * float(state.position.get(self._option_symbol(4000), 0))
        current_net_delta = float(state.position.get(self.VE, 0)) + option_delta_now
        ve_cash_position = int(state.position.get(self.VE, 0))
        pending_buy_delta = 0.0
        pending_sell_delta = 0.0
        result: dict[str, list[Order]] = {}
        option_models: dict[int, dict[str, float]] = {}
        for strike in self.ACTIVE_STRIKES:
            symbol = self._option_symbol(strike)
            depth = state.order_depths.get(symbol)
            if depth is None or ve_mid is None:
                result[symbol] = []
                continue
            mid = self._mid_price(depth)
            if mid is None:
                result[symbol] = []
                continue
            sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.1, 0.7)
            bias_adj = 0.6 * float(store['b'].get(str(strike), 0.0))
            own_book_alpha = self._option_book_alpha(strike, depth, store)
            signal_spot = max(1.0, ve_signal_spot)
            fair_now = self._bs_call(signal_spot, strike, t_now, sigma_k) + bias_adj + own_book_alpha
            fair_end = self._bs_call(max(1.0, ve_fair), strike, t_end, sigma_k) + bias_adj + 0.55 * own_book_alpha
            micro_signal = self._option_micro_signal(strike, mid, ve_mid, store)
            carry_penalty = max(0.0, mid - fair_end)
            surface_residual = option_surface_residual.get(strike, 0.0)
            market_iv = self._implied_vol(mid, ve_mid, strike, t_now, sigma_k)
            vega = self._bs_vega(max(1.0, ve_mid), strike, t_now, sigma_k)
            edge_seashells = abs(market_iv - sigma_k) * vega
            edge_excess = max(0.0, edge_seashells - self.OPTION_MIN_EDGE[strike])
            edge_multiplier = self._clamp(edge_excess / self.OPTION_EDGE_SCALE[strike], 0.0, 2.5)
            option_queue = self._clamp(self._queue_pressure(symbol, depth, store), -40.0, 40.0)
            buy_toxicity, sell_toxicity = self._side_toxicity(depth, option_queue)
            option_vol_regime = self._clamp(0.55 + 0.45 * ve_vol_regime, 0.8, 2.0)
            granger_alpha = self._granger_option_alpha(strike, mid, store)
            score = fair_now - mid - 0.04 * carry_penalty + 0.3 * own_book_alpha + 0.18 * micro_signal - self.OPTION_SURFACE_RV_COEF[strike] * surface_residual + self.GRANGER_SCORE_COEF.get(strike, 0.0) * granger_alpha
            if strike == 5400:
                score -= 0.35 * max(0.0, fair_end - fair_now)
                score += 0.05 * own_book_alpha
            elif strike == 5200:
                score += 0.04 * own_book_alpha + 0.06 * max(0.0, ve_trend_signal)
            elif strike == 5500:
                score -= 0.18 * max(0.0, fair_end - fair_now)
                score += 0.1 * max(0.0, ve_trend_signal)
            else:
                score += 0.08 * own_book_alpha
            score *= self.OPTION_ALPHA_SHRINK
            target = self._round_target(score * edge_multiplier * self.OPTION_TARGET_COEF[strike], self.OPTION_TARGET_CAP[strike])
            max_toxicity = max(buy_toxicity, sell_toxicity)
            tox_soft = self.OPTION_TOXICITY_TARGET_SOFT.get(strike)
            tox_hard = self.OPTION_TOXICITY_TARGET_HARD.get(strike)
            if tox_soft is not None and max_toxicity > tox_soft:
                shrink = 1.0 + 0.65 * (max_toxicity - tox_soft)
                if tox_hard is not None and max_toxicity > tox_hard:
                    shrink += 0.8 * (max_toxicity - tox_hard)
                target = self._round_target(target / shrink, self.OPTION_TARGET_CAP[strike])
            vol_soft = self.OPTION_VOL_TARGET_SOFT.get(strike)
            vol_hard = self.OPTION_VOL_TARGET_HARD.get(strike)
            if vol_soft is not None and option_vol_regime > vol_soft:
                vol_shrink = 1.0 + 0.75 * (option_vol_regime - vol_soft)
                if vol_hard is not None and option_vol_regime > vol_hard:
                    vol_shrink += 0.9 * (option_vol_regime - vol_hard)
                target = self._round_target(target / vol_shrink, self.OPTION_TARGET_CAP[strike])
            tail_soft = self.OPTION_TAIL_RESIDUAL_SOFT.get(strike)
            tail_hard = self.OPTION_TAIL_RESIDUAL_HARD.get(strike)
            buy_tail_pressure = 0.0
            sell_tail_pressure = 0.0
            if tail_soft is not None:
                buy_tail_pressure = max(0.0, surface_residual - tail_soft) + 0.8 * max(0.0, micro_signal - 0.1) + 0.7 * max(0.0, own_book_alpha - 0.05) + 0.45 * max(0.0, wing_bearish - 0.8)
                sell_tail_pressure = max(0.0, -surface_residual - tail_soft) + 0.8 * max(0.0, -micro_signal - 0.1) + 0.7 * max(0.0, -own_book_alpha - 0.05)
                abs_resid = abs(surface_residual)
                if abs_resid > tail_soft:
                    shrink = 1.0 + self.OPTION_TAIL_TARGET_SHRINK.get(strike, 0.0) * (abs_resid - tail_soft)
                    if tail_hard is not None and abs_resid > tail_hard:
                        shrink += self.OPTION_TAIL_TARGET_HARD_SHRINK.get(strike, 0.0) * (abs_resid - tail_hard)
                    if target > 0:
                        shrink += 0.28 * buy_tail_pressure
                    elif target < 0:
                        shrink += 0.28 * sell_tail_pressure
                    target = self._round_target(target / shrink, self.OPTION_TARGET_CAP[strike])
            ve_pos_norm = abs(ve_cash_position) / max(1.0, float(self.POSITION_LIMITS[self.VE]))
            if target * ve_cash_position > 0:
                buffer_shrink = self.OPTION_BUFFER_SHRINK
                if ve_pos_norm > self.OPTION_BUFFER_POS_HARD:
                    buffer_shrink = self.OPTION_BUFFER_HARD_SHRINK
                elif ve_pos_norm <= self.OPTION_BUFFER_POS_SOFT:
                    buffer_shrink = 1.0 + 0.55 * (self.OPTION_BUFFER_SHRINK - 1.0)
                target = self._round_target(target / buffer_shrink, self.OPTION_TARGET_CAP[strike])
            if ve_confirm_up and target > 0 or (ve_confirm_down and target < 0):
                target = self._round_target(target / self.OPTION_EXTREME_STATE_SHRINK, self.OPTION_TARGET_CAP[strike])
            if ve_unconfirm_up and target < 0 or (ve_unconfirm_down and target > 0):
                target = self._round_target(target / self.OPTION_EXTREME_STATE_SHRINK, self.OPTION_TARGET_CAP[strike])
            option_models[strike] = {'mid': mid, 'fair_now': fair_now, 'fair_end': fair_end, 'score': score, 'target': float(target), 'delta': option_deltas.get(strike, 0.0), 'micro_signal': micro_signal, 'book_alpha': own_book_alpha, 'edge': edge_seashells, 'edge_mult': edge_multiplier, 'granger_alpha': granger_alpha, 'buy_toxicity': buy_toxicity, 'sell_toxicity': sell_toxicity, 'vol_regime': option_vol_regime, 'surface_residual': surface_residual, 'buy_tail_pressure': buy_tail_pressure, 'sell_tail_pressure': sell_tail_pressure}
        for strike in self.OPTION_PRIORITY:
            symbol = self._option_symbol(strike)
            depth = state.order_depths.get(symbol)
            model = option_models.get(strike)
            if depth is None or model is None:
                continue
            position = int(projected_positions.get(symbol, state.position.get(symbol, 0)))
            if state.timestamp < self.OPTION_WARMUP_END and position == 0:
                result[symbol] = []
                continue
            target = int(model['target'])
            fair_now = model['fair_now']
            fair_end = model['fair_end']
            delta = max(0.05, option_deltas.get(strike, 0.0))
            score = model['score']
            micro_signal = model['micro_signal']
            own_book_alpha = float(model.get('book_alpha', 0.0))
            edge_seashells = float(model.get('edge', 0.0))
            edge_multiplier = float(model.get('edge_mult', 0.0))
            granger_alpha = float(model.get('granger_alpha', 0.0))
            buy_toxicity = float(model.get('buy_toxicity', 0.0))
            sell_toxicity = float(model.get('sell_toxicity', 0.0))
            option_vol_regime = float(model.get('vol_regime', 1.0))
            buy_tail_pressure = float(model.get('buy_tail_pressure', 0.0))
            sell_tail_pressure = float(model.get('sell_tail_pressure', 0.0))
            if state.timestamp < self.OPTION_WARMUP_END:
                target = 0
                score = 0.0
                micro_signal = 0.0
                own_book_alpha = 0.0
                edge_seashells = 0.0
                edge_multiplier = 0.0
            buy_room_delta = max(0, int((self.DELTA_LIMIT - (current_net_delta + pending_buy_delta)) / delta))
            sell_room_delta = max(0, int((self.DELTA_LIMIT + (current_net_delta - pending_sell_delta)) / delta))
            orders: list[Order] = []
            target_gap = target - position
            if target_gap > 0:
                buy_cap = min(target_gap, buy_room_delta)
                allow_take_buy = edge_seashells >= self.OPTION_MIN_EDGE[strike]
                if strike == 5400:
                    allow_take_buy = allow_take_buy and (score > 0.55 or position < -8 or (micro_signal > 0.2 and own_book_alpha > 0.06 and (target_gap >= 6)))
                elif strike == 5200:
                    allow_take_buy = allow_take_buy and (score > 0.3 or (ve_trend_signal > 1.1 and micro_signal > 0.08) or position < -4)
                elif strike == 5500:
                    allow_take_buy = allow_take_buy and (score > 0.34 or (ve_trend_signal > 1.2 and micro_signal > 0.1) or position < -3)
                elif strike == 5300:
                    allow_take_buy = allow_take_buy and (score > 0.42 or position < -6)
                allow_take_buy = allow_take_buy and score > self.OPTION_EXTRA_TAKE_SCORE.get(strike, 0.0) * buy_toxicity
                tail_disable = self.OPTION_TAIL_DISABLE.get(strike)
                if tail_disable is not None:
                    allow_take_buy = allow_take_buy and (not (buy_tail_pressure > tail_disable and position >= 0))
                disable_level = self.OPTION_SMALL_LEG_DISABLE.get(strike)
                if disable_level is not None:
                    allow_take_buy = allow_take_buy and (not (max(buy_toxicity, option_vol_regime) > disable_level and position >= 0))
                if ve_cash_position > 0 and position >= 0:
                    allow_take_buy = allow_take_buy and ve_pos_norm <= self.OPTION_BUFFER_POS_SOFT
                if allow_take_buy:
                    take_edge = max(0.05, self.OPTION_TAKE_EDGE[strike] - self.MICRO_TAKE_ADJUST[strike] * max(0.0, micro_signal))
                    take_edge = max(0.05, take_edge - self.GRANGER_TAKE_ADJUST.get(strike, 0.0) * max(0.0, granger_alpha) + 0.1 * buy_toxicity)
                    take_edge += self.OPTION_TAIL_TAKE_EDGE.get(strike, 0.0) * buy_tail_pressure
                    take_limit = fair_now - take_edge
                    taken, position, bought, _ = self._take_book(symbol, depth, position, take_limit, None, buy_cap=buy_cap)
                    orders.extend(taken)
                    pending_buy_delta += bought * delta
            elif target_gap < 0:
                sell_cap = min(-target_gap, sell_room_delta)
                allow_take_sell = edge_seashells >= self.OPTION_MIN_EDGE[strike]
                if strike == 5400:
                    allow_take_sell = allow_take_sell and (score < -0.55 or position > 8 or (micro_signal < -0.2 and own_book_alpha < -0.06 and (target_gap <= -6)))
                elif strike == 5200:
                    allow_take_sell = allow_take_sell and (score < -0.38 or ve_trend_signal < -1.0 or position > 4)
                elif strike == 5500:
                    allow_take_sell = allow_take_sell and (score < -0.42 or ve_trend_signal < -1.1 or position > 3)
                elif strike == 5300:
                    allow_take_sell = allow_take_sell and (score < -0.42 or position > 6)
                allow_take_sell = allow_take_sell and score < -self.OPTION_EXTRA_TAKE_SCORE.get(strike, 0.0) * sell_toxicity
                tail_disable = self.OPTION_TAIL_DISABLE.get(strike)
                if tail_disable is not None:
                    allow_take_sell = allow_take_sell and (not (sell_tail_pressure > tail_disable and position <= 0))
                disable_level = self.OPTION_SMALL_LEG_DISABLE.get(strike)
                if disable_level is not None:
                    allow_take_sell = allow_take_sell and (not (max(sell_toxicity, option_vol_regime) > disable_level and position <= 0))
                if ve_cash_position < 0 and position <= 0:
                    allow_take_sell = allow_take_sell and ve_pos_norm <= self.OPTION_BUFFER_POS_SOFT
                if allow_take_sell:
                    take_edge = max(0.05, self.OPTION_TAKE_EDGE[strike] - self.MICRO_TAKE_ADJUST[strike] * max(0.0, -micro_signal))
                    take_edge = max(0.05, take_edge - self.GRANGER_TAKE_ADJUST.get(strike, 0.0) * max(0.0, -granger_alpha) + 0.1 * sell_toxicity)
                    take_edge += self.OPTION_TAIL_TAKE_EDGE.get(strike, 0.0) * sell_tail_pressure
                    take_limit = fair_now + take_edge
                    taken, position, _, sold = self._take_book(symbol, depth, position, None, take_limit, sell_cap=sell_cap)
                    orders.extend(taken)
                    pending_sell_delta += sold * delta
            target_gap = target - position
            buy_room_delta = max(0, int((self.DELTA_LIMIT - (current_net_delta + pending_buy_delta)) / delta))
            sell_room_delta = max(0, int((self.DELTA_LIMIT + (current_net_delta - pending_sell_delta)) / delta))
            reservation_shift = self.OPTION_RESERVATION_SHIFT[strike] * self._clamp((target - position) / max(1.0, float(self.POSITION_LIMITS[symbol])), -1.0, 1.0)
            granger_shift = self.GRANGER_QUOTE_SKEW.get(strike, 0.0) * granger_alpha
            passive_buy_ref = min(fair_now - self.OPTION_PASSIVE_EDGE[strike] + self.MICRO_QUOTE_SKEW[strike] * max(0.0, micro_signal) + self.OPTION_EXTRA_QUOTE_SKEW[strike] * max(0.0, own_book_alpha), fair_end + 0.75) + reservation_shift + granger_shift - (self.OPTION_TOXICITY_QUOTE[strike] + self.OPTION_PASSIVE_TOXICITY_EDGE.get(strike, 0.0)) * buy_toxicity - self.OPTION_RV_QUOTE * max(0.0, option_vol_regime - 1.0) - self.OPTION_TAIL_PASSIVE_EDGE.get(strike, 0.0) * buy_tail_pressure
            passive_sell_ref = max(fair_now + self.OPTION_PASSIVE_EDGE[strike] - self.MICRO_QUOTE_SKEW[strike] * max(0.0, -micro_signal) - self.OPTION_EXTRA_QUOTE_SKEW[strike] * max(0.0, -own_book_alpha), fair_end + 0.25) + reservation_shift + granger_shift + (self.OPTION_TOXICITY_QUOTE[strike] + self.OPTION_PASSIVE_TOXICITY_EDGE.get(strike, 0.0)) * sell_toxicity + self.OPTION_RV_QUOTE * max(0.0, option_vol_regime - 1.0) + self.OPTION_TAIL_PASSIVE_EDGE.get(strike, 0.0) * sell_tail_pressure
            enable_bid = edge_multiplier > 0.35 and (score > 0.0 or position < target)
            if strike in self.BID_FIRST_STRIKES:
                enable_bid = enable_bid or position <= 0
            enable_ask = edge_multiplier > 0.35 and (position > 0 or score < 0.0 or position > target)
            min_edge_mult = self.OPTION_PASSIVE_MIN_EDGE_MULT.get(strike, 0.35)
            enable_bid = enable_bid and edge_multiplier > min_edge_mult * (1.0 + 0.35 * buy_toxicity)
            enable_ask = enable_ask and edge_multiplier > min_edge_mult * (1.0 + 0.35 * sell_toxicity)
            disable_level = self.OPTION_SMALL_LEG_DISABLE.get(strike)
            if disable_level is not None:
                enable_bid = enable_bid and (not (max(buy_toxicity, option_vol_regime) > disable_level and position >= 0))
                enable_ask = enable_ask and (not (max(sell_toxicity, option_vol_regime) > disable_level and position <= 0))
            tail_disable = self.OPTION_TAIL_DISABLE.get(strike)
            if tail_disable is not None:
                enable_bid = enable_bid and (not (buy_tail_pressure > tail_disable and position >= 0))
                enable_ask = enable_ask and (not (sell_tail_pressure > tail_disable and position <= 0))
            enable_bid = enable_bid and buy_toxicity < self.OPTION_TOXICITY_DISABLE[strike]
            enable_ask = enable_ask and sell_toxicity < self.OPTION_TOXICITY_DISABLE[strike]
            base_size = self.OPTION_BASE_SIZE[strike]
            if target_gap > 0:
                base_size += min(8, max(0, target_gap) // 20)
            elif target_gap < 0:
                base_size += min(8, max(0, -target_gap) // 20)
            if strike in self.STICKY_STRIKES and micro_signal > 0.2:
                base_size += 2
            if strike in self.RESPONSIVE_STRIKES and abs(micro_signal) > 0.8:
                base_size += 1
            if edge_multiplier < 0.75:
                base_size = max(1, base_size // 2)
            base_size = max(1, int(round(base_size / (1.0 + self.OPTION_RV_SIZE_CUT * max(0.0, option_vol_regime - 1.0)))))
            base_size = max(1, int(round(base_size / (1.0 + self.OPTION_TAIL_SIZE_CUT.get(strike, 0.0) * max(buy_tail_pressure, sell_tail_pressure)))))
            bid_mult = max(0.25, 1.0 - self.OPTION_TOXICITY_SIZE_CUT[strike] * buy_toxicity)
            ask_mult = max(0.25, 1.0 - self.OPTION_TOXICITY_SIZE_CUT[strike] * sell_toxicity)
            passive, bid_size, ask_size = self._passive_quotes(symbol, depth, position, target, passive_buy_ref, passive_sell_ref, base_size, enable_bid=enable_bid and buy_room_delta > 0, enable_ask=enable_ask and sell_room_delta > 0, bid_size_mult=bid_mult, ask_size_mult=ask_mult)
            filtered: list[Order] = []
            used_bid = 0
            used_ask = 0
            for order in passive:
                if order.quantity > 0:
                    qty_cap = min(buy_room_delta - used_bid, self._allowable_buy(symbol, position))
                    qty = min(order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, qty))
                        used_bid += qty
                else:
                    qty_cap = min(sell_room_delta - used_ask, self._allowable_sell(symbol, position))
                    qty = min(-order.quantity, max(0, qty_cap))
                    if qty > 0:
                        filtered.append(Order(order.symbol, order.price, -qty))
                        used_ask += qty
            orders.extend(filtered)
            pending_buy_delta += used_bid * delta
            pending_sell_delta += used_ask * delta
            projected_positions[symbol] = position
            result[symbol] = self._compress_orders(orders)
        symbol_4000 = self._option_symbol(4000)
        opt4000_orders: list[Order] = []
        base_opt4000_position = int(projected_positions.get(symbol_4000, state.position.get(symbol_4000, 0)))
        opt4000_position = base_opt4000_position
        ve_option_signal = self._clamp(1.2 * float(ve_book.get('imbalance') or 0.0) + 2.2 * float(ve_book.get('micro_dev') or 0.0), -1.0, 1.0)
        projected_option_delta_pre4000 = delta_4000 * float(opt4000_position)
        for strike in self.ACTIVE_STRIKES:
            projected_option_delta_pre4000 += option_deltas.get(strike, 0.0) * float(projected_positions.get(self._option_symbol(strike), state.position.get(self._option_symbol(strike), 0)))
        current_net_delta_pre4000 = float(state.position.get(self.VE, 0)) + projected_option_delta_pre4000
        if depth_4000 is not None and mid_4000 is not None and fair_4000 is not None and delta_4000 > 0.0:
            spread_4000 = self._spread(depth_4000)
            opt4000_cap = self.OPTION4000_SOFT_CAP
            delta_pressure = self._clamp(current_net_delta_pre4000 / max(1.0, self.DELTA_LIMIT), -1.0, 1.0)
            inv_pressure = self._clamp(opt4000_position / max(1.0, float(opt4000_cap)), -1.5, 1.5)
            center_4000 = fair_4000 - 2.8 * inv_pressure - 3.2 * delta_pressure
            edge_4000 = self.OPTION4000_EDGE + 0.08 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
            bid_mult_4000 = 1.0
            ask_mult_4000 = 1.0
            if ve_option_signal > 0.1:
                center_4000 += 0.35
                bid_mult_4000 = 1.18
                ask_mult_4000 = 0.88
            elif ve_option_signal < -0.1:
                center_4000 -= 0.35
                bid_mult_4000 = 0.88
                ask_mult_4000 = 1.18
            buy_room_delta_4000 = max(0, int((self.DELTA_LIMIT - current_net_delta_pre4000) / max(0.05, delta_4000)))
            sell_room_delta_4000 = max(0, int((self.DELTA_LIMIT + current_net_delta_pre4000) / max(0.05, delta_4000)))
            passive_4000, _, _ = self._passive_quotes(
                symbol_4000,
                depth_4000,
                opt4000_position,
                0,
                center_4000 - edge_4000,
                center_4000 + edge_4000,
                self.OPTION4000_BASE_SIZE,
                enable_bid=spread_4000 >= self.OPTION4000_MIN_SPREAD and opt4000_position < opt4000_cap and current_net_delta_pre4000 < self.DELTA_LIMIT - 5.0,
                enable_ask=spread_4000 >= self.OPTION4000_MIN_SPREAD and opt4000_position > -opt4000_cap and current_net_delta_pre4000 > -self.DELTA_LIMIT + 5.0,
                bid_size_mult=bid_mult_4000,
                ask_size_mult=ask_mult_4000,
            )
            used_buy_4000 = 0
            used_sell_4000 = 0
            for order in passive_4000:
                if order.quantity > 0:
                    qty_cap = min(self._allowable_buy(symbol_4000, opt4000_position), buy_room_delta_4000 - used_buy_4000, opt4000_cap - opt4000_position)
                    qty = min(order.quantity, max(0, qty_cap))
                    if qty > 0:
                        opt4000_orders.append(Order(order.symbol, order.price, qty))
                        used_buy_4000 += qty
                else:
                    qty_cap = min(self._allowable_sell(symbol_4000, opt4000_position), sell_room_delta_4000 - used_sell_4000, opt4000_cap + opt4000_position)
                    qty = min(-order.quantity, max(0, qty_cap))
                    if qty > 0:
                        opt4000_orders.append(Order(order.symbol, order.price, -qty))
                        used_sell_4000 += qty
            if state.timestamp >= 95000 and abs(opt4000_position) > max(8, opt4000_cap // 3):
                cross_edge_4000 = 2.8 + 0.12 * max(0.0, spread_4000 - self.OPTION4000_MIN_SPREAD)
                crossed_4000, opt4000_position_after, _, _ = self._cross_toward_target(symbol_4000, depth_4000, opt4000_position, 0, fair_4000, max_step=max(4, self.OPTION4000_BASE_SIZE), cross_edge=cross_edge_4000)
                if crossed_4000:
                    opt4000_orders = crossed_4000 + opt4000_orders
                    opt4000_position = opt4000_position_after
        projected_positions[symbol_4000] = base_opt4000_position + sum((int(order.quantity) for order in opt4000_orders))
        result[symbol_4000] = self._compress_orders(opt4000_orders)
        ve_position = int(state.position.get(self.VE, 0))
        hydro_position = int(state.position.get(self.HYDRO, 0))
        projected_option_delta = 0.0
        if ve_mid is not None and delta_4000 > 0.0:
            projected_option_delta += delta_4000 * float(projected_positions.get(symbol_4000, state.position.get(symbol_4000, 0)))
        if ve_mid is not None:
            for strike in self.ACTIVE_STRIKES:
                symbol = self._option_symbol(strike)
                sigma_k = self._clamp(sigma_base + self.STRIKE_SIGMA_OFFSET.get(strike, 0.0), 0.1, 0.7)
                delta = self._bs_delta(ve_mid, strike, t_now, sigma_k)
                projected_option_delta += delta * float(projected_positions.get(symbol, state.position.get(symbol, 0)))
        ve_alpha_target = 0
        if ve_mid is not None:
            target_signal = (ve_fair - ve_mid) * self.CASH_TARGET_COEF[self.VE] * (1.0 - 0.25 * ve_regime)
            if wing_bearish > 1.0:
                target_signal -= 10.0 * wing_bearish
            target_signal += 5.5 * ve_flow_alpha
            target_signal += self.VE_TREND_TARGET_COEF * ve_trend_signal
            if ve_confirm_up:
                if target_signal > 0:
                    target_signal *= self.VE_CONFIRM_FOLLOW_BOOST
                elif target_signal < 0:
                    target_signal *= self.VE_CONFIRM_REVERSE_SHRINK
            elif ve_confirm_down:
                if target_signal < 0:
                    target_signal *= self.VE_CONFIRM_FOLLOW_BOOST
                elif target_signal > 0:
                    target_signal *= self.VE_CONFIRM_REVERSE_SHRINK
            elif ve_unconfirm_up:
                if target_signal > 0:
                    target_signal *= self.VE_UNCONFIRM_FOLLOW_SHRINK
                elif target_signal < 0:
                    target_signal *= self.VE_UNCONFIRM_REVERT_BOOST
            elif ve_unconfirm_down:
                if target_signal < 0:
                    target_signal *= self.VE_UNCONFIRM_FOLLOW_SHRINK
                elif target_signal > 0:
                    target_signal *= self.VE_UNCONFIRM_REVERT_BOOST
            base_cap = min(self.POSITION_LIMITS[self.VE], self.CASH_TARGET_CAP[self.VE] + self.VE_TREND_TARGET_CAP)
            if ve_confirm_up or ve_confirm_down:
                base_cap = int(round(min(self.POSITION_LIMITS[self.VE], base_cap * self.VE_CONFIRM_TARGET_EXPAND)))
            elif ve_unconfirm_up or ve_unconfirm_down:
                base_cap = int(round(max(36, base_cap / self.VE_UNCONFIRM_TARGET_SHRINK)))
            if ve_vol_regime > self.VE_CROSS_VOL_SOFT:
                base_cap = int(round(max(30, base_cap / (1.0 + self.VE_VOL_TARGET_SHRINK * (ve_vol_regime - self.VE_CROSS_VOL_SOFT)))))
            ve_alpha_target = self._round_target(target_signal, base_cap)
        ve_target_desired = int(self._clamp(ve_alpha_target - projected_option_delta, -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE]))
        hydro_norm = hydro_position / max(1.0, float(self.POSITION_LIMITS[self.HYDRO]))
        ve_norm = ve_position / max(1.0, float(self.POSITION_LIMITS[self.VE]))
        pair_same_side = max(0.0, hydro_norm * ve_norm)
        gross_load = abs(hydro_norm) + abs(ve_norm)
        gross_opposite = hydro_position * ve_position < 0
        if pair_same_side > self.PAIR_COORD_SOFT and ve_target_desired * hydro_position > 0:
            pair_shrink = 1.0 + self.PAIR_TARGET_SHRINK * (pair_same_side - self.PAIR_COORD_SOFT)
            if pair_same_side > self.PAIR_COORD_HARD:
                pair_shrink += self.VE_SAME_SIDE_TARGET_SHRINK * (pair_same_side - self.PAIR_COORD_HARD)
            ve_target_desired = int(self._clamp(round(ve_target_desired / pair_shrink), -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE]))
        ve_target_norm = abs(ve_position) / max(1.0, float(self.POSITION_LIMITS[self.VE]))
        if ve_target_desired * ve_position > 0:
            if ve_target_norm > self.VE_TARGET_SAME_SIDE_HARD:
                ve_target_desired = int(round(ve_target_desired / (1.0 + 1.2 * (ve_target_norm - self.VE_TARGET_SAME_SIDE_HARD))))
            elif ve_target_norm > self.VE_TARGET_SAME_SIDE_SOFT:
                ve_target_desired = int(round(ve_target_desired / (1.0 + 0.7 * (ve_target_norm - self.VE_TARGET_SAME_SIDE_SOFT))))
        ve_state = 'confirm_up' if ve_confirm_up else 'confirm_down' if ve_confirm_down else 'unconfirm_up' if ve_unconfirm_up else 'unconfirm_down' if ve_unconfirm_down else 'flat'
        prev_ve_target = int(store.get('vt', 0))
        prev_ve_state = str(store.get('vs', 'flat'))
        ve_target = ve_target_desired
        if ve_state != prev_ve_state:
            blend = self.VE_TARGET_SIGN_FLIP_BLEND if ve_target_desired * prev_ve_target < 0 else self.VE_TARGET_STATE_BLEND
            ve_target = int(round(blend * prev_ve_target + (1.0 - blend) * ve_target_desired))
        elif ve_target_desired * prev_ve_target > 0:
            if abs(ve_target_desired) > abs(prev_ve_target) + self.VE_TARGET_SWITCH_BUFFER:
                ve_target = int(round(self.VE_TARGET_EXPAND_BLEND * prev_ve_target + (1.0 - self.VE_TARGET_EXPAND_BLEND) * ve_target_desired))
            elif abs(ve_target_desired) + self.VE_TARGET_SWITCH_BUFFER < abs(prev_ve_target):
                ve_target = int(round(self.VE_TARGET_REDUCE_BLEND * prev_ve_target + (1.0 - self.VE_TARGET_REDUCE_BLEND) * ve_target_desired))
        if abs(ve_target_desired - prev_ve_target) <= self.VE_TARGET_SWITCH_BUFFER:
            ve_target = ve_target_desired
        ve_target = self._quantize_target(int(self._clamp(ve_target, -self.POSITION_LIMITS[self.VE], self.POSITION_LIMITS[self.VE])), self.VE_TARGET_STEP, self.POSITION_LIMITS[self.VE])
        ve_soft_limit = self._soft_position_limit(self.VE, state.timestamp)
        if ve_soft_limit < self.POSITION_LIMITS[self.VE]:
            ve_target = self._quantize_target(int(self._clamp(ve_target, -ve_soft_limit, ve_soft_limit)), self.VE_TARGET_STEP, ve_soft_limit)
        hydro_fair_simple = self._hydro_fair_simple(hydro_book, store)
        hydro_trend_signal = self._clamp(self.HYDRO_TREND_SIGNAL_COEF_RET * hydro_ret_ema + self.HYDRO_TREND_SIGNAL_COEF_IMB * hydro_imbalance + self.HYDRO_TREND_SIGNAL_COEF_GAP * hydro_gap, -3.0, 3.0)
        hydro_trade_fair = hydro_fair_simple + self._clamp(self.HYDRO_TREND_FAIR_SHIFT * hydro_trend_signal, -5.0, 5.0)
        hydro_take_edge = self.HYDRO_SIMPLE_TAKE_EDGE
        hydro_quote_edge = self.HYDRO_SIMPLE_QUOTE_EDGE
        hydro_passive_size = self.HYDRO_SIMPLE_PASSIVE_SIZE
        if abs(hydro_trend_signal) >= self.HYDRO_TREND_STRONG:
            hydro_take_edge += self.HYDRO_TREND_TAKE_EDGE
            hydro_quote_edge += self.HYDRO_TREND_QUOTE_EDGE
            hydro_passive_size = min(hydro_passive_size, self.HYDRO_TREND_PASSIVE_SIZE)
        hydro_quote_edge += self.HYDRO_RV_QUOTE * max(0.0, hydro_vol_regime - 1.0)
        hydro_passive_size = max(6, int(round(hydro_passive_size / (1.0 + self.HYDRO_RV_SIZE_CUT * max(0.0, hydro_vol_regime - 1.0)))))
        hydro_buy_toxicity, hydro_sell_toxicity = self._side_toxicity(hydro_depth, hydro_dqp)
        hydro_position = int(state.position.get(self.HYDRO, 0))
        hydro_soft_limit = self._soft_position_limit(self.HYDRO, state.timestamp)
        hydro_pos_norm = abs(hydro_position) / max(1.0, float(self.POSITION_LIMITS[self.HYDRO]))
        hydro_confirm = 0.0
        if abs(hydro_lag1_ret) > self.HYDRO_CONFIRM_RET:
            hydro_confirm = math.copysign(1.0, hydro_lag1_ret) * hydro_gap
        hydro_confirm_up = hydro_confirm > self.HYDRO_CONFIRM_SOFT
        hydro_confirm_down = hydro_confirm < -self.HYDRO_CONFIRM_SOFT
        hydro_hard_up = hydro_confirm > self.HYDRO_CONFIRM_HARD
        hydro_hard_down = hydro_confirm < -self.HYDRO_CONFIRM_HARD
        hydro_unconfirm_up = hydro_lag1_ret > self.HYDRO_UNCONFIRM_RET and hydro_gap < self.HYDRO_UNCONFIRM_GAP and (not hydro_confirm_up)
        hydro_unconfirm_down = hydro_lag1_ret < -self.HYDRO_UNCONFIRM_RET and hydro_gap > -self.HYDRO_UNCONFIRM_GAP and (not hydro_confirm_down)
        hydro_bid_mult = max(0.25, 1.0 - self.HYDRO_TOXICITY_SIZE_CUT * hydro_buy_toxicity)
        hydro_ask_mult = max(0.25, 1.0 - self.HYDRO_TOXICITY_SIZE_CUT * hydro_sell_toxicity)
        hydro_enable_bid = hydro_buy_toxicity < self.HYDRO_TOXICITY_DISABLE
        hydro_enable_ask = hydro_sell_toxicity < self.HYDRO_TOXICITY_DISABLE
        hydro_enable_buy_take = True
        hydro_enable_sell_take = True
        if hydro_confirm_up:
            hydro_quote_edge += self.HYDRO_CONFIRM_QUOTE_ADD * min(2.0, hydro_confirm - self.HYDRO_CONFIRM_SOFT)
            hydro_take_edge += 0.25
            hydro_enable_sell_take = hydro_position > max(6, int(0.06 * self.POSITION_LIMITS[self.HYDRO]))
            if hydro_hard_up and hydro_position <= max(10, int(0.1 * self.POSITION_LIMITS[self.HYDRO])):
                hydro_enable_ask = False
            elif hydro_position > max(26, int(0.26 * self.POSITION_LIMITS[self.HYDRO])):
                hydro_quote_edge += 0.2
                hydro_ask_mult *= 0.82
            else:
                hydro_ask_mult *= max(0.25, 1.0 - self.HYDRO_CONFIRM_SIZE_CUT * min(1.5, hydro_confirm))
        elif hydro_confirm_down:
            hydro_quote_edge += self.HYDRO_CONFIRM_QUOTE_ADD * min(2.0, -hydro_confirm - self.HYDRO_CONFIRM_SOFT)
            hydro_take_edge += 0.45
            hydro_enable_buy_take = hydro_position < -max(6, int(0.06 * self.POSITION_LIMITS[self.HYDRO]))
            hydro_ask_mult *= 1.1
            hydro_passive_size = max(8, int(round(hydro_passive_size * 0.9)))
            if hydro_hard_down and hydro_position >= -max(14, int(0.14 * self.POSITION_LIMITS[self.HYDRO])):
                hydro_enable_bid = False
            elif hydro_position < -max(26, int(0.26 * self.POSITION_LIMITS[self.HYDRO])):
                hydro_quote_edge += 0.18
                hydro_bid_mult *= 0.82
            else:
                hydro_bid_mult *= max(0.15, 1.0 - 1.15 * self.HYDRO_CONFIRM_SIZE_CUT * min(1.5, -hydro_confirm))
        elif hydro_unconfirm_up:
            hydro_quote_edge = max(1.6, hydro_quote_edge - self.HYDRO_UNCONFIRM_QUOTE_CUT)
            hydro_enable_buy_take = False
            hydro_bid_mult *= max(0.25, 1.0 - self.HYDRO_UNCONFIRM_CHASE_SIZE_CUT)
            hydro_ask_mult *= self.HYDRO_UNCONFIRM_REVERT_SIZE_BOOST
            hydro_passive_size = max(hydro_passive_size, self.HYDRO_TREND_PASSIVE_SIZE)
        elif hydro_unconfirm_down:
            hydro_quote_edge = max(1.6, hydro_quote_edge - self.HYDRO_UNCONFIRM_QUOTE_CUT)
            hydro_enable_sell_take = False
            hydro_take_edge = max(1.4, hydro_take_edge - 0.2)
            hydro_ask_mult *= max(0.35, 1.0 - 0.75 * self.HYDRO_UNCONFIRM_CHASE_SIZE_CUT)
            hydro_bid_mult *= 1.25 * self.HYDRO_UNCONFIRM_REVERT_SIZE_BOOST
            hydro_passive_size = max(hydro_passive_size, int(round(1.15 * self.HYDRO_TREND_PASSIVE_SIZE)))
        if state.timestamp <= self.EARLY_PAIR_WINDOW and abs(ve_position) >= self.EARLY_VE_HEAVY * self.POSITION_LIMITS[self.VE]:
            if ve_position < 0 and hydro_position <= 0 and (not hydro_hard_down):
                hydro_enable_ask = False
                hydro_enable_sell_take = False
            elif ve_position > 0 and hydro_position >= 0 and (not hydro_hard_up):
                hydro_enable_bid = False
                hydro_enable_buy_take = False
        hydro_inventory_cap = self._hydro_inventory_cap(hydro_mid, hydro_trade_fair, hydro_imbalance, hydro_trend_signal, hydro_confirm)
        hydro_inventory_cap = min(hydro_inventory_cap, hydro_soft_limit)
        hydro_side = 0
        hydro_signed_edge = 0.0
        if hydro_mid is not None:
            if hydro_trade_fair > hydro_mid + self.HYDRO_FAIR_DEADBAND:
                hydro_side = 1
            elif hydro_trade_fair < hydro_mid - self.HYDRO_FAIR_DEADBAND:
                hydro_side = -1
            if hydro_position != 0:
                hydro_signed_edge = math.copysign(1.0, hydro_position) * (hydro_trade_fair - hydro_mid)
        prev_hydro_count = int(store.get('hc', 0))
        hydro_wrong_sign = 0
        if hydro_position > 0 and hydro_side <= 0 and (hydro_confirm_down or hydro_unconfirm_down or hydro_trend_signal < -0.45):
            hydro_wrong_sign = 1
        elif hydro_position < 0 and hydro_side >= 0 and (hydro_confirm_up or hydro_unconfirm_up or hydro_trend_signal > 0.45):
            hydro_wrong_sign = -1
        if hydro_wrong_sign > 0:
            hydro_retreat_count = prev_hydro_count + 1 if prev_hydro_count > 0 else 1
        elif hydro_wrong_sign < 0:
            hydro_retreat_count = prev_hydro_count - 1 if prev_hydro_count < 0 else -1
        elif prev_hydro_count > 0:
            hydro_retreat_count = prev_hydro_count - 1
        elif prev_hydro_count < 0:
            hydro_retreat_count = prev_hydro_count + 1
        else:
            hydro_retreat_count = 0
        store['hc'] = hydro_retreat_count
        prev_harvest_count = int(store.get('hh', 0))
        hydro_harvest_sign = 0
        if self.HYDRO_HARVEST_START <= state.timestamp <= self.HYDRO_HARVEST_END and hydro_pos_norm >= self.HYDRO_HARVEST_POS:
            if hydro_position > 0:
                hydro_strong_same = hydro_confirm_up or hydro_trend_signal > 0.95
                if hydro_side <= 0 or hydro_signed_edge <= self.HYDRO_HARVEST_EDGE_HARD or hydro_signed_edge < self.HYDRO_HARVEST_EDGE_SOFT and not hydro_strong_same:
                    hydro_harvest_sign = 1
            elif hydro_position < 0:
                hydro_strong_same = hydro_confirm_down or hydro_trend_signal < -0.95
                if hydro_side >= 0 or hydro_signed_edge <= self.HYDRO_HARVEST_EDGE_HARD or hydro_signed_edge < self.HYDRO_HARVEST_EDGE_SOFT and not hydro_strong_same:
                    hydro_harvest_sign = -1
        if hydro_harvest_sign > 0:
            hydro_harvest_count = prev_harvest_count + 1 if prev_harvest_count > 0 else 1
        elif hydro_harvest_sign < 0:
            hydro_harvest_count = prev_harvest_count - 1 if prev_harvest_count < 0 else -1
        elif prev_harvest_count > 0:
            hydro_harvest_count = prev_harvest_count - 1
        elif prev_harvest_count < 0:
            hydro_harvest_count = prev_harvest_count + 1
        else:
            hydro_harvest_count = 0
        store['hh'] = hydro_harvest_count
        if hydro_side > 0 and hydro_position >= hydro_inventory_cap:
            hydro_enable_bid = False
            hydro_enable_buy_take = False
            hydro_quote_edge += 0.15
            hydro_ask_mult *= 1.1
        elif hydro_side < 0 and hydro_position <= -hydro_inventory_cap:
            hydro_enable_ask = False
            hydro_enable_sell_take = False
            hydro_quote_edge += 0.15
            hydro_bid_mult *= 1.1
        if hydro_position > 0 and hydro_pos_norm > self.HYDRO_WRONGWAY_POS and (hydro_confirm_down or (gross_opposite and gross_load > self.HYDRO_GROSS_OPPOSITE_SOFT and hydro_unconfirm_down)):
            hydro_enable_bid = False
            hydro_enable_buy_take = False
            hydro_quote_edge = max(1.4, hydro_quote_edge - self.HYDRO_WRONGWAY_QUOTE_CUT)
            hydro_bid_mult *= 0.7
            hydro_ask_mult *= 1.0 + self.HYDRO_WRONGWAY_UNWIND_BOOST
        elif hydro_position < 0 and hydro_pos_norm > self.HYDRO_WRONGWAY_POS and (hydro_confirm_up or (gross_opposite and gross_load > self.HYDRO_GROSS_OPPOSITE_SOFT and hydro_unconfirm_up)):
            hydro_enable_ask = False
            hydro_enable_sell_take = False
            hydro_quote_edge = max(1.4, hydro_quote_edge - self.HYDRO_WRONGWAY_QUOTE_CUT)
            hydro_ask_mult *= 0.7
            hydro_bid_mult *= 1.0 + self.HYDRO_WRONGWAY_UNWIND_BOOST
        if state.timestamp >= self.HYDRO_LATE_NOADD_START and hydro_pos_norm >= self.HYDRO_LATE_NOADD_POS and hydro_signed_edge < self.HYDRO_LATE_NOADD_EDGE:
            hydro_inventory_cap = min(hydro_inventory_cap, self.HYDRO_LATE_NOADD_CAP)
            hydro_quote_edge = max(1.2, hydro_quote_edge - self.HYDRO_LATE_UNLOAD_QUOTE_CUT)
            if hydro_position > 0:
                hydro_enable_bid = False
                hydro_enable_buy_take = False
                hydro_ask_mult *= self.HYDRO_LATE_UNLOAD_MULT
                if state.timestamp >= self.HYDRO_LATE_NOADD_HARD or hydro_signed_edge <= self.HYDRO_LATE_NOADD_EDGE_HARD:
                    hydro_ask_mult *= 1.08
            elif hydro_position < 0:
                hydro_enable_ask = False
                hydro_enable_sell_take = False
                hydro_bid_mult *= self.HYDRO_LATE_UNLOAD_MULT
                if state.timestamp >= self.HYDRO_LATE_NOADD_HARD or hydro_signed_edge <= self.HYDRO_LATE_NOADD_EDGE_HARD:
                    hydro_bid_mult *= 1.08
        hydro_harvest_cap = None
        hydro_harvest_mag = abs(hydro_harvest_count)
        if hydro_harvest_mag >= self.HYDRO_HARVEST_PERSIST_SOFT:
            hydro_inventory_cap = min(hydro_inventory_cap, self.HYDRO_HARVEST_CAP_SOFT)
            hydro_quote_edge = max(1.2, hydro_quote_edge - self.HYDRO_HARVEST_QUOTE_CUT)
            if hydro_position > 0:
                hydro_enable_bid = False
                hydro_enable_buy_take = False
                hydro_ask_mult *= self.HYDRO_HARVEST_UNLOAD_MULT
                hydro_harvest_cap = self.HYDRO_HARVEST_CAP_HARD if hydro_harvest_mag >= self.HYDRO_HARVEST_PERSIST_HARD or hydro_signed_edge <= self.HYDRO_HARVEST_EDGE_HARD or hydro_side <= 0 else self.HYDRO_HARVEST_CAP_SOFT
            elif hydro_position < 0:
                hydro_enable_ask = False
                hydro_enable_sell_take = False
                hydro_bid_mult *= self.HYDRO_HARVEST_UNLOAD_MULT
                hydro_harvest_cap = self.HYDRO_HARVEST_CAP_HARD if hydro_harvest_mag >= self.HYDRO_HARVEST_PERSIST_HARD or hydro_signed_edge <= self.HYDRO_HARVEST_EDGE_HARD or hydro_side >= 0 else self.HYDRO_HARVEST_CAP_SOFT
        pair_both_confirm = hydro_confirm_up and ve_confirm_up or (hydro_confirm_down and ve_confirm_down)
        pair_governor = 0.0
        if hydro_position * ve_target > 0:
            pair_governor = max(0.0, pair_same_side - self.PAIR_GOV_SOFT)
            if pair_governor > 0.0:
                if pair_both_confirm:
                    pair_governor *= self.PAIR_CONFIRM_RELIEF
                pair_scale = 1.0 + 2.0 * pair_governor
                if hydro_position > 0 and ve_target > 0:
                    if pair_same_side > self.PAIR_GOV_HARD and (not pair_both_confirm):
                        hydro_enable_bid = False
                    if pair_same_side > self.HYDRO_PAIR_TAKE_DISABLE and (not pair_both_confirm):
                        hydro_enable_buy_take = False
                    if pair_same_side > self.PAIR_GOV_HARD:
                        hydro_ask_mult *= 1.0 + self.HYDRO_PAIR_UNWIND_BOOST * pair_scale
                elif hydro_position < 0 and ve_target < 0:
                    if pair_same_side > self.PAIR_GOV_HARD and (not pair_both_confirm):
                        hydro_enable_ask = False
                    if pair_same_side > self.HYDRO_PAIR_TAKE_DISABLE and (not pair_both_confirm):
                        hydro_enable_sell_take = False
                    if pair_same_side > self.PAIR_GOV_HARD:
                        hydro_bid_mult *= 1.0 + self.HYDRO_PAIR_UNWIND_BOOST * pair_scale
        hydro_unwind_target = hydro_position
        hydro_retreat_mag = abs(hydro_retreat_count)
        if hydro_position > 0 and hydro_pos_norm > 0.88 and hydro_retreat_count >= self.HYDRO_RETREAT_PERSIST_SOFT:
            if hydro_confirm_down or (gross_opposite and gross_load > self.HYDRO_GROSS_OPPOSITE_SOFT and ve_position < 0 and hydro_side <= 0) or state.timestamp >= self.HYDRO_RETREAT_LATE_TS and hydro_side <= 0:
                hydro_unwind_target = min(hydro_unwind_target, self.HYDRO_RETREAT_CAP_HARD if hydro_retreat_mag >= self.HYDRO_RETREAT_PERSIST_HARD else self.HYDRO_RETREAT_CAP_SOFT)
        elif hydro_position < 0 and hydro_pos_norm > 0.88 and hydro_retreat_count <= -self.HYDRO_RETREAT_PERSIST_SOFT:
            if hydro_confirm_up or (gross_opposite and gross_load > self.HYDRO_GROSS_OPPOSITE_SOFT and ve_position > 0 and hydro_side >= 0) or state.timestamp >= self.HYDRO_RETREAT_LATE_TS and hydro_side >= 0:
                hydro_unwind_target = max(hydro_unwind_target, -self.HYDRO_RETREAT_CAP_HARD if hydro_retreat_mag >= self.HYDRO_RETREAT_PERSIST_HARD else -self.HYDRO_RETREAT_CAP_SOFT)
        hydro_unwind_step = self.HYDRO_RETREAT_STEP if hydro_unwind_target != hydro_position else 0
        hydro_unwind_edge = self.HYDRO_RETREAT_EDGE
        if hydro_harvest_cap is not None:
            if hydro_position > 0:
                hydro_unwind_target = min(hydro_unwind_target, hydro_harvest_cap)
            elif hydro_position < 0:
                hydro_unwind_target = max(hydro_unwind_target, -hydro_harvest_cap)
            if hydro_unwind_target != hydro_position:
                hydro_unwind_step = max(hydro_unwind_step, self.HYDRO_HARVEST_STEP)
                hydro_unwind_edge = min(hydro_unwind_edge, self.HYDRO_HARVEST_UNWIND_EDGE)
        if state.timestamp >= self.HYDRO_LATE_RETREAT_START and hydro_pos_norm >= self.HYDRO_LATE_RETREAT_POS and hydro_signed_edge < self.HYDRO_LATE_RETREAT_EDGE:
            if hydro_position > 0:
                late_cap = self.HYDRO_LATE_RETREAT_CAP_SOFT
                if state.timestamp >= self.HYDRO_LATE_RETREAT_HARD or hydro_signed_edge <= self.HYDRO_LATE_RETREAT_EDGE_HARD:
                    late_cap = self.HYDRO_LATE_RETREAT_CAP_HARD
                hydro_unwind_target = min(hydro_unwind_target, late_cap)
            elif hydro_position < 0:
                late_cap = self.HYDRO_LATE_RETREAT_CAP_SOFT
                if state.timestamp >= self.HYDRO_LATE_RETREAT_HARD or hydro_signed_edge <= self.HYDRO_LATE_RETREAT_EDGE_HARD:
                    late_cap = self.HYDRO_LATE_RETREAT_CAP_HARD
                hydro_unwind_target = max(hydro_unwind_target, -late_cap)
            if hydro_unwind_target != hydro_position:
                hydro_unwind_step = max(hydro_unwind_step, self.HYDRO_LATE_RETREAT_STEP)
                hydro_unwind_edge = min(hydro_unwind_edge, self.HYDRO_LATE_RETREAT_UNWIND_EDGE)
        result[self.HYDRO] = self._trade_delta_one(product=self.HYDRO, fair=hydro_trade_fair, book=hydro_book, position=hydro_position, take_edge=hydro_take_edge, quote_edge=hydro_quote_edge, passive_size=hydro_passive_size, buy_take_adjust=self.HYDRO_TOXICITY_TAKE * hydro_buy_toxicity, sell_take_adjust=self.HYDRO_TOXICITY_TAKE * hydro_sell_toxicity, buy_quote_adjust=self.HYDRO_TOXICITY_QUOTE * hydro_buy_toxicity, sell_quote_adjust=self.HYDRO_TOXICITY_QUOTE * hydro_sell_toxicity, enable_bid=hydro_enable_bid, enable_ask=hydro_enable_ask, bid_size_mult=hydro_bid_mult, ask_size_mult=hydro_ask_mult, enable_buy_take=hydro_enable_buy_take, enable_sell_take=hydro_enable_sell_take, target=hydro_unwind_target, unwind_step=hydro_unwind_step, unwind_edge=hydro_unwind_edge, soft_limit=hydro_soft_limit)
        ve_orders: list[Order] = []
        if ve_depth is not None and ve_mid is not None:
            ve_buy_toxicity, ve_sell_toxicity = self._side_toxicity(ve_depth, ve_dqp)
            ve_take_edge = self.CASH_TAKE_EDGE[self.VE] + 0.25 * wing_bearish
            take_buy_limit = ve_fair - ve_take_edge
            take_sell_limit = ve_fair + ve_take_edge
            if ve_trend_signal >= self.VE_TREND_STRONG:
                take_buy_limit += 0.5
                take_sell_limit += 0.7
            elif ve_trend_signal <= -self.VE_TREND_STRONG:
                take_buy_limit -= 0.7
                take_sell_limit -= 0.5
            if ve_disloc_adj > 1.0 and ve_imbalance > 0.15 and (wing_bearish < 0.8):
                take_buy_limit += 0.75
            if ve_trade_flow > 0.9 and wing_bearish < 1.0:
                take_buy_limit += 0.55
            if ve_disloc_adj < -1.0 or wing_bearish > 1.3:
                take_sell_limit -= 0.5
            if ve_trade_flow < -0.9:
                take_sell_limit -= 0.45
            if ve_confirm_up:
                take_sell_limit += 0.35
                take_buy_limit += 0.2
            elif ve_confirm_down:
                take_buy_limit -= 0.35
                take_sell_limit -= 0.2
            elif ve_unconfirm_up:
                take_buy_limit -= 0.18
                take_sell_limit -= 0.1
            elif ve_unconfirm_down:
                take_sell_limit += 0.18
                take_buy_limit += 0.1
            take_buy_limit -= 0.25 * ve_buy_toxicity
            take_sell_limit += 0.25 * ve_sell_toxicity
            ve_buy_cap = max(0, ve_soft_limit - ve_position)
            ve_sell_cap = max(0, ve_soft_limit + ve_position)
            taken, ve_position, _, _ = self._take_book(self.VE, ve_depth, ve_position, take_buy_limit, take_sell_limit, buy_cap=ve_buy_cap, sell_cap=ve_sell_cap)
            ve_orders.extend(taken)
            ve_cross_toxicity = max(ve_buy_toxicity, ve_sell_toxicity)
            ve_cross_max_step = 38 if abs(ve_trend_signal) > self.VE_TREND_STRONG or abs(ve_disloc_adj) > 1.1 or abs(ve_imbalance) > 0.18 or (abs(ve_trade_flow) > 0.95) else 22
            ve_cross_max_step = max(6, int(round(ve_cross_max_step * max(0.25, 1.0 - 0.38 * ve_cross_toxicity))))
            ve_cross_edge = 1.35 if abs(ve_trend_signal) > self.VE_TREND_STRONG else 1.25 if (abs(ve_disloc_adj) > 1.0 or abs(ve_trade_flow) > 0.95) and wing_bearish < 1.0 else 0.85
            ve_cross_edge += 0.3 * ve_cross_toxicity
            cross_dir = 0
            if ve_target > ve_position:
                cross_dir = 1
            elif ve_target < ve_position:
                cross_dir = -1
            if ve_confirm_up and cross_dir < 0:
                ve_cross_edge += self.VE_CONFIRM_CROSS_EDGE * min(2.0, ve_confirm - self.VE_CONFIRM_SOFT)
                ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + self.VE_CONFIRM_CROSS_STEP_CUT * min(2.0, ve_confirm)))))
            elif ve_confirm_down and cross_dir > 0:
                ve_cross_edge += self.VE_CONFIRM_CROSS_EDGE * min(2.0, -ve_confirm - self.VE_CONFIRM_SOFT)
                ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + self.VE_CONFIRM_CROSS_STEP_CUT * min(2.0, -ve_confirm)))))
            elif ve_unconfirm_up and cross_dir > 0:
                ve_cross_edge += self.VE_UNCONFIRM_CROSS_EDGE
                ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + self.VE_UNCONFIRM_CROSS_STEP_CUT))))
            elif ve_unconfirm_down and cross_dir < 0:
                ve_cross_edge += self.VE_UNCONFIRM_CROSS_EDGE
                ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + self.VE_UNCONFIRM_CROSS_STEP_CUT))))
            shock_same_dir = cross_dir != 0 and cross_dir * ve_lag1_ret > self.VE_SHOCK_CROSS_RET
            if shock_same_dir:
                shock_excess = cross_dir * ve_lag1_ret - self.VE_SHOCK_CROSS_RET
                ve_cross_edge += self.VE_SHOCK_CROSS_EDGE * shock_excess
                ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + self.VE_SHOCK_CROSS_STEP_CUT * shock_excess))))
            if ve_cross_toxicity > self.VE_CROSS_TOXICITY_SOFT:
                ve_cross_edge += self.VE_CROSS_TOXICITY_EDGE * (ve_cross_toxicity - self.VE_CROSS_TOXICITY_SOFT)
                ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + self.VE_CROSS_TOXICITY_STEP_CUT * (ve_cross_toxicity - self.VE_CROSS_TOXICITY_SOFT)))))
            pair_cross_pressure = 0.0
            if ve_target * hydro_position > 0:
                pair_cross_pressure = max(0.0, pair_same_side - self.PAIR_COORD_SOFT)
                if pair_cross_pressure > 0.0:
                    ve_cross_edge += self.PAIR_CROSS_EDGE * pair_cross_pressure
                    ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + self.PAIR_CROSS_STEP_CUT * pair_cross_pressure))))
            if ve_vol_regime > self.VE_CROSS_VOL_SOFT:
                ve_cross_edge += self.VE_CROSS_VOL_EDGE * (ve_vol_regime - self.VE_CROSS_VOL_SOFT)
                ve_cross_max_step = max(3, int(round(ve_cross_max_step / (1.0 + self.VE_CROSS_VOL_STEP_CUT * (ve_vol_regime - self.VE_CROSS_VOL_SOFT)))))
            ve_cross_allowed = ve_vol_regime < self.VE_RV_CROSS_HARD
            ve_cross_allowed = ve_cross_allowed and ve_cross_toxicity < self.VE_CROSS_TOXICITY_HARD
            ve_cross_allowed = ve_cross_allowed and ve_vol_regime < self.VE_CROSS_VOL_HARD
            ve_cross_allowed = ve_cross_allowed and (not (wing_bearish > self.VE_CROSS_WING_HARD and ve_vol_regime > self.VE_CROSS_VOL_SOFT))
            ve_cross_allowed = ve_cross_allowed and (not (shock_same_dir and ve_cross_toxicity > self.VE_SHOCK_CROSS_TOX))
            ve_cross_allowed = ve_cross_allowed and (not (pair_same_side > self.PAIR_COORD_HARD and ve_target * hydro_position > 0))
            ve_cross_allowed = ve_cross_allowed and (not (ve_hard_up and cross_dir < 0 or (ve_hard_down and cross_dir > 0)))
            if ve_cross_allowed:
                if ve_vol_regime >= self.VE_RV_CROSS_SOFT:
                    ve_cross_max_step = max(4, int(round(ve_cross_max_step / (1.0 + 1.1 * (ve_vol_regime - self.VE_RV_CROSS_SOFT)))))
                    ve_cross_edge += 0.55 * (ve_vol_regime - self.VE_RV_CROSS_SOFT)
                crossed, ve_position, _, _ = self._cross_toward_target(self.VE, ve_depth, ve_position, ve_target, ve_fair, max_step=ve_cross_max_step, cross_edge=ve_cross_edge)
                ve_orders.extend(crossed)
            ve_enable_bid = wing_bearish < 1.8 or ve_position < 0
            ve_enable_ask = True
            if ve_trend_signal >= self.VE_TREND_STRONG and ve_position <= ve_target + self.VE_TREND_HOLD_BAND:
                ve_enable_ask = False
            elif ve_trend_signal <= -self.VE_TREND_STRONG and ve_position >= ve_target - self.VE_TREND_HOLD_BAND:
                ve_enable_bid = False
            ve_enable_bid = ve_enable_bid and ve_buy_toxicity < self.VE_TOXICITY_DISABLE
            ve_enable_ask = ve_enable_ask and ve_sell_toxicity < self.VE_TOXICITY_DISABLE
            ve_quote_edge = self.CASH_QUOTE_EDGE[self.VE] + self.VE_RV_QUOTE * max(0.0, ve_vol_regime - 1.0)
            ve_base_size = self.CASH_BASE_SIZE[self.VE] + (4 if abs(ve_disloc_adj) > 1.2 else 0) + (2 if abs(ve_trade_flow) > 1.0 else 0) + (2 if abs(ve_trend_signal) > self.VE_TREND_STRONG else 0)
            ve_base_size = max(8, int(round(ve_base_size / (1.0 + self.VE_RV_SIZE_CUT * max(0.0, ve_vol_regime - 1.0)))))
            ve_bid_mult = max(0.35, 1.0 - self.VE_TOXICITY_SIZE_CUT * ve_buy_toxicity)
            ve_ask_mult = max(0.35, 1.0 - self.VE_TOXICITY_SIZE_CUT * ve_sell_toxicity)
            if ve_confirm_up:
                ve_quote_edge += self.VE_CONFIRM_QUOTE_ADD * min(2.0, ve_confirm - self.VE_CONFIRM_SOFT)
                if ve_hard_up and ve_position <= ve_target + self.VE_TREND_HOLD_BAND:
                    ve_enable_ask = False
                else:
                    ve_ask_mult *= max(0.35, 1.0 - self.VE_CONFIRM_SIZE_CUT * min(1.5, ve_confirm))
            elif ve_confirm_down:
                ve_quote_edge += self.VE_CONFIRM_QUOTE_ADD * min(2.0, -ve_confirm - self.VE_CONFIRM_SOFT)
                if ve_hard_down and ve_position >= ve_target - self.VE_TREND_HOLD_BAND:
                    ve_enable_bid = False
                else:
                    ve_bid_mult *= max(0.35, 1.0 - self.VE_CONFIRM_SIZE_CUT * min(1.5, -ve_confirm))
            elif ve_unconfirm_up:
                ve_quote_edge = max(0.9, ve_quote_edge - self.VE_UNCONFIRM_QUOTE_CUT)
                ve_bid_mult *= max(0.35, 1.0 - self.VE_UNCONFIRM_CHASE_SIZE_CUT)
                ve_ask_mult *= self.VE_UNCONFIRM_REVERT_SIZE_BOOST
            elif ve_unconfirm_down:
                ve_quote_edge = max(0.9, ve_quote_edge - self.VE_UNCONFIRM_QUOTE_CUT)
                ve_ask_mult *= max(0.35, 1.0 - self.VE_UNCONFIRM_CHASE_SIZE_CUT)
                ve_bid_mult *= self.VE_UNCONFIRM_REVERT_SIZE_BOOST
            ve_reservation_shift = self.VE_RESERVATION_SHIFT * self._clamp((ve_target - ve_position) / max(1.0, float(self.POSITION_LIMITS[self.VE])), -1.0, 1.0)
            if ve_confirm_up:
                if ve_position > ve_target + self.VE_CONFIRM_UNWIND_BAND:
                    ve_enable_ask = True
                    if ve_position > ve_target + self.VE_CONFIRM_UNWIND_HARD_BAND:
                        ve_quote_edge += 0.18
                        ve_ask_mult *= 0.82
                        ve_reservation_shift -= 1.35 * self.VE_CONFIRM_RESERVATION_BOOST
                    else:
                        ve_quote_edge += 0.08
                        ve_ask_mult *= 0.94
                        ve_reservation_shift -= 0.75 * self.VE_CONFIRM_RESERVATION_BOOST
                elif ve_position < ve_target - self.VE_CONFIRM_UNWIND_BAND:
                    ve_enable_bid = True
                    if ve_position < ve_target - self.VE_CONFIRM_UNWIND_HARD_BAND:
                        ve_bid_mult *= 1.12
                        ve_reservation_shift += 1.2 * self.VE_CONFIRM_RESERVATION_BOOST
                    else:
                        ve_bid_mult *= 1.04
                        ve_reservation_shift += 0.7 * self.VE_CONFIRM_RESERVATION_BOOST
            elif ve_confirm_down:
                if ve_position < ve_target - self.VE_CONFIRM_UNWIND_BAND:
                    ve_enable_bid = True
                    if ve_position < ve_target - self.VE_CONFIRM_UNWIND_HARD_BAND:
                        ve_quote_edge += 0.18
                        ve_bid_mult *= 0.82
                        ve_reservation_shift += 1.35 * self.VE_CONFIRM_RESERVATION_BOOST
                    else:
                        ve_quote_edge += 0.08
                        ve_bid_mult *= 0.94
                        ve_reservation_shift += 0.75 * self.VE_CONFIRM_RESERVATION_BOOST
                elif ve_position > ve_target + self.VE_CONFIRM_UNWIND_BAND:
                    ve_enable_ask = True
                    if ve_position > ve_target + self.VE_CONFIRM_UNWIND_HARD_BAND:
                        ve_ask_mult *= 1.12
                        ve_reservation_shift -= 1.2 * self.VE_CONFIRM_RESERVATION_BOOST
                    else:
                        ve_ask_mult *= 1.04
                        ve_reservation_shift -= 0.7 * self.VE_CONFIRM_RESERVATION_BOOST
            elif ve_unconfirm_up:
                if ve_position > ve_target + self.VE_UNCONFIRM_UNWIND_BAND:
                    ve_enable_ask = True
                    ve_quote_edge = max(0.9, ve_quote_edge - 0.08)
                    ve_ask_mult *= 1.12
                    ve_reservation_shift -= self.VE_UNCONFIRM_RESERVATION_BOOST
                elif ve_position < ve_target - self.VE_UNCONFIRM_UNWIND_BAND:
                    ve_enable_bid = True
                    ve_bid_mult *= 0.88
            elif ve_unconfirm_down:
                if ve_position < ve_target - self.VE_UNCONFIRM_UNWIND_BAND:
                    ve_enable_bid = True
                    ve_quote_edge = max(0.9, ve_quote_edge - 0.08)
                    ve_bid_mult *= 1.12
                    ve_reservation_shift += self.VE_UNCONFIRM_RESERVATION_BOOST
                elif ve_position > ve_target + self.VE_UNCONFIRM_UNWIND_BAND:
                    ve_enable_ask = True
                    ve_ask_mult *= 0.88
            if pair_same_side > self.PAIR_COORD_SOFT and hydro_position != 0:
                ve_reservation_shift -= self.PAIR_RESERVATION_SHIFT * (pair_same_side - self.PAIR_COORD_SOFT) * (1.0 if hydro_position > 0 else -1.0)
            if pair_governor > 0.0 and ve_target * hydro_position > 0:
                if hydro_position > 0 and ve_target > 0 and pair_same_side > self.VE_PAIR_ADD_DISABLE and (not pair_both_confirm):
                    ve_enable_bid = False
                elif hydro_position < 0 and ve_target < 0 and pair_same_side > self.VE_PAIR_ADD_DISABLE and (not pair_both_confirm):
                    ve_enable_ask = False
            passive, _, _ = self._passive_quotes(self.VE, ve_depth, ve_position, ve_target, ve_fair - ve_quote_edge + 0.45 * max(0.0, ve_book_alpha) + 0.35 * max(0.0, ve_flow_alpha) + 0.25 * max(0.0, ve_trend_signal) + ve_reservation_shift - self.VE_TOXICITY_QUOTE * ve_buy_toxicity, ve_fair + ve_quote_edge - 0.45 * max(0.0, -ve_book_alpha) - 0.22 * min(0.0, ve_flow_alpha) + 0.3 * wing_bearish + 0.35 * max(0.0, ve_trend_signal) + ve_reservation_shift + self.VE_TOXICITY_QUOTE * ve_sell_toxicity, ve_base_size, enable_bid=ve_enable_bid, enable_ask=ve_enable_ask, bid_size_mult=ve_bid_mult, ask_size_mult=ve_ask_mult)
            ve_orders.extend(passive)
        result[self.VE] = self._compress_orders(ve_orders)
        for strike in self.EXTRA_STRIKES:
            symbol = self._option_symbol(strike)
            result.setdefault(symbol, [])
        store['t'] = int(state.timestamp)
        if hydro_mid is not None:
            store['hm'] = round(hydro_mid, 4)
        if ve_mid is not None:
            store['vm'] = round(ve_mid, 4)
        store['vt'] = int(ve_target)
        store['vs'] = ve_state
        for strike in self.ACTIVE_STRIKES:
            option_mid = option_models.get(strike, {}).get('mid')
            if option_mid is not None:
                store['m'][str(strike)] = round(float(option_mid), 4)
        for symbol, depth in state.order_depths.items():
            if symbol in store.get('q', {}):
                b1, a1 = self._best_sizes(depth)
                store['q'][symbol] = [int(b1), int(a1)]
        trader_data = self._save_store(store)
        conversions = 0
        logger.print(f"sigma={sigma_base:.4f} hydro_fair={hydro_fair_simple:.1f} ve_mid={(ve_mid if ve_mid is not None else 'na')} ve_fair={ve_fair:.2f} ve_target={ve_target} hv_reg={hydro_vol_regime:.2f} vv_reg={ve_vol_regime:.2f} opt_delta={projected_option_delta:.1f} fair4000={(round(fair_4000,2) if fair_4000 is not None else 'na')} d4500={disloc_4500:.2f} wing={wing_flow:.1f} vflow={ve_trade_flow:.2f} vsig={ve_trend_signal:.2f} hsig={hydro_trend_signal:.2f} gv={store.get('gv', [])[-3:]}")
        logger.flush(state, result, conversions, trader_data)
        return (result, conversions, trader_data)
