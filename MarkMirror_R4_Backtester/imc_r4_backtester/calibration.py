from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CalibrationPoint:
    label: str
    raw_simulator: float
    actual_simulator: float


ROUND4_SIMULATOR_CALIBRATION = [
    CalibrationPoint(label="499640", raw_simulator=3452.0, actual_simulator=4747.6845703125),
    CalibrationPoint(label="499685", raw_simulator=4114.0, actual_simulator=5314.3408203125),
]


def average_round4_simulator_uplift() -> float:
    ratios = [
        point.actual_simulator / point.raw_simulator
        for point in ROUND4_SIMULATOR_CALIBRATION
        if abs(point.raw_simulator) > 1e-9
    ]
    if not ratios:
        return 1.0
    return sum(ratios) / len(ratios)
