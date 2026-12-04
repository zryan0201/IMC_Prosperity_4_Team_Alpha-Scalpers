from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "Data"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

DAYS = [2, 3, 4]
HOLD_STEPS = 5
MIN_EVENTS = 2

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


def label_signal_role(edge_norm: float, threshold: float = 0.20) -> str:
    if pd.isna(edge_norm):
        return "NOISE"
    if edge_norm >= threshold:
        return "FOLLOW"
    if edge_norm <= -threshold:
        return "REVERSE"
    return "NOISE"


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
    prices["step"] = grp.cumcount()
    prices["fwd_mid_5"] = grp["mid_price"].shift(-HOLD_STEPS)
    prices["fwd_spread_5"] = grp["spread"].shift(-HOLD_STEPS)
    for h in [1, 5, 10, 20]:
        prices[f"fwd_dmid_{h}"] = grp["mid_price"].shift(-h) - prices["mid_price"]
    return prices


def load_trades(prices: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for day in DAYS:
        df = pd.read_csv(DATA_DIR / f"trades_round_5_day_{day}.csv", sep=";")
        df["day"] = day
        frames.append(df)
    trades = pd.concat(frames, ignore_index=True)
    trades = trades.rename(columns={"symbol": "product"})
    trades["group"] = trades["product"].map(PRODUCT_TO_GROUP)

    enrich_cols = [
        "day",
        "timestamp",
        "product",
        "step",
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
        "fwd_dmid_20",
    ]
    trades = trades.merge(prices[enrich_cols], on=["day", "timestamp", "product"], how="left", validate="many_to_one")
    trades["distance_to_mid"] = trades["price"] - trades["mid_price"]
    trades["distance_to_bid"] = trades["price"] - trades["bid_price_1"]
    trades["distance_to_ask"] = trades["price"] - trades["ask_price_1"]
    trades["loc_in_spread"] = np.where(trades["spread"] > 0, 2.0 * trades["distance_to_mid"] / trades["spread"], 0.0)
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
    trades["signed_qty"] = trades["quantity"] * trades["aggressor_sign"]
    trades["notional"] = trades["price"] * trades["quantity"]
    trades["abs_distance_to_mid"] = trades["distance_to_mid"].abs()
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


def build_trade_behavior_ids(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    event_cols = ["day", "product", "timestamp", "aggressor_side"]
    events = (
        trades.groupby(event_cols, as_index=False)
        .agg(
            group=("group", "first"),
            step=("step", "first"),
            event_qty=("quantity", "sum"),
            event_notional=("notional", "sum"),
            n_prints=("quantity", "size"),
            mean_price=("price", "mean"),
            mean_distance_to_mid=("distance_to_mid", "mean"),
            abs_distance_to_mid=("abs_distance_to_mid", "mean"),
            loc_in_spread=("loc_in_spread", "mean"),
            spread=("spread", "first"),
            imbalance_1=("imbalance_1", "first"),
            mid_price=("mid_price", "first"),
            microprice=("microprice", "first"),
            micro_minus_mid=("micro_minus_mid", "first"),
            mean_micro_offset=("micro_offset", "mean"),
            touch_bucket=("touch_bucket", lambda s: s.mode().iat[0] if not s.mode().empty else s.iloc[0]),
            fwd_dmid_1=("fwd_dmid_1", "first"),
            fwd_dmid_5=("fwd_dmid_5", "first"),
            fwd_dmid_10=("fwd_dmid_10", "first"),
            fwd_dmid_20=("fwd_dmid_20", "first"),
        )
        .sort_values(["day", "product", "timestamp", "aggressor_side"])
        .reset_index(drop=True)
    )

    events["aggressor_sign"] = events["aggressor_side"].map(
        {"BUY": 1, "BUY_LEAN": 1, "SELL": -1, "SELL_LEAN": -1, "MID": 0}
    )
    for h in [1, 5, 10, 20]:
        events[f"signed_edge_{h}"] = events["aggressor_sign"] * events[f"fwd_dmid_{h}"]
        events[f"edge_norm_{h}"] = np.where(
            events["spread"] > 0,
            events[f"signed_edge_{h}"] / events["spread"],
            np.nan,
        )

    q35, q70, q90 = events["event_qty"].quantile([0.35, 0.70, 0.90]).tolist()
    events["qty_bucket"] = pd.cut(
        events["event_qty"],
        bins=[-np.inf, q35, q70, q90, np.inf],
        labels=["Q1", "Q2", "Q3", "Q4"],
        include_lowest=True,
    ).astype(str)
    events["print_bucket"] = pd.cut(
        events["n_prints"],
        bins=[-np.inf, 1, 2, 4, np.inf],
        labels=["P1", "P2", "P3_4", "P5+"],
        include_lowest=True,
    ).astype(str)
    events["imb_bucket"] = np.select(
        [events["imbalance_1"] <= -0.25, events["imbalance_1"] >= 0.25],
        ["IMB_NEG", "IMB_POS"],
        default="IMB_FLAT",
    )
    events["micro_ctx_ratio"] = np.where(events["spread"] > 0, events["micro_minus_mid"] / events["spread"], 0.0)
    events["micro_ctx_bucket"] = np.select(
        [events["micro_ctx_ratio"] <= -0.15, events["micro_ctx_ratio"] >= 0.15],
        ["MICRO_BELOW", "MICRO_ABOVE"],
        default="MICRO_NEUTRAL",
    )
    events["route_key"] = (
        events["aggressor_side"]
        + "|"
        + events["touch_bucket"]
        + "|"
        + events["qty_bucket"]
        + "|"
        + events["print_bucket"]
        + "|"
        + events["imb_bucket"]
        + "|"
        + events["micro_ctx_bucket"]
    )

    archetype_table = (
        events.groupby(
            [
                "route_key",
                "aggressor_side",
                "touch_bucket",
                "qty_bucket",
                "print_bucket",
                "imb_bucket",
                "micro_ctx_bucket",
            ],
            as_index=False,
        )
        .agg(
            event_count=("event_qty", "size"),
            total_qty=("event_qty", "sum"),
            avg_qty=("event_qty", "mean"),
            avg_n_prints=("n_prints", "mean"),
            avg_loc_in_spread=("loc_in_spread", "mean"),
            avg_imbalance=("imbalance_1", "mean"),
            edge_norm_1=("edge_norm_1", "mean"),
            edge_norm_5=("edge_norm_5", "mean"),
            edge_norm_10=("edge_norm_10", "mean"),
            edge_norm_20=("edge_norm_20", "mean"),
        )
        .sort_values(["event_count", "total_qty"], ascending=[False, False])
        .reset_index(drop=True)
    )
    archetype_table["behavior_id"] = [f"RID_{i:02d}" for i in range(1, len(archetype_table) + 1)]
    archetype_table["signal_role_5"] = archetype_table["edge_norm_5"].map(label_signal_role)

    events = events.merge(
        archetype_table[["route_key", "behavior_id", "signal_role_5"]],
        on="route_key",
        how="left",
        validate="many_to_one",
    )

    product_route_table = (
        events.groupby(["group", "product", "behavior_id", "signal_role_5"], as_index=False)
        .agg(
            event_count=("event_qty", "size"),
            total_qty=("event_qty", "sum"),
            avg_qty=("event_qty", "mean"),
            avg_loc_in_spread=("loc_in_spread", "mean"),
            avg_imbalance=("imbalance_1", "mean"),
            edge_norm_1=("edge_norm_1", "mean"),
            edge_norm_5=("edge_norm_5", "mean"),
            edge_norm_10=("edge_norm_10", "mean"),
        )
        .sort_values(["product", "event_count", "total_qty"], ascending=[True, False, False])
        .reset_index(drop=True)
    )
    product_route_table["behavior_rank_in_product"] = (
        product_route_table.groupby("product")["event_count"].rank(method="first", ascending=False).astype(int)
    )
    product_route_table["product_behavior_id"] = product_route_table["behavior_rank_in_product"].map(
        lambda x: f"B{x:02d}"
    )
    product_route_table = product_route_table.merge(
        archetype_table[
            [
                "behavior_id",
                "aggressor_side",
                "touch_bucket",
                "qty_bucket",
                "print_bucket",
                "imb_bucket",
                "micro_ctx_bucket",
            ]
        ],
        on="behavior_id",
        how="left",
        validate="many_to_one",
    )
    events = events.merge(
        product_route_table[["product", "behavior_id", "product_behavior_id"]].drop_duplicates(),
        on=["product", "behavior_id"],
        how="left",
        validate="many_to_one",
    )
    return events, archetype_table, product_route_table


def score_behavior_candidates(events: pd.DataFrame, product_route_table: pd.DataFrame) -> pd.DataFrame:
    product_event_totals = (
        events.groupby(["group", "product"], as_index=False)
        .agg(product_event_total=("event_qty", "size"), product_total_qty=("event_qty", "sum"))
    )
    behavior_candidate_table = product_route_table.merge(
        product_event_totals,
        on=["group", "product"],
        how="left",
        validate="many_to_one",
    )
    behavior_candidate_table["event_share"] = np.where(
        behavior_candidate_table["product_event_total"] > 0,
        behavior_candidate_table["event_count"] / behavior_candidate_table["product_event_total"],
        0.0,
    )
    behavior_candidate_table["qty_share"] = np.where(
        behavior_candidate_table["product_total_qty"] > 0,
        behavior_candidate_table["total_qty"] / behavior_candidate_table["product_total_qty"],
        0.0,
    )
    behavior_candidate_table["same_sign_1_5"] = np.sign(behavior_candidate_table["edge_norm_1"]) == np.sign(
        behavior_candidate_table["edge_norm_5"]
    )
    behavior_candidate_table["same_sign_5_10"] = np.sign(behavior_candidate_table["edge_norm_5"]) == np.sign(
        behavior_candidate_table["edge_norm_10"]
    )
    behavior_candidate_table["consistency_bonus"] = (
        1.0
        + 0.35 * behavior_candidate_table["same_sign_1_5"].astype(float)
        + 0.35 * behavior_candidate_table["same_sign_5_10"].astype(float)
    )
    behavior_candidate_table["shrunk_edge_5"] = (
        behavior_candidate_table["edge_norm_5"] * behavior_candidate_table["event_count"]
        / (behavior_candidate_table["event_count"] + 5.0)
    )
    behavior_candidate_table["candidate_score"] = (
        behavior_candidate_table["shrunk_edge_5"].abs()
        * np.log1p(behavior_candidate_table["event_count"])
        * (0.50 + np.sqrt(behavior_candidate_table["event_share"].clip(lower=0)))
        * behavior_candidate_table["consistency_bonus"]
    )
    return behavior_candidate_table


def attach_price_paths(events: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    same_tick = prices[
        ["day", "product", "step", "timestamp", "mid_price", "spread"]
    ].rename(
        columns={
            "step": "event_step",
            "timestamp": "event_timestamp",
            "mid_price": "event_mid",
            "spread": "event_spread",
        }
    )
    priced = events.merge(
        same_tick,
        left_on=["day", "product", "step"],
        right_on=["day", "product", "event_step"],
        how="left",
        validate="many_to_one",
    )
    priced["entry_step_same"] = priced["event_step"]
    priced["exit_step_same"] = priced["event_step"] + HOLD_STEPS
    priced["entry_step_next"] = priced["event_step"] + 1
    priced["exit_step_next"] = priced["event_step"] + 1 + HOLD_STEPS

    price_lookup = prices[["day", "product", "step", "timestamp", "mid_price", "spread"]]

    for prefix, step_col in [
        ("same_entry", "entry_step_same"),
        ("same_exit", "exit_step_same"),
        ("next_entry", "entry_step_next"),
        ("next_exit", "exit_step_next"),
    ]:
        lookup = price_lookup.rename(
            columns={
                "step": step_col,
                "timestamp": f"{prefix}_timestamp",
                "mid_price": f"{prefix}_mid",
                "spread": f"{prefix}_spread",
            }
        )
        priced = priced.merge(
            lookup,
            on=["day", "product", step_col],
            how="left",
            validate="many_to_one",
        )

    return priced


def simulate_candidate(
    candidate_events: pd.DataFrame,
    candidate_row: pd.Series,
    mode: str,
    execution: str,
) -> tuple[pd.DataFrame, dict]:
    assert execution in {"same_tick", "next_tick"}
    assert mode in {"FOLLOW", "REVERSE"}

    if candidate_events.empty:
        return pd.DataFrame(), {}

    if execution == "same_tick":
        entry_mid_col = "same_entry_mid"
        entry_spread_col = "same_entry_spread"
        exit_mid_col = "same_exit_mid"
        exit_spread_col = "same_exit_spread"
        entry_step_col = "entry_step_same"
        exit_step_col = "exit_step_same"
    else:
        entry_mid_col = "next_entry_mid"
        entry_spread_col = "next_entry_spread"
        exit_mid_col = "next_exit_mid"
        exit_spread_col = "next_exit_spread"
        entry_step_col = "entry_step_next"
        exit_step_col = "exit_step_next"

    frame = candidate_events.copy()
    frame = frame.dropna(subset=[entry_mid_col, entry_spread_col, exit_mid_col, exit_spread_col]).copy()
    if frame.empty:
        return pd.DataFrame(), {}

    frame["trade_direction"] = np.where(mode == "FOLLOW", frame["aggressor_sign"], -frame["aggressor_sign"])
    frame["gross_pnl"] = frame["trade_direction"] * (frame[exit_mid_col] - frame[entry_mid_col])
    frame["cost"] = 0.5 * (frame[entry_spread_col] + frame[exit_spread_col])
    frame["net_pnl"] = frame["gross_pnl"] - frame["cost"]
    frame["net_pnl_in_spreads"] = np.where(frame["cost"] > 0, frame["net_pnl"] / frame["cost"], np.nan)
    frame["gross_pnl_in_spreads"] = np.where(frame["cost"] > 0, frame["gross_pnl"] / frame["cost"], np.nan)

    accepted_parts = []
    for (day, product), pf in frame.groupby(["day", "product"], sort=False):
        next_free_step = -1
        chosen = []
        for _, row in pf.sort_values(["step", "timestamp"]).iterrows():
            entry_step = int(row[entry_step_col])
            exit_step = int(row[exit_step_col])
            if entry_step < next_free_step:
                continue
            chosen.append(row)
            next_free_step = exit_step + 1
        if chosen:
            accepted_parts.append(pd.DataFrame(chosen))

    accepted = pd.concat(accepted_parts, ignore_index=True) if accepted_parts else pd.DataFrame(columns=frame.columns)
    if accepted.empty:
        return accepted, {}

    day_pnl = accepted.groupby("day")["net_pnl"].sum()
    summary = {
        "group": candidate_row["group"],
        "product": candidate_row["product"],
        "product_behavior_id": candidate_row["product_behavior_id"],
        "behavior_id": candidate_row["behavior_id"],
        "signal_role_5": candidate_row["signal_role_5"],
        "mode": mode,
        "execution": execution,
        "event_count": int(candidate_row["event_count"]),
        "candidate_score": float(candidate_row["candidate_score"]),
        "event_share": float(candidate_row["event_share"]),
        "touch_bucket": candidate_row["touch_bucket"],
        "aggressor_side": candidate_row["aggressor_side"],
        "edge_norm_5": float(candidate_row["edge_norm_5"]),
        "edge_norm_10": float(candidate_row["edge_norm_10"]),
        "accepted_trades": int(len(accepted)),
        "gross_pnl_total": float(accepted["gross_pnl"].sum()),
        "net_pnl_total": float(accepted["net_pnl"].sum()),
        "net_pnl_per_trade": float(accepted["net_pnl"].mean()),
        "net_pnl_spreads_per_trade": float(accepted["net_pnl_in_spreads"].mean()),
        "gross_hit_rate": float((accepted["gross_pnl"] > 0).mean()),
        "net_hit_rate": float((accepted["net_pnl"] > 0).mean()),
        "positive_days": int((day_pnl > 0).sum()),
        "day2_pnl": float(day_pnl.get(2, 0.0)),
        "day3_pnl": float(day_pnl.get(3, 0.0)),
        "day4_pnl": float(day_pnl.get(4, 0.0)),
    }
    return accepted, summary


def evaluate_candidates(
    priced_events: pd.DataFrame,
    behavior_candidate_table: pd.DataFrame,
    min_events: int = MIN_EVENTS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    all_trades = []
    summaries = []
    candidates = behavior_candidate_table[
        (behavior_candidate_table["signal_role_5"].isin(["FOLLOW", "REVERSE"]))
        & (behavior_candidate_table["event_count"] >= min_events)
    ].copy()

    for _, candidate_row in candidates.iterrows():
        behavior_events = priced_events[
            (priced_events["product"] == candidate_row["product"])
            & (priced_events["behavior_id"] == candidate_row["behavior_id"])
        ].copy()
        for execution in ["same_tick", "next_tick"]:
            for mode in ["FOLLOW", "REVERSE"]:
                accepted, summary = simulate_candidate(behavior_events, candidate_row, mode=mode, execution=execution)
                if summary:
                    all_trades.append(accepted.assign(strategy_mode=mode, execution=execution))
                    summaries.append(summary)

    return (
        pd.concat(all_trades, ignore_index=True) if all_trades else pd.DataFrame(),
        pd.DataFrame(summaries).sort_values(["execution", "net_pnl_total"], ascending=[True, False]),
    )


def classify_viability(row: pd.Series) -> str:
    if row["accepted_trades"] >= 8 and row["net_pnl_total"] > 0 and row["positive_days"] >= 2 and row["net_hit_rate"] >= 0.45:
        return "VIABLE"
    if row["accepted_trades"] >= 5 and row["gross_pnl_total"] > 0 and row["net_pnl_total"] > -2 * abs(row["net_pnl_per_trade"]):
        return "WATCHLIST"
    return "WEAK"


def build_product_strategy_sheet(summary_table: pd.DataFrame) -> pd.DataFrame:
    same_tick_best = (
        summary_table[summary_table["execution"] == "same_tick"]
        .sort_values(["product", "net_pnl_total", "net_hit_rate"], ascending=[True, False, False])
        .drop_duplicates(["product"])
        .rename(
            columns={
                "product_behavior_id": "same_tick_best_local_id",
                "behavior_id": "same_tick_best_behavior_id",
                "mode": "same_tick_best_mode",
                "net_pnl_total": "same_tick_best_net_pnl_total",
                "net_hit_rate": "same_tick_best_net_hit_rate",
            }
        )
    )
    next_tick_best = (
        summary_table[summary_table["execution"] == "next_tick"]
        .sort_values(["product", "net_pnl_total", "net_hit_rate"], ascending=[True, False, False])
        .drop_duplicates(["product"])
        .rename(
            columns={
                "product_behavior_id": "next_tick_best_local_id",
                "behavior_id": "next_tick_best_behavior_id",
                "mode": "next_tick_best_mode",
                "net_pnl_total": "next_tick_best_net_pnl_total",
                "net_hit_rate": "next_tick_best_net_hit_rate",
                "viability": "next_tick_viability",
            }
        )
    )

    sheet = (
        same_tick_best[
            [
                "group",
                "product",
                "same_tick_best_local_id",
                "same_tick_best_behavior_id",
                "same_tick_best_mode",
                "same_tick_best_net_pnl_total",
                "same_tick_best_net_hit_rate",
            ]
        ]
        .merge(
            next_tick_best[
                [
                    "product",
                    "next_tick_best_local_id",
                    "next_tick_best_behavior_id",
                    "next_tick_best_mode",
                    "next_tick_best_net_pnl_total",
                    "next_tick_best_net_hit_rate",
                    "next_tick_viability",
                    "accepted_trades",
                    "event_share",
                    "touch_bucket",
                    "aggressor_side",
                    "candidate_score",
                    "edge_norm_5",
                    "day2_pnl",
                    "day3_pnl",
                    "day4_pnl",
                ]
            ],
            on="product",
            how="outer",
        )
        .sort_values(["next_tick_viability", "next_tick_best_net_pnl_total"], ascending=[True, False])
        .reset_index(drop=True)
    )
    sheet["speed_decay"] = (
        sheet["same_tick_best_net_pnl_total"].fillna(0.0) - sheet["next_tick_best_net_pnl_total"].fillna(0.0)
    )
    return sheet


def write_markdown_report(
    summary_table: pd.DataFrame,
    strategy_sheet: pd.DataFrame,
    output_path: Path,
) -> None:
    next_tick = summary_table[summary_table["execution"] == "next_tick"].copy()
    same_tick = summary_table[summary_table["execution"] == "same_tick"].copy()

    viable = strategy_sheet[strategy_sheet["next_tick_viability"] == "VIABLE"].copy()
    watch = strategy_sheet[strategy_sheet["next_tick_viability"] == "WATCHLIST"].copy()
    weak = strategy_sheet[strategy_sheet["next_tick_viability"] == "WEAK"].copy()

    def table(df: pd.DataFrame, cols: Iterable[str], n: int = 12) -> str:
        if df.empty:
            return "_none_\n"
        return df.loc[:, list(cols)].head(n).to_markdown(index=False) + "\n"

    lines = [
        "# Behavior Signal Feasibility",
        "",
        "这份报告测试的是：把 EDA 里的行为编号直接当信号，是否在 **扣掉跨价成本** 且 **允许 only-next-tick 反应** 的前提下，仍然有交易价值。",
        "",
        "## Headline",
        "",
        f"- `same_tick` 候选数: {same_tick['product'].nunique()} 个产品，正净 PnL 候选 {int((same_tick['net_pnl_total'] > 0).sum())} 个",
        f"- `next_tick` 候选数: {next_tick['product'].nunique()} 个产品，正净 PnL 候选 {int((next_tick['net_pnl_total'] > 0).sum())} 个",
        f"- `VIABLE` 产品数: {len(viable)}",
        f"- `WATCHLIST` 产品数: {len(watch)}",
        f"- `WEAK` 产品数: {len(weak)}",
        "",
        "## Viable Products",
        "",
        table(
            viable.sort_values("next_tick_best_net_pnl_total", ascending=False),
            [
                "group",
                "product",
                "next_tick_best_local_id",
                "next_tick_best_mode",
                "next_tick_best_net_pnl_total",
                "next_tick_best_net_hit_rate",
                "accepted_trades",
                "touch_bucket",
                "aggressor_side",
                "day2_pnl",
                "day3_pnl",
                "day4_pnl",
            ],
        ),
        "## Watchlist Products",
        "",
        table(
            watch.sort_values("next_tick_best_net_pnl_total", ascending=False),
            [
                "group",
                "product",
                "next_tick_best_local_id",
                "next_tick_best_mode",
                "next_tick_best_net_pnl_total",
                "next_tick_best_net_hit_rate",
                "accepted_trades",
                "touch_bucket",
                "aggressor_side",
                "speed_decay",
            ],
        ),
        "## Fast-Decay Cases",
        "",
        table(
            strategy_sheet.sort_values("speed_decay", ascending=False),
            [
                "group",
                "product",
                "same_tick_best_local_id",
                "same_tick_best_mode",
                "same_tick_best_net_pnl_total",
                "next_tick_best_local_id",
                "next_tick_best_mode",
                "next_tick_best_net_pnl_total",
                "speed_decay",
            ],
        ),
        "## Initial Read",
        "",
        "- 如果一个产品 `same_tick` 很强，但 `next_tick` 明显掉光，说明这条路对执行速度过于敏感，更像 observation 工具，不适合裸跟单。",
        "- 如果 `next_tick` 还能保留正净值，才值得真的接进策略。",
        "- `FOLLOW`/`REVERSE` 的最终方向以 `next_tick_best_mode` 为准，而不是只看 EDA 的静态标签。",
        "",
    ]
    output_path.write_text("\n".join(lines))


def main() -> None:
    prices = load_prices()
    trades = load_trades(prices)
    trade_events, _, product_route_table = build_trade_behavior_ids(trades)
    behavior_candidate_table = score_behavior_candidates(trade_events, product_route_table)
    priced_events = attach_price_paths(trade_events, prices)
    trade_log, summary_table = evaluate_candidates(priced_events, behavior_candidate_table)
    summary_table["viability"] = summary_table.apply(classify_viability, axis=1)
    strategy_sheet = build_product_strategy_sheet(summary_table)

    summary_path = RESULTS_DIR / "behavior_signal_candidate_summary.csv"
    trade_log_path = RESULTS_DIR / "behavior_signal_trade_log.csv"
    sheet_path = RESULTS_DIR / "behavior_signal_strategy_sheet.csv"
    report_path = ROOT / "behavior_signal_strategy_sheet.md"

    summary_table.to_csv(summary_path, index=False)
    trade_log.to_csv(trade_log_path, index=False)
    strategy_sheet.to_csv(sheet_path, index=False)
    write_markdown_report(summary_table, strategy_sheet, report_path)

    next_tick_best = (
        summary_table[summary_table["execution"] == "next_tick"]
        .sort_values(["product", "net_pnl_total", "net_hit_rate"], ascending=[True, False, False])
        .drop_duplicates("product")
        .copy()
    )
    print("Wrote:")
    print(f"- {summary_path}")
    print(f"- {trade_log_path}")
    print(f"- {sheet_path}")
    print(f"- {report_path}")
    print()
    print("Next-tick best candidates by net_pnl_total:")
    print(
        next_tick_best[
            ["product", "product_behavior_id", "mode", "net_pnl_total", "accepted_trades", "net_hit_rate", "viability"]
        ]
        .sort_values("net_pnl_total", ascending=False)
        .head(15)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
