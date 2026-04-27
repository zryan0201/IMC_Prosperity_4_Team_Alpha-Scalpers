# MarkMirror R4 Backtester

`MarkMirror_R4_Backtester` is a local research backtester for **IMC Prosperity Round 4**.

Its job is not to produce the prettiest local PnL. Its job is to make strategy development less misleading by separating:

1. a **simulator-like** local estimate
2. a **long-horizon / official-like** research proxy

This project is intentionally conservative and diagnostic-heavy. It is built to reduce false confidence, not inflate local results.

## What It Supports

- Round 4 products:
  - `HYDROGEL_PACK`
  - `VELVETFRUIT_EXTRACT`
  - `VEV_4000` to `VEV_6500`
- Visible round 4 counterparties:
  - `buyer`
  - `seller`
  - e.g. `Mark 01`, `Mark 14`, `Mark 22`
- Round 4 position-limit handling:
  - if aggregated orders for a product breach limits in one iteration, that product's orders are rejected as a group
- Fill-model sensitivity:
  - `optimistic`
  - `conservative`
  - `queue_risk`
  - `midpoint`

## Main Views

### `simulator`

Short-horizon replay meant to be closer to the live submission simulator view.

### `official`

Longer-horizon public-data replay used as a research proxy. This is useful for comparing strategy robustness, but it should **not** be treated as a guaranteed replica of the hidden final official score.

## Repo-Friendly Notes

- Historical market data is **not** bundled in this folder.
- Pass `--data-dir` explicitly when running.
- Results are written to `MarkMirror_R4_Backtester/results/`.
- Legacy old-backtester comparison is optional and disabled unless `MARKMIRROR_OLD_BACKTESTER_ROOT` is set.

## Quick Start

From the repository root:

```bash
python3 MarkMirror_R4_Backtester/run_markmirror_r4.py "/path/to/trader.py" \
  --round 4 \
  --data-dir "/path/to/ROUND_4_data"
```

Run with explicit fill models:

```bash
python3 MarkMirror_R4_Backtester/run_markmirror_r4.py "/path/to/trader.py" \
  --round 4 \
  --data-dir "/path/to/ROUND_4_data" \
  --fill-models optimistic,conservative,midpoint,queue_risk
```

Compare against a real simulator log:

```bash
python3 MarkMirror_R4_Backtester/run_markmirror_r4.py "/path/to/trader.py" \
  --round 4 \
  --data-dir "/path/to/ROUND_4_data" \
  --profiles simulator \
  --fill-models queue_risk \
  --simulator-log "/path/to/real_simulator.log"
```

## Outputs

Each run can produce:

- `comparison_report.json`
- `comparison_report.html`
- `daily_pnl_table.csv`
- per-day fill logs
- per-day position time series
- risk-event summaries
- counterparty summaries

## Recommended Reading Order

When comparing strategies, we usually inspect:

1. `simulator:queue_risk`
2. the simulator calibrated estimate, if available
3. `midpoint` vs `queue_risk`
4. the longer-horizon `official` proxy

## Limitations

- true exchange queue priority is unknown
- hidden official paths are not public
- final official scores are not perfectly reproducible
- some strategy families calibrate better than others
- option execution realism is still approximate

Treat this package as:

- a research framework
- a sanity-check against fake local alpha
- a strategy ranking tool

and not as a guarantee of final official scores.
