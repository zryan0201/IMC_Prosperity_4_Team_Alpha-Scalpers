# %% [markdown]
# # Round 3 EDA
#
# This notebook-style script explores the Round 3 dataset end to end:
# - market structure overview
# - cash product price behaviour
# - spread / depth / imbalance diagnostics
# - option chain behaviour for `VEV_*`
# - candidate signals that look promising for strategy design
#
# You can run this file either:
# - as a Jupyter-style script with cell markers (`# %%`)
# - or as a normal Python script
#
# Figures are saved to `eda_outputs/round3/`.

# %%
from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    from IPython.display import Image, Markdown, display
except ImportError:  # pragma: no cover - fallback for plain Python execution
    Image = None
    Markdown = None

    def display(obj):
        if hasattr(obj, "to_string"):
            print(obj.to_string())
        else:
            print(obj)


plt.style.use("seaborn-v0_8-whitegrid")
pd.set_option("display.max_columns", 50)
pd.set_option("display.width", 140)
pd.set_option("display.float_format", lambda value: f"{value:,.4f}")


# %%
ROOT = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
DATA_DIR = ROOT / "ROUND_3_Data"
OUT_DIR = ROOT / "eda_outputs" / "round3"
OUT_DIR.mkdir(parents=True, exist_ok=True)

ACTIVE_STRIKES = [5000, 5100, 5200, 5300, 5400, 5500]
ALL_STRIKES = [4000, 4500, 5000, 5100, 5200, 5300, 5400, 5500, 6000, 6500]
CORE_PRODUCTS = ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT"]
ANCHORS = {"HYDROGEL_PACK": 10_000, "VELVETFRUIT_EXTRACT": 5_250}
DAYS_LEFT_GUESS = {0: 8, 1: 7, 2: 6}


def savefig(name: str) -> Path:
    path = OUT_DIR / name
    plt.savefig(path, dpi=160, bbox_inches="tight")
    return path


def render_plot() -> None:
    if "agg" in plt.get_backend().lower():
        plt.close()
    else:
        plt.show()


def load_prices() -> pd.DataFrame:
    frames = [pd.read_csv(path, sep=";") for path in sorted(DATA_DIR.glob("prices_round_3_day_*.csv"))]
    prices = pd.concat(frames, ignore_index=True)
    prices["global_ts"] = prices["day"] * 1_000_000 + prices["timestamp"]
    prices["spread"] = prices["ask_price_1"] - prices["bid_price_1"]
    prices["top_depth"] = prices["bid_volume_1"].fillna(0) + prices["ask_volume_1"].fillna(0)
    prices["imbalance_l1"] = (
        (prices["bid_volume_1"].fillna(0) - prices["ask_volume_1"].fillna(0))
        / (prices["bid_volume_1"].fillna(0) + prices["ask_volume_1"].fillna(0)).replace(0, np.nan)
    )
    return prices


def load_trades() -> pd.DataFrame:
    frames = [pd.read_csv(path, sep=";") for path in sorted(DATA_DIR.glob("trades_round_3_day_*.csv"))]
    trades = pd.concat(frames, ignore_index=True)
    trades["notional"] = trades["price"] * trades["quantity"]
    return trades


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_call(spot: float, strike: int, t: float, sigma: float) -> float:
    intrinsic = max(0.0, spot - float(strike))
    if t <= 0.0 or sigma <= 1e-9:
        return intrinsic
    spot = max(spot, 1e-9)
    root_t = math.sqrt(t)
    d1 = (math.log(spot / float(strike)) + 0.5 * sigma * sigma * t) / (sigma * root_t)
    d2 = d1 - sigma * root_t
    return spot * norm_cdf(d1) - float(strike) * norm_cdf(d2)


def implied_vol(price: float, spot: float, strike: int, t: float) -> float:
    intrinsic = max(0.0, spot - float(strike))
    if price <= intrinsic + 1e-9:
        return np.nan
    lo, hi = 1e-4, 3.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if bs_call(spot, strike, t, mid) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def regression_slope(x: pd.Series, y: pd.Series) -> float:
    mask = x.notna() & y.notna()
    if mask.sum() < 2:
        return np.nan
    return float(np.polyfit(x[mask], y[mask], 1)[0])


def grouped_future_move(frame: pd.DataFrame, signal: str, future_change: str) -> pd.DataFrame:
    bins = [-1.01, -0.5, 0.0, 0.5, 1.01]
    labels = ["[-1,-0.5]", "(-0.5,0]", "(0,0.5]", "(0.5,1]"]
    temp = frame[[signal, future_change]].dropna().copy()
    temp["bucket"] = pd.cut(temp[signal], bins=bins, labels=labels)
    out = temp.groupby("bucket", observed=False)[future_change].agg(["mean", "count"])
    return out


prices = load_prices()
trades = load_trades()
wide_mid = prices.pivot_table(index=["day", "timestamp"], columns="product", values="mid_price").sort_index()


# %% [markdown]
# ## Dataset Overview
#
# We have:
# - 3 historical days
# - 12 listed products
# - top-3 order book snapshots in `prices_*`
# - market trade prints in `trades_*`

# %%
overview = pd.DataFrame(
    {
        "prices_rows": [len(prices)],
        "trades_rows": [len(trades)],
        "days": [prices["day"].nunique()],
        "products": [prices["product"].nunique()],
        "timestamps_per_day": [prices.groupby("day")["timestamp"].nunique().iloc[0]],
    }
)
display(overview)

product_counts = prices["product"].value_counts().sort_index().rename("price_rows").to_frame()
trade_counts = trades["symbol"].value_counts().sort_index().rename("trade_count").to_frame()
trade_volume = trades.groupby("symbol")["quantity"].sum().rename("trade_qty")
market_overview = product_counts.join(trade_counts, how="left").join(trade_volume, how="left").fillna(0)
display(market_overview)


# %% [markdown]
# ## Core Product Summary
#
# First we summarize the two cash products and the actively relevant option strikes.

# %%
summary_products = CORE_PRODUCTS + [f"VEV_{strike}" for strike in ACTIVE_STRIKES]
summary = (
    prices.loc[prices["product"].isin(summary_products)]
    .groupby("product")
    .agg(
        mid_mean=("mid_price", "mean"),
        mid_std=("mid_price", "std"),
        mid_min=("mid_price", "min"),
        mid_max=("mid_price", "max"),
        spread_mean=("spread", "mean"),
        spread_median=("spread", "median"),
        top_depth_mean=("top_depth", "mean"),
    )
    .sort_index()
)
display(summary.round(4))


# %% [markdown]
# ## Price Paths
#
# The first question is whether the cash names trend, mean revert, or mostly oscillate around stable anchors.

# %%
fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)

for ax, product in zip(axes, CORE_PRODUCTS):
    sub = prices.loc[prices["product"] == product].sort_values(["day", "timestamp"])
    for day, day_frame in sub.groupby("day"):
        ax.plot(day_frame["global_ts"], day_frame["mid_price"], label=f"day {day}", linewidth=1.2)
    ax.axhline(ANCHORS[product], color="black", linestyle="--", linewidth=1, alpha=0.7)
    ax.set_title(f"{product} mid price")
    ax.set_ylabel("mid price")
    ax.legend(loc="upper right", ncol=3)

axes[-1].set_xlabel("global timestamp")
cash_price_path_path = savefig("cash_mid_price_paths.png")
render_plot()


# %%
fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)

for ax, product in zip(axes, CORE_PRODUCTS):
    sub = prices.loc[prices["product"] == product].sort_values(["day", "timestamp"]).copy()
    sub["mid_change"] = sub.groupby("day")["mid_price"].diff()
    ax.plot(sub["global_ts"], sub["mid_change"], linewidth=0.7, alpha=0.75)
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.set_title(f"{product} 1-tick mid-price change")
    ax.set_ylabel("delta mid")

axes[-1].set_xlabel("global timestamp")
cash_change_path = savefig("cash_mid_price_changes.png")
render_plot()


# %% [markdown]
# ## Daily Behaviour
#
# Looking day by day helps us see whether the process is stable or changes materially between days.

# %%
daily_cash = []
for product in CORE_PRODUCTS:
    sub = prices.loc[prices["product"] == product].sort_values(["day", "timestamp"]).copy()
    sub["ret_1"] = sub.groupby("day")["mid_price"].diff()
    out = (
        sub.groupby("day")
        .agg(
            mid_mean=("mid_price", "mean"),
            mid_std=("mid_price", "std"),
            price_range=("mid_price", lambda x: x.max() - x.min()),
            spread_mean=("spread", "mean"),
            ret_std=("ret_1", "std"),
        )
        .round(4)
    )
    out.insert(0, "product", product)
    daily_cash.append(out.reset_index())

display(pd.concat(daily_cash, ignore_index=True))


# %% [markdown]
# ## Mean Reversion Check
#
# A simple but useful diagnostic:
# - x-axis: current deviation from a natural anchor
# - y-axis: future 20-tick move
#
# If the cloud slopes down, the instrument tends to revert toward the anchor.

# %%
fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)
mean_rev_rows = []

for ax, product in zip(axes, CORE_PRODUCTS):
    sub = prices.loc[prices["product"] == product].sort_values(["day", "timestamp"]).copy()
    sub["deviation"] = sub["mid_price"] - ANCHORS[product]
    sub["future_20"] = sub.groupby("day")["mid_price"].shift(-20) - sub["mid_price"]
    mask = sub["deviation"].notna() & sub["future_20"].notna()
    x = sub.loc[mask, "deviation"]
    y = sub.loc[mask, "future_20"]
    beta = regression_slope(x, y)
    corr = x.corr(y)
    mean_rev_rows.append({"product": product, "anchor": ANCHORS[product], "beta_future20_vs_dev": beta, "corr": corr})

    ax.scatter(x, y, s=3, alpha=0.08)
    if len(x) > 1:
        grid = np.linspace(x.min(), x.max(), 200)
        ax.plot(grid, beta * grid + (y.mean() - beta * x.mean()), color="crimson", linewidth=2)
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.axvline(0, color="black", linestyle="--", linewidth=1)
    ax.set_title(product)
    ax.set_xlabel("deviation from anchor")
    ax.set_ylabel("future 20-tick move")

mean_reversion_path = savefig("mean_reversion_scatter.png")
render_plot()

display(pd.DataFrame(mean_rev_rows).round(4))


# %% [markdown]
# ## Spread, Depth, and Imbalance
#
# This section looks at whether the top-of-book contains usable microstructure signals.

# %%
microstructure = (
    prices.loc[prices["product"].isin(summary_products)]
    .groupby("product")
    .agg(
        spread_mode=("spread", lambda x: x.mode().iloc[0]),
        spread_mean=("spread", "mean"),
        top_depth_mean=("top_depth", "mean"),
        top_depth_median=("top_depth", "median"),
        imbalance_mean=("imbalance_l1", "mean"),
        imbalance_std=("imbalance_l1", "std"),
    )
    .round(4)
    .sort_index()
)
display(microstructure)


# %%
fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))
imbalance_tables = []

for ax, product in zip(axes, CORE_PRODUCTS):
    sub = prices.loc[prices["product"] == product].sort_values(["day", "timestamp"]).copy()
    sub["future_10"] = sub.groupby("day")["mid_price"].shift(-10) - sub["mid_price"]
    bucket_table = grouped_future_move(sub, "imbalance_l1", "future_10")
    imbalance_tables.append(bucket_table.assign(product=product).reset_index())

    ax.bar(bucket_table.index.astype(str), bucket_table["mean"], color="#4C78A8")
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.set_title(f"{product}: future 10-tick move by L1 imbalance")
    ax.set_ylabel("avg future move")
    ax.set_xlabel("imbalance bucket")
    ax.tick_params(axis="x", rotation=20)

imbalance_path = savefig("imbalance_signal.png")
render_plot()

display(pd.concat(imbalance_tables, ignore_index=True).round(4))


# %% [markdown]
# ## Option Chain Overview
#
# `VEV_*` behaves like a call option strip on `VELVETFRUIT_EXTRACT`:
# - deep ITM strikes are close to intrinsic value
# - higher strikes have positive time value
# - 6000 / 6500 are almost always pinned at `0.5`

# %%
option_summary = []
spot = wide_mid["VELVETFRUIT_EXTRACT"]

for strike in ALL_STRIKES:
    symbol = f"VEV_{strike}"
    mid = wide_mid[symbol]
    intrinsic = np.maximum(spot - strike, 0)
    time_value = mid - intrinsic
    d_option = mid.groupby(level=0).diff()
    d_spot = spot.groupby(level=0).diff()
    option_summary.append(
        {
            "symbol": symbol,
            "strike": strike,
            "mid_mean": mid.mean(),
            "mid_std": mid.std(),
            "time_value_mean": time_value.mean(),
            "time_value_std": time_value.std(),
            "hist_delta_beta": regression_slope(d_spot, d_option),
            "trade_count": int(trades.loc[trades["symbol"] == symbol].shape[0]),
        }
    )

option_summary_df = pd.DataFrame(option_summary).sort_values("strike")
display(option_summary_df.round(4))


# %%
fig, ax = plt.subplots(figsize=(10, 5))
for day in sorted(prices["day"].unique()):
    row = {"strike": ACTIVE_STRIKES}
    row["avg_mid"] = [wide_mid.loc[day, f"VEV_{strike}"].mean() for strike in ACTIVE_STRIKES]
    ax.plot(row["strike"], row["avg_mid"], marker="o", linewidth=2, label=f"day {day}")

ax.set_title("Average option mid-price by strike")
ax.set_xlabel("strike")
ax.set_ylabel("average option mid")
ax.legend()
option_mid_curve_path = savefig("option_mid_curve_by_day.png")
render_plot()


# %%
fig, ax = plt.subplots(figsize=(10, 5))
for day in sorted(prices["day"].unique()):
    avg_time_value = []
    for strike in ACTIVE_STRIKES:
        option_mid = wide_mid.loc[day, f"VEV_{strike}"]
        spot_day = wide_mid.loc[day, "VELVETFRUIT_EXTRACT"]
        avg_time_value.append((option_mid - np.maximum(spot_day - strike, 0)).mean())
    ax.plot(ACTIVE_STRIKES, avg_time_value, marker="o", linewidth=2, label=f"day {day}")

ax.set_title("Average option time value by strike")
ax.set_xlabel("strike")
ax.set_ylabel("average time value")
ax.legend()
option_time_value_path = savefig("option_time_value_by_day.png")
render_plot()


# %%
fig, ax = plt.subplots(figsize=(10, 5))
active_option_df = option_summary_df.loc[option_summary_df["strike"].isin(ACTIVE_STRIKES)]
ax.bar(active_option_df["strike"].astype(str), active_option_df["hist_delta_beta"], color="#F58518")
ax.set_title("Historical option delta proxy: d(option) / d(spot)")
ax.set_xlabel("strike")
ax.set_ylabel("historical delta beta")
option_delta_path = savefig("option_historical_delta.png")
render_plot()


# %% [markdown]
# ## Implied Volatility Snapshot
#
# Using a simple assumption that the historical files correspond to roughly:
# - day 0: 8 days to expiry
# - day 1: 7 days to expiry
# - day 2: 6 days to expiry
#
# we can back out an approximate implied-vol surface. Even if the exact expiry is off by a bit,
# the cross-strike structure is still useful.

# %%
iv_rows = []
for day, days_left in DAYS_LEFT_GUESS.items():
    t = days_left / 365.0
    spot_day = wide_mid.loc[day, "VELVETFRUIT_EXTRACT"]
    for strike in ACTIVE_STRIKES:
        option_day = wide_mid.loc[day, f"VEV_{strike}"]
        iv_series = pd.Series(
            [implied_vol(price, spot, strike, t) for spot, price in zip(spot_day, option_day)],
            index=option_day.index,
        )
        iv_rows.append(
            {
                "day": day,
                "strike": strike,
                "iv_mean": iv_series.mean(),
                "iv_std": iv_series.std(),
                "iv_nan_frac": iv_series.isna().mean(),
            }
        )

iv_df = pd.DataFrame(iv_rows)
display(iv_df.round(4))

fig, ax = plt.subplots(figsize=(10, 5))
for day, frame in iv_df.groupby("day"):
    ax.plot(frame["strike"], frame["iv_mean"], marker="o", linewidth=2, label=f"day {day}")
ax.set_title("Approximate implied vol by strike")
ax.set_xlabel("strike")
ax.set_ylabel("implied vol")
ax.legend()
iv_curve_path = savefig("option_implied_vol_curve.png")
render_plot()


# %% [markdown]
# ## Static No-Arbitrage Sanity Check
#
# The chain is surprisingly clean:
# - option prices are monotone decreasing in strike
# - the cross-section is convex
#
# So the edge is more likely in dynamics / quoting / relative richness rather than blatant static arbitrage.

# %%
monotonic_violations = 0
convex_violations = 0
chain = wide_mid[[f"VEV_{strike}" for strike in ALL_STRIKES]]

for idx in range(len(ALL_STRIKES) - 1):
    left = chain[f"VEV_{ALL_STRIKES[idx]}"]
    right = chain[f"VEV_{ALL_STRIKES[idx + 1]}"]
    monotonic_violations += int((left < right).sum())

for idx in range(1, len(ALL_STRIKES) - 1):
    k0, k1, k2 = ALL_STRIKES[idx - 1], ALL_STRIKES[idx], ALL_STRIKES[idx + 1]
    c0 = chain[f"VEV_{k0}"]
    c1 = chain[f"VEV_{k1}"]
    c2 = chain[f"VEV_{k2}"]
    left_slope = (c1 - c0) / (k1 - k0)
    right_slope = (c2 - c1) / (k2 - k1)
    convex_violations += int((left_slope > right_slope + 1e-12).sum())

display(
    pd.DataFrame(
        {
            "metric": ["monotonic violations", "convexity violations"],
            "count": [monotonic_violations, convex_violations],
        }
    )
)


# %% [markdown]
# ## Trade Activity
#
# This tells us where external flow is actually printing.

# %%
trade_activity = (
    trades.groupby("symbol")
    .agg(trade_count=("quantity", "size"), total_qty=("quantity", "sum"), total_notional=("notional", "sum"))
    .sort_values("trade_count", ascending=False)
)
display(trade_activity.round(2))

fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))

trade_activity["trade_count"].plot(kind="bar", ax=axes[0], color="#54A24B")
axes[0].set_title("Trade count by symbol")
axes[0].set_ylabel("count")

trade_activity["total_qty"].plot(kind="bar", ax=axes[1], color="#E45756")
axes[1].set_title("Total traded quantity by symbol")
axes[1].set_ylabel("quantity")

for ax in axes:
    ax.tick_params(axis="x", rotation=45)

trade_activity_path = savefig("trade_activity.png")
render_plot()


# %% [markdown]
# ## Visual Clue
#
# The round also ships with `La_trahison_des_images.png`.
# The safe interpretation is:
# - do not trust names or labels blindly
# - validate product relationships empirically from data
#
# In practice, the data strongly supports treating `VEV_*` as a clean option strip on
# `VELVETFRUIT_EXTRACT`, but the clue is still worth keeping in mind.

# %%
image_path = DATA_DIR / "La_trahison_des_images.png"
if Image is not None and image_path.exists():
    display(Image(filename=str(image_path)))
else:
    print(f"Image available at: {image_path}")


# %% [markdown]
# ## Strategy Takeaways
#
# The most actionable findings from this EDA:
# 1. `HYDROGEL_PACK` and `VELVETFRUIT_EXTRACT` both look mildly mean reverting around stable anchors near `10000` and `5250`.
# 2. L1 order-book imbalance has predictive power for the next ~10 ticks, so quote skew / inventory skew is justified.
# 3. The option strip is internally consistent and can be modeled as calls on `VELVETFRUIT_EXTRACT`.
# 4. Approximate implied vol is very stable around `22%` to `24%`, which supports using a lightweight Black-Scholes fair-value model.
# 5. Historical delta falls smoothly from `VEV_5000` to `VEV_5500`, so delta-hedged option inventory in `VELVETFRUIT_EXTRACT` is a natural extension.
# 6. `VEV_6000` and `VEV_6500` are effectively pinned near `0.5`, so they look more like low-value quote-capture products than meaningful directional exposures.
# 7. External trade flow is concentrated in the underlyings and higher strikes, so execution assumptions should not be uniform across the whole strip.

# %%
strategy_notes = [
    "Cash layer: anchor-based market making with small directional tilt from imbalance.",
    "Option layer: Black-Scholes fair value + strike-specific bias adjustments from historical residuals.",
    "Risk layer: hedge option delta with VELVETFRUIT_EXTRACT rather than treating each strike independently.",
    "Execution layer: favor active strikes for taking; keep passive width-aware quotes on quieter strikes.",
]

for idx, note in enumerate(strategy_notes, start=1):
    print(f"{idx}. {note}")

print("\nSaved figures:")
for path in [
    cash_price_path_path,
    cash_change_path,
    mean_reversion_path,
    imbalance_path,
    option_mid_curve_path,
    option_time_value_path,
    option_delta_path,
    iv_curve_path,
    trade_activity_path,
]:
    print(f"- {path}")
