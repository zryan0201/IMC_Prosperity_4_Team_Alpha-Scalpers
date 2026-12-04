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
    """Walk-forward variant: fit on train days [0, 1], evaluated on day 2."""

    STATIC_SIGMA = 0.24154209315948413
    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0006589737398545181, 5400: -0.013789392616526647}
    VE_STATE_WEIGHTS = {'anchor_dev': -0.051784865900354846,
 'continuation_flag': 0.003886653390112498,
 'imbalance_l1': 0.39981868290463074,
 'imbalance_l3': -0.030928920438025993,
 'micro_dev': -0.3134697462706079,
 'ret_1': -0.005286791408366104,
 'ret_5': -0.00528679140836653,
 'trade_imbalance_5': -0.00460638244409673}
    VE_STATE_SCALE = {'anchor_dev': (-3.5, 14.184121833161717),
 'continuation_flag': (0.0, 0.4193244704918858),
 'imbalance_l1': (0.0, 0.3951059480152585),
 'imbalance_l3': (0.0, 0.019708178663537818),
 'micro_dev': (0.0, 0.9257259358177897),
 'ret_1': (0.0038488484958737017, 0.4186956492274949),
 'ret_5': (0.0038488484958737017, 0.4186956492274949),
 'trade_imbalance_5': (0.0, 0.21070512618245216)}
    VE_STATE_THRESH_UP = 0.03999872853485771
    VE_STATE_THRESH_DOWN = -0.045972127182848856
    OPTION_STATE_EDGE = {('long(~8d)', 'mixed', 'normal'): -0.12931995540700236,
 ('long(~8d)', 'mixed', 'tight'): 0.3172757475081946,
 ('long(~8d)', 'mixed', 'wide'): -0.03521126760572987,
 ('long(~8d)', 'strong_down', 'normal'): -0.43004676539368264,
 ('long(~8d)', 'strong_down', 'tight'): -0.658273381295023,
 ('long(~8d)', 'strong_down', 'wide'): -0.5321931589537132,
 ('long(~8d)', 'strong_up', 'normal'): 0.4371886120995279,
 ('long(~8d)', 'strong_up', 'tight'): 0.605612998522703,
 ('long(~8d)', 'strong_up', 'wide'): 1.0384615384615243,
 ('mid(~7d)', 'mixed', 'normal'): 0.030319735391418936,
 ('mid(~7d)', 'mixed', 'tight'): 0.14872798434444673,
 ('mid(~7d)', 'mixed', 'wide'): -0.09401709401704349,
 ('mid(~7d)', 'strong_down', 'normal'): -0.37633451957292136,
 ('mid(~7d)', 'strong_down', 'tight'): -0.31944444444447917,
 ('mid(~7d)', 'strong_down', 'wide'): -0.41152597402595487,
 ('mid(~7d)', 'strong_up', 'normal'): 0.4658497388509586,
 ('mid(~7d)', 'strong_up', 'tight'): 0.5802650957290106,
 ('mid(~7d)', 'strong_up', 'wide'): 0.9107142857142857,
 ('short(~6d)', 'mixed', 'normal'): 0.030319735391418936,
 ('short(~6d)', 'mixed', 'tight'): 0.14872798434444673,
 ('short(~6d)', 'mixed', 'wide'): -0.09401709401704349,
 ('short(~6d)', 'strong_down', 'normal'): -0.37633451957292136,
 ('short(~6d)', 'strong_down', 'tight'): -0.31944444444447917,
 ('short(~6d)', 'strong_down', 'wide'): -0.41152597402595487,
 ('short(~6d)', 'strong_up', 'normal'): 0.4658497388509586,
 ('short(~6d)', 'strong_up', 'tight'): 0.5802650957290106,
 ('short(~6d)', 'strong_up', 'wide'): 0.9107142857142857}
    HYDRO_MODEL_SCALE = {'anchor_dev': 32.06755371150098,
 'imbalance_l1': 0.05828254396287735,
 'imbalance_l3': 0.016523071909047803,
 'micro_dev': 0.23208065148557258}
