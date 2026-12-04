import sys
from pathlib import Path

MODEL_ROOT = Path(__file__).resolve().parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from trader_veopt_hydro_model_g1_walkforward_day01 import Trader as BaseTrader


class Trader(BaseTrader):
    """Simplified alpha variant generated from the walk-forward model."""

    VE_STATE_WEIGHTS = {'anchor_dev': 0.0,
 'continuation_flag': 0.0018894524087764027,
 'imbalance_l1': 0.0,
 'imbalance_l3': -0.015035743442198334,
 'micro_dev': -0.15238975738775212,
 'ret_1': -0.0025701136063863393,
 'ret_5': -0.0025701136063865466,
 'trade_imbalance_5': -0.002239340515129387}
    VE_STATE_THRESH_UP = 0.0072009585921625225
    VE_STATE_THRESH_DOWN = -0.006721629755959945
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
