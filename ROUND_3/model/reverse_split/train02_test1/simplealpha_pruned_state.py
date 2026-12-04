import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ROOT = HERE.parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [HERE, MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from trader_walkforward_train02_test1 import Trader as BaseTrader


class Trader(BaseTrader):
    """Keep the VEV_4000 fair-residual core, zero option state edge, and prune VE state by removing imbalance_l1 and anchor_dev."""

    VE_STATE_WEIGHTS = {'anchor_dev': 0.0,
 'continuation_flag': 0.0052823092298986355,
 'imbalance_l1': 0.0,
 'imbalance_l3': -0.031840469696684914,
 'micro_dev': -0.1442504645369871,
 'ret_1': -0.004286306372547096,
 'ret_5': -0.004286306372547734,
 'trade_imbalance_5': 0.005207124612822762}
    VE_STATE_THRESH_UP = 0.012794666884085513
    VE_STATE_THRESH_DOWN = -0.009962917742316939
    OPTION_STATE_EDGE = {('long(~8d)', 'mixed', 'normal'): 0.0,
 ('long(~8d)', 'mixed', 'tight'): 0.0,
 ('long(~8d)', 'mixed', 'wide'): 0.0,
 ('long(~8d)', 'strong_down', 'normal'): 0.0,
 ('long(~8d)', 'strong_down', 'tight'): 0.0,
 ('long(~8d)', 'strong_down', 'wide'): 0.0,
 ('long(~8d)', 'strong_up', 'normal'): 0.0,
 ('long(~8d)', 'strong_up', 'tight'): 0.0,
 ('long(~8d)', 'strong_up', 'wide'): 0.0,
 ('mid(~7d)', 'mixed', 'normal'): 0.0,
 ('mid(~7d)', 'mixed', 'tight'): 0.0,
 ('mid(~7d)', 'mixed', 'wide'): 0.0,
 ('mid(~7d)', 'strong_down', 'normal'): 0.0,
 ('mid(~7d)', 'strong_down', 'tight'): 0.0,
 ('mid(~7d)', 'strong_down', 'wide'): 0.0,
 ('mid(~7d)', 'strong_up', 'normal'): 0.0,
 ('mid(~7d)', 'strong_up', 'tight'): 0.0,
 ('mid(~7d)', 'strong_up', 'wide'): 0.0,
 ('short(~6d)', 'mixed', 'normal'): 0.0,
 ('short(~6d)', 'mixed', 'tight'): 0.0,
 ('short(~6d)', 'mixed', 'wide'): 0.0,
 ('short(~6d)', 'strong_down', 'normal'): 0.0,
 ('short(~6d)', 'strong_down', 'tight'): 0.0,
 ('short(~6d)', 'strong_down', 'wide'): 0.0,
 ('short(~6d)', 'strong_up', 'normal'): 0.0,
 ('short(~6d)', 'strong_up', 'tight'): 0.0,
 ('short(~6d)', 'strong_up', 'wide'): 0.0}
