import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from trader_veopt_hydro_model_g1_fill_ve_hydro_long4000 import Trader as BaseTrader


class Trader(BaseTrader):
    """All-public-days fitted reference model (in-sample reference only)."""

    STATIC_SIGMA = 0.24195486077066464
    STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0022639749525710795, 5400: -0.013357854289192922}
    VE_STATE_WEIGHTS = {'anchor_dev': -0.042999582038318857,
 'continuation_flag': 0.004200557002880541,
 'imbalance_l1': 0.35599668530447903,
 'imbalance_l3': -0.03813821034057224,
 'micro_dev': -0.27098457058779757,
 'ret_1': -0.007026189188219044,
 'ret_5': -0.007026189188219691,
 'trade_imbalance_5': 0.003661776170614392}
    VE_STATE_SCALE = {'anchor_dev': (-0.5, 15.620806593134343),
 'continuation_flag': (0.0, 0.4190968363608918),
 'imbalance_l1': (0.0, 0.3948879135341172),
 'imbalance_l3': (0.0, 0.019912305505056273),
 'micro_dev': (0.0, 0.9243296621910613),
 'ret_1': (0.00541424644685636, 0.4195521341073717),
 'ret_5': (0.00541424644685636, 0.4195521341073717),
 'trade_imbalance_5': (0.0, 0.21273403438840013)}
    VE_STATE_THRESH_UP = 0.04039255786639221
    VE_STATE_THRESH_DOWN = -0.04328010441500453
    OPTION_STATE_EDGE = {('long(~8d)', 'mixed', 'normal'): -0.17382297551799147,
 ('long(~8d)', 'mixed', 'tight'): 0.22428330522757778,
 ('long(~8d)', 'mixed', 'wide'): -0.08769230769235666,
 ('long(~8d)', 'strong_down', 'normal'): -0.3886148787505511,
 ('long(~8d)', 'strong_down', 'tight'): -0.383647798742207,
 ('long(~8d)', 'strong_down', 'wide'): -0.6442048517519309,
 ('long(~8d)', 'strong_up', 'normal'): 0.39744880832480495,
 ('long(~8d)', 'strong_up', 'tight'): 0.656906906906782,
 ('long(~8d)', 'strong_up', 'wide'): 0.7974683544303452,
 ('mid(~7d)', 'mixed', 'normal'): 0.016497937757828533,
 ('mid(~7d)', 'mixed', 'tight'): 0.1353591160221564,
 ('mid(~7d)', 'mixed', 'wide'): 0.18668407310709237,
 ('mid(~7d)', 'strong_down', 'normal'): -0.39667318982384864,
 ('mid(~7d)', 'strong_down', 'tight'): -0.3802816901408354,
 ('mid(~7d)', 'strong_down', 'wide'): -0.7505643340857798,
 ('mid(~7d)', 'strong_up', 'normal'): 0.4124374553252887,
 ('mid(~7d)', 'strong_up', 'tight'): 0.6232665639445377,
 ('mid(~7d)', 'strong_up', 'wide'): 0.45625,
 ('short(~6d)', 'mixed', 'normal'): 0.1457507705856451,
 ('short(~6d)', 'mixed', 'tight'): -0.013636363636363636,
 ('short(~6d)', 'mixed', 'wide'): 0.2226027397260274,
 ('short(~6d)', 'strong_down', 'normal'): -0.3463928201587849,
 ('short(~6d)', 'strong_down', 'tight'): -0.26510067114093955,
 ('short(~6d)', 'strong_down', 'wide'): -0.525844930417495,
 ('short(~6d)', 'strong_up', 'normal'): 0.4490541702493551,
 ('short(~6d)', 'strong_up', 'tight'): 0.6825221238938053,
 ('short(~6d)', 'strong_up', 'wide'): 0.951851851851852}
    HYDRO_MODEL_SCALE = {'anchor_dev': 31.934681505361674,
 'imbalance_l1': 0.05793920569220502,
 'imbalance_l3': 0.016209830795187487,
 'micro_dev': 0.23044920121476029}
