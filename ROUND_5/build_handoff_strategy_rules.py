from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "Data"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

DAYS = [2, 3, 4]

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
ALL_PRODUCTS = [product for products in GROUPS.values() for product in products]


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
    prices["microprice"] = np.where(
        prices["depth1_total"] > 0,
        (
            prices["ask_price_1"] * prices["bid_volume_1"].fillna(0).abs()
            + prices["bid_price_1"] * prices["ask_volume_1"].fillna(0).abs()
        )
        / prices["depth1_total"],
        prices["mid_price"],
    )
    prices["micro_minus_mid"] = prices["microprice"] - prices["mid_price"]
    prices = prices.sort_values(["day", "product", "timestamp"]).reset_index(drop=True)

    grp = prices.groupby(["day", "product"], sort=False)
    for h in [1, 5, 10]:
        prices[f"fwd_dmid_{h}"] = grp["mid_price"].shift(-h) - prices["mid_price"]
    return prices


def load_trades(prices: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for day in DAYS:
        df = pd.read_csv(DATA_DIR / f"trades_round_5_day_{day}.csv", sep=";")
        df["day"] = day
        frames.append(df)
    trades = pd.concat(frames, ignore_index=True).rename(columns={"symbol": "product"})
    trades["group"] = trades["product"].map(PRODUCT_TO_GROUP)

    enrich_cols = [
        "day",
        "timestamp",
        "product",
        "mid_price",
        "bid_price_1",
        "ask_price_1",
        "spread",
        "imbalance_1",
        "microprice",
        "micro_minus_mid",
        "fwd_dmid_1",
        "fwd_dmid_5",
        "fwd_dmid_10",
    ]
    trades = trades.merge(prices[enrich_cols], on=["day", "timestamp", "product"], how="left", validate="many_to_one")
    trades["distance_to_mid"] = trades["price"] - trades["mid_price"]
    trades["loc_in_spread"] = np.where(
        trades["spread"] > 0,
        2.0 * trades["distance_to_mid"] / trades["spread"],
        0.0,
    )
    trades["micro_offset"] = trades["price"] - trades["microprice"]

    tol = 1e-9
    buy_aggr = trades["price"] >= trades["ask_price_1"] - tol
    sell_aggr = trades["price"] <= trades["bid_price_1"] + tol
    above_mid = trades["price"] > trades["mid_price"] + tol
    below_mid = trades["price"] < trades["mid_price"] - tol

    trades["aggressor_side"] = np.select(
        [buy_aggr, sell_aggr, above_mid, below_mid],
        ["BUY", "SELL", "BUY_LEAN", "SELL_LEAN"],
        default="MID",
    )
    trades["aggressor_sign"] = trades["aggressor_side"].map(
        {"BUY": 1, "BUY_LEAN": 1, "SELL": -1, "SELL_LEAN": -1, "MID": 0}
    )
    trades["notional"] = trades["price"] * trades["quantity"]
    trades["touch_bucket"] = np.select(
        [
            trades["loc_in_spread"] >= 0.95,
            trades["loc_in_spread"] <= -0.95,
            trades["loc_in_spread"] > 0.15,
            trades["loc_in_spread"] < -0.15,
        ],
        ["ASK_TOUCH", "BID_TOUCH", "ASK_LEAN", "BID_LEAN"],
        default="MID",
    )
    return trades


def build_trade_events(trades: pd.DataFrame) -> pd.DataFrame:
    events = (
        trades.groupby(["day", "product", "timestamp", "aggressor_side"], as_index=False)
        .agg(
            group=("group", "first"),
            event_qty=("quantity", "sum"),
            event_notional=("notional", "sum"),
            n_prints=("quantity", "size"),
            loc_in_spread=("loc_in_spread", "mean"),
            spread=("spread", "first"),
            imbalance_1=("imbalance_1", "first"),
            mid_price=("mid_price", "first"),
            micro_minus_mid=("micro_minus_mid", "first"),
            touch_bucket=("touch_bucket", lambda s: s.mode().iat[0] if not s.mode().empty else s.iloc[0]),
            fwd_dmid_1=("fwd_dmid_1", "first"),
            fwd_dmid_5=("fwd_dmid_5", "first"),
            fwd_dmid_10=("fwd_dmid_10", "first"),
        )
        .sort_values(["day", "product", "timestamp", "aggressor_side"])
        .reset_index(drop=True)
    )
    events["aggressor_sign"] = events["aggressor_side"].map(
        {"BUY": 1, "BUY_LEAN": 1, "SELL": -1, "SELL_LEAN": -1, "MID": 0}
    )
    for h in [1, 5, 10]:
        events[f"signed_edge_{h}"] = events["aggressor_sign"] * events[f"fwd_dmid_{h}"]
        events[f"edge_norm_{h}"] = np.where(
            events["spread"] > 0,
            events[f"signed_edge_{h}"] / events["spread"],
            np.nan,
        )
        events[f"cont_flag_{h}"] = np.where(
            events[f"signed_edge_{h}"].notna(),
            (events[f"signed_edge_{h}"] > 0).astype(float),
            np.nan,
        )
        events[f"reverse_flag_{h}"] = np.where(
            events[f"signed_edge_{h}"].notna(),
            (events[f"signed_edge_{h}"] < 0).astype(float),
            np.nan,
        )
    events["handoff_slot"] = events["aggressor_side"] + " @ " + events["touch_bucket"]
    return events


def label_handoff_role(score: float, threshold: float = 0.22) -> str:
    if pd.isna(score):
        return "MIXED"
    if score >= threshold:
        return "FOLLOW"
    if score <= -threshold:
        return "REVERSE"
    return "MIXED"


def build_handoff_table(events: pd.DataFrame) -> pd.DataFrame:
    product_event_totals = (
        events.groupby(["group", "product"], as_index=False)
        .agg(product_event_total=("event_qty", "size"), product_total_qty=("event_qty", "sum"))
    )
    handoff_table = (
        events.groupby(["group", "product", "touch_bucket", "aggressor_side", "handoff_slot"], as_index=False)
        .agg(
            event_count=("event_qty", "size"),
            total_qty=("event_qty", "sum"),
            avg_qty=("event_qty", "mean"),
            qty_p50=("event_qty", "median"),
            qty_p75=("event_qty", lambda s: s.quantile(0.75)),
            avg_spread=("spread", "mean"),
            avg_loc_in_spread=("loc_in_spread", "mean"),
            edge_norm_1=("edge_norm_1", "mean"),
            edge_norm_5=("edge_norm_5", "mean"),
            edge_norm_10=("edge_norm_10", "mean"),
            cont_rate_1=("cont_flag_1", "mean"),
            cont_rate_5=("cont_flag_5", "mean"),
            cont_rate_10=("cont_flag_10", "mean"),
            reverse_rate_1=("reverse_flag_1", "mean"),
            reverse_rate_5=("reverse_flag_5", "mean"),
            reverse_rate_10=("reverse_flag_10", "mean"),
        )
        .merge(product_event_totals, on=["group", "product"], how="left", validate="many_to_one")
        .sort_values(["product", "event_count", "total_qty"], ascending=[True, False, False])
        .reset_index(drop=True)
    )
    handoff_table["event_share"] = np.where(
        handoff_table["product_event_total"] > 0,
        handoff_table["event_count"] / handoff_table["product_event_total"],
        0.0,
    )
    for h in [1, 5, 10]:
        handoff_table[f"handoff_bias_{h}"] = handoff_table[f"cont_rate_{h}"] - handoff_table[f"reverse_rate_{h}"]
        handoff_table[f"handoff_score_{h}"] = (
            handoff_table[f"handoff_bias_{h}"]
            * handoff_table[f"edge_norm_{h}"].abs()
            * np.log1p(handoff_table["event_count"])
            * (0.45 + np.sqrt(handoff_table["event_share"].clip(lower=0)))
        )
    return handoff_table


def choose_best_horizon(row: pd.Series) -> int:
    scored = {h: abs(float(row[f"handoff_score_{h}"])) for h in [1, 5, 10]}
    return max(scored, key=scored.get)


def classify_tier(score_abs: float, event_count: int, event_share: float) -> str:
    if score_abs >= 0.55 and event_count >= 4 and event_share >= 0.04:
        return "A"
    if score_abs >= 0.35 and event_count >= 3 and event_share >= 0.03:
        return "B"
    return "C"


def target_side(aggressor_side: str, mode: str) -> str:
    base = "BUY" if aggressor_side.startswith("BUY") else "SELL"
    if mode == "FOLLOW":
        return base
    return "SELL" if base == "BUY" else "BUY"


def build_strategy_rules(handoff_table: pd.DataFrame) -> pd.DataFrame:
    rules = handoff_table.copy()
    rules["best_horizon"] = rules.apply(choose_best_horizon, axis=1)
    rules["best_score"] = rules.apply(lambda row: float(row[f"handoff_score_{int(row['best_horizon'])}"]), axis=1)
    rules["best_bias"] = rules.apply(lambda row: float(row[f"handoff_bias_{int(row['best_horizon'])}"]), axis=1)
    rules["best_edge_norm"] = rules.apply(lambda row: float(row[f"edge_norm_{int(row['best_horizon'])}"]), axis=1)
    rules["best_cont_rate"] = rules.apply(lambda row: float(row[f"cont_rate_{int(row['best_horizon'])}"]), axis=1)
    rules["best_reverse_rate"] = rules.apply(lambda row: float(row[f"reverse_rate_{int(row['best_horizon'])}"]), axis=1)
    rules["mode"] = rules["best_score"].map(label_handoff_role)
    rules = rules[rules["mode"] != "MIXED"].copy()
    rules["score_abs"] = rules["best_score"].abs()
    rules["tier"] = rules.apply(
        lambda row: classify_tier(float(row["score_abs"]), int(row["event_count"]), float(row["event_share"])),
        axis=1,
    )
    rules["target_side"] = rules.apply(lambda row: target_side(str(row["aggressor_side"]), str(row["mode"])), axis=1)
    rules["entry_style"] = np.where(rules["mode"] == "FOLLOW", "reactive_follow", "fade_then_unwind")
    rules["suggested_hold_steps"] = rules["best_horizon"].astype(int)
    rules["suggested_min_qty"] = (
        rules["qty_p50"].fillna(rules["avg_qty"]).round().clip(lower=2, upper=8).astype(int)
    )
    rules["suggested_limit"] = rules["tier"].map({"A": 3, "B": 2, "C": 1}).astype(int)
    rules["suggested_spread_floor"] = rules["avg_spread"].round().clip(lower=2).astype(int)
    rules["strategy_ready"] = rules["tier"].isin(["A", "B"])
    rules["rule_id"] = [
        f"HR_{i:03d}"
        for i in range(1, len(rules) + 1)
    ]
    rules = rules.sort_values(
        ["strategy_ready", "tier", "score_abs", "event_share", "event_count"],
        ascending=[False, True, False, False, False],
    ).reset_index(drop=True)
    return rules


def build_product_rule_map(rules: pd.DataFrame) -> pd.DataFrame:
    best_overall = (
        rules.sort_values(["product", "strategy_ready", "score_abs", "event_share"], ascending=[True, False, False, False])
        .drop_duplicates("product")
        .copy()
    )
    best_follow = (
        rules[rules["mode"] == "FOLLOW"]
        .sort_values(["product", "score_abs", "event_share"], ascending=[True, False, False])
        .drop_duplicates("product")
        .copy()
    )
    best_reverse = (
        rules[rules["mode"] == "REVERSE"]
        .sort_values(["product", "score_abs", "event_share"], ascending=[True, False, False])
        .drop_duplicates("product")
        .copy()
    )
    product_map = (
        best_overall[
            [
                "group",
                "product",
                "rule_id",
                "handoff_slot",
                "mode",
                "target_side",
                "score_abs",
                "event_count",
                "event_share",
                "suggested_hold_steps",
                "suggested_min_qty",
                "suggested_limit",
                "suggested_spread_floor",
                "tier",
                "strategy_ready",
            ]
        ]
        .rename(
            columns={
                "rule_id": "primary_rule_id",
                "handoff_slot": "primary_handoff_slot",
                "mode": "primary_mode",
                "target_side": "primary_target_side",
                "score_abs": "primary_score_abs",
                "event_count": "primary_event_count",
                "event_share": "primary_event_share",
                "suggested_hold_steps": "primary_hold_steps",
                "suggested_min_qty": "primary_min_qty",
                "suggested_limit": "primary_limit",
                "suggested_spread_floor": "primary_spread_floor",
                "tier": "primary_tier",
                "strategy_ready": "primary_strategy_ready",
            }
        )
        .merge(
            best_follow[["product", "rule_id", "handoff_slot", "score_abs"]].rename(
                columns={
                    "rule_id": "best_follow_rule_id",
                    "handoff_slot": "best_follow_handoff_slot",
                    "score_abs": "best_follow_score_abs",
                }
            ),
            on="product",
            how="left",
        )
        .merge(
            best_reverse[["product", "rule_id", "handoff_slot", "score_abs"]].rename(
                columns={
                    "rule_id": "best_reverse_rule_id",
                    "handoff_slot": "best_reverse_handoff_slot",
                    "score_abs": "best_reverse_score_abs",
                }
            ),
            on="product",
            how="left",
        )
        .sort_values(["primary_strategy_ready", "primary_score_abs"], ascending=[False, False])
        .reset_index(drop=True)
    )
    return product_map


def build_json_config(product_map: pd.DataFrame, rules: pd.DataFrame) -> dict[str, dict[str, object]]:
    rule_lookup = rules.set_index("rule_id")
    config: dict[str, dict[str, object]] = {}
    for _, row in product_map.iterrows():
        if not bool(row["primary_strategy_ready"]):
            continue
        rule = rule_lookup.loc[row["primary_rule_id"]]
        config[str(row["product"])] = {
            "rule_id": str(row["primary_rule_id"]),
            "handoff_slot": str(rule["handoff_slot"]),
            "touch_bucket": str(rule["touch_bucket"]),
            "aggressor_side": str(rule["aggressor_side"]),
            "mode": str(rule["mode"]),
            "target_side": str(rule["target_side"]),
            "hold_steps": int(rule["suggested_hold_steps"]),
            "min_qty": int(rule["suggested_min_qty"]),
            "limit": int(rule["suggested_limit"]),
            "spread_floor": int(rule["suggested_spread_floor"]),
            "tier": str(rule["tier"]),
            "score_abs": round(float(rule["score_abs"]), 6),
            "event_share": round(float(rule["event_share"]), 6),
        }
    return config


def write_markdown(product_map: pd.DataFrame, rules: pd.DataFrame, path: Path) -> None:
    top_ready = product_map[product_map["primary_strategy_ready"]].copy()
    watch = product_map[~product_map["primary_strategy_ready"]].copy()

    lines = [
        "# Handoff Strategy Rules",
        "",
        "这些规则不是“真实 bot 身份”，而是基于公开成交数据识别出来的 **价格点位转手模式**。",
        "它们的目标是把 EDA 里的 handoff map 直接翻译成策略入口层：什么时候跟，什么时候反手，最少要看到多大触发量。",
        "",
        "## Ready Rules",
        "",
    ]
    if top_ready.empty:
        lines.append("_No ready rules under current thresholds._")
    else:
        lines.append(
            top_ready[
                [
                    "group",
                    "product",
                    "primary_rule_id",
                    "primary_handoff_slot",
                    "primary_mode",
                    "primary_target_side",
                    "primary_score_abs",
                    "primary_event_count",
                    "primary_event_share",
                    "primary_hold_steps",
                    "primary_min_qty",
                    "primary_limit",
                    "primary_tier",
                ]
            ].to_markdown(index=False)
        )
    lines.extend(
        [
            "",
            "## Watchlist",
            "",
        ]
    )
    if watch.empty:
        lines.append("_No watchlist rules._")
    else:
        lines.append(
            watch.head(20)[
                [
                    "group",
                    "product",
                    "primary_rule_id",
                    "primary_handoff_slot",
                    "primary_mode",
                    "primary_score_abs",
                    "primary_event_count",
                    "primary_event_share",
                    "primary_tier",
                ]
            ].to_markdown(index=False)
        )
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- `FOLLOW` 表示转手后更像延续，`REVERSE` 表示转手后更像陷阱位。",
            "- `primary_min_qty` 是建议的最小触发量，低于它时不建议直接触发。",
            "- `primary_hold_steps` 是在公开数据上最强的 1/5/10-step horizon。",
            "- `primary_limit` 是建议的单产品小仓位上限，不是最终实盘限制。",
        ]
    )
    path.write_text("\n".join(lines))


def main() -> None:
    prices = load_prices()
    trades = load_trades(prices)
    events = build_trade_events(trades)
    handoff_table = build_handoff_table(events)
    rules = build_strategy_rules(handoff_table)
    product_map = build_product_rule_map(rules)
    config = build_json_config(product_map, rules)

    rules_path = RESULTS_DIR / "handoff_strategy_rules.csv"
    product_map_path = RESULTS_DIR / "handoff_strategy_product_map.csv"
    config_path = RESULTS_DIR / "handoff_strategy_rules.json"
    markdown_path = ROOT / "handoff_strategy_rules.md"

    handoff_table.to_csv(RESULTS_DIR / "handoff_table.csv", index=False)
    rules.to_csv(rules_path, index=False)
    product_map.to_csv(product_map_path, index=False)
    config_path.write_text(json.dumps(config, indent=2, ensure_ascii=True))
    write_markdown(product_map, rules, markdown_path)

    print(f"Wrote {rules_path}")
    print(f"Wrote {product_map_path}")
    print(f"Wrote {config_path}")
    print(f"Wrote {markdown_path}")
    print()
    print("Top ready rules:")
    if product_map[product_map["primary_strategy_ready"]].empty:
        print("No ready rules.")
    else:
        print(
            product_map[product_map["primary_strategy_ready"]][
                [
                    "product",
                    "primary_rule_id",
                    "primary_handoff_slot",
                    "primary_mode",
                    "primary_target_side",
                    "primary_score_abs",
                    "primary_event_count",
                    "primary_hold_steps",
                    "primary_min_qty",
                    "primary_tier",
                ]
            ]
            .head(15)
            .to_string(index=False)
        )


if __name__ == "__main__":
    main()
