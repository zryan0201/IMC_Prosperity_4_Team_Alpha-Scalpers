# Round 5 Backtester

This tool reconstructs a Round 5 replay directly from the public `prices` and `trades` files.

## Why This Exists

The old local replay path was not trustworthy for Round 5 because the public raw data and the official logs clearly run on different clocks:

- Public `prices_round_5_day_X.csv` has `10000` timestamps from `0` to `999900` in steps of `100`.
- Official logs only expose `1000` decision timestamps from `0` to `99900`.

This backtester fixes that by defaulting to an `official` timeline.

## Main Choices

- Default timeline is `official`.
  - Keep only raw price snapshots where `timestamp % 1000 == 0`.
  - Rescale timestamps by `/ 10`, so the decision clock matches official logs (`0..99900`, 1000 steps).
- Public trades are bucketed into the interval after the previous decision step.
  - They become visible as `market_trades` on the next step.
  - The same interval is used to estimate passive fills for quotes posted on the previous step.
- Passive fills are estimated from:
  - trade tape at bid/ask,
  - queue ahead at the quoted price,
  - hidden-liquidity penalty,
  - participation rate.
- Monte Carlo perturbs:
  - passive participation,
  - hidden queue,
  - queue scale,
  - effective interval trade volume.

## Files

- Backtester CLI: [round5_backtester.py](round5_backtester.py)
- Local datamodel shim: [datamodel.py](datamodel.py)

## Commands

- Deterministic replay:
  - `python3 round5_backtester.py replay round5_v1.py --days 2 3 4 --timeline official --fill-model official`
- Save reconstructed activity log:
  - `python3 round5_backtester.py replay round5_v1.py --days 4 --activity-out results/day4_activity.csv`
- Monte Carlo:
  - `python3 round5_backtester.py mc round5_v1.py --days 2 3 4 --timeline official --sessions 40`
- Compare with an official submission log:
  - `python3 round5_backtester.py compare-official round5_v1.py /path/to/official.log --fill-model official`
- Execution-gap diagnostic:
  - `python3 execution_gap_diagnostic.py round5_v15.py --days 2 3 4 --timeline official --fill-model official`
- Focused execution-gap diagnostic on a few products:
  - `python3 execution_gap_diagnostic.py round5_v15.py --days 4 --products TRANSLATOR_ECLIPSE_CHARCOAL SNACKPACK_CHOCOLATE MICROCHIP_SQUARE`

## Fill Modes

- `strict`
  - Aggressive fills only. No passive fill estimation.
- `tape`
  - Deterministic passive fills from tape with no hidden queue penalty.
- `official`
  - Conservative deterministic passive fill model.
- `mc`
  - Sampled conservative fill model for Monte Carlo sessions.

## Calibration Workflow

Recommended loop:

1. Run `compare-official` on a strategy and official log.
2. Look at:
   - total PnL gap,
   - trade count gap,
   - largest per-product PnL gaps.
3. Adjust fill assumptions, not the strategy, until replay behavior is directionally consistent.
4. Then use `mc` to test whether a strategy is fragile to execution assumptions.

## Current Caveat

This is a research-grade Round 5 engine, not a claim of perfect official parity yet.

The biggest improvement already in place is the official-style time mapping. The next calibration axis is fill behavior, especially for:

- aggressive crossing frequency on sparse official steps,
- passive queue depletion assumptions,
- hidden-liquidity penalty by product family.

## Execution Gap Tool

The execution-gap tool breaks "we were right but did not get filled" into concrete buckets:

- `quote_too_far`
- `queue_blocked`
- `inside_spread_no_fill`
- `late_by_steps`
- `gate_closed_with_activity`

It writes:

- step-level snapshots
- order/fill event rows
- gate-delay rows
- a markdown summary with per-product recommendations
