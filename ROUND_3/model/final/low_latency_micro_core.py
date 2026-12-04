import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from trader_veopt_hydro_model_g1_fill_ve_hydro_long4000 import Trader as BaseTrader


class Trader(BaseTrader):
    """Low-latency tradable candidate: robust core only (no option-state-edge, no strip IV solve, micro-only VE state)."""

    ALL_PRODUCTS = [BaseTrader.HYDRO, BaseTrader.VE, BaseTrader.VEV_4000]
    STATIC_SIGMA = 0.24195486077066464
    OPTION_STRIP = []
    STRIKE_SIGMA_OFFSET = {}
    SIGMA_ALPHA = 0.0
    OPTION_STATE_EDGE = {}
    VE_STATE_WEIGHTS = {'micro_dev': -0.14789399043533635}
    VE_STATE_SCALE = {'micro_dev': (0.0, 0.9243296621910613)}
    VE_STATE_THRESH_UP = 0.0
    VE_STATE_THRESH_DOWN = 0.0
    HYDRO_MODEL_SCALE = {'anchor_dev': 31.934681505361674,
 'imbalance_l1': 0.05793920569220502,
 'imbalance_l3': 0.016209830795187487,
 'micro_dev': 0.23044920121476029}

    def _trade_imbalance_now(self, trades: list[Any], depth: Optional[Any]) -> tuple[float, int, float]:
        return 0.0, 0, 0.0

    def _ve_state_score(self, ve_mid, ve_micro, ve_imb_l1, ve_imb_l3, ve_ret, ve_trade_imb):
        median, std = self.VE_STATE_SCALE['micro_dev']
        score = self.VE_STATE_WEIGHTS['micro_dev'] * ((ve_micro - median) / max(1e-6, std))
        if score >= self.VE_STATE_THRESH_UP:
            return score, 'strong_up'
        if score <= self.VE_STATE_THRESH_DOWN:
            return score, 'strong_down'
        return score, 'mixed'
