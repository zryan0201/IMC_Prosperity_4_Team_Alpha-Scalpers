# ASH Behavior Notes

Based on `ROUND_1/ROUND1 Data Set` and
`ROUND_2/ash_behavior_scan.py`.

## Core Book Templates

- The market is highly templated, not free-form.
- The dominant two-sided books are:
  - `best = center +/- 8`, outer = `-11/+10`
  - `best = center +/- 8`, outer = `-10/+11`
- Secondary families are wider:
  - `best = center +/- 9`
  - `best = center +/- 9.5`
- Volumes are also templated and symmetric. Common families are:
  - `13/21`
  - `12/26`
  - `15/21`
  - `13/28`
  - `12/30`

## One-Sided Behavior

- Many one-sided snapshots are transient "residual" states after one side is consumed.
- `bid_only (0, -3)` often refills to a normal two-sided state on the next tick with a mid jump of about `+8`.
- `ask_only (0, +3)` often refills to a normal two-sided state on the next tick with a mid jump of about `-8`.
- Interpretation:
  - `bid_only` is usually not a real bullish regime. It is often a post-fill hole on the ask side.
  - `ask_only` is usually not a real bearish regime. It is often a post-fill hole on the bid side.

## Center Process

- The inferred center moves slowly.
- Most common center move is `0`.
- Next most common are `+/-1`, `+/-1.5`, `+/-0.5`, `+/-2`.
- This looks like a slow-moving anchor plus transient missing-side distortions.

## Trade Reversion

- Low prints mean-revert strongly within about `1000ms`.
- Rough guide from the dataset:
  - `9988-9993` trades revert upward by about `+8` to `+9`
  - `10008-10013` trades revert downward by about `-8` to `-9`
- Deep extremes (`9981-9985`, `10015+`) revert even harder, but occur less often.

## Strategy Implications

- Reserve real inventory for deep buys. The deepest `9988-9992` prints are too valuable to miss.
- Sell rich levels aggressively. High prints also revert quickly and should be harvested.
- Do not overreact to one-sided books as directional signals.
- The most exploitable pattern is symmetric reversion around a slowly moving center, not trend following.
- Inventory should be managed around two goals:
  - keep room for `9988-9992` and lower
  - unload more aggressively once `10008+` is available
