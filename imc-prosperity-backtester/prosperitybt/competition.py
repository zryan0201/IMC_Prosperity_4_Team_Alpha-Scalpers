from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


DEFAULT_OBSERVATION_FIELDS = (
    "bidPrice",
    "askPrice",
    "transportFees",
    "exportTariff",
    "importTariff",
    "sugarPrice",
    "sunlightIndex",
)


PROSPERITY3_LIMITS = {
    "RAINFOREST_RESIN": 50,
    "KELP": 50,
    "SQUID_INK": 50,
    "CROISSANTS": 250,
    "JAMS": 350,
    "DJEMBES": 60,
    "PICNIC_BASKET1": 60,
    "PICNIC_BASKET2": 100,
    "VOLCANIC_ROCK": 400,
    "VOLCANIC_ROCK_VOUCHER_9500": 200,
    "VOLCANIC_ROCK_VOUCHER_9750": 200,
    "VOLCANIC_ROCK_VOUCHER_10000": 200,
    "VOLCANIC_ROCK_VOUCHER_10250": 200,
    "VOLCANIC_ROCK_VOUCHER_10500": 200,
    "MAGNIFICENT_MACARONS": 75,
}


@dataclass(frozen=True)
class CompetitionSpec:
    season: str
    limits: dict[str, int]
    observation_product: str | None = None
    observation_fields: tuple[str, ...] = DEFAULT_OBSERVATION_FIELDS
    env_prefix: str = "PROSPERITYBT"
    default_position_limit: int | None = None

    def get_position_limit(self, product: str, overrides: dict[str, int] | None = None) -> int | None:
        if overrides is not None and product in overrides:
            return overrides[product]
        if product in self.limits:
            return self.limits[product]
        return self.default_position_limit

    @property
    def round_env_var(self) -> str:
        return f"{self.env_prefix}_ROUND"

    @property
    def day_env_var(self) -> str:
        return f"{self.env_prefix}_DAY"

    @property
    def season_env_var(self) -> str:
        return f"{self.env_prefix}_SEASON"


def default_spec_for(season: str) -> CompetitionSpec:
    if season == "prosperity3":
        return CompetitionSpec(
            season="prosperity3",
            limits=PROSPERITY3_LIMITS,
            observation_product="MAGNIFICENT_MACARONS",
        )

    if season == "prosperity4":
        return CompetitionSpec(
            season="prosperity4",
            limits={},
            observation_product=None,
            default_position_limit=50,
        )

    raise ValueError(f"Unsupported season '{season}'. Try prosperity3 or prosperity4.")


def load_competition_spec(season: str, config_path: Path | None = None) -> CompetitionSpec:
    base = default_spec_for(season)
    if config_path is None:
        return base

    with config_path.open("r", encoding="utf-8") as file:
        raw = json.load(file)

    merged_limits = dict(base.limits)
    merged_limits.update({key: int(value) for key, value in raw.get("limits", {}).items()})

    return CompetitionSpec(
        season=raw.get("season", base.season),
        limits=merged_limits,
        observation_product=raw.get("observation_product", base.observation_product),
        observation_fields=tuple(raw.get("observation_fields", base.observation_fields)),
        env_prefix=raw.get("env_prefix", base.env_prefix),
        default_position_limit=raw.get("default_position_limit", base.default_position_limit),
    )
