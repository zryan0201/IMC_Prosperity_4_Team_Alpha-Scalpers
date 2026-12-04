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
