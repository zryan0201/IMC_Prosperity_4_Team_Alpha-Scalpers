from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


DATA_DIR = Path(__file__).resolve().parent
PRICE_GLOB = "prices_round_0_day_*.csv"
TRADE_GLOB = "trades_round_0_day_*.csv"
REPORT_PATH = DATA_DIR / "basic_eda.md"
PLOT_PATH = DATA_DIR / "basic_eda_plots.png"


def load_csv_group(pattern: str) -> pd.DataFrame:
    files = sorted(DATA_DIR.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No files matched {pattern!r} in {DATA_DIR}")
    frames = [pd.read_csv(path, sep=";") for path in files]
    return pd.concat(frames, ignore_index=True)


def enrich_prices(prices: pd.DataFrame) -> pd.DataFrame:
    prices = prices.sort_values(["product", "day", "timestamp"]).reset_index(drop=True)
    prices["spread"] = prices["ask_price_1"] - prices["bid_price_1"]
    prices["mid_change"] = prices.groupby("product")["mid_price"].diff()
    prices["next_change"] = prices.groupby("product")["mid_change"].shift(-1)

    best_bid_volume = prices["bid_volume_1"].abs()
    best_ask_volume = prices["ask_volume_1"].abs()
    total_volume = best_bid_volume + best_ask_volume

    prices["imbalance_1"] = (best_bid_volume - best_ask_volume) / total_volume
    prices["microprice"] = (
        prices["ask_price_1"] * best_bid_volume + prices["bid_price_1"] * best_ask_volume
    ) / total_volume
    prices["micro_minus_mid"] = prices["microprice"] - prices["mid_price"]
    return prices


def build_summary(prices: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for product, product_prices in prices.groupby("product"):
        product_trades = trades[trades["symbol"] == product]
        next_change = product_prices["next_change"]
        rolling_10 = product_prices["mid_price"].rolling(10, min_periods=10).mean()

        rows.append(
            {
                "product": product,
                "snapshots": len(product_prices),
                "mid_mean": round(product_prices["mid_price"].mean(), 4),
                "mid_std": round(product_prices["mid_price"].std(), 4),
                "mid_min": round(product_prices["mid_price"].min(), 4),
                "mid_max": round(product_prices["mid_price"].max(), 4),
                "spread_mean": round(product_prices["spread"].mean(), 4),
                "spread_median": round(product_prices["spread"].median(), 4),
                "lag1_reversion": round(product_prices["mid_change"].corr(next_change), 4),
                "imbalance_signal": round(product_prices["imbalance_1"].corr(next_change), 4),
                "rolling_10_reversion": round(
                    (product_prices["mid_price"] - rolling_10).corr(next_change), 4
                ),
                "trade_count": int(len(product_trades)),
                "avg_trade_qty": round(product_trades["quantity"].mean(), 4),
            }
        )
    return pd.DataFrame(rows)


def build_day_summary(prices: pd.DataFrame) -> pd.DataFrame:
    summary = (
        prices.groupby(["day", "product"])
        .agg(
            mid_mean=("mid_price", "mean"),
            mid_std=("mid_price", "std"),
            mid_min=("mid_price", "min"),
            mid_max=("mid_price", "max"),
        )
        .reset_index()
    )
    return summary.round(4)


def render_markdown(summary: pd.DataFrame, day_summary: pd.DataFrame) -> str:
    lines = [
        "# Basic EDA For Round 0 Tutorial Products",
        "",
        "Files used:",
        "- prices_round_0_day_-2.csv",
        "- prices_round_0_day_-1.csv",
        "- trades_round_0_day_-2.csv",
        "- trades_round_0_day_-1.csv",
        "",
        "## High-level takeaways",
        "- EMERALDS behaves like a stable-value product around 10,000 with very small deviations and strong one-step mean reversion.",
        "- TOMATOES is much noisier and drifts materially between days, so a rolling fair value is safer than a fixed anchor.",
        "- Both products show short-horizon predictive value from top-of-book imbalance, which supports light inventory-aware market making.",
        "",
        "## Product summary",
        "",
        summary.to_markdown(index=False),
        "",
        "## Per-day price summary",
        "",
        day_summary.to_markdown(index=False),
        "",
        "## Strategy implications",
        "- EMERALDS: use 10,000 as the primary fair anchor, but allow a small imbalance adjustment before deciding whether to take or quote.",
        "- TOMATOES: keep a rolling estimate of fair value, then trade around it with smaller imbalance adjustments and tighter inventory control.",
        "- Avoid overfitting by using simple features that are likely to remain useful out of sample: anchor/EMA fair value, spread, imbalance, and position skew.",
        "",
        f"Plot output: `{PLOT_PATH.name}`",
    ]
    return "\n".join(lines)


def save_plots(prices: pd.DataFrame) -> None:
    products = sorted(prices["product"].unique())
    figure, axes = plt.subplots(len(products), 2, figsize=(14, 4 * len(products)), constrained_layout=True)

    if len(products) == 1:
        axes = [axes]

    for row_index, product in enumerate(products):
        product_prices = prices[prices["product"] == product]
        x_axis = range(len(product_prices))

        axes[row_index][0].plot(x_axis, product_prices["mid_price"], linewidth=1)
        axes[row_index][0].set_title(f"{product} mid price")
        axes[row_index][0].set_xlabel("Snapshot")
        axes[row_index][0].set_ylabel("Mid price")

        axes[row_index][1].hist(product_prices["spread"], bins=20)
        axes[row_index][1].set_title(f"{product} spread distribution")
        axes[row_index][1].set_xlabel("Spread")
        axes[row_index][1].set_ylabel("Count")

    figure.savefig(PLOT_PATH, dpi=160)
    plt.close(figure)


def main() -> None:
    prices = enrich_prices(load_csv_group(PRICE_GLOB))
    trades = load_csv_group(TRADE_GLOB)

    summary = build_summary(prices, trades)
    day_summary = build_day_summary(prices)
    REPORT_PATH.write_text(render_markdown(summary, day_summary))
    save_plots(prices)

    print(f"Wrote report to {REPORT_PATH}")
    print(f"Wrote plots to {PLOT_PATH}")


if __name__ == "__main__":
    main()
