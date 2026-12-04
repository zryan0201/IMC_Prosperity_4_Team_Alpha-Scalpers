from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.stats import norm


DEFAULT_HORIZONS: tuple[int, ...] = (100, 500, 1000, 5000, 10000)
PHASE_WINDOWS: tuple[tuple[int, int, str], ...] = (
    (0, 42000, "open_to_42k"),
    (42000, 80000, "42k_to_80k"),
    (80000, 100000, "80k_to_close"),
)
CORE_PRODUCTS: list[str] = ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT", "VEV_4000"]
OPTION_PRODUCTS: list[str] = [
    "VEV_4000",
    "VEV_4500",
    "VEV_5000",
    "VEV_5100",
    "VEV_5200",
    "VEV_5300",
    "VEV_5400",
    "VEV_5500",
    "VEV_6000",
    "VEV_6500",
]
ANCHORS: dict[str, float] = {
    "HYDROGEL_PACK": 10000.0,
    "VELVETFRUIT_EXTRACT": 5250.0,
}
TTE_BY_DAY: dict[int, float] = {
    1: 4.0 / 252.0,
    2: 3.0 / 252.0,
    3: 2.0 / 252.0,
}
VE_WHOLE_PRIORS: dict[str, float] = {
    "Mark 01": 1.0,
    "Mark 14": 0.7,
    "Mark 67": 0.5,
    "Mark 55": -0.9,
    "Mark 22": -0.4,
}


def _extract_day(path: Path) -> int:
    match = re.search(r"day_(\d+)", path.name)
    if not match:
        raise ValueError(f"Could not infer day from {path}")
    return int(match.group(1))


def _steps_for_horizon(horizon: int) -> int:
    return max(1, int(round(horizon / 100)))


def option_strike(symbol: str) -> int | None:
    if not symbol.startswith("VEV_"):
        return None
    return int(symbol.split("_", 1)[1])


def bs_call_price(spot: float, strike: float, tte: float, sigma: float) -> float:
    if not math.isfinite(spot) or spot <= 0 or tte <= 0:
        return float("nan")
    intrinsic = max(spot - strike, 0.0)
    if sigma <= 1e-9:
        return intrinsic
    vol = sigma * math.sqrt(tte)
    if vol <= 1e-9:
        return intrinsic
    d1 = (math.log(spot / strike) + 0.5 * sigma * sigma * tte) / vol
    d2 = d1 - vol
    return spot * norm.cdf(d1) - strike * norm.cdf(d2)


def bs_call_delta(spot: float, strike: float, tte: float, sigma: float) -> float:
    if not math.isfinite(spot) or spot <= 0 or tte <= 0:
        return float("nan")
    if sigma <= 1e-9:
        return 1.0 if spot > strike else 0.0
    vol = sigma * math.sqrt(tte)
    if vol <= 1e-9:
        return 1.0 if spot > strike else 0.0
    d1 = (math.log(spot / strike) + 0.5 * sigma * sigma * tte) / vol
    return norm.cdf(d1)


def implied_vol_call(price: float, spot: float, strike: float, tte: float) -> float:
    if not all(map(math.isfinite, [price, spot, strike, tte])) or spot <= 0 or tte <= 0:
        return float("nan")
    intrinsic = max(spot - strike, 0.0)
    if price < intrinsic - 1e-9:
        return float("nan")
    if price <= intrinsic + 1e-6:
        return 0.01
    low = 1e-4
    high = 6.0
    for _ in range(80):
        mid = 0.5 * (low + high)
        px = bs_call_price(spot, strike, tte, mid)
        if not math.isfinite(px):
            return float("nan")
        if px > price:
            high = mid
        else:
            low = mid
    return 0.5 * (low + high)


@lru_cache(maxsize=50000)
def _implied_vol_call_cached(price: float, spot: float, strike: float, tte: float) -> float:
    return implied_vol_call(price, spot, strike, tte)


@lru_cache(maxsize=50000)
def _bs_call_delta_cached(spot: float, strike: float, tte: float, sigma: float) -> float:
    return bs_call_delta(spot, strike, tte, sigma)


def load_round4_data(
    data_dir: str | Path,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    data_dir = Path(data_dir)
    price_frames: list[pd.DataFrame] = []
    trade_frames: list[pd.DataFrame] = []

    for path in sorted(data_dir.glob("prices_round_4_day_*.csv")):
        frame = pd.read_csv(path, sep=";")
        frame["day"] = frame["day"].astype(int)
        price_frames.append(frame)

    for path in sorted(data_dir.glob("trades_round_4_day_*.csv")):
        frame = pd.read_csv(path, sep=";")
        frame["day"] = _extract_day(path)
        trade_frames.append(frame)

    prices = pd.concat(price_frames, ignore_index=True)
    trades = pd.concat(trade_frames, ignore_index=True)

    prices = prices.sort_values(["product", "day", "timestamp"]).reset_index(drop=True)
    trades = trades.sort_values(["symbol", "day", "timestamp"]).reset_index(drop=True)

    prices["best_bid"] = prices["bid_price_1"].astype(float)
    prices["best_ask"] = prices["ask_price_1"].astype(float)
    prices["spread"] = prices["best_ask"] - prices["best_bid"]
    bid_vol = prices["bid_volume_1"].fillna(0.0).astype(float)
    ask_vol = prices["ask_volume_1"].fillna(0.0).astype(float)
    total_vol = bid_vol + ask_vol
    prices["imbalance"] = np.where(total_vol > 0, (bid_vol - ask_vol) / total_vol, 0.0)
    prices["microprice"] = np.where(
        total_vol > 0,
        (prices["best_ask"] * bid_vol + prices["best_bid"] * ask_vol) / total_vol,
        prices["mid_price"],
    )
    prices["micro_gap"] = prices["microprice"] - prices["mid_price"]
    prices["timestamp_frac"] = prices["timestamp"] / prices["timestamp"].max()

    grouped = prices.groupby(["day", "product"], sort=False)
    for horizon in horizons:
        steps = _steps_for_horizon(horizon)
        prices[f"future_mid_{horizon}"] = grouped["mid_price"].shift(-steps)
        prices[f"move_{horizon}"] = prices[f"future_mid_{horizon}"] - prices["mid_price"]
        prices[f"ret_{horizon}"] = prices[f"move_{horizon}"] / prices["mid_price"]
        prices[f"past_move_{horizon}"] = prices["mid_price"] - grouped["mid_price"].shift(steps)

    for product, anchor in ANCHORS.items():
        mask = prices["product"] == product
        prices.loc[mask, "anchor_dev"] = prices.loc[mask, "mid_price"] - anchor

    lookup = prices[["day", "product", "timestamp", "mid_price"]].rename(columns={"product": "symbol"})
    trades = trades.merge(
        lookup.rename(columns={"mid_price": "mid_at_trade"}),
        on=["day", "symbol", "timestamp"],
        how="left",
    )
    for horizon in horizons:
        cols = ["day", "symbol", "timestamp", f"future_mid_{horizon}"]
        future_lookup = prices[["day", "product", "timestamp", f"future_mid_{horizon}"]].rename(
            columns={"product": "symbol"}
        )
        trades = trades.merge(future_lookup, on=["day", "symbol", "timestamp"], how="left")
        trades[f"buyer_m{horizon}"] = trades[f"future_mid_{horizon}"] - trades["price"]
        trades[f"seller_m{horizon}"] = trades["price"] - trades[f"future_mid_{horizon}"]
        trades[f"abs_m{horizon}"] = (trades[f"future_mid_{horizon}"] - trades["price"]).abs()

    trades["notional"] = trades["price"] * trades["quantity"]
    trades["timestamp_bucket_10"] = pd.cut(
        trades["timestamp"],
        bins=np.linspace(trades["timestamp"].min(), trades["timestamp"].max(), 11),
        include_lowest=True,
    )
    return prices, trades


def product_overview(prices: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    trade_counts = trades.groupby("symbol").size().rename("trade_events")
    trade_qty = trades.groupby("symbol")["quantity"].mean().rename("avg_trade_qty")
    overview = (
        prices.groupby("product")
        .agg(
            days=("day", "nunique"),
            obs=("timestamp", "size"),
            mid_min=("mid_price", "min"),
            mid_max=("mid_price", "max"),
            avg_spread=("spread", "mean"),
            spread_p90=("spread", lambda s: float(np.nanpercentile(s, 90))),
            mid_std=("mid_price", "std"),
        )
        .join(trade_counts, how="left")
        .join(trade_qty, how="left")
        .fillna({"trade_events": 0, "avg_trade_qty": 0})
        .sort_values(["trade_events", "mid_std"], ascending=[False, False])
    )
    return overview


def counterparty_markout_table(
    trades: pd.DataFrame,
    symbols: Iterable[str] | None = None,
    party: str = "buyer",
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    min_events: int = 8,
    by_day: bool = False,
    qty_range: tuple[int, int] | None = None,
) -> pd.DataFrame:
    frame = trades.copy()
    if symbols is not None:
        frame = frame[frame["symbol"].isin(list(symbols))]
    if qty_range is not None:
        low, high = qty_range
        frame = frame[(frame["quantity"] >= low) & (frame["quantity"] <= high)]
    key = party
    group_cols = ["symbol", key]
    if by_day:
        group_cols = ["day", *group_cols]
    agg = {"events": ("price", "size"), "avg_qty": ("quantity", "mean")}
    for horizon in horizons:
        agg[f"m{horizon}"] = (f"{party}_m{horizon}", "mean")
        agg[f"abs{horizon}"] = (f"abs_m{horizon}", "mean")
    table = frame.groupby(group_cols).agg(**agg).reset_index()
    table = table[table["events"] >= min_events].sort_values(["events"], ascending=False)
    return table


def pair_markout_table(
    trades: pd.DataFrame,
    symbol: str,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    min_events: int = 6,
    by_day: bool = False,
) -> pd.DataFrame:
    frame = trades.loc[trades["symbol"] == symbol].copy()
    group_cols = ["buyer", "seller"]
    if by_day:
        group_cols = ["day", *group_cols]
    agg = {"events": ("price", "size"), "avg_qty": ("quantity", "mean")}
    for horizon in horizons:
        agg[f"buyer_m{horizon}"] = (f"buyer_m{horizon}", "mean")
        agg[f"seller_m{horizon}"] = (f"seller_m{horizon}", "mean")
    table = frame.groupby(group_cols).agg(**agg).reset_index()
    table = table[table["events"] >= min_events].sort_values(["events"], ascending=False)
    return table


def trade_size_markout_table(
    trades: pd.DataFrame,
    symbol: str,
    party: str = "buyer",
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    bins: Sequence[int] = (1, 3, 5, 7, 9, 16),
) -> pd.DataFrame:
    frame = trades.loc[trades["symbol"] == symbol].copy()
    labels = [f"{bins[i]}-{bins[i + 1] - 1}" for i in range(len(bins) - 1)]
    frame["qty_bucket"] = pd.cut(frame["quantity"], bins=bins, labels=labels, include_lowest=True, right=False)
    agg = {"events": ("price", "size"), "avg_qty": ("quantity", "mean")}
    for horizon in horizons:
        agg[f"m{horizon}"] = (f"{party}_m{horizon}", "mean")
    return frame.groupby("qty_bucket", observed=True).agg(**agg).reset_index()


def time_bucket_markout_table(
    trades: pd.DataFrame,
    symbol: str,
    party: str = "buyer",
    horizon: int = 5000,
    buckets: int = 10,
) -> pd.DataFrame:
    frame = trades.loc[trades["symbol"] == symbol].copy()
    frame["time_bucket"] = pd.cut(
        frame["timestamp"],
        bins=np.linspace(frame["timestamp"].min(), frame["timestamp"].max(), buckets + 1),
        include_lowest=True,
    )
    out = (
        frame.groupby(["day", "time_bucket"], observed=True)
        .agg(events=("price", "size"), avg_qty=("quantity", "mean"), markout=(f"{party}_m{horizon}", "mean"))
        .reset_index()
    )
    return out


def _bucketize_signal(
    series: pd.Series,
    bins: int | Sequence[float],
    method: str = "quantile",
) -> pd.Series:
    if isinstance(bins, int):
        if method == "quantile":
            return pd.qcut(series, q=bins, duplicates="drop")
        return pd.cut(series, bins=bins)
    return pd.cut(series, bins=bins, include_lowest=True)


def add_phase_column(
    frame: pd.DataFrame,
    *,
    timestamp_col: str = "timestamp",
    windows: Sequence[tuple[int, int, str]] = PHASE_WINDOWS,
    label_col: str = "phase",
) -> pd.DataFrame:
    out = frame.copy()
    phases: list[str | None] = []
    last_idx = len(windows) - 1
    for ts in out[timestamp_col]:
        label = None
        for idx, (start_ts, end_ts, phase_label) in enumerate(windows):
            right_inclusive = idx == last_idx
            in_window = start_ts <= ts < end_ts or (right_inclusive and start_ts <= ts <= end_ts)
            if in_window:
                label = phase_label
                break
        phases.append(label)
    out[label_col] = phases
    return out


def signal_response_table(
    prices: pd.DataFrame,
    product: str,
    signal_col: str,
    horizon: int = 500,
    bins: int | Sequence[float] = 7,
    method: str = "quantile",
    day: int | None = None,
    min_count: int = 40,
) -> pd.DataFrame:
    frame = prices.loc[prices["product"] == product].copy()
    if day is not None:
        frame = frame[frame["day"] == day]
    frame = frame[np.isfinite(frame[signal_col]) & np.isfinite(frame[f"move_{horizon}"])]
    frame["bucket"] = _bucketize_signal(frame[signal_col], bins=bins, method=method)
    table = (
        frame.groupby("bucket", observed=True)
        .agg(
            count=("timestamp", "size"),
            avg_signal=(signal_col, "mean"),
            mean_move=(f"move_{horizon}", "mean"),
            median_move=(f"move_{horizon}", "median"),
            mean_ret=(f"ret_{horizon}", "mean"),
        )
        .reset_index()
    )
    table = table[table["count"] >= min_count]
    return table


def anchor_response_table(
    prices: pd.DataFrame,
    product: str,
    horizon: int = 500,
    day: int | None = None,
) -> pd.DataFrame:
    if product == "HYDROGEL_PACK":
        bins: Sequence[float] = [-1e9, -20, -10, -5, 0, 5, 10, 20, 1e9]
    else:
        bins = [-1e9, -30, -18, -10, 0, 10, 18, 30, 1e9]
    return signal_response_table(
        prices,
        product=product,
        signal_col="anchor_dev",
        horizon=horizon,
        bins=bins,
        method="fixed",
        day=day,
        min_count=20,
    )


def momentum_response_table(
    prices: pd.DataFrame,
    product: str,
    lookback: int = 500,
    horizon: int = 500,
    day: int | None = None,
    bins: int = 7,
) -> pd.DataFrame:
    signal_col = f"past_move_{lookback}"
    return signal_response_table(
        prices,
        product=product,
        signal_col=signal_col,
        horizon=horizon,
        bins=bins,
        method="quantile",
        day=day,
        min_count=20,
    )


def option_chain_summary(
    prices: pd.DataFrame,
    trades: pd.DataFrame,
) -> pd.DataFrame:
    options = prices.loc[prices["product"].isin(OPTION_PRODUCTS)].copy()
    options["strike"] = options["product"].map(option_strike)
    ve_lookup = prices.loc[prices["product"] == "VELVETFRUIT_EXTRACT", ["day", "timestamp", "mid_price"]].rename(
        columns={"mid_price": "spot"}
    )
    options = options.merge(ve_lookup, on=["day", "timestamp"], how="left")
    trade_events = trades.groupby("symbol").size().rename("trade_events")
    avg_qty = trades.groupby("symbol")["quantity"].mean().rename("avg_trade_qty")
    summary = (
        options.groupby(["day", "product", "strike"])
        .agg(
            avg_mid=("mid_price", "mean"),
            median_mid=("mid_price", "median"),
            mid_p25=("mid_price", lambda s: float(np.nanpercentile(s, 25))),
            mid_p75=("mid_price", lambda s: float(np.nanpercentile(s, 75))),
            avg_spread=("spread", "mean"),
            median_spot=("spot", "median"),
        )
        .reset_index()
    )
    summary["tte"] = summary["day"].map(TTE_BY_DAY)
    summary["median_iv"] = [
        _implied_vol_call_cached(
            round(float(price), 4),
            round(float(spot), 4),
            int(strike),
            round(float(tte), 6),
        )
        for price, spot, strike, tte in zip(summary["median_mid"], summary["median_spot"], summary["strike"], summary["tte"])
    ]
    summary["iv_p25"] = [
        _implied_vol_call_cached(
            round(float(price), 4),
            round(float(spot), 4),
            int(strike),
            round(float(tte), 6),
        )
        for price, spot, strike, tte in zip(summary["mid_p25"], summary["median_spot"], summary["strike"], summary["tte"])
    ]
    summary["iv_p75"] = [
        _implied_vol_call_cached(
            round(float(price), 4),
            round(float(spot), 4),
            int(strike),
            round(float(tte), 6),
        )
        for price, spot, strike, tte in zip(summary["mid_p75"], summary["median_spot"], summary["strike"], summary["tte"])
    ]
    summary["iv_iqr"] = summary["iv_p75"] - summary["iv_p25"]
    summary["avg_delta"] = [
        _bs_call_delta_cached(
            round(float(spot), 4),
            int(strike),
            round(float(tte), 6),
            round(float(iv if math.isfinite(iv) else 0.01), 6),
        )
        for spot, strike, tte, iv in zip(summary["median_spot"], summary["strike"], summary["tte"], summary["median_iv"])
    ]
    summary = (
        summary.merge(trade_events, left_on="product", right_index=True, how="left")
        .merge(avg_qty, left_on="product", right_index=True, how="left")
        .fillna({"trade_events": 0, "avg_trade_qty": 0})
        .sort_values(["day", "strike"])
    )
    return summary


def trade_flow_by_timestamp(
    trades: pd.DataFrame,
    symbol: str,
    priors: dict[str, float],
) -> pd.DataFrame:
    frame = trades.loc[trades["symbol"] == symbol].copy()
    if frame.empty:
        return pd.DataFrame(columns=["day", "timestamp", "flow_cp", "flow_events", "flow_qty"])
    score = []
    for buyer, seller, qty in zip(frame["buyer"], frame["seller"], frame["quantity"]):
        q = abs(int(qty))
        val = 0.0
        if buyer in priors:
            val += float(priors[buyer]) * q
        if seller in priors:
            val -= float(priors[seller]) * q
        score.append(val)
    frame["flow_score"] = score
    out = (
        frame.groupby(["day", "timestamp"], as_index=False)
        .agg(
            flow_score=("flow_score", "sum"),
            flow_events=("price", "size"),
            flow_qty=("quantity", "sum"),
        )
        .sort_values(["day", "timestamp"])
    )
    out["flow_cp"] = np.clip(out["flow_score"] / 30.0, -3.0, 3.0)
    return out[["day", "timestamp", "flow_cp", "flow_events", "flow_qty"]]


def build_whole_market_state(
    prices: pd.DataFrame,
    trades: pd.DataFrame,
    *,
    symbol: str = "VELVETFRUIT_EXTRACT",
    priors: dict[str, float] | None = None,
    open_end: int = 3000,
    open_upper: float = 5278.0,
    open_lower: float = 5260.0,
    sig_regime: float = 1.0,
    sig_cp: float = 0.75,
    sig_imb: float = 0.75,
    sig_ret: float = 0.18,
    conv_decay: float = 0.68,
    slow_decay: float = 0.94,
) -> pd.DataFrame:
    priors = priors or VE_WHOLE_PRIORS
    frame = prices.loc[prices["product"] == symbol, ["day", "timestamp", "mid_price", "imbalance", "spread"]].copy()
    frame = frame.sort_values(["day", "timestamp"]).reset_index(drop=True)
    frame["ret_1"] = frame.groupby("day", sort=False)["mid_price"].diff().fillna(0.0)

    open_avg = (
        frame.loc[frame["timestamp"] <= open_end]
        .groupby("day", as_index=False)
        .agg(open_avg=("mid_price", "mean"))
    )
    open_avg["regime"] = np.select(
        [open_avg["open_avg"] >= open_upper, open_avg["open_avg"] <= open_lower],
        [-1, 1],
        default=0,
    )
    frame = frame.merge(open_avg, on="day", how="left")

    flow = trade_flow_by_timestamp(trades, symbol, priors)
    frame = frame.merge(flow, on=["day", "timestamp"], how="left")
    frame[["flow_cp", "flow_events", "flow_qty"]] = frame[["flow_cp", "flow_events", "flow_qty"]].fillna(0.0)

    frame["drive"] = frame["regime"] * (
        sig_regime
        + sig_cp * frame["flow_cp"]
        + sig_imb * frame["imbalance"]
        + sig_ret * frame["ret_1"]
    )

    conv_values: list[float] = []
    slow_values: list[float] = []
    for _, group in frame.groupby("day", sort=False):
        conv = 0.0
        slow = 0.0
        for drive in group["drive"]:
            conv = conv_decay * conv + (1.0 - conv_decay) * float(drive)
            slow = slow_decay * slow + (1.0 - slow_decay) * conv
            conv_values.append(conv)
            slow_values.append(slow)
    frame["conv"] = conv_values
    frame["slow"] = slow_values
    frame["conv_sign"] = np.sign(frame["conv"]).astype(int)
    frame["slow_sign"] = np.sign(frame["slow"]).astype(int)
    return frame


def regime_window_return_table(
    prices: pd.DataFrame,
    *,
    leader_product: str = "VELVETFRUIT_EXTRACT",
    products: Sequence[str] = ("VELVETFRUIT_EXTRACT", "HYDROGEL_PACK", "VEV_4000", "VEV_4500", "VEV_5000"),
    open_end: int = 3000,
    open_upper: float = 5278.0,
    open_lower: float = 5260.0,
    windows: Sequence[tuple[int, int, str]] = ((3000, 42000, "open_to_42k"), (42000, 80000, "42k_to_80k"), (80000, 99900, "80k_to_close")),
) -> pd.DataFrame:
    leader = prices.loc[prices["product"] == leader_product, ["day", "timestamp", "mid_price"]].copy()
    leader_open = (
        leader.loc[leader["timestamp"] <= open_end]
        .groupby("day", as_index=False)
        .agg(open_avg=("mid_price", "mean"))
    )
    leader_open["regime"] = np.select(
        [leader_open["open_avg"] >= open_upper, leader_open["open_avg"] <= open_lower],
        [-1, 1],
        default=0,
    )

    rows: list[dict[str, object]] = []
    for product in products:
        frame = prices.loc[prices["product"] == product, ["day", "timestamp", "mid_price"]].copy()
        for day, group in frame.groupby("day", sort=False):
            group = group.sort_values("timestamp").reset_index(drop=True)
            reg_row = leader_open.loc[leader_open["day"] == day]
            regime = int(reg_row["regime"].iloc[0]) if not reg_row.empty else 0
            open_avg = float(reg_row["open_avg"].iloc[0]) if not reg_row.empty else float("nan")
            row: dict[str, object] = {"day": int(day), "product": product, "leader_open_avg": open_avg, "leader_regime": regime}
            for start_ts, end_ts, label in windows:
                start_idx = (group["timestamp"] - start_ts).abs().idxmin()
                end_idx = (group["timestamp"] - end_ts).abs().idxmin()
                start_mid = float(group.loc[start_idx, "mid_price"])
                end_mid = float(group.loc[end_idx, "mid_price"])
                row[f"{label}_move"] = end_mid - start_mid
                row[f"{label}_ret_bps"] = 1e4 * (end_mid - start_mid) / max(1.0, start_mid)
            rows.append(row)
    return pd.DataFrame(rows).sort_values(["day", "product"]).reset_index(drop=True)


def signal_persistence_table(
    state: pd.DataFrame,
    signal_col: str = "conv",
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for day, group in state.groupby("day", sort=False):
        series = np.sign(group[signal_col].to_numpy())
        nonzero = series[series != 0]
        sign_changes = int(np.sum(nonzero[1:] != nonzero[:-1])) if len(nonzero) > 1 else 0
        runs: list[int] = []
        if len(nonzero) > 0:
            run = 1
            for idx in range(1, len(nonzero)):
                if nonzero[idx] == nonzero[idx - 1]:
                    run += 1
                else:
                    runs.append(run)
                    run = 1
            runs.append(run)
        rows.append(
            {
                "day": int(day),
                "mean_abs_signal": float(group[signal_col].abs().mean()),
                "pct_positive": float((group[signal_col] > 0).mean()),
                "pct_negative": float((group[signal_col] < 0).mean()),
                "sign_changes": sign_changes,
                "avg_run_length": float(np.mean(runs)) if runs else 0.0,
                "max_run_length": int(max(runs)) if runs else 0,
            }
        )
    return pd.DataFrame(rows)


def cross_product_signal_response(
    prices: pd.DataFrame,
    state: pd.DataFrame,
    *,
    target_product: str,
    signal_col: str = "conv",
    horizon: int = 5000,
    bins: int = 7,
    min_count: int = 20,
) -> pd.DataFrame:
    target = prices.loc[prices["product"] == target_product].copy()
    merged = target.merge(state[["day", "timestamp", signal_col]], on=["day", "timestamp"], how="left")
    merged = merged[np.isfinite(merged[signal_col]) & np.isfinite(merged[f"move_{horizon}"])]
    merged["bucket"] = _bucketize_signal(merged[signal_col], bins=bins, method="quantile")
    table = (
        merged.groupby("bucket", observed=True)
        .agg(
            count=("timestamp", "size"),
            avg_signal=(signal_col, "mean"),
            mean_move=(f"move_{horizon}", "mean"),
            median_move=(f"move_{horizon}", "median"),
            mean_ret=(f"ret_{horizon}", "mean"),
        )
        .reset_index()
    )
    return table[table["count"] >= min_count]


def signal_alignment_table(
    prices: pd.DataFrame,
    state: pd.DataFrame,
    *,
    targets: Sequence[str],
    signal_col: str = "conv",
    horizon: int = 5000,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for product in targets:
        frame = prices.loc[prices["product"] == product].copy()
        merged = frame.merge(state[["day", "timestamp", signal_col]], on=["day", "timestamp"], how="left")
        merged = merged[np.isfinite(merged[signal_col]) & np.isfinite(merged[f"move_{horizon}"])]
        if merged.empty:
            continue
        lo = float(merged[signal_col].quantile(0.25))
        hi = float(merged[signal_col].quantile(0.75))
        low_frame = merged.loc[merged[signal_col] <= lo]
        high_frame = merged.loc[merged[signal_col] >= hi]
        rows.append(
            {
                "product": product,
                "events": int(len(merged)),
                "signal_q25": lo,
                "signal_q75": hi,
                "low_move": float(low_frame[f"move_{horizon}"].mean()),
                "high_move": float(high_frame[f"move_{horizon}"].mean()),
                "alignment_spread": float(high_frame[f"move_{horizon}"].mean() - low_frame[f"move_{horizon}"].mean()),
                "corr": float(merged[[signal_col, f"move_{horizon}"]].corr().iloc[0, 1]),
            }
        )
    return pd.DataFrame(rows).sort_values("alignment_spread", ascending=False).reset_index(drop=True)


def phase_signal_alignment_table(
    prices: pd.DataFrame,
    state: pd.DataFrame,
    *,
    targets: Sequence[str],
    signal_col: str = "conv",
    horizon: int = 5000,
    windows: Sequence[tuple[int, int, str]] = PHASE_WINDOWS,
    min_obs: int = 40,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for product in targets:
        frame = prices.loc[prices["product"] == product].copy()
        merged = frame.merge(state[["day", "timestamp", signal_col]], on=["day", "timestamp"], how="left")
        merged = add_phase_column(merged, windows=windows)
        merged = merged[np.isfinite(merged[signal_col]) & np.isfinite(merged[f"move_{horizon}"])]
        for phase, phase_frame in merged.groupby("phase", sort=False):
            if phase is None or len(phase_frame) < min_obs:
                continue
            lo = float(phase_frame[signal_col].quantile(0.25))
            hi = float(phase_frame[signal_col].quantile(0.75))
            low_frame = phase_frame.loc[phase_frame[signal_col] <= lo]
            high_frame = phase_frame.loc[phase_frame[signal_col] >= hi]
            rows.append(
                {
                    "phase": phase,
                    "product": product,
                    "events": int(len(phase_frame)),
                    "signal_q25": lo,
                    "signal_q75": hi,
                    "low_move": float(low_frame[f"move_{horizon}"].mean()),
                    "high_move": float(high_frame[f"move_{horizon}"].mean()),
                    "alignment_spread": float(high_frame[f"move_{horizon}"].mean() - low_frame[f"move_{horizon}"].mean()),
                    "corr": float(phase_frame[[signal_col, f"move_{horizon}"]].corr().iloc[0, 1]),
                }
            )
    if not rows:
        return pd.DataFrame(
            columns=["phase", "product", "events", "signal_q25", "signal_q75", "low_move", "high_move", "alignment_spread", "corr"]
        )
    return pd.DataFrame(rows).sort_values(["phase", "alignment_spread"], ascending=[True, False]).reset_index(drop=True)


def phase_leader_capture_table(
    prices: pd.DataFrame,
    *,
    leader_product: str = "VELVETFRUIT_EXTRACT",
    products: Sequence[str] = ("VEV_4000", "VEV_4500", "VEV_5000", "VEV_5100"),
    open_end: int = 3000,
    open_upper: float = 5278.0,
    open_lower: float = 5260.0,
    windows: Sequence[tuple[int, int, str]] = ((3000, 42000, "open_to_42k"), (42000, 80000, "42k_to_80k"), (80000, 99900, "80k_to_close")),
    min_abs_leader_ret_bps: float = 20.0,
) -> pd.DataFrame:
    regime_table = regime_window_return_table(
        prices,
        leader_product=leader_product,
        products=(leader_product, *products),
        open_end=open_end,
        open_upper=open_upper,
        open_lower=open_lower,
        windows=windows,
    )
    leader = regime_table.loc[regime_table["product"] == leader_product].copy()
    leader_cols = {
        f"{label}_move": f"leader_{label}_move"
        for _, _, label in windows
    }
    leader_cols.update({f"{label}_ret_bps": f"leader_{label}_ret_bps" for _, _, label in windows})
    leader = leader.rename(columns=leader_cols)

    merged = regime_table.merge(
        leader[["day", *leader_cols.values()]],
        on="day",
        how="left",
    )
    rows: list[dict[str, object]] = []
    for _, row in merged.iterrows():
        product = str(row["product"])
        if product == leader_product:
            continue
        for _, _, label in windows:
            leader_ret = float(row[f"leader_{label}_ret_bps"])
            product_ret = float(row[f"{label}_ret_bps"])
            capture_ratio = float("nan")
            if abs(leader_ret) >= min_abs_leader_ret_bps:
                capture_ratio = product_ret / leader_ret
            rows.append(
                {
                    "day": int(row["day"]),
                    "leader_regime": int(row["leader_regime"]),
                    "product": product,
                    "phase": label,
                    "product_move": float(row[f"{label}_move"]),
                    "product_ret_bps": product_ret,
                    "leader_move": float(row[f"leader_{label}_move"]),
                    "leader_ret_bps": leader_ret,
                    "same_direction": int(np.sign(product_ret) == np.sign(leader_ret) and np.sign(leader_ret) != 0),
                    "capture_ratio": capture_ratio,
                }
            )
    return pd.DataFrame(rows).sort_values(["day", "phase", "product"]).reset_index(drop=True)


def plot_price_triptych(
    prices: pd.DataFrame,
    product: str,
    days: Sequence[int] = (1, 2, 3),
    anchor: float | None = None,
) -> tuple[plt.Figure, np.ndarray]:
    fig, axes = plt.subplots(len(days), 1, figsize=(16, 3.8 * len(days)), sharex=False)
    axes = np.atleast_1d(axes)
    for ax, day in zip(axes, days):
        frame = prices[(prices["product"] == product) & (prices["day"] == day)]
        ax.plot(frame["timestamp"], frame["mid_price"], color="tab:blue", lw=1.3, label="mid")
        ax.plot(frame["timestamp"], frame["best_bid"], color="tab:red", lw=0.8, alpha=0.6, label="bid")
        ax.plot(frame["timestamp"], frame["best_ask"], color="tab:green", lw=0.8, alpha=0.6, label="ask")
        if anchor is not None:
            ax.axhline(anchor, color="black", lw=1.0, ls="--", alpha=0.7)
        ax.set_title(f"{product} | day {day}")
        ax.set_ylabel("price")
        ax.grid(alpha=0.2)
    axes[0].legend(loc="upper right", ncol=4)
    axes[-1].set_xlabel("timestamp")
    fig.tight_layout()
    return fig, axes


def plot_trade_tape(
    prices: pd.DataFrame,
    trades: pd.DataFrame,
    product: str,
    day: int,
    focus_traders: Sequence[str] | None = None,
    min_qty: int = 1,
) -> tuple[plt.Figure, plt.Axes]:
    frame = prices[(prices["product"] == product) & (prices["day"] == day)]
    tape = trades[(trades["symbol"] == product) & (trades["day"] == day) & (trades["quantity"] >= min_qty)].copy()
    if focus_traders:
        tape = tape[(tape["buyer"].isin(focus_traders)) | (tape["seller"].isin(focus_traders))]
    fig, ax = plt.subplots(figsize=(16, 6))
    ax.plot(frame["timestamp"], frame["mid_price"], color="black", lw=1.2, label="mid")
    buy_mask = tape["buyer"].isin(focus_traders) if focus_traders else pd.Series(True, index=tape.index)
    sell_mask = tape["seller"].isin(focus_traders) if focus_traders else pd.Series(True, index=tape.index)
    ax.scatter(
        tape.loc[buy_mask, "timestamp"],
        tape.loc[buy_mask, "price"],
        s=25 + tape.loc[buy_mask, "quantity"] * 18,
        color="tab:green",
        alpha=0.65,
        marker="^",
        label="buyer focus",
    )
    ax.scatter(
        tape.loc[sell_mask, "timestamp"],
        tape.loc[sell_mask, "price"],
        s=25 + tape.loc[sell_mask, "quantity"] * 18,
        color="tab:red",
        alpha=0.55,
        marker="v",
        label="seller focus",
    )
    ax.set_title(f"{product} trade tape | day {day}")
    ax.set_xlabel("timestamp")
    ax.set_ylabel("price")
    ax.grid(alpha=0.2)
    ax.legend(loc="upper right")
    fig.tight_layout()
    return fig, ax


def plot_bucket_response(table: pd.DataFrame, title: str, value_col: str = "mean_move") -> tuple[plt.Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=(12, 4.5))
    labels = table["bucket"].astype(str)
    ax.bar(labels, table[value_col], color="tab:blue", alpha=0.8)
    ax.axhline(0.0, color="black", lw=1.0)
    ax.set_title(title)
    ax.set_ylabel(value_col)
    ax.set_xlabel("bucket")
    ax.tick_params(axis="x", rotation=30)
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    return fig, ax


def plot_counterparty_heatmap(
    table: pd.DataFrame,
    party_col: str,
    value_cols: Sequence[str],
    title: str,
    top_n: int = 12,
) -> tuple[plt.Figure, plt.Axes]:
    frame = table.sort_values("events", ascending=False).head(top_n).set_index(party_col)[list(value_cols)]
    fig, ax = plt.subplots(figsize=(8, 0.5 * len(frame) + 2.5))
    sns.heatmap(frame, cmap="RdYlGn", center=0.0, annot=True, fmt=".2f", ax=ax)
    ax.set_title(title)
    fig.tight_layout()
    return fig, ax


def plot_pair_heatmap(
    table: pd.DataFrame,
    value_col: str,
    title: str,
) -> tuple[plt.Figure, plt.Axes]:
    pivot = table.pivot(index="buyer", columns="seller", values=value_col).sort_index()
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(pivot, cmap="RdYlGn", center=0.0, annot=True, fmt=".2f", ax=ax)
    ax.set_title(title)
    fig.tight_layout()
    return fig, ax


def plot_option_smile(summary: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=(10, 5))
    for day, frame in summary.groupby("day"):
        ax.plot(frame["strike"], frame["median_iv"], marker="o", lw=1.5, label=f"day {day}")
    ax.set_title("Option smile by day")
    ax.set_xlabel("strike")
    ax.set_ylabel("median implied vol")
    ax.grid(alpha=0.2)
    ax.legend()
    fig.tight_layout()
    return fig, ax


def plot_time_bucket_heatmap(
    table: pd.DataFrame,
    value_col: str = "markout",
    title: str = "Time bucket markout",
) -> tuple[plt.Figure, plt.Axes]:
    pivot = table.pivot(index="day", columns="time_bucket", values=value_col)
    fig, ax = plt.subplots(figsize=(12, 3.5))
    sns.heatmap(pivot, cmap="RdYlGn", center=0.0, annot=True, fmt=".2f", ax=ax)
    ax.set_title(title)
    fig.tight_layout()
    return fig, ax


def alpha_scorecard(prices: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for product in ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT", "VEV_4000"]:
        buyer_table = counterparty_markout_table(trades, symbols=[product], party="buyer", min_events=8)
        seller_table = counterparty_markout_table(trades, symbols=[product], party="seller", min_events=8)
        if not buyer_table.empty:
            best_buyer = buyer_table.sort_values("m5000", ascending=False).iloc[0]
            worst_buyer = buyer_table.sort_values("m5000", ascending=True).iloc[0]
            rows.append(
                {
                    "product": product,
                    "alpha_family": "counterparty",
                    "signal": f"follow buyer {best_buyer['buyer']}",
                    "strength": float(best_buyer["m5000"]),
                    "frequency": int(best_buyer["events"]),
                    "note": "best buyer-side markout at 5000 horizon",
                }
            )
            rows.append(
                {
                    "product": product,
                    "alpha_family": "counterparty",
                    "signal": f"fade buyer {worst_buyer['buyer']}",
                    "strength": float(-worst_buyer["m5000"]),
                    "frequency": int(worst_buyer["events"]),
                    "note": "most negative buyer-side markout at 5000 horizon",
                }
            )
        if not seller_table.empty:
            best_seller = seller_table.sort_values("m5000", ascending=False).iloc[0]
            rows.append(
                {
                    "product": product,
                    "alpha_family": "counterparty",
                    "signal": f"fade seller {best_seller['seller']}",
                    "strength": float(best_seller["m5000"]),
                    "frequency": int(best_seller["events"]),
                    "note": "seller-side information edge at 5000 horizon",
                }
            )

    for product in ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT"]:
        if product not in ANCHORS:
            continue
        anchor_table = anchor_response_table(prices, product, horizon=5000)
        if not anchor_table.empty:
            best = anchor_table.iloc[anchor_table["mean_move"].abs().argmax()]
            direction = "mean reversion" if best["avg_signal"] < 0 < best["mean_move"] or best["avg_signal"] > 0 > best["mean_move"] else "trend"
            rows.append(
                {
                    "product": product,
                    "alpha_family": "price_structure",
                    "signal": f"anchor dev bucket {best['bucket']}",
                    "strength": float(best["mean_move"]),
                    "frequency": int(best["count"]),
                    "note": f"largest 5000-horizon response; reads like {direction}",
                }
            )

    pair = pair_markout_table(trades, "HYDROGEL_PACK", min_events=6)
    if not pair.empty:
        best_pair = pair.sort_values("buyer_m5000", ascending=False).iloc[0]
        rows.append(
            {
                "product": "HYDROGEL_PACK",
                "alpha_family": "pair_flow",
                "signal": f"{best_pair['buyer']} -> {best_pair['seller']}",
                "strength": float(best_pair["buyer_m5000"]),
                "frequency": int(best_pair["events"]),
                "note": "best buyer/seller event at 5000 horizon",
            }
        )

    scorecard = pd.DataFrame(rows).sort_values(["product", "alpha_family", "strength"], ascending=[True, True, False])
    return scorecard.reset_index(drop=True)
