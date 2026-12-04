import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
for path in [HERE.parent, ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from low_latency_micro_core import Trader as BaseTrader


class Trader(BaseTrader):
    """Submission inventory-policy variant."""

    OPTION4000_SOFT_CAP = 240
    DELTA_LIMIT = 190.0
    VE_FILL_HEDGE_WEIGHT = 0.7
    OPTION4000_LATE_TARGET_FRAC = 0.4
    OPTION4000_EDGE = 5.5
    OPTION4000_BASE_SIZE = 18
