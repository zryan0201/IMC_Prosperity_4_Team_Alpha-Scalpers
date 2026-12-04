import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from trader_veopt_hydro_model_g1_fill_ve_hydro_long4000 import Trader as BaseTrader


class Trader(BaseTrader):
    """Research candidate: no option-state-edge, micro-only VE state, full option sigma strip kept."""

    STATIC_SIGMA = 0.24195486077066464
    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0022639749525710795, 5400: -0.013357854289192922}
    VE_STATE_WEIGHTS = {'anchor_dev': 0.0,
 'continuation_flag': 0.0,
 'imbalance_l1': 0.0,
 'imbalance_l3': 0.0,
 'micro_dev': -0.14789399043533635,
 'ret_1': 0.0,
 'ret_5': 0.0,
 'trade_imbalance_5': 0.0}
    VE_STATE_SCALE = {'anchor_dev': (-0.5, 15.620806593134343),
 'continuation_flag': (0.0, 0.4190968363608918),
 'imbalance_l1': (0.0, 0.3948879135341172),
 'imbalance_l3': (0.0, 0.019912305505056273),
 'micro_dev': (0.0, 0.9243296621910613),
 'ret_1': (0.00541424644685636, 0.4195521341073717),
 'ret_5': (0.00541424644685636, 0.4195521341073717),
 'trade_imbalance_5': (0.0, 0.21273403438840013)}
    VE_STATE_THRESH_UP = 0.0
    VE_STATE_THRESH_DOWN = 0.0
    OPTION_STATE_EDGE = {}
    HYDRO_MODEL_SCALE = {'anchor_dev': 31.934681505361674,
 'imbalance_l1': 0.05793920569220502,
 'imbalance_l3': 0.016209830795187487,
 'micro_dev': 0.23044920121476029}
