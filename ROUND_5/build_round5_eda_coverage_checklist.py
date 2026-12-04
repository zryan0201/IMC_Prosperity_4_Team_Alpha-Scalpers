#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
DATA_DIR = ROOT / "Data"
OFFICIAL_RAW_STRIDE = 1000


GROUP_MEMBERS = {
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

PRODUCT_TO_GROUP = {product: group for group, products in GROUP_MEMBERS.items() for product in products}
SNACKPAIR_MAP = {
    "SNACKPACK_CHOCOLATE": "SNACKPACK_VANILLA",
    "SNACKPACK_VANILLA": "SNACKPACK_CHOCOLATE",
    "SNACKPACK_PISTACHIO": "SNACKPACK_RASPBERRY",
    "SNACKPACK_RASPBERRY": "SNACKPACK_PISTACHIO",
}


def load_v15_active_products() -> set[str]:
    path = ROOT / "round5_v15.py"
    spec = importlib.util.spec_from_file_location("round5_v15_module_for_coverage", path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return set(module.Trader.ACTIVE_PRODUCTS)


def structure_label(code: str) -> str:
    return {
        "exact_basket": "hard basket identity",
        "pair_sum_strong": "strong pair relation",
        "pair_sum_medium": "medium pair relation",
        "group_reg_plus_pair_shadow": "group RV plus pair shadow",
        "group_reg": "group-relative shape",
    }.get(code, code)


def regime_label(code: str) -> str:
    return {
        "TREND_CANDIDATE": "trend candidate",
        "RANGE_REVERT_CANDIDATE": "range/revert candidate",
        "HIGH_VOL_UNCERTAIN": "high-vol uncertain",
        "MIXED": "mixed regime",
    }.get(code, code)


def role_label(code: str) -> str:
    return {
        "primary_basket_mm": "basket core",
        "shock_absorber_leg": "basket absorber",
        "balancer_leg": "rebalance leg",
        "primary_pair_mm": "pair core",
        "secondary_pair_mm": "pair secondary",
        "shadow_leg": "shadow leg",
        "rv_first": "RV-first",
        "passive_mm_first": "passive-MM-first",
        "quote_light": "quote-light",
    }.get(code, code)


def behavior_label(viability: Any, mode: Any, touch: Any) -> str:
    if pd.isna(viability):
        return "no behavior lens"
    if viability == "VIABLE":
        return f"behavior viable: {str(mode).lower()} on {str(touch).lower()}"
    if viability == "WATCHLIST":
        return f"behavior watchlist: {str(mode).lower()} on {str(touch).lower()}"
    return "behavior weak"


def handoff_label(ready: Any, mode: Any, slot: Any) -> str:
    if pd.isna(ready) and pd.isna(mode):
        return "no handoff edge"
    if bool(ready):
        return f"handoff ready: {str(mode).lower()} via {str(slot).lower()}"
    if pd.notna(mode):
        return f"handoff partial: {str(mode).lower()} via {str(slot).lower()}"
    return "no handoff edge"


def shape_strength_bucket(row: pd.Series) -> str:
    if (
        row["structure_strength"] == "A"
        or row["behavior_viability"] == "VIABLE"
        or bool(row.get("handoff_ready") is True)
        or row["decision_tier"] in {"LIVE_CORE", "BOT_CANDIDATE"}
    ):
        return "STRONG"
    if row["decision_tier"] in {"RESEARCH_CORE", "SELECTIVE_ONLY", "WATCHLIST"}:
        return "MEDIUM"
    return "WEAK"


def strategy_translation_bucket(row: pd.Series) -> str:
    if row["recommended_use"] == "current_live":
        return "YES_LIVE"
    if row["recommended_use"] in {
        "pair_leg_only",
        "basket_leg_only",
        "bot_route_candidate",
        "selective_passive_or_rv",
    }:
        return "YES_CONDITIONAL"
    if row["decision_tier"] in {"WATCHLIST", "RESEARCH_CORE"}:
        return "PARTIAL_RESEARCH"
    return "NO_CLEAR_EDGE"


def current_status_bucket(row: pd.Series) -> str:
    if bool(row["in_v15_active"]):
        return "ACTIVE_IN_V15"
    if row["strategy_translation"] in {"YES_LIVE", "YES_CONDITIONAL"}:
        return "NOT_IN_V15_BUT_ACTIONABLE"
    if row["strategy_translation"] == "PARTIAL_RESEARCH":
        return "RESEARCH_ONLY"
    return "DO_NOT_FORCE"


def best_regime_plan(row: pd.Series) -> str:
    plans: list[str] = []
    if row["trend_action"] not in {"WATCH_ONLY", "AVOID_OR_DE-RISK"}:
        plans.append(f"trend:{row['trend_action'].lower()}")
    if row["range_action"] not in {"WATCH_ONLY", "AVOID_OR_DE-RISK"}:
        plans.append(f"range:{row['range_action'].lower()}")
    if row["mixed_action"] not in {"WATCH_ONLY", "AVOID_OR_DE-RISK"}:
        plans.append(f"mixed:{row['mixed_action'].lower()}")
    if row["high_vol_uncertain_action"] not in {"WATCH_ONLY", "AVOID_OR_DE-RISK"}:
        plans.append(f"high-vol:{row['high_vol_uncertain_action'].lower()}")
    return "; ".join(plans) if plans else "no strong regime plan"


def load_mid_frame() -> pd.DataFrame:
    parts: list[pd.DataFrame] = []
    for day in [2, 3, 4]:
        path = DATA_DIR / f"prices_round_5_day_{day}.csv"
        pf = pd.read_csv(path, sep=";")
        pf["timestamp"] = pf["timestamp"].astype(int)
        pf = pf[pf["timestamp"] % OFFICIAL_RAW_STRIDE == 0].copy()
        pf["step_timestamp"] = pf["timestamp"] // 10
        pf["day"] = day
        parts.append(pf[["day", "step_timestamp", "product", "mid_price"]])
    prices = pd.concat(parts, ignore_index=True)
    pivot = prices.pivot_table(index=["day", "step_timestamp"], columns="product", values="mid_price", aggfunc="last").sort_index()
    return pivot


def lag_corr(source: pd.Series, target: pd.Series, lag: int) -> float:
    if lag <= 0:
        return float("nan")
    x = source.iloc[:-lag]
    y = target.iloc[lag:]
    mask = x.notna() & y.notna()
    if int(mask.sum()) < 30:
        return float("nan")
    xv = x[mask].to_numpy()
    yv = y[mask].to_numpy()
    sx = xv.std()
    sy = yv.std()
    if sx <= 1e-12 or sy <= 1e-12:
        return float("nan")
    return float(np.corrcoef(xv, yv)[0, 1])


def build_linkage_map(products: list[str]) -> pd.DataFrame:
    pivot = load_mid_frame()
    returns = pivot.groupby(level=0).diff()
    zret = returns.copy()
    for product in returns.columns:
        series = returns[product]
        std = float(series.std()) if series.notna().any() else 0.0
        zret[product] = series / std if std > 1e-12 else series * np.nan

    rows: list[dict[str, Any]] = []
    for product in products:
        group = PRODUCT_TO_GROUP[product]
        peers = [p for p in GROUP_MEMBERS[group] if p != product]

        in_group_best_source = None
        in_group_best_lag = None
        in_group_best_corr = None
        in_group_best_target = None
        in_group_best_target_lag = None
        in_group_best_target_corr = None

        for peer in peers:
            best_src_corr = None
            best_src_lag = None
            for lag in range(1, 11):
                corr = 0.0
                day_corrs = []
                for day in [2, 3, 4]:
                    src = zret.loc[day, peer]
                    tgt = zret.loc[day, product]
                    value = lag_corr(src, tgt, lag)
                    if not np.isnan(value):
                        day_corrs.append(value)
                if day_corrs:
                    corr = float(np.mean(day_corrs))
                    if best_src_corr is None or corr > best_src_corr:
                        best_src_corr = corr
                        best_src_lag = lag
            if best_src_corr is not None and (in_group_best_corr is None or best_src_corr > in_group_best_corr):
                in_group_best_source = peer
                in_group_best_lag = best_src_lag
                in_group_best_corr = best_src_corr

            best_tgt_corr = None
            best_tgt_lag = None
            for lag in range(1, 11):
                corr = 0.0
                day_corrs = []
                for day in [2, 3, 4]:
                    src = zret.loc[day, product]
                    tgt = zret.loc[day, peer]
                    value = lag_corr(src, tgt, lag)
                    if not np.isnan(value):
                        day_corrs.append(value)
                if day_corrs:
                    corr = float(np.mean(day_corrs))
                    if best_tgt_corr is None or corr > best_tgt_corr:
                        best_tgt_corr = corr
                        best_tgt_lag = lag
            if best_tgt_corr is not None and (in_group_best_target_corr is None or best_tgt_corr > in_group_best_target_corr):
                in_group_best_target = peer
                in_group_best_target_lag = best_tgt_lag
                in_group_best_target_corr = best_tgt_corr

        if group == "PEBBLES":
            linkage_basis = "hard_basket"
            signal_source = ",".join(peers)
            signal_source_lag = 0
            signal_source_corr = 1.0
            signal_target = ",".join(peers)
            signal_target_lag = 0
            signal_target_corr = 1.0
            linkage_role = "STRUCTURE_NET"
        elif product in SNACKPAIR_MAP:
            linkage_basis = "pair_identity"
            pair_peer = SNACKPAIR_MAP[product]
            signal_source = pair_peer
            signal_source_lag = 0
            signal_source_corr = 1.0
            signal_target = pair_peer
            signal_target_lag = 0
            signal_target_corr = 1.0
            linkage_role = "PAIR_LINK"
        else:
            linkage_basis = "in_group_lag"
            signal_source = in_group_best_source
            signal_source_lag = in_group_best_lag
            signal_source_corr = in_group_best_corr
            signal_target = in_group_best_target
            signal_target_lag = in_group_best_target_lag
            signal_target_corr = in_group_best_target_corr
            source_score = -999.0 if in_group_best_target_corr is None else float(in_group_best_target_corr)
            target_score = -999.0 if in_group_best_corr is None else float(in_group_best_corr)
            if max(source_score, target_score) < 0.04:
                linkage_role = "SELF_CONTAINED"
            elif source_score > target_score + 0.01:
                linkage_role = "SIGNAL_SOURCE"
            elif target_score > source_score + 0.01:
                linkage_role = "SIGNAL_TARGET"
            else:
                linkage_role = "MUTUAL_CLUSTER"

        rows.append(
            {
                "product": product,
                "linkage_basis": linkage_basis,
                "linkage_role": linkage_role,
                "primary_signal_source": signal_source,
                "primary_signal_source_lag": signal_source_lag,
                "primary_signal_source_corr": signal_source_corr,
                "primary_signal_target": signal_target,
                "primary_signal_target_lag": signal_target_lag,
                "primary_signal_target_corr": signal_target_corr,
            }
        )
    return pd.DataFrame(rows)


def build_shape_summary(row: pd.Series) -> str:
    parts = [
        structure_label(str(row["structure"])),
        role_label(str(row["role"])),
        regime_label(str(row["primary_regime_candidate"])),
        behavior_label(row["behavior_viability"], row["behavior_mode"], row["behavior_touch"]),
        handoff_label(row["handoff_ready"], row["handoff_mode"], row["handoff_slot"]),
    ]
    return " | ".join(parts)


def markdown_report(df: pd.DataFrame) -> str:
    shape_order = {"STRONG": 0, "MEDIUM": 1, "WEAK": 2}
    translation_order = {"YES_LIVE": 0, "YES_CONDITIONAL": 1, "PARTIAL_RESEARCH": 2, "NO_CLEAR_EDGE": 3}
    lines: list[str] = []
    lines.append("# Round 5 EDA Coverage Checklist")
    lines.append("")
    lines.append("这张表回答四件事：")
    lines.append("- 50 个产品在 EDA 里有没有被覆盖")
    lines.append("- 我们看到了什么交易形态")
    lines.append("- 这些形态能不能转成策略")
    lines.append("- 它们现在处于 `v15` 的什么状态")
    lines.append("")
    lines.append("## Coverage")
    lines.append(f"- Total products: {len(df)}")
    lines.append(f"- Price path covered: {int(df['price_path_covered'].sum())}")
    lines.append(f"- Trade route covered: {int(df['trade_route_covered'].sum())}")
    lines.append(f"- Behavior map covered: {int(df['behavior_covered'].sum())}")
    lines.append(f"- Handoff map covered: {int(df['handoff_covered'].sum())}")
    lines.append(f"- Regime map covered: {int(df['regime_covered'].sum())}")
    lines.append(f"- Linkage map covered: {int(df['linkage_covered'].sum())}")
    lines.append("")
    lines.append("## Translation Status")
    for status, count in df["strategy_translation"].value_counts().items():
        lines.append(f"- `{status}`: {count}")
    lines.append("")
    lines.append("## Current Status")
    for status, count in df["current_status"].value_counts().items():
        lines.append(f"- `{status}`: {count}")
    lines.append("")
    lines.append("## Linkage Roles")
    for status, count in df["linkage_role"].value_counts().items():
        lines.append(f"- `{status}`: {count}")
    lines.append("")
    lines.append("## Strongest Actionable Names")
    lines.append("")
    lines.append("| Product | Group | Shape Strength | Strategy Translation | Current Status | Linkage Role | Source -> This | This -> Target | Shape Summary | Best Regime Plan |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    actionable = df[
        df["strategy_translation"].isin(["YES_LIVE", "YES_CONDITIONAL", "PARTIAL_RESEARCH"])
    ].assign(
        _shape_rank=lambda x: x["shape_strength"].map(shape_order).fillna(99),
        _translation_rank=lambda x: x["strategy_translation"].map(translation_order).fillna(99),
    ).sort_values(["_shape_rank", "_translation_rank", "group", "product"])
    for _, row in actionable.iterrows():
        shape_summary = str(row["shape_summary"]).replace("|", ";")
        source_text = "-"
        if pd.notna(row["primary_signal_source"]):
            lag = "" if pd.isna(row["primary_signal_source_lag"]) else f" (lag {int(row['primary_signal_source_lag'])})"
            source_text = f"{row['primary_signal_source']}{lag}"
        target_text = "-"
        if pd.notna(row["primary_signal_target"]):
            lag = "" if pd.isna(row["primary_signal_target_lag"]) else f" (lag {int(row['primary_signal_target_lag'])})"
            target_text = f"{row['primary_signal_target']}{lag}"
        lines.append(
            f"| {row['product']} | {row['group']} | {row['shape_strength']} | {row['strategy_translation']} | "
            f"{row['current_status']} | {row['linkage_role']} | {source_text} | {target_text} | {shape_summary} | {row['best_regime_plan']} |"
        )
    lines.append("")
    lines.append("## Reading Guide")
    lines.append("- `YES_LIVE`: 形态已经比较明确，而且我们已经有过较明确的策略落地。")
    lines.append("- `YES_CONDITIONAL`: 有 edge，但更适合 pair / basket / bot-route / selective regime。")
    lines.append("- `PARTIAL_RESEARCH`: 看得到形态，但还没被验证成稳定实盘规则。")
    lines.append("- `DO_NOT_FORCE`: 图能看，但不值得逼自己每天都做。")
    return "\n".join(lines)


def main() -> None:
    decision = pd.read_csv(ROOT / "round5_product_decision_matrix.csv")
    regime_summary = pd.read_csv(RESULTS_DIR / "regime_product_summary.csv")
    regime_plan = pd.read_csv(RESULTS_DIR / "regime_product_plan.csv")
    behavior = pd.read_csv(RESULTS_DIR / "behavior_signal_strategy_sheet.csv")
    handoff = pd.read_csv(RESULTS_DIR / "handoff_strategy_product_map.csv")
    linkage = build_linkage_map(sorted(decision["product"].tolist()))

    active_v15 = load_v15_active_products()

    df = decision.merge(
        regime_summary[
            [
                "product",
                "primary_regime_candidate",
                "trend_score",
                "meanrev_score",
                "volatility_score",
            ]
        ],
        on="product",
        how="left",
    ).merge(
        regime_plan,
        on="product",
        how="left",
    ).merge(
        behavior[
            [
                "product",
                "next_tick_viability",
                "next_tick_best_mode",
                "touch_bucket",
                "candidate_score",
            ]
        ].rename(
            columns={
                "next_tick_viability": "behavior_next_tick_viability",
                "next_tick_best_mode": "behavior_next_tick_mode",
                "touch_bucket": "behavior_touch_bucket",
                "candidate_score": "behavior_candidate_score",
            }
        ),
        on="product",
        how="left",
    ).merge(
        handoff[
            [
                "product",
                "primary_rule_id",
                "primary_strategy_ready",
                "primary_tier",
            ]
        ].rename(
            columns={
                "primary_rule_id": "handoff_rule_id",
                "primary_strategy_ready": "handoff_strategy_ready",
                "primary_tier": "handoff_tier",
            }
        ),
        on="product",
        how="left",
    ).merge(
        linkage,
        on="product",
        how="left",
    )

    df["price_path_covered"] = True
    df["trade_route_covered"] = True
    df["orderbook_covered"] = True
    df["behavior_covered"] = df["behavior_viability"].notna() | df["behavior_next_tick_viability"].notna()
    df["handoff_covered"] = df["handoff_mode"].notna() | df["handoff_rule_id"].notna()
    df["regime_covered"] = df["primary_regime_candidate"].notna()
    df["linkage_covered"] = df["linkage_basis"].notna()
    df["in_v15_active"] = df["product"].isin(active_v15)
    df["shape_summary"] = df.apply(build_shape_summary, axis=1)
    df["shape_strength"] = df.apply(shape_strength_bucket, axis=1)
    df["strategy_translation"] = df.apply(strategy_translation_bucket, axis=1)
    df["best_regime_plan"] = df.apply(best_regime_plan, axis=1)
    df["current_status"] = df.apply(current_status_bucket, axis=1)

    out_cols = [
        "group",
        "product",
        "price_path_covered",
        "trade_route_covered",
        "orderbook_covered",
        "behavior_covered",
        "handoff_covered",
        "regime_covered",
        "linkage_covered",
        "structure",
        "role",
        "structure_strength",
        "shape_strength",
        "primary_regime_candidate",
        "linkage_basis",
        "linkage_role",
        "primary_signal_source",
        "primary_signal_source_lag",
        "primary_signal_source_corr",
        "primary_signal_target",
        "primary_signal_target_lag",
        "primary_signal_target_corr",
        "behavior_viability",
        "handoff_ready",
        "decision_tier",
        "recommended_use",
        "strategy_translation",
        "best_regime_plan",
        "in_v15_active",
        "current_status",
        "shape_summary",
        "notes",
    ]
    out = df[out_cols].sort_values(["group", "product"]).reset_index(drop=True)

    csv_path = ROOT / "round5_eda_coverage_checklist.csv"
    md_path = ROOT / "round5_eda_coverage_checklist.md"
    out.to_csv(csv_path, index=False)
    md_path.write_text(markdown_report(out), encoding="utf-8")
    print(csv_path)
    print(md_path)


if __name__ == "__main__":
    main()
