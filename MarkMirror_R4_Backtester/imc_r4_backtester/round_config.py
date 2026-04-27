from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RoundConfig:
    round_num: int
    data_dir: Path
    default_days: tuple[int, ...]
    limits: dict[str, int]
    old_backtester_tmp_root: Path
    limit_breach_behavior: str


ROUND3_LIMITS = {
    "HYDROGEL_PACK": 200,
    "VELVETFRUIT_EXTRACT": 200,
    "VEV_4000": 300,
    "VEV_4500": 300,
    "VEV_5000": 300,
    "VEV_5100": 300,
    "VEV_5200": 300,
    "VEV_5300": 300,
    "VEV_5400": 300,
    "VEV_5500": 300,
    "VEV_6000": 300,
    "VEV_6500": 300,
}

ROUND4_LIMITS = ROUND3_LIMITS.copy()


def _default_data_dir(round_num: int) -> Path:
    return Path.cwd() / "data" / f"ROUND_{round_num}"


def _default_old_backtester_tmp_root(round_num: int) -> Path:
    return Path.cwd() / ".markmirror_tmp" / f"round{round_num}"


def get_round_config(round_num: int) -> RoundConfig:
    if round_num == 3:
        return RoundConfig(
            round_num=3,
            data_dir=_default_data_dir(3),
            default_days=(0, 1, 2),
            limits=ROUND3_LIMITS,
            old_backtester_tmp_root=_default_old_backtester_tmp_root(3),
            limit_breach_behavior="reject_all",
        )
    if round_num == 4:
        return RoundConfig(
            round_num=4,
            data_dir=_default_data_dir(4),
            default_days=(1, 2, 3),
            limits=ROUND4_LIMITS,
            old_backtester_tmp_root=_default_old_backtester_tmp_root(4),
            limit_breach_behavior="reject_all",
        )
    raise ValueError(f"Unsupported round: {round_num}")
