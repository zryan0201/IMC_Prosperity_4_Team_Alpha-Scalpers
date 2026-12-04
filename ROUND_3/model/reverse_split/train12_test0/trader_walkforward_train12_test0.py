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
    """Walk-forward variant: fit on train days [1, 2], evaluated on day 0."""

    STATIC_SIGMA = 0.24332679487979939
    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.004274207633071236, 5400: -0.014030727305592433}
    VE_STATE_WEIGHTS = {'anchor_dev': -0.04283430273494123,
 'continuation_flag': 0.0013208445329141777,
 'imbalance_l1': 0.3514225870078236,
 'imbalance_l3': -0.04381105185302813,
 'micro_dev': -0.26756090319791515,
 'ret_1': -0.009677644928741458,
 'ret_5': -0.009677644928742977,
 'trade_imbalance_5': 0.00823880369667894}
    VE_STATE_SCALE = {'anchor_dev': (2.5, 16.212332948957034),
 'continuation_flag': (0.0, 0.4180180832609442),
 'imbalance_l1': (0.0, 0.39449984016872824),
 'imbalance_l3': (0.0, 0.020129009926905396),
 'micro_dev': (0.0, 0.9223554996740322),
 'ret_1': (0.008249037341143777, 0.41858880181895564),
 'ret_5': (0.008249037341143777, 0.41858880181895564),
 'trade_imbalance_5': (0.0, 0.21375047447118073)}
    VE_STATE_THRESH_UP = 0.04256957587300452
    VE_STATE_THRESH_DOWN = -0.04043777449596621
    OPTION_STATE_EDGE = {('long(~8d)', 'mixed', 'normal'): 0.057015770319461465,
 ('long(~8d)', 'mixed', 'tight'): 0.06207289293851575,
 ('long(~8d)', 'mixed', 'wide'): 0.10640301318268705,
 ('long(~8d)', 'strong_down', 'normal'): -0.3905159038013885,
 ('long(~8d)', 'strong_down', 'tight'): -0.2882352941176613,
 ('long(~8d)', 'strong_down', 'wide'): -0.6113744075829387,
 ('long(~8d)', 'strong_up', 'normal'): 0.4299135663284655,
 ('long(~8d)', 'strong_up', 'tight'): 0.6128472222222278,
 ('long(~8d)', 'strong_up', 'wide'): 0.7793427230046928,
 ('mid(~7d)', 'mixed', 'normal'): -0.00018917896327794599,
 ('mid(~7d)', 'mixed', 'tight'): 0.1620278330020215,
 ('mid(~7d)', 'mixed', 'wide'): 0.06026785714288759,
 ('mid(~7d)', 'strong_down', 'normal'): -0.4023993493289789,
 ('mid(~7d)', 'strong_down', 'tight'): -0.37062937062939605,
 ('mid(~7d)', 'strong_down', 'wide'): -0.7755376344086033,
 ('mid(~7d)', 'strong_up', 'normal'): 0.402501713502431,
 ('mid(~7d)', 'strong_up', 'tight'): 0.5748546511628,
 ('mid(~7d)', 'strong_up', 'wide'): 0.43023255813952965,
 ('short(~6d)', 'mixed', 'normal'): 0.12108872696099443,
 ('short(~6d)', 'mixed', 'tight'): -0.06666666666666667,
 ('short(~6d)', 'mixed', 'wide'): 0.13354037267080746,
 ('short(~6d)', 'strong_down', 'normal'): -0.3755042170883755,
 ('short(~6d)', 'strong_down', 'tight'): -0.14436619718309857,
 ('short(~6d)', 'strong_down', 'wide'): -0.5254329004329005,
 ('short(~6d)', 'strong_up', 'normal'): 0.45747740345110927,
 ('short(~6d)', 'strong_up', 'tight'): 0.6285425101214576,
 ('short(~6d)', 'strong_up', 'wide'): 0.821656050955414}
    HYDRO_MODEL_SCALE = {'anchor_dev': 34.77048992231056,
 'imbalance_l1': 0.057629270598795024,
 'imbalance_l3': 0.015834862624872315,
 'micro_dev': 0.23017997411410354}
