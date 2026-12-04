from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "round5_detailed_eda.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text)


def code(text: str):
    return nbf.v4.new_code_cell(text.strip("\n"))


nb = nbf.v4.new_notebook()
nb.metadata = {
    "kernelspec": {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    },
    "language_info": {
        "name": "python",
        "version": "3.x",
    },
}

cells = [
    md(
        """
# Round 5 Detailed EDA

这个 notebook 的目标不是只做一个轻量 summary，而是把 Round 5 的 **macro + micro** 信息尽量完整地铺开，方便你直接在这里找结构、看轨迹、做信号筛选。

覆盖内容包括：

1. 数据质量检查与 schema 审核
2. 全市场宏观结构：价格、波动、点差、流动性、成交分布
3. 10 个 product groups 的组内结构、相对定价、相关性、偏离路径
4. 每个产品的 **价格路径 + 盘口路径 + 成交路径** atlas
5. 逐组的 trade route 视图，帮助识别什么时候是主动买/主动卖在驱动价格
6. 成交位置 / 行为模式编号（behavior IDs）：识别更像 lead signal 还是 reverse signal 的成交模板
7. 价格点位转手地图（handoff maps）：识别哪些价位转手后更像延续、哪些更像陷阱
8. 微观结构与候选 alpha：imbalance、mean reversion、pair stability、group regression residual、篮子约束
9. regime / technical state 地图：趋势、波动、均值回复、相关性与状态占比
10. 特别聚焦：自动发现并可视化稳定 basket / pair 结构

备注：

- 这个 notebook 会生成很多图，属于“重型 EDA”。
- 如果你只想快速跑前半段，可先把渲染开关调成 `False`。
"""
    ),
    code(
        """
from pathlib import Path
from itertools import combinations
import math

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from IPython.display import display, Markdown

pd.set_option("display.max_rows", 200)
pd.set_option("display.max_columns", 200)
pd.set_option("display.width", 200)

sns.set_theme(style="whitegrid", context="talk")
plt.rcParams["figure.figsize"] = (16, 8)
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
plt.rcParams["axes.titlelocation"] = "left"

ROOT = Path(".").resolve()
DATA_DIR = ROOT / "Data"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)
DAYS = [2, 3, 4]
HORIZONS = [1, 5, 10, 20, 50]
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

RENDER_GROUP_DASHBOARDS = True
RENDER_PRODUCT_ATLAS = True
RENDER_GROUP_TRADE_ROUTES = True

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
GROUP_ORDER = list(GROUPS.keys())

assert len(ALL_PRODUCTS) == 50
"""
    ),
    code(
        """
def load_prices() -> pd.DataFrame:
    def add_regime_features(pf: pd.DataFrame) -> pd.DataFrame:
        pf = pf.sort_values("timestamp").copy()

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

        pf["jump_flag_3sigma"] = (
            ret_1.abs() > 3.0 * sigma_long.fillna(np.inf)
        ).astype(float)
        prev_spread = pf["spread"].shift(1).replace(0, np.nan)
        pf["gap_flag_spread"] = (
            pf["dmid_1"].abs() > prev_spread.fillna(np.inf)
        ).astype(float)
        pf["jump_freq_100"] = pf["jump_flag_3sigma"].rolling(TECH_WINDOWS["vol_long"], min_periods=20).mean()
        pf["gap_freq_100"] = pf["gap_flag_spread"].rolling(TECH_WINDOWS["vol_long"], min_periods=20).mean()
        return pf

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
    prices["book_pressure"] = prices["imbalance_1"] * prices["spread"]
    prices = prices.sort_values(["day", "product", "timestamp"]).reset_index(drop=True)

    grp = prices.groupby(["day", "product"], sort=False)
    prices["dmid_1"] = grp["mid_price"].diff()
    prices["ret_1"] = grp["mid_price"].pct_change()
    prices["spread_change_1"] = grp["spread"].diff()
    prices["imbalance_change_1"] = grp["imbalance_1"].diff()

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
    ]:
        prices[f"{col}_pct_day"] = rank_group[col].rank(pct=True)

    prices["ma_slow_slope_abs_pct_day"] = rank_group["ma_slow_slope_atr_20"].transform(
        lambda s: s.abs().rank(pct=True)
    )
    prices["mom_50_abs_pct_day"] = (2.0 * (prices["mom_50_pct_day"] - 0.5).abs()).clip(0.0, 1.0)
    prices["trend_strength_pct"] = (
        0.45 * prices["adx_20"].groupby([prices["day"], prices["product"]]).rank(pct=True)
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
        0.50 * (1.0 - prices["adx_20"].groupby([prices["day"], prices["product"]]).rank(pct=True))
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
    trades["signed_qty"] = trades["quantity"] * trades["aggressor_sign"]
    trades["notional"] = trades["price"] * trades["quantity"]
    trades["abs_distance_to_mid"] = trades["distance_to_mid"].abs()
    trades["is_inside_spread"] = trades["price"].between(trades["bid_price_1"], trades["ask_price_1"], inclusive="both")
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


prices = load_prices()
trades = load_trades(prices)

mid_pivot = prices.pivot_table(index=["day", "timestamp"], columns="product", values="mid_price").sort_index()
spread_pivot = prices.pivot_table(index=["day", "timestamp"], columns="product", values="spread").sort_index()
imbalance_pivot = prices.pivot_table(index=["day", "timestamp"], columns="product", values="imbalance_1").sort_index()

trade_counts_ts = (
    trades.groupby(["day", "timestamp", "product"], as_index=False)
    .agg(trade_count=("quantity", "size"), trade_qty=("quantity", "sum"), signed_trade_qty=("signed_qty", "sum"))
)
trade_counts_pivot = trade_counts_ts.pivot_table(
    index=["day", "timestamp"], columns="product", values="trade_count", fill_value=0
).sort_index()


def label_signal_role(edge_norm: float, threshold: float = 0.20) -> str:
    if pd.isna(edge_norm):
        return "NOISE"
    if edge_norm >= threshold:
        return "FOLLOW"
    if edge_norm <= -threshold:
        return "REVERSE"
    return "NOISE"


def build_trade_behavior_ids(trades: pd.DataFrame):
    event_cols = ["day", "product", "timestamp", "aggressor_side"]
    events = (
        trades.groupby(event_cols, as_index=False)
        .agg(
            group=("group", "first"),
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


trade_events, archetype_table, product_route_table = build_trade_behavior_ids(trades)

product_role_mix = (
    product_route_table.pivot_table(
        index=["group", "product"],
        columns="signal_role_5",
        values="event_count",
        aggfunc="sum",
        fill_value=0,
    )
    .reset_index()
)
for role in ["FOLLOW", "REVERSE", "NOISE"]:
    if role not in product_role_mix.columns:
        product_role_mix[role] = 0
product_role_mix["follow_minus_reverse"] = product_role_mix["FOLLOW"] - product_role_mix["REVERSE"]

top_follow_behavior = (
    product_route_table[product_route_table["signal_role_5"] == "FOLLOW"]
    .sort_values(["product", "edge_norm_5", "event_count"], ascending=[True, False, False])
    .drop_duplicates("product")
    [["product", "product_behavior_id", "behavior_id", "edge_norm_5", "event_count"]]
    .rename(
        columns={
            "product_behavior_id": "top_follow_local_id",
            "behavior_id": "top_follow_behavior_id",
            "edge_norm_5": "top_follow_edge_norm_5",
            "event_count": "top_follow_event_count",
        }
    )
)
top_reverse_behavior = (
    product_route_table[product_route_table["signal_role_5"] == "REVERSE"]
    .sort_values(["product", "edge_norm_5", "event_count"], ascending=[True, True, False])
    .drop_duplicates("product")
    [["product", "product_behavior_id", "behavior_id", "edge_norm_5", "event_count"]]
    .rename(
        columns={
            "product_behavior_id": "top_reverse_local_id",
            "behavior_id": "top_reverse_behavior_id",
            "edge_norm_5": "top_reverse_edge_norm_5",
            "event_count": "top_reverse_event_count",
        }
    )
)
product_behavior_summary = (
    product_role_mix.merge(top_follow_behavior, on="product", how="left")
    .merge(top_reverse_behavior, on="product", how="left")
    .sort_values(["group", "follow_minus_reverse"], ascending=[True, False])
    .reset_index(drop=True)
)

product_event_totals = (
    trade_events.groupby(["group", "product"], as_index=False)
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
behavior_candidate_table["action_bias"] = np.where(
    behavior_candidate_table["signal_role_5"] == "FOLLOW",
    behavior_candidate_table["candidate_score"],
    np.where(
        behavior_candidate_table["signal_role_5"] == "REVERSE",
        -behavior_candidate_table["candidate_score"],
        0.0,
    ),
)

follow_candidate_table = (
    behavior_candidate_table[
        (behavior_candidate_table["signal_role_5"] == "FOLLOW") & (behavior_candidate_table["event_count"] >= 2)
    ]
    .sort_values(["product", "candidate_score", "event_count"], ascending=[True, False, False])
    .copy()
)
follow_candidate_table["rank_in_product"] = (
    follow_candidate_table.groupby("product")["candidate_score"].rank(method="first", ascending=False).astype(int)
)
reverse_candidate_table = (
    behavior_candidate_table[
        (behavior_candidate_table["signal_role_5"] == "REVERSE") & (behavior_candidate_table["event_count"] >= 2)
    ]
    .sort_values(["product", "candidate_score", "event_count"], ascending=[True, False, False])
    .copy()
)
reverse_candidate_table["rank_in_product"] = (
    reverse_candidate_table.groupby("product")["candidate_score"].rank(method="first", ascending=False).astype(int)
)

best_follow_per_product = (
    follow_candidate_table[follow_candidate_table["rank_in_product"] == 1]
    .sort_values(["candidate_score", "event_share"], ascending=[False, False])
    .reset_index(drop=True)
)
best_reverse_per_product = (
    reverse_candidate_table[reverse_candidate_table["rank_in_product"] == 1]
    .sort_values(["candidate_score", "event_share"], ascending=[False, False])
    .reset_index(drop=True)
)

product_signal_action_map = (
    product_behavior_summary[["group", "product", "FOLLOW", "REVERSE", "NOISE", "follow_minus_reverse"]]
    .merge(
        best_follow_per_product[
            [
                "product",
                "product_behavior_id",
                "behavior_id",
                "candidate_score",
                "event_share",
                "edge_norm_5",
                "touch_bucket",
                "aggressor_side",
            ]
        ].rename(
            columns={
                "product_behavior_id": "best_follow_local_id",
                "behavior_id": "best_follow_behavior_id",
                "candidate_score": "best_follow_score",
                "event_share": "best_follow_share",
                "edge_norm_5": "best_follow_edge_norm_5",
                "touch_bucket": "best_follow_touch_bucket",
                "aggressor_side": "best_follow_side",
            }
        ),
        on="product",
        how="left",
    )
    .merge(
        best_reverse_per_product[
            [
                "product",
                "product_behavior_id",
                "behavior_id",
                "candidate_score",
                "event_share",
                "edge_norm_5",
                "touch_bucket",
                "aggressor_side",
            ]
        ].rename(
            columns={
                "product_behavior_id": "best_reverse_local_id",
                "behavior_id": "best_reverse_behavior_id",
                "candidate_score": "best_reverse_score",
                "event_share": "best_reverse_share",
                "edge_norm_5": "best_reverse_edge_norm_5",
                "touch_bucket": "best_reverse_touch_bucket",
                "aggressor_side": "best_reverse_side",
            }
        ),
        on="product",
        how="left",
    )
)
product_signal_action_map["net_signal_edge"] = (
    product_signal_action_map["best_follow_score"].fillna(0.0)
    - product_signal_action_map["best_reverse_score"].fillna(0.0)
)
product_signal_action_map["action_label"] = np.select(
    [
        product_signal_action_map["net_signal_edge"] >= 0.75,
        product_signal_action_map["net_signal_edge"] <= -0.75,
    ],
    ["FOLLOW_FIRST", "REVERSE_FIRST"],
    default="MIXED",
)
product_signal_action_map = product_signal_action_map.sort_values(
    ["action_label", "net_signal_edge"], ascending=[True, False]
).reset_index(drop=True)

def label_handoff_role(score: float, threshold: float = 0.22) -> str:
    if pd.isna(score):
        return "MIXED"
    if score >= threshold:
        return "HANDOFF_FOLLOW"
    if score <= -threshold:
        return "HANDOFF_REVERSE"
    return "MIXED"


for h in [1, 5, 10]:
    trade_events[f"cont_flag_{h}"] = np.where(
        trade_events[f"signed_edge_{h}"].notna(),
        (trade_events[f"signed_edge_{h}"] > 0).astype(float),
        np.nan,
    )
    trade_events[f"reverse_flag_{h}"] = np.where(
        trade_events[f"signed_edge_{h}"].notna(),
        (trade_events[f"signed_edge_{h}"] < 0).astype(float),
        np.nan,
    )
    trade_events[f"flat_flag_{h}"] = np.where(
        trade_events[f"signed_edge_{h}"].notna(),
        (trade_events[f"signed_edge_{h}"] == 0).astype(float),
        np.nan,
    )

trade_events["handoff_slot"] = trade_events["aggressor_side"] + " @ " + trade_events["touch_bucket"]

handoff_table = (
    trade_events.groupby(
        ["group", "product", "touch_bucket", "aggressor_side", "handoff_slot"],
        as_index=False,
    )
    .agg(
        event_count=("event_qty", "size"),
        total_qty=("event_qty", "sum"),
        avg_qty=("event_qty", "mean"),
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
        flat_rate_1=("flat_flag_1", "mean"),
        flat_rate_5=("flat_flag_5", "mean"),
        flat_rate_10=("flat_flag_10", "mean"),
    )
    .sort_values(["product", "event_count", "total_qty"], ascending=[True, False, False])
    .reset_index(drop=True)
)
handoff_table = handoff_table.merge(
    product_event_totals,
    on=["group", "product"],
    how="left",
    validate="many_to_one",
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
handoff_table["handoff_role_5"] = handoff_table["handoff_score_5"].map(label_handoff_role)
handoff_table["handoff_rank_in_product"] = (
    handoff_table.groupby("product")["handoff_score_5"].rank(method="first", ascending=False).astype(int)
)

best_follow_handoff_per_product = (
    handoff_table[
        (handoff_table["handoff_role_5"] == "HANDOFF_FOLLOW")
        & (handoff_table["event_count"] >= 2)
    ]
    .sort_values(["product", "handoff_score_5", "event_count"], ascending=[True, False, False])
    .drop_duplicates("product")
    .reset_index(drop=True)
)
best_reverse_handoff_per_product = (
    handoff_table[
        (handoff_table["handoff_role_5"] == "HANDOFF_REVERSE")
        & (handoff_table["event_count"] >= 2)
    ]
    .sort_values(["product", "handoff_score_5", "event_count"], ascending=[True, True, False])
    .drop_duplicates("product")
    .reset_index(drop=True)
)

product_handoff_map = (
    product_event_totals[["group", "product", "product_event_total"]]
    .merge(
        best_follow_handoff_per_product[
            [
                "product",
                "handoff_slot",
                "touch_bucket",
                "aggressor_side",
                "handoff_score_5",
                "cont_rate_5",
                "reverse_rate_5",
                "event_share",
                "edge_norm_5",
            ]
        ].rename(
            columns={
                "handoff_slot": "best_follow_handoff_slot",
                "touch_bucket": "best_follow_touch_bucket",
                "aggressor_side": "best_follow_handoff_side",
                "handoff_score_5": "best_follow_handoff_score_5",
                "cont_rate_5": "best_follow_cont_rate_5",
                "reverse_rate_5": "best_follow_reverse_rate_5",
                "event_share": "best_follow_event_share",
                "edge_norm_5": "best_follow_edge_norm_5",
            }
        ),
        on="product",
        how="left",
    )
    .merge(
        best_reverse_handoff_per_product[
            [
                "product",
                "handoff_slot",
                "touch_bucket",
                "aggressor_side",
                "handoff_score_5",
                "cont_rate_5",
                "reverse_rate_5",
                "event_share",
                "edge_norm_5",
            ]
        ].rename(
            columns={
                "handoff_slot": "best_reverse_handoff_slot",
                "touch_bucket": "best_reverse_touch_bucket",
                "aggressor_side": "best_reverse_handoff_side",
                "handoff_score_5": "best_reverse_handoff_score_5",
                "cont_rate_5": "best_reverse_cont_rate_5",
                "reverse_rate_5": "best_reverse_reverse_rate_5",
                "event_share": "best_reverse_event_share",
                "edge_norm_5": "best_reverse_edge_norm_5",
            }
        ),
        on="product",
        how="left",
    )
)
product_handoff_map["net_handoff_edge"] = (
    product_handoff_map["best_follow_handoff_score_5"].fillna(0.0)
    + product_handoff_map["best_reverse_handoff_score_5"].fillna(0.0)
)
product_handoff_map["handoff_label"] = np.select(
    [
        product_handoff_map["net_handoff_edge"] >= 0.30,
        product_handoff_map["net_handoff_edge"] <= -0.30,
    ],
    ["FOLLOW_HANDOFF", "REVERSE_HANDOFF"],
    default="MIXED_HANDOFF",
)
product_handoff_map = product_handoff_map.sort_values(
    ["handoff_label", "net_handoff_edge"], ascending=[True, False]
).reset_index(drop=True)

global_handoff_slots = (
    handoff_table.groupby("handoff_slot")["event_count"].sum().sort_values(ascending=False).head(12).index.tolist()
)

top_follow_handoff_points = (
    handoff_table[handoff_table["handoff_role_5"] == "HANDOFF_FOLLOW"]
    .sort_values(["handoff_score_5", "event_share"], ascending=[False, False])
    .reset_index(drop=True)
)
top_reverse_handoff_points = (
    handoff_table[handoff_table["handoff_role_5"] == "HANDOFF_REVERSE"]
    .sort_values(["handoff_score_5", "event_share"], ascending=[True, False])
    .reset_index(drop=True)
)

display(Markdown("### Loaded data"))
display(pd.DataFrame({
    "table": ["prices", "trades"],
    "rows": [len(prices), len(trades)],
    "columns": [len(prices.columns), len(trades.columns)],
    "days": [sorted(prices["day"].unique()), sorted(trades["day"].unique())],
}))
"""
    ),
    md(
        """
## 1. Data Quality / Schema / Coverage

先确保数据本身没有结构性问题，再进入市场分析。
"""
    ),
    code(
        """
display(Markdown("### Prices schema"))
display(prices.head())
display(prices.dtypes.to_frame("dtype").T)

display(Markdown("### Trades schema"))
display(trades.head())
display(trades.dtypes.to_frame("dtype").T)

coverage = prices.groupby("day").agg(
    n_rows=("product", "size"),
    n_products=("product", "nunique"),
    n_timestamps=("timestamp", "nunique"),
    ts_min=("timestamp", "min"),
    ts_max=("timestamp", "max"),
)
display(Markdown("### Coverage by day"))
display(coverage)

dup_prices = prices.duplicated(["day", "timestamp", "product"]).sum()
dup_trades = trades.duplicated(["day", "timestamp", "product", "price", "quantity"]).sum()
missing_prices = prices.isna().mean().sort_values(ascending=False).to_frame("missing_ratio")
missing_trades = trades.isna().mean().sort_values(ascending=False).to_frame("missing_ratio")

display(Markdown("### Duplicate checks"))
display(pd.DataFrame({"metric": ["duplicate_price_rows", "duplicate_trade_rows"], "value": [dup_prices, dup_trades]}))

display(Markdown("### Missingness: prices"))
display(missing_prices.head(20))

display(Markdown("### Missingness: trades"))
display(missing_trades.head(20))

display(Markdown("### Counterparty ID availability"))
counterparty_availability = pd.DataFrame(
    {
        "field": ["buyer", "seller"],
        "non_null_ratio": [1.0 - trades["buyer"].isna().mean(), 1.0 - trades["seller"].isna().mean()],
    }
)
display(counterparty_availability)
print(
    "Public Round 5 trades do not contain usable buyer/seller IDs, "
    "so later sections construct behavioral IDs from trade-location motifs instead."
)

expected_products = set(ALL_PRODUCTS)
observed_products = set(prices["product"].unique())
print("Missing products from prices:", sorted(expected_products - observed_products))
print("Extra products in prices:", sorted(observed_products - expected_products))
"""
    ),
    md(
        """
## 2. Universe-Level Macro Overview

这一段看全市场，不先做任何强假设，重点回答：

- 哪些产品/组波动最大？
- 哪些产品/组点差最宽、深度最大？
- 成交集中在哪些产品？
- 不同天是否存在明显 regime 切换？
"""
    ),
    code(
        """
product_summary = prices.groupby(["group", "product"]).agg(
    mid_mean=("mid_price", "mean"),
    mid_std=("mid_price", "std"),
    mid_min=("mid_price", "min"),
    mid_max=("mid_price", "max"),
    spread_mean=("spread", "mean"),
    spread_std=("spread", "std"),
    depth1_mean=("depth1_total", "mean"),
    imbalance_std=("imbalance_1", "std"),
).reset_index()

trade_summary = trades.groupby(["group", "product"]).agg(
    trade_count=("quantity", "size"),
    total_qty=("quantity", "sum"),
    avg_qty=("quantity", "mean"),
    total_notional=("notional", "sum"),
    buy_share=("aggressor_sign", lambda s: (s > 0).mean()),
    sell_share=("aggressor_sign", lambda s: (s < 0).mean()),
    inside_spread_share=("is_inside_spread", "mean"),
).reset_index()

summary = product_summary.merge(trade_summary, on=["group", "product"], how="left")
summary["std_to_spread"] = summary["mid_std"] / summary["spread_mean"]
summary["qty_per_trade"] = summary["total_qty"] / summary["trade_count"]

display(Markdown("### Product summary"))
display(summary.sort_values(["group", "mid_std"], ascending=[True, False]))

group_summary = prices.groupby("group").agg(
    n_products=("product", "nunique"),
    mid_std_mean=("mid_price", "std"),
    spread_mean=("spread", "mean"),
    depth1_mean=("depth1_total", "mean"),
).merge(
    trades.groupby("group").agg(
        trade_count=("quantity", "size"),
        total_qty=("quantity", "sum"),
        total_notional=("notional", "sum"),
    ),
    left_index=True,
    right_index=True,
)

display(Markdown("### Group summary"))
display(group_summary.sort_values("total_notional", ascending=False))
"""
    ),
    code(
        """
fig, axes = plt.subplots(2, 2, figsize=(22, 14))

for group_name, products in GROUPS.items():
    normalized = (
        prices[prices["product"].isin(products)]
        .assign(norm_mid=lambda df: df["mid_price"] / df.groupby("product")["mid_price"].transform("first") - 1.0)
        .groupby(["day", "timestamp"])["norm_mid"]
        .mean()
        .reset_index()
    )
    for day, frame in normalized.groupby("day"):
        axes[0, 0].plot(frame["timestamp"], frame["norm_mid"], alpha=0.8, label=f"{group_name}-day{day}")

axes[0, 0].set_title("Group mean normalized price path")
axes[0, 0].set_ylabel("normalized return vs first tick")
axes[0, 0].legend(loc="upper left", ncol=3, fontsize=9)

dispersion = (
    prices.groupby(["day", "timestamp"])["mid_price"]
    .std()
    .reset_index(name="cross_sectional_mid_std")
)
for day, frame in dispersion.groupby("day"):
    axes[0, 1].plot(frame["timestamp"], frame["cross_sectional_mid_std"], label=f"day {day}")
axes[0, 1].set_title("Cross-sectional price dispersion over time")
axes[0, 1].legend()

sns.boxplot(data=prices, x="group", y="spread", ax=axes[1, 0], order=GROUP_ORDER)
axes[1, 0].set_title("Spread distribution by group")
axes[1, 0].tick_params(axis="x", rotation=45)

trade_by_day_group = trades.groupby(["day", "group"])["quantity"].sum().reset_index()
sns.barplot(data=trade_by_day_group, x="group", y="quantity", hue="day", ax=axes[1, 1], order=GROUP_ORDER)
axes[1, 1].set_title("Total traded quantity by group / day")
axes[1, 1].tick_params(axis="x", rotation=45)

plt.tight_layout()
plt.show()
"""
    ),
    code(
        """
level_corr = mid_pivot.corr()
return_corr = mid_pivot.groupby(level=0).diff().corr()

fig, axes = plt.subplots(1, 2, figsize=(24, 10))
sns.heatmap(level_corr, cmap="coolwarm", center=0, ax=axes[0])
axes[0].set_title("Mid-price level correlation (all products)")
sns.heatmap(return_corr, cmap="coolwarm", center=0, ax=axes[1])
axes[1].set_title("Mid-price delta correlation (all products)")
plt.tight_layout()
plt.show()
"""
    ),
    md(
        """
## 3. Group Dashboards

每个 5-product 组都画一套 macro + relative-value dashboard：

- 原始 mid path
- 归一化后的路径
- 相对组均值的偏离路径
- 点差路径
- top-of-book imbalance 路径
- 成交频率路径
- 组内 return correlation heatmap
"""
    ),
    code(
        """
def plot_group_dashboard(group_name: str):
    products = GROUPS[group_name]
    frame = prices[prices["product"].isin(products)].copy()
    trades_frame = trade_counts_ts[trade_counts_ts["product"].isin(products)].copy()

    fig, axes = plt.subplots(3, 2, figsize=(24, 18))
    axes = axes.ravel()

    for product in products:
        pf = frame[frame["product"] == product]
        axes[0].plot(pf["timestamp"], pf["mid_price"], label=product, alpha=0.85)
    axes[0].set_title(f"{group_name}: raw mid path")
    axes[0].legend(loc="upper left", fontsize=9)

    for product in products:
        pf = frame[frame["product"] == product].copy()
        pf["norm_mid"] = pf["mid_price"] / pf.groupby("day")["mid_price"].transform("first") - 1.0
        axes[1].plot(pf["timestamp"], pf["norm_mid"], label=product, alpha=0.85)
    axes[1].set_title(f"{group_name}: normalized mid path")

    for product in products:
        pf = frame[frame["product"] == product]
        axes[2].plot(pf["timestamp"], pf["offset_from_group_mean"], label=product, alpha=0.85)
    axes[2].axhline(0, color="black", lw=1, alpha=0.4)
    axes[2].set_title(f"{group_name}: deviation from group mean")

    for product in products:
        pf = frame[frame["product"] == product]
        axes[3].plot(pf["timestamp"], pf["spread"], label=product, alpha=0.85)
    axes[3].set_title(f"{group_name}: spread path")

    for product in products:
        pf = frame[frame["product"] == product]
        axes[4].plot(pf["timestamp"], pf["imbalance_1"], label=product, alpha=0.85)
    axes[4].axhline(0, color="black", lw=1, alpha=0.4)
    axes[4].set_title(f"{group_name}: top-of-book imbalance")

    for product in products:
        tf = trades_frame[trades_frame["product"] == product]
        axes[5].plot(tf["timestamp"], tf["trade_count"], label=product, alpha=0.85)
    axes[5].set_title(f"{group_name}: trade count path")

    for ax in axes:
        ax.set_xlabel("timestamp")

    plt.tight_layout()
    plt.show()

    pivot = frame.pivot_table(index=["day", "timestamp"], columns="product", values="mid_price")[products]
    fig, axes = plt.subplots(1, 2, figsize=(20, 7))
    sns.heatmap(pivot.corr(), annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=axes[0])
    axes[0].set_title(f"{group_name}: level correlation")
    sns.heatmap(pivot.groupby(level=0).diff().corr(), annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=axes[1])
    axes[1].set_title(f"{group_name}: delta correlation")
    plt.tight_layout()
    plt.show()


if RENDER_GROUP_DASHBOARDS:
    for group_name in GROUP_ORDER:
        display(Markdown(f"### {group_name}"))
        plot_group_dashboard(group_name)
"""
    ),
    md(
        """
## 4. Product Atlas: Price Path + Order Book Path + Trade Route

这一段是 **micro** 视角。每个产品都会画一张 atlas：

1. bid / ask / mid / microprice 路线
2. 逐笔成交路径（点大小表示 quantity，颜色表示推断的主动方向）
3. spread、depth、imbalance 的路径
4. 成交的 signed flow / cumulative flow 路径
5. 价格偏离与成交偏离的分布
6. 成交事件在 spread 里的位置图
7. 行为编号 `B01/B02/...` 与 `FOLLOW/REVERSE/NOISE` 信号记分板
"""
    ),
    code(
        """
SIDE_COLOR = {
    "BUY": "#d62728",
    "BUY_LEAN": "#ff9896",
    "SELL": "#1f77b4",
    "SELL_LEAN": "#9ecae1",
    "MID": "#7f7f7f",
}
ROLE_COLOR = {
    "FOLLOW": "#d62728",
    "REVERSE": "#1f77b4",
    "NOISE": "#7f7f7f",
}


def plot_product_atlas(product: str):
    p = prices[prices["product"] == product].copy()
    t = trades[trades["product"] == product].copy()
    e = trade_events[trade_events["product"] == product].copy()
    route_table = (
        product_route_table[product_route_table["product"] == product]
        .sort_values(["behavior_rank_in_product", "event_count"])
        .copy()
    )

    fig = plt.figure(figsize=(24, 26))
    gs = fig.add_gridspec(5, 2, height_ratios=[2.2, 1.2, 1.1, 1.1, 1.3])

    ax0 = fig.add_subplot(gs[0, :])
    ax1 = fig.add_subplot(gs[1, 0], sharex=ax0)
    ax2 = fig.add_subplot(gs[1, 1], sharex=ax0)
    ax3 = fig.add_subplot(gs[2, 0], sharex=ax0)
    ax4 = fig.add_subplot(gs[2, 1], sharex=ax0)
    ax5 = fig.add_subplot(gs[3, 0])
    ax6 = fig.add_subplot(gs[3, 1])
    ax7 = fig.add_subplot(gs[4, 0], sharex=ax0)
    ax8 = fig.add_subplot(gs[4, 1])

    ax0.plot(p["timestamp"], p["bid_price_1"], color="tab:blue", alpha=0.55, label="bid_1")
    ax0.plot(p["timestamp"], p["ask_price_1"], color="tab:red", alpha=0.55, label="ask_1")
    ax0.plot(p["timestamp"], p["mid_price"], color="black", lw=1.5, label="mid")
    ax0.plot(p["timestamp"], p["microprice"], color="tab:green", lw=1.0, alpha=0.8, label="microprice")
    if not t.empty:
        for side, tf in t.groupby("aggressor_side"):
            ax0.scatter(
                tf["timestamp"],
                tf["price"],
                s=tf["quantity"] * 8,
                alpha=0.55,
                c=SIDE_COLOR.get(side, "#7f7f7f"),
                label=f"trade:{side}",
            )
    ax0.set_title(f"{product}: quote path + trade route")
    ax0.legend(loc="upper left", ncol=3, fontsize=9)

    ax1.plot(p["timestamp"], p["spread"], color="tab:purple")
    ax1.set_title("spread path")

    ax2.plot(p["timestamp"], p["depth1_total"], color="tab:orange")
    ax2.set_title("top-of-book total depth")

    ax3.plot(p["timestamp"], p["imbalance_1"], color="tab:green")
    ax3.axhline(0, color="black", lw=1, alpha=0.4)
    ax3.set_title("top-of-book imbalance")

    if not t.empty:
        signed_by_ts = t.groupby("timestamp")["signed_qty"].sum().reindex(p["timestamp"], fill_value=0)
        ax4.plot(signed_by_ts.index, signed_by_ts.values.cumsum(), color="tab:brown")
        ax4.set_title("cumulative signed trade flow")
    else:
        ax4.text(0.5, 0.5, "No trades", ha="center", va="center", transform=ax4.transAxes)
        ax4.set_title("cumulative signed trade flow")

    if not t.empty:
        sns.histplot(t["distance_to_mid"].dropna(), bins=50, kde=True, ax=ax5, color="tab:gray")
        ax5.set_title("trade price - mid distribution")
        sns.scatterplot(
            data=t,
            x="distance_to_mid",
            y="quantity",
            hue="aggressor_side",
            palette=SIDE_COLOR,
            alpha=0.55,
            ax=ax6,
            legend=False,
        )
        ax6.set_title("trade distance to mid vs quantity")
    else:
        ax5.text(0.5, 0.5, "No trades", ha="center", va="center", transform=ax5.transAxes)
        ax6.text(0.5, 0.5, "No trades", ha="center", va="center", transform=ax6.transAxes)

    if not e.empty:
        for role, ef in e.groupby("signal_role_5"):
            ax7.scatter(
                ef["timestamp"],
                ef["loc_in_spread"],
                s=np.clip(ef["event_qty"] * 10, 20, 260),
                alpha=0.45,
                c=ROLE_COLOR.get(role, "#7f7f7f"),
                label=role,
            )
        ax7.axhline(1.0, color="tab:red", lw=0.8, ls="--", alpha=0.5)
        ax7.axhline(-1.0, color="tab:blue", lw=0.8, ls="--", alpha=0.5)
        ax7.axhline(0.0, color="black", lw=0.8, alpha=0.4)
        ax7.set_ylim(-1.35, 1.35)
        ax7.set_title("event location in spread (size = event qty, color = signal role)")
        ax7.set_ylabel("loc_in_spread")
        ax7.legend(loc="upper left", ncol=3, fontsize=9)

        label_points = (
            e.groupby(["product_behavior_id", "behavior_id", "signal_role_5"], as_index=False)
            .agg(
                event_count=("event_qty", "size"),
                median_ts=("timestamp", "median"),
                mean_loc=("loc_in_spread", "mean"),
            )
            .sort_values("event_count", ascending=False)
            .head(6)
        )
        for _, row in label_points.iterrows():
            ax7.text(
                row["median_ts"],
                row["mean_loc"] + 0.03,
                row["product_behavior_id"],
                fontsize=9,
                color=ROLE_COLOR.get(row["signal_role_5"], "#222222"),
            )
    else:
        ax7.text(0.5, 0.5, "No event routes", ha="center", va="center", transform=ax7.transAxes)
        ax7.set_title("event location in spread")

    if not route_table.empty:
        route_plot = (
            route_table.sort_values(["behavior_rank_in_product", "event_count"])
            .head(10)
            .sort_values("edge_norm_5")
            .copy()
        )
        labels = route_plot["product_behavior_id"] + " / " + route_plot["behavior_id"]
        ax8.barh(
            labels,
            route_plot["edge_norm_5"],
            color=route_plot["signal_role_5"].map(ROLE_COLOR).fillna("#7f7f7f"),
            alpha=0.85,
        )
        ax8.axvline(0, color="black", lw=1, alpha=0.5)
        ax8.set_title("top behavior IDs: signed 5-step edge / spread")
        ax8.set_xlabel("edge_norm_5")
        for i, (_, row) in enumerate(route_plot.iterrows()):
            x = row["edge_norm_5"]
            x_text = x + (0.02 if x >= 0 else -0.02)
            ha = "left" if x >= 0 else "right"
            ax8.text(
                x_text,
                i,
                f"n={int(row['event_count'])} | {row['aggressor_side']} | {row['touch_bucket']}",
                va="center",
                ha=ha,
                fontsize=8,
            )
    else:
        ax8.text(0.5, 0.5, "No behavior IDs", ha="center", va="center", transform=ax8.transAxes)
        ax8.set_title("top behavior IDs")

    plt.tight_layout()
    plt.show()


if RENDER_PRODUCT_ATLAS:
    for group_name in GROUP_ORDER:
        display(Markdown(f"### Atlas: {group_name}"))
        for product in GROUPS[group_name]:
            plot_product_atlas(product)
"""
    ),
    md(
        """
## 5. Group Trade Route Panels

如果你更习惯按组看“成交是如何沿着价格路径流动的”，这一段会把每个组拆成 5 个 stacked panels。
"""
    ),
    code(
        """
def plot_group_trade_routes(group_name: str):
    products = GROUPS[group_name]
    fig, axes = plt.subplots(len(products), 1, figsize=(24, 4 * len(products)), sharex=True)

    if len(products) == 1:
        axes = [axes]

    for ax, product in zip(axes, products):
        p = prices[prices["product"] == product]
        t = trades[trades["product"] == product]
        ax.plot(p["timestamp"], p["mid_price"], color="black", lw=1.3, label="mid")
        ax.plot(p["timestamp"], p["bid_price_1"], color="tab:blue", alpha=0.4, label="bid_1")
        ax.plot(p["timestamp"], p["ask_price_1"], color="tab:red", alpha=0.4, label="ask_1")

        if not t.empty:
            for side, tf in t.groupby("aggressor_side"):
                ax.scatter(
                    tf["timestamp"],
                    tf["price"],
                    s=np.clip(tf["quantity"] * 10, 20, 250),
                    alpha=0.5,
                    c=SIDE_COLOR.get(side, "#7f7f7f"),
                    label=side,
                )

        ax.set_title(product)
        ax.legend(loc="upper left", ncol=4, fontsize=8)

    axes[-1].set_xlabel("timestamp")
    fig.suptitle(f"{group_name}: trade route panels", y=1.01, fontsize=20)
    plt.tight_layout()
    plt.show()


if RENDER_GROUP_TRADE_ROUTES:
    for group_name in GROUP_ORDER:
        display(Markdown(f"### Trade Routes: {group_name}"))
        plot_group_trade_routes(group_name)
"""
    ),
    md(
        """
## 6. Trade Location / Behavioral IDs

这一段明确说明一件事：公开数据没有真实 `buyer/seller` 身份，所以这里的编号不是“真实 bot ID”，而是基于成交位置、单次事件大小、盘口上下文构造出来的 **行为 ID**。

你可以把它理解成：

- `RID_xx`：全市场共用的行为原型编号
- `B01/B02/...`：某个产品内部最常见的行为编号
- `FOLLOW`：这类行为之后，沿着其主动方向继续走的概率更高
- `REVERSE`：这类行为之后，更像短期冲击，后面更容易回

如果某个产品里 `FOLLOW` 的高频行为很集中，它更适合当 lead signal；如果 `REVERSE` 更集中，它更适合拿来做反手或被动承接。
"""
    ),
    code(
        """
display(Markdown("### Global behavior archetypes"))
display(
    archetype_table[
        [
            "behavior_id",
            "route_key",
            "event_count",
            "total_qty",
            "avg_qty",
            "avg_loc_in_spread",
            "edge_norm_1",
            "edge_norm_5",
            "edge_norm_10",
            "signal_role_5",
        ]
    ].head(30)
)

display(Markdown("### Product-level behavior summary"))
display(
    product_behavior_summary[
        [
            "group",
            "product",
            "FOLLOW",
            "REVERSE",
            "NOISE",
            "follow_minus_reverse",
            "top_follow_local_id",
            "top_follow_behavior_id",
            "top_follow_edge_norm_5",
            "top_reverse_local_id",
            "top_reverse_behavior_id",
            "top_reverse_edge_norm_5",
        ]
    ]
)

fig, axes = plt.subplots(1, 2, figsize=(24, 9))

group_role_table = (
    product_route_table.groupby(["group", "signal_role_5"])["event_count"].sum().unstack(fill_value=0)
)
for role in ["FOLLOW", "REVERSE", "NOISE"]:
    if role not in group_role_table.columns:
        group_role_table[role] = 0
group_role_table = group_role_table[["FOLLOW", "REVERSE", "NOISE"]].reindex(GROUP_ORDER)
group_role_table.plot(
    kind="bar",
    stacked=True,
    color=[ROLE_COLOR["FOLLOW"], ROLE_COLOR["REVERSE"], ROLE_COLOR["NOISE"]],
    ax=axes[0],
)
axes[0].set_title("Behavior role mix by group")
axes[0].set_ylabel("event count")
axes[0].tick_params(axis="x", rotation=45)

global_plot = archetype_table.head(40).copy()
axes[1].scatter(
    global_plot["avg_loc_in_spread"],
    global_plot["edge_norm_5"],
    s=np.clip(global_plot["event_count"] * 2, 40, 450),
    c=global_plot["signal_role_5"].map(ROLE_COLOR),
    alpha=0.7,
)
axes[1].axhline(0, color="black", lw=1, alpha=0.4)
axes[1].axvline(0, color="black", lw=1, alpha=0.2)
axes[1].set_title("Top global behavior IDs: location vs signed 5-step edge")
axes[1].set_xlabel("avg_loc_in_spread")
axes[1].set_ylabel("edge_norm_5")
for _, row in global_plot.head(12).iterrows():
    axes[1].text(row["avg_loc_in_spread"], row["edge_norm_5"], row["behavior_id"], fontsize=9)

plt.tight_layout()
plt.show()

display(Markdown("### Best follow / reverse IDs per product"))
display(
    product_signal_action_map[
        [
            "group",
            "product",
            "action_label",
            "net_signal_edge",
            "best_follow_local_id",
            "best_follow_behavior_id",
            "best_follow_score",
            "best_follow_share",
            "best_follow_touch_bucket",
            "best_follow_side",
            "best_reverse_local_id",
            "best_reverse_behavior_id",
            "best_reverse_score",
            "best_reverse_share",
            "best_reverse_touch_bucket",
            "best_reverse_side",
        ]
    ].sort_values(["action_label", "net_signal_edge"], ascending=[True, False])
)

display(Markdown("### Top follow candidates across all product behaviors"))
display(
    best_follow_per_product[
        [
            "group",
            "product",
            "product_behavior_id",
            "behavior_id",
            "candidate_score",
            "event_share",
            "edge_norm_5",
            "edge_norm_10",
            "touch_bucket",
            "aggressor_side",
        ]
    ].head(20)
)

display(Markdown("### Top reverse candidates across all product behaviors"))
display(
    best_reverse_per_product[
        [
            "group",
            "product",
            "product_behavior_id",
            "behavior_id",
            "candidate_score",
            "event_share",
            "edge_norm_5",
            "edge_norm_10",
            "touch_bucket",
            "aggressor_side",
        ]
    ].head(20)
)

fig, axes = plt.subplots(1, 2, figsize=(24, 10))

follow_plot = best_follow_per_product.head(20).sort_values("candidate_score")
axes[0].barh(
    follow_plot["product"] + " / " + follow_plot["product_behavior_id"],
    follow_plot["candidate_score"],
    color=ROLE_COLOR["FOLLOW"],
    alpha=0.85,
)
axes[0].set_title("Best follow IDs by product")
axes[0].set_xlabel("candidate_score")

reverse_plot = best_reverse_per_product.head(20).sort_values("candidate_score")
axes[1].barh(
    reverse_plot["product"] + " / " + reverse_plot["product_behavior_id"],
    reverse_plot["candidate_score"],
    color=ROLE_COLOR["REVERSE"],
    alpha=0.85,
)
axes[1].set_title("Best reverse IDs by product")
axes[1].set_xlabel("candidate_score")

plt.tight_layout()
plt.show()
"""
    ),
    md(
        """
## 7. Price Handoff Maps

这一段专门回答“价格点位转手以后，谁更容易吃亏”。

这里的核心对象不是某个抽象 alpha，而是：

- `BUY @ ASK_TOUCH`：高位主动接货后，价格是继续走，还是很快回落
- `SELL @ BID_TOUCH`：低位主动砸货后，价格是继续走，还是被人吸走反弹
- `ASK_LEAN / BID_LEAN / MID`：发生在 spread 内部或贴近一侧的转手，是否也有稳定胜负关系

`handoff_score` 的直觉是：

- continuation rate 越高越偏正
- reversal rate 越高越偏负
- 同时还会考虑平均 edge 大小、事件次数、以及这个点位在该产品里的占比

所以它更像一个“这个转手点能不能当信号源”的综合分数。
"""
    ),
    code(
        """
display(Markdown("### Product handoff summary"))
display(
    product_handoff_map[
        [
            "group",
            "product",
            "handoff_label",
            "net_handoff_edge",
            "best_follow_handoff_slot",
            "best_follow_handoff_score_5",
            "best_follow_cont_rate_5",
            "best_follow_reverse_rate_5",
            "best_reverse_handoff_slot",
            "best_reverse_handoff_score_5",
            "best_reverse_cont_rate_5",
            "best_reverse_reverse_rate_5",
        ]
    ]
)

display(Markdown("### Top continuation handoff points"))
display(
    top_follow_handoff_points[
        [
            "group",
            "product",
            "handoff_slot",
            "event_count",
            "event_share",
            "cont_rate_1",
            "cont_rate_5",
            "cont_rate_10",
            "reverse_rate_5",
            "edge_norm_5",
            "handoff_score_5",
        ]
    ].head(25)
)

display(Markdown("### Top reversal handoff points"))
display(
    top_reverse_handoff_points[
        [
            "group",
            "product",
            "handoff_slot",
            "event_count",
            "event_share",
            "reverse_rate_1",
            "reverse_rate_5",
            "reverse_rate_10",
            "cont_rate_5",
            "edge_norm_5",
            "handoff_score_5",
        ]
    ].head(25)
)

fig, axes = plt.subplots(2, 2, figsize=(28, 18))

slot_score_heatmap = (
    handoff_table[handoff_table["handoff_slot"].isin(global_handoff_slots)]
    .pivot_table(index="product", columns="handoff_slot", values="handoff_score_5", aggfunc="mean")
    .reindex(ALL_PRODUCTS)
)
sns.heatmap(slot_score_heatmap, cmap="coolwarm", center=0, ax=axes[0, 0])
axes[0, 0].set_title("Handoff score by product and transfer slot")

slot_bias_heatmap = (
    handoff_table[handoff_table["handoff_slot"].isin(global_handoff_slots)]
    .pivot_table(index="product", columns="handoff_slot", values="handoff_bias_5", aggfunc="mean")
    .reindex(ALL_PRODUCTS)
)
sns.heatmap(slot_bias_heatmap, cmap="coolwarm", center=0, ax=axes[0, 1])
axes[0, 1].set_title("Continuation minus reversal rate (5-step)")

touch_bucket_score = (
    handoff_table.groupby(["touch_bucket", "group"], as_index=False)
    .agg(
        avg_handoff_score_5=("handoff_score_5", "mean"),
        avg_event_share=("event_share", "mean"),
    )
)
sns.barplot(
    data=touch_bucket_score,
    x="touch_bucket",
    y="avg_handoff_score_5",
    hue="group",
    ax=axes[1, 0],
)
axes[1, 0].axhline(0, color="black", lw=1, alpha=0.4)
axes[1, 0].set_title("Average handoff score by touch bucket / group")
axes[1, 0].tick_params(axis="x", rotation=35)

scatter_plot = handoff_table.copy()
axes[1, 1].scatter(
    scatter_plot["event_share"],
    scatter_plot["handoff_score_5"],
    s=np.clip(scatter_plot["event_count"] * 6, 30, 320),
    c=scatter_plot["handoff_role_5"].map(
        {
            "HANDOFF_FOLLOW": ROLE_COLOR["FOLLOW"],
            "HANDOFF_REVERSE": ROLE_COLOR["REVERSE"],
            "MIXED": ROLE_COLOR["NOISE"],
        }
    ),
    alpha=0.55,
)
axes[1, 1].axhline(0, color="black", lw=1, alpha=0.4)
axes[1, 1].set_title("Handoff score vs event share")
axes[1, 1].set_xlabel("event_share")
axes[1, 1].set_ylabel("handoff_score_5")
for _, row in pd.concat([top_follow_handoff_points.head(6), top_reverse_handoff_points.head(6)]).iterrows():
    axes[1, 1].text(row["event_share"], row["handoff_score_5"], row["product"], fontsize=8)

plt.tight_layout()
plt.show()
"""
    ),
    md(
        """
## 8. Microstructure / Signal Mining Tables

这一部分是为了系统筛选机会，而不是只看图凭感觉。

会输出：

- return autocorr
- imbalance 对 forward return 的解释力
- 相对组均值偏离的 mean reversion
- pair 的 sum / diff 稳定性
- 用组内其他 4 个产品回归某一产品时的 residual 质量
"""
    ),
    code(
        """
def safe_corr(a: pd.Series, b: pd.Series) -> float:
    frame = pd.DataFrame({"a": a, "b": b}).dropna()
    if len(frame) < 5:
        return np.nan
    if frame["a"].std(ddof=0) == 0 or frame["b"].std(ddof=0) == 0:
        return np.nan
    return frame["a"].corr(frame["b"])


autocorr_rows = []
for product, pf in prices.groupby("product"):
    series = pf["dmid_1"].dropna()
    autocorr_rows.append(
        {
            "product": product,
            "group": PRODUCT_TO_GROUP[product],
            "ac_lag_1": series.autocorr(1),
            "ac_lag_5": series.autocorr(5),
            "ac_lag_10": series.autocorr(10),
        }
    )
autocorr_table = pd.DataFrame(autocorr_rows).sort_values(["group", "ac_lag_1"])

imbalance_rows = []
for product, pf in prices.groupby("product"):
    row = {"product": product, "group": PRODUCT_TO_GROUP[product]}
    for h in [1, 5, 10, 20]:
        signal = pf["imbalance_1"]
        target = pf[f"fwd_dmid_{h}"]
        corr = safe_corr(signal, target)
        valid = pd.DataFrame({"signal": signal, "target": target}).dropna()
        if len(valid) >= 5 and valid["signal"].var(ddof=0) > 0:
            beta = np.cov(valid["signal"], valid["target"], bias=True)[0, 1] / valid["signal"].var(ddof=0)
        else:
            beta = np.nan
        row[f"imb_corr_{h}"] = corr
        row[f"imb_beta_{h}"] = beta
    imbalance_rows.append(row)
imbalance_table = pd.DataFrame(imbalance_rows).sort_values("imb_corr_1", ascending=False)

meanrev_rows = []
for product, pf in prices.groupby("product"):
    row = {"product": product, "group": PRODUCT_TO_GROUP[product]}
    for h in [1, 5, 10, 20]:
        signal = pf["offset_from_group_mean"]
        target = pf[f"fwd_dmid_{h}"]
        corr = safe_corr(signal, target)
        valid = pd.DataFrame({"signal": signal, "target": target}).dropna()
        if len(valid) >= 5 and valid["signal"].var(ddof=0) > 0:
            beta = np.cov(valid["signal"], valid["target"], bias=True)[0, 1] / valid["signal"].var(ddof=0)
        else:
            beta = np.nan
        row[f"mr_corr_{h}"] = corr
        row[f"mr_beta_{h}"] = beta
    meanrev_rows.append(row)
meanrev_table = pd.DataFrame(meanrev_rows).sort_values("mr_corr_10")

pair_rows = []
for group_name, products in GROUPS.items():
    pivot = mid_pivot[products]
    spreads = prices[prices["product"].isin(products)].groupby("product")["spread"].mean()
    for a, b in combinations(products, 2):
        combo_spread = spreads[a] + spreads[b]
        s = pivot[a] + pivot[b]
        d = pivot[a] - pivot[b]
        pair_rows.append(
            {
                "group": group_name,
                "a": a,
                "b": b,
                "kind": "sum",
                "std": s.std(),
                "mean": s.mean(),
                "spread_cost_proxy": combo_spread,
                "std_to_cost": s.std() / combo_spread,
            }
        )
        pair_rows.append(
            {
                "group": group_name,
                "a": a,
                "b": b,
                "kind": "diff",
                "std": d.std(),
                "mean": d.mean(),
                "spread_cost_proxy": combo_spread,
                "std_to_cost": d.std() / combo_spread,
            }
        )
pair_table = pd.DataFrame(pair_rows).sort_values("std_to_cost")

reg_rows = []
for group_name, products in GROUPS.items():
    pivot = mid_pivot[products]
    for product in products:
        others = [p for p in products if p != product]
        X = pivot[others].values
        y = pivot[product].values
        A = np.column_stack([np.ones(len(X)), X])
        beta = np.linalg.lstsq(A, y, rcond=None)[0]
        fair = A @ beta
        resid = y - fair
        record = {
            "group": group_name,
            "product": product,
            "resid_std": resid.std(),
            "resid_mean": resid.mean(),
        }
        for h in [1, 5, 10, 20]:
            fwd = pivot[product].shift(-h).values - y
            mask = ~np.isnan(fwd)
            record[f"resid_fwd_corr_{h}"] = np.corrcoef(resid[mask], fwd[mask])[0, 1] if mask.sum() > 5 else np.nan
        reg_rows.append(record)
regression_table = pd.DataFrame(reg_rows).sort_values("resid_std")

display(Markdown("### Return autocorrelation table"))
display(autocorr_table)

display(Markdown("### Imbalance -> forward delta table"))
display(imbalance_table.sort_values("imb_corr_1", ascending=False))

display(Markdown("### Group deviation -> forward delta mean-reversion table"))
display(meanrev_table.sort_values("mr_corr_10"))

display(Markdown("### Most stable pair sums / diffs"))
display(pair_table.head(50))

display(Markdown("### Regression residual quality inside each 5-product group"))
display(regression_table)
"""
    ),
    code(
        """
metric_tables = {
    "imbalance_corr_1": imbalance_table.pivot(index="group", columns="product", values="imb_corr_1"),
    "meanrev_corr_10": meanrev_table.pivot(index="group", columns="product", values="mr_corr_10"),
    "resid_fwd_corr_10": regression_table.pivot(index="group", columns="product", values="resid_fwd_corr_10"),
}

fig, axes = plt.subplots(3, 1, figsize=(24, 18))
for ax, (title, table) in zip(axes, metric_tables.items()):
    sns.heatmap(table, cmap="coolwarm", center=0, ax=ax)
    ax.set_title(title)
plt.tight_layout()
plt.show()
"""
    ),
    md(
        """
## 9. Regime / Technical State Maps

这一段开始把“按标的看”推进到“按状态看”。

会补这几类特征：

- 趋势强弱：长期均线斜率、`ADX`、动量分位数
- 波动特征：realized vol、`ATR` proxy、jump / gap 频率
- 均值回复程度：return autocorr、`Hurst` 指数
- 相关性：和其他标的的 return co-move 强度
- 状态标签：`TREND / RANGE / HIGH_VOL_UNCERTAIN / MIXED`

备注：

- `ADX / ATR` 是用 top-of-book 的 `ask/bid` 近似 high/low 做的 proxy，不是标准 K 线高低点。
- `Hurst` 用 mid-price path 的 log-log variance scaling 近似估计，适合做相对比较，不适合当作绝对真值。
"""
    ),
    code(
        """
def estimate_hurst(series: pd.Series, max_lag: int = 32) -> float:
    values = pd.Series(series).dropna().astype(float)
    if len(values) < max_lag * 4:
        return np.nan
    max_use_lag = min(max_lag, max(8, len(values) // 4))
    lags = np.arange(2, max_use_lag + 1)
    tau = []
    for lag in lags:
        diff = values.diff(lag).dropna()
        std = diff.std(ddof=0)
        if std > 0 and np.isfinite(std):
            tau.append((lag, std))
    if len(tau) < 5:
        return np.nan
    x = np.log([lag for lag, _ in tau])
    y = np.log([std for _, std in tau])
    slope, _ = np.polyfit(x, y, 1)
    return float(np.clip(slope, 0.0, 1.0))


regime_day_rows = []
for (day, product), pf in prices.groupby(["day", "product"], sort=False):
    recent = pf.tail(256)
    regime_day_rows.append(
        {
            "day": day,
            "group": PRODUCT_TO_GROUP[product],
            "product": product,
            "ma_slow_slope_atr_median": pf["ma_slow_slope_atr_20"].median(),
            "ma_slow_slope_atr_abs_median": pf["ma_slow_slope_atr_20"].abs().median(),
            "adx_20_median": pf["adx_20"].median(),
            "mom_50_pct_mean": pf["mom_50_pct_day"].mean(),
            "mom_50_abs_pct_mean": pf["mom_50_abs_pct_day"].mean(),
            "realized_vol_20_median": pf["realized_vol_20"].median(),
            "atr_20_median": pf["atr_20"].median(),
            "jump_freq_100_mean": pf["jump_freq_100"].mean(),
            "gap_freq_100_mean": pf["gap_freq_100"].mean(),
            "trend_state_share": (pf["regime_state"] == "TREND").mean(),
            "range_state_share": (pf["regime_state"] == "RANGE").mean(),
            "high_vol_state_share": (pf["regime_state"] == "HIGH_VOL_UNCERTAIN").mean(),
            "mixed_state_share": (pf["regime_state"] == "MIXED").mean(),
            "hurst_full": estimate_hurst(pf["mid_price"]),
            "hurst_last_256": estimate_hurst(recent["mid_price"]),
        }
    )

regime_day_summary = pd.DataFrame(regime_day_rows)

regime_product_summary = (
    regime_day_summary.groupby(["group", "product"], as_index=False)
    .agg(
        ma_slow_slope_atr_mean=("ma_slow_slope_atr_median", "mean"),
        ma_slow_slope_atr_abs_mean=("ma_slow_slope_atr_abs_median", "mean"),
        adx_20_median=("adx_20_median", "mean"),
        mom_50_pct_mean=("mom_50_pct_mean", "mean"),
        mom_50_abs_pct_mean=("mom_50_abs_pct_mean", "mean"),
        realized_vol_20_median=("realized_vol_20_median", "mean"),
        atr_20_median=("atr_20_median", "mean"),
        jump_freq_100_mean=("jump_freq_100_mean", "mean"),
        gap_freq_100_mean=("gap_freq_100_mean", "mean"),
        trend_state_share=("trend_state_share", "mean"),
        range_state_share=("range_state_share", "mean"),
        high_vol_state_share=("high_vol_state_share", "mean"),
        mixed_state_share=("mixed_state_share", "mean"),
        hurst_full_mean=("hurst_full", "mean"),
        hurst_last_256_mean=("hurst_last_256", "mean"),
    )
)

regime_product_summary = regime_product_summary.merge(
    autocorr_table[["product", "ac_lag_1", "ac_lag_5", "ac_lag_10"]],
    on="product",
    how="left",
)
regime_product_summary = regime_product_summary.merge(
    meanrev_table[["product", "mr_corr_10", "mr_beta_10"]],
    on="product",
    how="left",
)

return_corr_no_diag = return_corr.copy()
np.fill_diagonal(return_corr_no_diag.values, np.nan)
corr_summary = pd.DataFrame(
    {
        "product": return_corr_no_diag.columns,
        "avg_abs_return_corr": return_corr_no_diag.abs().mean().values,
        "max_abs_return_corr": return_corr_no_diag.abs().max().values,
        "avg_signed_return_corr": return_corr_no_diag.mean().values,
    }
)
regime_product_summary = regime_product_summary.merge(corr_summary, on="product", how="left")


def pct_rank_series(series: pd.Series) -> pd.Series:
    filled = series.fillna(series.median() if series.notna().any() else 0.0)
    return filled.rank(pct=True)


trend_score = (
    pct_rank_series(regime_product_summary["adx_20_median"])
    + pct_rank_series(regime_product_summary["ma_slow_slope_atr_abs_mean"])
    + pct_rank_series(regime_product_summary["mom_50_abs_pct_mean"])
    + pct_rank_series(regime_product_summary["hurst_last_256_mean"])
) / 4.0

meanrev_score = (
    pct_rank_series(-regime_product_summary["ac_lag_1"])
    + pct_rank_series(-regime_product_summary["mr_corr_10"])
    + pct_rank_series(0.55 - regime_product_summary["hurst_last_256_mean"])
) / 3.0

volatility_score = (
    pct_rank_series(regime_product_summary["realized_vol_20_median"])
    + pct_rank_series(regime_product_summary["atr_20_median"])
    + pct_rank_series(regime_product_summary["jump_freq_100_mean"])
    + pct_rank_series(regime_product_summary["gap_freq_100_mean"])
) / 4.0

regime_product_summary["trend_score"] = trend_score
regime_product_summary["meanrev_score"] = meanrev_score
regime_product_summary["volatility_score"] = volatility_score

regime_product_summary["primary_regime_candidate"] = np.select(
    [
        (regime_product_summary["volatility_score"] >= 0.70)
        & (regime_product_summary["trend_score"] < 0.62)
        & (regime_product_summary["meanrev_score"] < 0.62),
        (regime_product_summary["trend_score"] >= 0.67)
        & (regime_product_summary["trend_score"] > regime_product_summary["meanrev_score"] + 0.05),
        (regime_product_summary["meanrev_score"] >= 0.67)
        & (regime_product_summary["meanrev_score"] > regime_product_summary["trend_score"] + 0.05),
    ],
    ["HIGH_VOL_UNCERTAIN", "TREND_CANDIDATE", "RANGE_REVERT_CANDIDATE"],
    default="MIXED",
)

display(Markdown("### Regime summary by product"))
display(
    regime_product_summary.sort_values(
        ["primary_regime_candidate", "trend_score", "meanrev_score", "volatility_score"],
        ascending=[True, False, False, False],
    )
)

display(Markdown("### Regime summary by day / product"))
display(
    regime_day_summary.sort_values(
        ["day", "group", "trend_state_share", "range_state_share"],
        ascending=[True, True, False, False],
    )
)

regime_product_summary.to_csv(RESULTS_DIR / "regime_product_summary.csv", index=False)
regime_day_summary.to_csv(RESULTS_DIR / "regime_day_summary.csv", index=False)
"""
    ),
    code(
        """
fig, axes = plt.subplots(2, 2, figsize=(24, 18))

sns.scatterplot(
    data=regime_product_summary,
    x="trend_score",
    y="meanrev_score",
    hue="primary_regime_candidate",
    size="volatility_score",
    sizes=(80, 500),
    ax=axes[0, 0],
)
axes[0, 0].set_title("Trend score vs mean-reversion score")

sns.scatterplot(
    data=regime_product_summary,
    x="adx_20_median",
    y="ma_slow_slope_atr_abs_mean",
    hue="group",
    size="mom_50_abs_pct_mean",
    sizes=(60, 450),
    ax=axes[0, 1],
)
axes[0, 1].set_title("Trend feature map: ADX vs ATR-normalized MA slope")

sns.scatterplot(
    data=regime_product_summary,
    x="realized_vol_20_median",
    y="jump_freq_100_mean",
    hue="primary_regime_candidate",
    size="atr_20_median",
    sizes=(60, 450),
    ax=axes[1, 0],
)
axes[1, 0].set_title("Volatility feature map: realized vol vs jump frequency")

sns.scatterplot(
    data=regime_product_summary,
    x="hurst_last_256_mean",
    y="ac_lag_1",
    hue="primary_regime_candidate",
    size="avg_abs_return_corr",
    sizes=(60, 450),
    ax=axes[1, 1],
)
axes[1, 1].axvline(0.5, color="black", lw=1, alpha=0.4)
axes[1, 1].axhline(0, color="black", lw=1, alpha=0.4)
axes[1, 1].set_title("Persistence / mean-reversion map: Hurst vs autocorr")

plt.tight_layout()
plt.show()

state_share_table = (
    regime_product_summary.set_index(["group", "product"])[
        ["trend_state_share", "range_state_share", "high_vol_state_share", "mixed_state_share"]
    ]
)
display(Markdown("### Share of time spent in each regime state"))
display(state_share_table.sort_index())

fig, axes = plt.subplots(4, 1, figsize=(24, 20))
heatmap_tables = {
    "trend_score": regime_product_summary.pivot(index="group", columns="product", values="trend_score"),
    "meanrev_score": regime_product_summary.pivot(index="group", columns="product", values="meanrev_score"),
    "volatility_score": regime_product_summary.pivot(index="group", columns="product", values="volatility_score"),
    "avg_abs_return_corr": regime_product_summary.pivot(index="group", columns="product", values="avg_abs_return_corr"),
}
for ax, (title, table) in zip(axes, heatmap_tables.items()):
    sns.heatmap(table, cmap="coolwarm", center=0.5 if "score" in title else None, ax=ax)
    ax.set_title(title)
plt.tight_layout()
plt.show()
"""
    ),
    md(
        """
## 10. Event Studies

这部分把极端状态拿出来看：

- 极端 imbalance 之后会不会继续走？
- 极端组内偏离之后会不会回归？
"""
    ),
    code(
        """
def event_study(frame: pd.DataFrame, signal_col: str, target_col: str, q: float = 0.95) -> pd.DataFrame:
    valid = frame[[signal_col, target_col]].dropna()
    if len(valid) < 20:
        return pd.DataFrame()
    hi = valid[signal_col].quantile(q)
    lo = valid[signal_col].quantile(1 - q)
    return pd.DataFrame(
        {
            "signal": [signal_col],
            "target": [target_col],
            "n_high": [(valid[signal_col] >= hi).sum()],
            "n_low": [(valid[signal_col] <= lo).sum()],
            "high_target_mean": [valid.loc[valid[signal_col] >= hi, target_col].mean()],
            "low_target_mean": [valid.loc[valid[signal_col] <= lo, target_col].mean()],
            "full_target_mean": [valid[target_col].mean()],
        }
    )


event_rows = []
for product, pf in prices.groupby("product"):
    for target_col in ["fwd_dmid_1", "fwd_dmid_5", "fwd_dmid_10", "fwd_dmid_20"]:
        e1 = event_study(pf, "imbalance_1", target_col)
        if not e1.empty:
            e1["product"] = product
            e1["group"] = PRODUCT_TO_GROUP[product]
            e1["event_type"] = "imbalance"
            event_rows.append(e1)

        e2 = event_study(pf, "offset_from_group_mean", target_col)
        if not e2.empty:
            e2["product"] = product
            e2["group"] = PRODUCT_TO_GROUP[product]
            e2["event_type"] = "offset_from_group_mean"
            event_rows.append(e2)

event_table = pd.concat(event_rows, ignore_index=True)
display(event_table.sort_values(["event_type", "target", "high_target_mean"], ascending=[True, True, False]))
"""
    ),
    md(
        """
## 11. Special Focus: Auto-Detected Structures

这里把目前最值得盯的结构单独拉出来画：

- `PEBBLES`：是否存在接近常数和的 basket 约束
- `SNACKPACK`：哪些 pair-sum 最稳定
- 其他组里是否有肉眼可交易的 relative-value 轨迹
"""
    ),
    code(
        """
def plot_pebbles_focus():
    products = GROUPS["PEBBLES"]
    pivot = mid_pivot[products]
    total = pivot.sum(axis=1)

    fig, axes = plt.subplots(2, 1, figsize=(22, 10), sharex=True)
    axes[0].plot(total.index.get_level_values("timestamp"), total.values, color="black")
    axes[0].axhline(total.mean(), color="tab:red", ls="--", alpha=0.7, label=f"mean={total.mean():.2f}")
    axes[0].set_title("PEBBLES: total mid sum path")
    axes[0].legend()

    for product in products:
        fair = 50000.0 - (pivot.sum(axis=1) - pivot[product])
        resid = pivot[product] - fair
        axes[1].plot(resid.index.get_level_values("timestamp"), resid.values, label=product, alpha=0.8)
    axes[1].axhline(0, color="black", lw=1, alpha=0.4)
    axes[1].set_title("PEBBLES: product minus exact-basket fair")
    axes[1].legend(loc="upper left", ncol=3)
    plt.tight_layout()
    plt.show()


def plot_snackpack_focus():
    pairs = [
        ("SNACKPACK_CHOCOLATE", "SNACKPACK_VANILLA"),
        ("SNACKPACK_PISTACHIO", "SNACKPACK_RASPBERRY"),
        ("SNACKPACK_STRAWBERRY", "SNACKPACK_RASPBERRY"),
    ]
    fig, axes = plt.subplots(len(pairs), 1, figsize=(22, 4.5 * len(pairs)), sharex=True)
    if len(pairs) == 1:
        axes = [axes]
    for ax, (a, b) in zip(axes, pairs):
        s = mid_pivot[a] + mid_pivot[b]
        ax.plot(s.index.get_level_values("timestamp"), s.values, label=f"{a} + {b}")
        ax.axhline(s.mean(), color="tab:red", ls="--", alpha=0.7, label=f"mean={s.mean():.2f}")
        ax.set_title(f"SNACKPACK pair-sum path: {a} + {b}")
        ax.legend()
    plt.tight_layout()
    plt.show()


plot_pebbles_focus()
plot_snackpack_focus()
"""
    ),
    md(
        """
## 12. Research Checklist

建议下一步按下面顺序继续找：

1. 先看 `PEBBLES` 的 exact basket 偏离是否在你关心的 execution 假设下仍然值得做。
2. 再看 `SNACKPACK` 的 pair-sum 与单边 imbalance 是否能组合成更稳的信号。
3. 在 group dashboard 里找：
   - 组内一条线是否长期明显高估/低估
   - 点差突然放宽但成交仍然活跃的时段
   - imbalance 极端但价格没有立即跟随的时段
4. 在 product atlas 里找：
   - trade dots 是否总是贴着 ask / bid 走
   - microprice 是否能提前于 mid 漂移
   - spread 扩大后是否伴随方向性成交
   - `B01/B02/...` 这些本地行为编号里，谁更像 `FOLLOW`，谁更像 `REVERSE`
   - 某些行为编号是否总是集中在 ask-touch / bid-touch 附近出现
5. 先看 behavior ranking：
   - `FOLLOW_FIRST` 的产品更适合把高分 `Bxx` 当 lead signal
   - `REVERSE_FIRST` 的产品更适合拿高分 `Bxx` 做反手或被动承接
   - `MIXED` 的产品不要急着做 bot-follow，先结合 spread 和 execution 看
6. 再看 handoff maps：
   - `FOLLOW_HANDOFF` 的产品更适合在高分转手点顺着做
   - `REVERSE_HANDOFF` 的产品更适合把高分转手点当成“陷阱位”
   - 优先看 `event_share` 不低、`handoff_score_5` 绝对值也大的点位
7. 在 event study table 里筛：
   - `high_target_mean` / `low_target_mean` 明显偏离总体均值的产品
8. 用 regression residual table 看：
   - residual std 很小、但 `resid_fwd_corr_10` 为负的产品，通常更适合做 relative-value mean reversion

如果你愿意，下一步我可以继续在这个 notebook 的基础上：

- 再补一个“自动生成候选策略草案”的 section
- 或者直接把这里识别到的结构转成可回测的信号 prototype
"""
    ),
]

nb.cells = cells
nbf.write(nb, OUTPUT)
print(f"Wrote notebook to {OUTPUT}")
