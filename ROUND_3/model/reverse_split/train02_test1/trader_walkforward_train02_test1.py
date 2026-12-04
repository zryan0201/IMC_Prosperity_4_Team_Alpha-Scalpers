import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ROOT = HERE.parent.parent
ROUND_ROOT = MODEL_ROOT.parent
for path in [HERE, MODEL_ROOT, ROUND_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from trader_veopt_hydro_model_g1_fill_ve_hydro_long4000 import Trader as BaseTrader


class Trader(BaseTrader):
    """Walk-forward variant: fit on train days [0, 2], evaluated on day 1."""

    STATIC_SIGMA = 0.24067213094697754
    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0018643730340744402, 5400: -0.01238906473201934}
    VE_STATE_WEIGHTS = {'anchor_dev': -0.03695750592639995,
 'continuation_flag': 0.00743578038434917,
 'imbalance_l1': 0.28633991966002853,
 'imbalance_l3': -0.04482106777448489,
 'micro_dev': -0.20305792939312017,
 'ret_1': -0.006033730979984325,
 'ret_5': -0.006033730979985224,
 'trade_imbalance_5': 0.007329944796819905}
    VE_STATE_SCALE = {'anchor_dev': (-0.5, 16.034165628940578),
 'continuation_flag': (0.0, 0.41994024065129415),
 'imbalance_l1': (0.0, 0.39505726852838113),
 'imbalance_l3': (0.0, 0.01989732653989473),
 'micro_dev': (0.0, 0.9249036999660287),
 'ret_1': (0.003282968271365328, 0.42136380550464114),
 'ret_5': (0.003282968271365328, 0.42136380550464114),
 'trade_imbalance_5': (0.0, 0.21372823130305504)}
    VE_STATE_THRESH_UP = 0.039200202468569076
    VE_STATE_THRESH_DOWN = -0.042090575892511924
    OPTION_STATE_EDGE = {('long(~8d)', 'mixed', 'normal'): -0.1820060105184967,
 ('long(~8d)', 'mixed', 'tight'): 0.24511278195478328,
 ('long(~8d)', 'mixed', 'wide'): -0.1823361823362199,
 ('long(~8d)', 'strong_down', 'normal'): -0.3673511293634891,
 ('long(~8d)', 'strong_down', 'tight'): -0.3072625698324632,
 ('long(~8d)', 'strong_down', 'wide'): -0.7025723472667976,
 ('long(~8d)', 'strong_up', 'normal'): 0.38922558922547185,
 ('long(~8d)', 'strong_up', 'tight'): 0.6994773519162757,
 ('long(~8d)', 'strong_up', 'wide'): 0.6902654867256718,
 ('mid(~7d)', 'mixed', 'normal'): -0.032790266034283005,
 ('mid(~7d)', 'mixed', 'tight'): 0.13844086021499183,
 ('mid(~7d)', 'mixed', 'wide'): 0.014176663031610482,
 ('mid(~7d)', 'strong_down', 'normal'): -0.3709957545349471,
 ('mid(~7d)', 'strong_down', 'tight'): -0.20297029702973898,
 ('mid(~7d)', 'strong_down', 'wide'): -0.5964912280701538,
 ('mid(~7d)', 'strong_up', 'normal'): 0.4100183823528771,
 ('mid(~7d)', 'strong_up', 'tight'): 0.7152631578946761,
 ('mid(~7d)', 'strong_up', 'wide'): 0.7635135135135166,
 ('short(~6d)', 'mixed', 'normal'): 0.14682002706359945,
 ('short(~6d)', 'mixed', 'tight'): -0.017671517671517672,
 ('short(~6d)', 'mixed', 'wide'): 0.12919463087248323,
 ('short(~6d)', 'strong_down', 'normal'): -0.3701836514223983,
 ('short(~6d)', 'strong_down', 'tight'): -0.042207792207792215,
 ('short(~6d)', 'strong_down', 'wide'): -0.5409388646288209,
 ('short(~6d)', 'strong_up', 'normal'): 0.4298,
 ('short(~6d)', 'strong_up', 'tight'): 0.6847290640394089,
 ('short(~6d)', 'strong_up', 'wide'): 0.6948356807511736}
    HYDRO_MODEL_SCALE = {'anchor_dev': 28.657786070063054,
 'imbalance_l1': 0.057902393350235004,
 'imbalance_l3': 0.016263346883046585,
 'micro_dev': 0.22907001575218305}
