from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvaluationProfile:
    name: str
    max_timestamp: int | None
    description: str


SIMULATOR_PROFILE = EvaluationProfile(
    name="simulator",
    max_timestamp=99_900,
    description="Short-horizon simulator-like profile intended to mimic the shorter pre-results web simulator runs.",
)

OFFICIAL_PROFILE = EvaluationProfile(
    name="official",
    max_timestamp=None,
    description="Full-horizon official-like profile intended to mimic the longer final evaluation runs.",
)


PROFILE_MAP = {
    SIMULATOR_PROFILE.name: SIMULATOR_PROFILE,
    OFFICIAL_PROFILE.name: OFFICIAL_PROFILE,
}


def parse_profiles(raw: str | None) -> list[EvaluationProfile]:
    if not raw:
        return [SIMULATOR_PROFILE, OFFICIAL_PROFILE]
    profiles: list[EvaluationProfile] = []
    for item in raw.split(","):
        key = item.strip()
        if not key:
            continue
        try:
            profiles.append(PROFILE_MAP[key])
        except KeyError as exc:
            raise ValueError(f"Unsupported evaluation profile: {key}") from exc
    if not profiles:
        raise ValueError("At least one evaluation profile must be selected")
    return profiles
