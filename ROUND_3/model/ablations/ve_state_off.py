import sys
from pathlib import Path

MODEL_ROOT = Path(__file__).resolve().parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from trader_veopt_hydro_model_g1_walkforward_day01 import Trader as BaseTrader


class Trader(BaseTrader):
    """Ablation variant generated from the walk-forward day0-1 trained model."""
    VE_STATE_WEIGHTS = {'anchor_dev': 0.0,
 'continuation_flag': 0.0,
 'imbalance_l1': 0.0,
 'imbalance_l3': 0.0,
 'micro_dev': 0.0,
 'ret_1': 0.0,
 'ret_5': 0.0,
 'trade_imbalance_5': 0.0}
