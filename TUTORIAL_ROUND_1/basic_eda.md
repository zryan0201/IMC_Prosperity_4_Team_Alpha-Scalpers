# Basic EDA For Round 0 Tutorial Products

Files used:
- prices_round_0_day_-2.csv
- prices_round_0_day_-1.csv
- trades_round_0_day_-2.csv
- trades_round_0_day_-1.csv

## High-level takeaways
- EMERALDS behaves like a stable-value product around 10,000 with very small deviations and strong one-step mean reversion.
- TOMATOES is much noisier and drifts materially between days, so a rolling fair value is safer than a fixed anchor.
- Both products show short-horizon predictive value from top-of-book imbalance, which supports light inventory-aware market making.

## Product summary

| product   |   snapshots |   mid_mean |   mid_std |   mid_min |   mid_max |   spread_mean |   spread_median |   lag1_reversion |   imbalance_signal |   rolling_10_reversion |   trade_count |   avg_trade_qty |
|:----------|------------:|-----------:|----------:|----------:|----------:|--------------:|----------------:|-----------------:|-------------------:|-----------------------:|--------------:|----------------:|
| EMERALDS  |       20000 |   10000    |    0.7233 |    9996   |     10004 |       15.7384 |              16 |          -0.4875 |             0.6306 |                -0.6632 |           399 |          5.4862 |
| TOMATOES  |       20000 |    4992.76 |   19.7471 |    4946.5 |      5036 |       13.0203 |              13 |          -0.4203 |             0.3258 |                -0.4343 |           820 |          3.4793 |

## Per-day price summary

|   day | product   |   mid_mean |   mid_std |   mid_min |   mid_max |
|------:|:----------|-----------:|----------:|----------:|----------:|
|    -2 | EMERALDS  |   10000    |    0.73   |    9996   |     10004 |
|    -2 | TOMATOES  |    5007.95 |   10.2887 |    4988   |      5036 |
|    -1 | EMERALDS  |   10000    |    0.7167 |    9996   |     10004 |
|    -1 | TOMATOES  |    4977.57 |   14.5785 |    4946.5 |      5011 |

## Strategy implications
- EMERALDS: use 10,000 as the primary fair anchor, but allow a small imbalance adjustment before deciding whether to take or quote.
- TOMATOES: keep a rolling estimate of fair value, then trade around it with smaller imbalance adjustments and tighter inventory control.
- Avoid overfitting by using simple features that are likely to remain useful out of sample: anchor/EMA fair value, spread, imbalance, and position skew.

Plot output: `basic_eda_plots.png`