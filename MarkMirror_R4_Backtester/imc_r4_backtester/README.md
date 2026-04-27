# MarkMirror R4 Backtester

Round 4-focused IMC Prosperity backtester with two goals:

1. Give a simulator-like short-horizon estimate that is comparable to the shorter pre-results simulator runs.
2. Give an official-like estimate pipeline that can replay observed official-length paths or extrapolate from calibrated simulator-to-official pairs.

This package is intentionally skeptical. It is designed to reduce false confidence, not inflate local PnL.

## What Is Round 4-Specific

- Preserves `buyer` and `seller` counterparty IDs from the round 4 trade files.
- Enforces round 4 position-limit behavior at the product level:
  if the aggregate buy or sell order quantity for one product would breach limits, the exchange rejects that product's whole order set for the iteration.
- Supports fill-model sensitivity analysis:
  - `optimistic`
  - `conservative`
  - `queue_risk`
  - `midpoint`
- Writes counterparty diagnostics so `Mark xx` flow can be inspected directly.

## Main Modes

- `simulator` profile:
  truncates replay to `timestamp <= 99900` to mimic shorter simulator-style runs.
- `official` profile:
  replays the full available path.
- `official_like_estimate`:
  - if an observed official log is provided, the engine replays that path directly.
  - otherwise, it can extrapolate from a simulator score using historical simulator-to-official calibration pairs.

## Basic Round 4 Run

```bash
python3 -m imc_r4_backtester.run_backtest '/path/to/trader.py' \
  --round 4 \
  --data-dir '/Users/huang/Desktop/imc/ROUND_4 Data' \
  --profiles simulator,official \
  --fill-models optimistic,conservative,midpoint,queue_risk \
  --results-dir '/Users/huang/Documents/New project/imc_r4_backtester/results_round4'
```

## Compare Against A Real Simulator Log

```bash
python3 -m imc_r4_backtester.run_backtest '/path/to/trader.py' \
  --round 4 \
  --data-dir '/Users/huang/Desktop/imc/ROUND_4 Data' \
  --profiles simulator \
  --fill-models queue_risk \
  --simulator-log '/path/to/real_simulator.log' \
  --results-dir '/Users/huang/Documents/New project/imc_r4_backtester/results_round4'
```

## Outputs

- `comparison_report.json`
- `comparison_report.html`
- `daily_pnl_table.csv`
- per-day fill logs
- per-day position time series
- risk-event summaries
- market counterparty summaries

## Interpretation

- Trust `simulator_actual` more than `simulator` if you have a real simulator log.
- Trust `official_actual` more than `official_like_estimate` if you have a real official-length log.
- Treat `official_like_estimate` without observed official logs as a calibrated forecast, not a fact.
- Treat large gaps between `optimistic` and `queue_risk` as a warning sign that the strategy depends on fragile passive fills.
