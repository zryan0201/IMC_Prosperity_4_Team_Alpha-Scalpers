from __future__ import annotations

from pathlib import Path
import math

import numpy as np
import pandas as pd


ROOT = Path(".").resolve()
DATA_DIR = ROOT / "Data"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

DAYS = [2, 3, 4]
HORIZONS = [5, 10, 20]
TECH_WINDOWS = {
    "ma_fast": 20,
    "ma_mid": 50,
    "ma_slow": 100,
    "slope_lookback": 20,
    "vol_short": 20,
    "vol_long": 100,
    "mom_short": 20,
    "mom_mid": 50,
    "mom_long": 100,
    "adx": 20,
}

GROUPS = {
    "GALAXY_SOUNDS": [
        "GALAXY_SOUNDS_DARK_MATTER",
        "GALAXY_SOUNDS_BLACK_HOLES",
        "GALAXY_SOUNDS_PLANETARY_RINGS",
        "GALAXY_SOUNDS_SOLAR_WINDS",
        "GALAXY_SOUNDS_SOLAR_FLAMES",
    ],
    "SLEEP_POD": [
        "SLEEP_POD_SUEDE",
        "SLEEP_POD_LAMB_WOOL",
        "SLEEP_POD_POLYESTER",
        "SLEEP_POD_NYLON",
        "SLEEP_POD_COTTON",
    ],
    "MICROCHIP": [
        "MICROCHIP_CIRCLE",
        "MICROCHIP_OVAL",
        "MICROCHIP_SQUARE",
        "MICROCHIP_RECTANGLE",
        "MICROCHIP_TRIANGLE",
    ],
    "PEBBLES": ["PEBBLES_XS", "PEBBLES_S", "PEBBLES_M", "PEBBLES_L", "PEBBLES_XL"],
    "ROBOT": [
        "ROBOT_VACUUMING",
        "ROBOT_MOPPING",
        "ROBOT_DISHES",
        "ROBOT_LAUNDRY",
        "ROBOT_IRONING",
    ],
    "UV_VISOR": [
        "UV_VISOR_YELLOW",
        "UV_VISOR_AMBER",
        "UV_VISOR_ORANGE",
        "UV_VISOR_RED",
        "UV_VISOR_MAGENTA",
    ],
    "TRANSLATOR": [
        "TRANSLATOR_SPACE_GRAY",
        "TRANSLATOR_ASTRO_BLACK",
        "TRANSLATOR_ECLIPSE_CHARCOAL",
        "TRANSLATOR_GRAPHITE_MIST",
        "TRANSLATOR_VOID_BLUE",
    ],
    "PANEL": ["PANEL_1X2", "PANEL_2X2", "PANEL_1X4", "PANEL_2X4", "PANEL_4X4"],
    "OXYGEN_SHAKE": [
        "OXYGEN_SHAKE_MORNING_BREATH",
        "OXYGEN_SHAKE_EVENING_BREATH",
        "OXYGEN_SHAKE_MINT",
        "OXYGEN_SHAKE_CHOCOLATE",
        "OXYGEN_SHAKE_GARLIC",
    ],
    "SNACKPACK": [
        "SNACKPACK_CHOCOLATE",
        "SNACKPACK_VANILLA",
        "SNACKPACK_PISTACHIO",
        "SNACKPACK_STRAWBERRY",
        "SNACKPACK_RASPBERRY",
    ],
}

PRODUCT_TO_GROUP = {product: group for group, products in GROUPS.items() for product in products}

SIGNAL_SPECS = [
    {
        "name": "trend_mom20",
        "family": "FOLLOW",
        "regimes": {"TREND", "MIXED"},
    },
    {
        "name": "trend_breakout_ma50",
        "family": "FOLLOW",
        "regimes": {"TREND", "MIXED"},
    },
    {
        "name": "revert_ma50_atr",
        "family": "REVERT",
        "regimes": {"RANGE", "MIXED", "HIGH_VOL_UNCERTAIN"},
    },
    {
        "name": "revert_group_z",
        "family": "REVERT",
        "regimes": {"RANGE", "MIXED", "HIGH_VOL_UNCERTAIN"},
    },
    {
        "name": "imbalance_follow",
        "family": "FOLLOW",
        "regimes": {"TREND", "MIXED"},
    },
    {
        "name": "imbalance_revert",
        "family": "REVERT",
        "regimes": {"RANGE", "MIXED", "HIGH_VOL_UNCERTAIN"},
    },
]

ALLOWED_FAMILIES = {
    "TREND": {"FOLLOW"},
    "RANGE": {"REVERT"},
    "HIGH_VOL_UNCERTAIN": {"REVERT"},
    "MIXED": {"FOLLOW", "REVERT"},
}


def add_regime_features(frame: pd.DataFrame) -> pd.DataFrame:
    pf = frame.sort_values("timestamp").copy()

    close = pf["mid_price"].astype(float)
    high = pf["ask_price_1"].fillna(close).astype(float)
    low = pf["bid_price_1"].fillna(close).astype(float)
    prev_close = close.shift(1)

    pf["ma_fast_20"] = close.rolling(TECH_WINDOWS["ma_fast"], min_periods=5).mean()
    pf["ma_mid_50"] = close.rolling(TECH_WINDOWS["ma_mid"], min_periods=10).mean()
    pf["ma_slow_100"] = close.rolling(TECH_WINDOWS["ma_slow"], min_periods=20).mean()
    pf["ma_slow_slope_20"] = (
        pf["ma_slow_100"] - pf["ma_slow_100"].shift(TECH_WINDOWS["slope_lookback"])
    ) / TECH_WINDOWS["slope_lookback"]

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = pd.Series(
        np.where((up_move > down_move) & (up_move > 0), up_move, 0.0),
        index=pf.index,
    )
    minus_dm = pd.Series(
        np.where((down_move > up_move) & (down_move > 0), down_move, 0.0),
        index=pf.index,
    )
    true_range = pd.Series(
        np.maximum.reduce(
            [
                (high - low).fillna(0.0).to_numpy(),
                (high - prev_close).abs().fillna(0.0).to_numpy(),
                (low - prev_close).abs().fillna(0.0).to_numpy(),
            ]
        ),
        index=pf.index,
    )
    pf["true_range"] = true_range
    pf["atr_20"] = true_range.rolling(TECH_WINDOWS["adx"], min_periods=5).mean()
    pf["ma_slow_slope_atr_20"] = pf["ma_slow_slope_20"] / pf["atr_20"].replace(0, np.nan)
    pf["atr_norm_dist_ma50"] = (close - pf["ma_mid_50"]) / pf["atr_20"].replace(0, np.nan)

    tr_s = true_range.rolling(TECH_WINDOWS["adx"], min_periods=5).sum()
    plus_di = 100.0 * plus_dm.rolling(TECH_WINDOWS["adx"], min_periods=5).sum() / tr_s.replace(0, np.nan)
    minus_di = 100.0 * minus_dm.rolling(TECH_WINDOWS["adx"], min_periods=5).sum() / tr_s.replace(0, np.nan)
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    pf["adx_20"] = dx.rolling(TECH_WINDOWS["adx"], min_periods=5).mean()

    ret_1 = close.pct_change()
    sigma_short = ret_1.rolling(TECH_WINDOWS["vol_short"], min_periods=5).std(ddof=0)
    sigma_long = ret_1.rolling(TECH_WINDOWS["vol_long"], min_periods=20).std(ddof=0)
    pf["realized_vol_20"] = sigma_short * np.sqrt(TECH_WINDOWS["vol_short"])
    pf["realized_vol_100"] = sigma_long * np.sqrt(TECH_WINDOWS["vol_long"])

    pf["mom_20"] = close.pct_change(TECH_WINDOWS["mom_short"])
    pf["mom_50"] = close.pct_change(TECH_WINDOWS["mom_mid"])
    pf["mom_100"] = close.pct_change(TECH_WINDOWS["mom_long"])

    pf["jump_flag_3sigma"] = (ret_1.abs() > 3.0 * sigma_long.fillna(np.inf)).astype(float)
    prev_spread = pf["spread"].shift(1).replace(0, np.nan)
    pf["gap_flag_spread"] = (pf["dmid_1"].abs() > prev_spread.fillna(np.inf)).astype(float)
    pf["jump_freq_100"] = pf["jump_flag_3sigma"].rolling(TECH_WINDOWS["vol_long"], min_periods=20).mean()
    pf["gap_freq_100"] = pf["gap_flag_spread"].rolling(TECH_WINDOWS["vol_long"], min_periods=20).mean()
    return pf


def load_prices() -> pd.DataFrame:
    frames = []
    for day in DAYS:
        df = pd.read_csv(DATA_DIR / f"prices_round_5_day_{day}.csv", sep=";")
        df["day"] = day
        frames.append(df)
    prices = pd.concat(frames, ignore_index=True)
    prices["group"] = prices["product"].map(PRODUCT_TO_GROUP)
    prices["spread"] = prices["ask_price_1"] - prices["bid_price_1"]
    prices["depth1_total"] = prices["bid_volume_1"].fillna(0).abs() + prices["ask_volume_1"].fillna(0).abs()
    prices["imbalance_1"] = np.where(
        prices["depth1_total"] > 0,
        (prices["bid_volume_1"].fillna(0) - prices["ask_volume_1"].fillna(0)) / prices["depth1_total"],
        0.0,
    )
    prices = prices.sort_values(["day", "product", "timestamp"]).reset_index(drop=True)

    grp = prices.groupby(["day", "product"], sort=False)
    prices["dmid_1"] = grp["mid_price"].diff()
    prices["ret_1"] = grp["mid_price"].pct_change()
    for h in HORIZONS:
        prices[f"fwd_dmid_{h}"] = grp["mid_price"].shift(-h) - prices["mid_price"]
        prices[f"fwd_ret_{h}"] = grp["mid_price"].shift(-h) / prices["mid_price"] - 1.0

    prices["group_mid_mean"] = prices.groupby(["day", "group", "timestamp"])["mid_price"].transform("mean")
    prices["offset_from_group_mean"] = prices["mid_price"] - prices["group_mid_mean"]
    prices["offset_z_in_group_day"] = prices.groupby(["day", "group"])["offset_from_group_mean"].transform(
        lambda s: (s - s.mean()) / (s.std(ddof=0) if s.std(ddof=0) > 0 else 1.0)
    )

    regime_frames = []
    for (_, _), pf in prices.groupby(["day", "product"], sort=False):
        regime_frames.append(add_regime_features(pf))
    prices = pd.concat(regime_frames, ignore_index=True)

    rank_group = prices.groupby(["day", "product"], sort=False)
    for col in [
        "mom_20",
        "mom_50",
        "mom_100",
        "realized_vol_20",
        "realized_vol_100",
        "atr_20",
        "ma_slow_slope_atr_20",
        "jump_freq_100",
        "gap_freq_100",
        "adx_20",
    ]:
        prices[f"{col}_pct_day"] = rank_group[col].rank(pct=True)

    prices["ma_slow_slope_abs_pct_day"] = rank_group["ma_slow_slope_atr_20"].transform(lambda s: s.abs().rank(pct=True))
    prices["mom_50_abs_pct_day"] = (2.0 * (prices["mom_50_pct_day"] - 0.5).abs()).clip(0.0, 1.0)
    prices["trend_strength_pct"] = (
        0.45 * prices["adx_20_pct_day"]
        + 0.35 * prices["mom_50_abs_pct_day"]
        + 0.20 * prices["ma_slow_slope_abs_pct_day"]
    )
    prices["vol_stress_pct"] = (
        0.40 * prices["realized_vol_20_pct_day"]
        + 0.25 * prices["atr_20_pct_day"]
        + 0.20 * prices["jump_freq_100_pct_day"]
        + 0.15 * prices["gap_freq_100_pct_day"]
    )
    prices["range_strength_pct"] = (
        0.50 * (1.0 - prices["adx_20_pct_day"])
        + 0.30 * (1.0 - prices["ma_slow_slope_abs_pct_day"])
        + 0.20 * (1.0 - prices["mom_50_abs_pct_day"])
    )
    prices["regime_state"] = np.select(
        [
            prices["vol_stress_pct"] >= 0.80,
            (prices["trend_strength_pct"] >= 0.72) & (prices["vol_stress_pct"] < 0.80),
            (prices["range_strength_pct"] >= 0.72) & (prices["vol_stress_pct"] < 0.80),
        ],
        ["HIGH_VOL_UNCERTAIN", "TREND", "RANGE"],
        default="MIXED",
    )
    return prices


def make_signals(prices: pd.DataFrame) -> pd.DataFrame:
    data = prices.copy()
    data["sig_trend_mom20"] = np.select(
        [data["mom_20_pct_day"] >= 0.80, data["mom_20_pct_day"] <= 0.20],
        [1.0, -1.0],
        default=0.0,
    )
    data["sig_trend_breakout_ma50"] = np.select(
        [
            (data["adx_20_pct_day"] >= 0.60) & (data["atr_norm_dist_ma50"] >= 1.0),
            (data["adx_20_pct_day"] >= 0.60) & (data["atr_norm_dist_ma50"] <= -1.0),
        ],
        [1.0, -1.0],
        default=0.0,
    )
    data["sig_revert_ma50_atr"] = np.select(
        [data["atr_norm_dist_ma50"] >= 1.0, data["atr_norm_dist_ma50"] <= -1.0],
        [-1.0, 1.0],
        default=0.0,
    )
    data["sig_revert_group_z"] = np.select(
        [data["offset_z_in_group_day"] >= 1.0, data["offset_z_in_group_day"] <= -1.0],
        [-1.0, 1.0],
        default=0.0,
    )
    data["sig_imbalance_follow"] = np.select(
        [data["imbalance_1"] >= 0.45, data["imbalance_1"] <= -0.45],
        [1.0, -1.0],
        default=0.0,
    )
    data["sig_imbalance_revert"] = -data["sig_imbalance_follow"]
    return data


def safe_mean(series: pd.Series) -> float:
    values = pd.Series(series).replace([np.inf, -np.inf], np.nan).dropna()
    if values.empty:
        return math.nan
    return float(values.mean())


def nz(value: float, default: float = 0.0) -> float:
    if value is None or pd.isna(value):
        return default
    return float(value)


def evaluate_signals(prices: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (product, regime), pf in prices.groupby(["product", "regime_state"], sort=False):
        group = PRODUCT_TO_GROUP[product]
        regime_rows = len(pf)
        atr_scale = pf["atr_20"].replace(0, np.nan)

        for spec in SIGNAL_SPECS:
            signal = pf[f"sig_{spec['name']}"]
            active = signal != 0
            if active.sum() < 25:
                continue

            row = {
                "product": product,
                "group": group,
                "regime_state": regime,
                "signal_name": spec["name"],
                "signal_family": spec["family"],
                "n_obs": int(active.sum()),
                "regime_rows": int(regime_rows),
                "coverage": float(active.mean()),
                "signal_alignment": "REGIME_NATIVE" if regime in spec["regimes"] else "OFF_REGIME",
            }

            for h in HORIZONS:
                edge = signal[active] * pf.loc[active, f"fwd_dmid_{h}"] / atr_scale[active]
                row[f"edge_atr_{h}"] = safe_mean(edge)
                row[f"hit_rate_{h}"] = safe_mean(edge > 0)

            edge_score = (
                0.30 * nz(row.get("edge_atr_5"))
                + 0.45 * nz(row.get("edge_atr_10"))
                + 0.25 * nz(row.get("edge_atr_20"))
            )
            hit_score = (
                0.30 * (nz(row.get("hit_rate_5"), 0.5) - 0.5)
                + 0.45 * (nz(row.get("hit_rate_10"), 0.5) - 0.5)
                + 0.25 * (nz(row.get("hit_rate_20"), 0.5) - 0.5)
            )
            row["edge_score"] = edge_score
            row["hit_score"] = hit_score
            row["quality_score"] = edge_score * (1.0 + 2.0 * hit_score) * math.sqrt(row["n_obs"])
            rows.append(row)

    result = pd.DataFrame(rows)
    if result.empty:
        return result

    result["ready_flag"] = (
        (result["n_obs"] >= 40)
        & (result["coverage"] >= 0.02)
        & (result["edge_atr_10"] > 0)
        & (result["hit_rate_10"] >= 0.52)
        & (result["quality_score"] > 0)
    )
    return result.sort_values(
        ["product", "regime_state", "ready_flag", "quality_score"],
        ascending=[True, True, False, False],
    ).reset_index(drop=True)


def choose_action(best_row: pd.Series) -> str:
    regime = best_row["regime_state"]
    family = best_row["signal_family"]
    quality = best_row["quality_score"]
    edge10 = best_row["edge_atr_10"]
    hit10 = best_row["hit_rate_10"]
    on_regime = best_row["signal_alignment"] == "REGIME_NATIVE"
    coverage = best_row["coverage"]

    if regime == "HIGH_VOL_UNCERTAIN":
        if on_regime and family == "REVERT" and quality >= 6.0 and edge10 >= 0.12 and hit10 >= 0.55 and coverage <= 0.12:
            return "SMALL_REVERT"
        return "AVOID_OR_DE-RISK"

    if regime == "TREND":
        if on_regime and family == "FOLLOW" and quality >= 4.0 and edge10 >= 0.10 and hit10 >= 0.55 and 0.03 <= coverage <= 0.40:
            return "FOLLOW_READY"
        if on_regime and family == "FOLLOW" and quality >= 2.0 and edge10 >= 0.05 and hit10 >= 0.525 and coverage <= 0.45:
            return "FOLLOW_SELECTIVE"
        return "WATCH_ONLY"

    if regime == "RANGE":
        if on_regime and family == "REVERT" and quality >= 4.0 and edge10 >= 0.10 and hit10 >= 0.55 and 0.03 <= coverage <= 0.40:
            return "REVERT_READY"
        if on_regime and family == "REVERT" and quality >= 2.0 and edge10 >= 0.05 and hit10 >= 0.525 and coverage <= 0.45:
            return "REVERT_SELECTIVE"
        return "WATCH_ONLY"

    if regime == "MIXED":
        if quality >= 6.0 and edge10 >= 0.12 and hit10 >= 0.54 and coverage <= 0.15:
            return f"{family}_SELECTIVE"
        if quality >= 2.5 and edge10 >= 0.06 and hit10 >= 0.52 and coverage <= 0.30:
            return "MIXED_SELECTIVE"
        return "WATCH_ONLY"
    return "WATCH_ONLY"


def build_action_map(signal_table: pd.DataFrame) -> pd.DataFrame:
    if signal_table.empty:
        return pd.DataFrame()

    eligible = signal_table.loc[
        signal_table.apply(
            lambda row: row["signal_family"] in ALLOWED_FAMILIES.get(row["regime_state"], {row["signal_family"]}),
            axis=1,
        )
    ].copy()
    eligible["native_priority"] = (eligible["signal_alignment"] == "REGIME_NATIVE").astype(int)
    best = (
        eligible.sort_values(
            ["product", "regime_state", "native_priority", "ready_flag", "quality_score"],
            ascending=[True, True, False, False, False],
        )
        .groupby(["product", "regime_state"], as_index=False)
        .first()
    )
    best["recommended_action"] = best.apply(choose_action, axis=1)
    best["preferred_horizon"] = np.select(
        [
            best["edge_atr_10"] >= best[["edge_atr_5", "edge_atr_20"]].max(axis=1),
            best["edge_atr_5"] >= best[["edge_atr_10", "edge_atr_20"]].max(axis=1),
        ],
        [10, 5],
        default=20,
    )
    best["conviction"] = np.select(
        [
            best["recommended_action"].str.endswith("_READY"),
            best["recommended_action"].str.endswith("_SELECTIVE"),
            best["recommended_action"] == "AVOID_OR_DE-RISK",
        ],
        ["HIGH", "MEDIUM", "RISK_CONTROL"],
        default="LOW",
    )
    best["state_role"] = np.select(
        [
            best["recommended_action"].str.startswith("FOLLOW"),
            best["recommended_action"].str.startswith("REVERT") | (best["recommended_action"] == "SMALL_REVERT"),
            best["recommended_action"] == "AVOID_OR_DE-RISK",
        ],
        ["TREND_FOLLOW", "MEAN_REVERT", "RISK_OFF"],
        default="MIXED_OR_WATCH",
    )
    return best.sort_values(["product", "regime_state"]).reset_index(drop=True)


def build_product_plan(action_map: pd.DataFrame) -> pd.DataFrame:
    action_pivot = action_map.pivot(index="product", columns="regime_state", values="recommended_action")
    role_pivot = action_map.pivot(index="product", columns="regime_state", values="state_role")
    plan = pd.DataFrame({"product": sorted(action_map["product"].unique())})
    for state in ["TREND", "RANGE", "HIGH_VOL_UNCERTAIN", "MIXED"]:
        if state in action_pivot.columns:
            plan[f"{state.lower()}_action"] = plan["product"].map(action_pivot[state])
            plan[f"{state.lower()}_role"] = plan["product"].map(role_pivot[state])
    return plan


def build_markdown(action_map: pd.DataFrame, signal_table: pd.DataFrame) -> str:
    lines = [
        "# Round 5 Regime Strategy Action Map",
        "",
        "## Summary",
        "",
        "- This sheet validates signal families product-by-product, conditioned on regime state.",
        "- It does not run a combined portfolio backtest yet.",
        "- The default high-vol policy is still `AVOID_OR_DE-RISK` unless a product has unusually strong conditional evidence.",
        "",
        "## Action Counts",
        "",
    ]

    counts = action_map["recommended_action"].value_counts().sort_values(ascending=False)
    for action, count in counts.items():
        lines.append(f"- `{action}`: {count}")

    def add_section(title: str, mask: pd.Series, sort_cols: list[str]) -> None:
        subset = action_map.loc[mask].sort_values(sort_cols, ascending=[False] * len(sort_cols)).head(12)
        lines.extend(["", f"## {title}", ""])
        if subset.empty:
            lines.append("- None")
            return
        for _, row in subset.iterrows():
            lines.append(
                "- "
                f"`{row['product']}` ({row['regime_state']}) -> `{row['recommended_action']}`, "
                f"signal=`{row['signal_name']}`, horizon=`{int(row['preferred_horizon'])}`, "
                f"edge10=`{row['edge_atr_10']:.4f}`, hit10=`{row['hit_rate_10']:.3f}`, "
                f"quality=`{row['quality_score']:.3f}`"
            )

    add_section(
        "Follow-Ready Candidates",
        action_map["recommended_action"] == "FOLLOW_READY",
        ["quality_score", "edge_atr_10"],
    )
    add_section(
        "Revert-Ready Candidates",
        action_map["recommended_action"] == "REVERT_READY",
        ["quality_score", "edge_atr_10"],
    )
    add_section(
        "High-Vol Risk Control Names",
        action_map["regime_state"] == "HIGH_VOL_UNCERTAIN",
        ["quality_score", "edge_atr_10"],
    )

    mixed_top = signal_table.loc[signal_table["regime_state"] == "MIXED"].sort_values(
        ["ready_flag", "quality_score"], ascending=[False, False]
    ).head(12)
    lines.extend(["", "## Mixed-State Watchlist", ""])
    if mixed_top.empty:
        lines.append("- None")
    else:
        for _, row in mixed_top.iterrows():
            lines.append(
                "- "
                f"`{row['product']}` -> `{row['signal_name']}` ({row['signal_family']}), "
                f"edge10=`{row['edge_atr_10']:.4f}`, hit10=`{row['hit_rate_10']:.3f}`, "
                f"quality=`{row['quality_score']:.3f}`, coverage=`{row['coverage']:.3f}`"
            )

    return "\n".join(lines) + "\n"


def main() -> None:
    prices = make_signals(load_prices())
    signal_table = evaluate_signals(prices)
    action_map = build_action_map(signal_table)
    product_plan = build_product_plan(action_map)

    signal_out = RESULTS_DIR / "regime_signal_validation.csv"
    action_out = RESULTS_DIR / "regime_action_map.csv"
    plan_out = RESULTS_DIR / "regime_product_plan.csv"
    md_out = ROOT / "round5_regime_action_map.md"

    signal_table.to_csv(signal_out, index=False)
    action_map.to_csv(action_out, index=False)
    product_plan.to_csv(plan_out, index=False)
    md_out.write_text(build_markdown(action_map, signal_table))

    print(f"Wrote {signal_out}")
    print(f"Wrote {action_out}")
    print(f"Wrote {plan_out}")
    print(f"Wrote {md_out}")


if __name__ == "__main__":
    main()
