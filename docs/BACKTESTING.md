# Backtesting and reproduction

The repository preserves three distinct kinds of engines. Their scores answer different questions.

| Engine | Location | Purpose | Runtime |
|---|---|---|---|
| Historical replay | `imc-prosperity-backtester/` | Replay observed books and tape with season-specific limits | Python 3.10–3.13 |
| Perturbed replay | same package; Round 3/4 wrappers | Shock prices and volume around observed days; inspect fill sensitivity | Same Python environment; pandas/NumPy for research tools |
| Round 5 interval replay | `ROUND_5/round5_backtester.py` | Reconstruct decision timing and approximate queue-dependent passive fills | Python standard library plus local datamodel |
| Tutorial synthetic simulator | `research-toolkit/` | Generate modeled tutorial markets and inspect Monte Carlo paths | Separate Python environment, Rust/Cargo; Node for UI |

## Install the main engine

Run from the repository root:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e 'imc-prosperity-backtester[research]'
```

Python 3.13 was used for publication checks. Windows activation is `.venv\Scripts\activate`. Each round wrapper uses the interpreter running it; `IMC_BACKTESTER_PYTHON` can override the subprocess interpreter. The `imc-prosperity-backtester` directory must remain alongside the round folders.

## Round 1

```bash
cd imc-prosperity-backtester
python -m prosperitybt strategies/round1_two_products.py 1 \
  --season prosperity4 --config configs/prosperity4.round1.json \
  --data data/local_round1 --match-trades worse --no-out --no-progress
python -m prosperity4mcbt --round 1 --sessions 20 --sample-sessions 3 \
  --match-trades worse --out ../outputs/round1_mc/dashboard.json
cd ..
```

This uses the preserved two-product baseline snapshot. Other Round 1 variants live in `ROUND_1/` and can be passed explicitly.

## Round 3

From the repository root:

```bash
python ROUND_3/round3_backtester.py exact ROUND_3/r3_trader_final.py \
  --all-days --timeline official --match-trades worse
python ROUND_3/round3_backtester.py mc ROUND_3/r3_trader_final.py \
  --sessions 20 --sample-sessions 3 --timeline official --match-trades worse
```

`--timeline official` selects the short official-log calibration window ending at 99,900. `--timeline final` uses the full available public data; it is the default for research commands. Always state the timeline when reporting results. Round 3 also preserves model training, ablation, and behavior-analysis scripts, which may require separate analysis dependencies and regenerated outputs.

## Round 4

```bash
python ROUND_4/round4_backtester.py generalization ROUND_4/round4_final.py \
  --with-fills --timeline official
python ROUND_4/round4_backtester.py mc ROUND_4/round4_final.py \
  --sessions 20 --sample-sessions 3 --timeline official --match-trades worse
```

Generalization compares day mean, worst day, dispersion, and optional `all / worse / none` fill sensitivity. The same product limits as Round 3 are used. Use `--timeline final` to evaluate all public rows instead of the official-log comparison window. The historical repository wrapper is retained under `ROUND_4/historical_repository/` for provenance; use the top-level wrapper above.

## Round 5

```bash
python ROUND_5/round5_backtester.py replay ROUND_5/round5_final_submit.py \
  --days 2 3 4 --timeline official --fill-model official \
  --json-out outputs/round5_replay.json
python ROUND_5/round5_backtester.py mc ROUND_5/round5_final_submit.py \
  --days 2 3 4 --sessions 40 --json-out outputs/round5_mc.json
```

The `official` timeline samples raw books every 1,000 raw time units and divides time by 10, yielding 1,000 decision steps. Trades in the next interval estimate fills for current quotes and become visible to the strategy at the next decision. The name `official` denotes the team's calibrated research mode; it does not mean exact official-engine equivalence.

Fill modes are `strict` (crossing only), `tape` (tape fills without hidden-queue penalty), `official` (fixed conservative queue assumptions), and `mc` (sampled queue/participation assumptions). The Monte Carlo command samples the fill model. Round 5 rejects or clips oversized order totals according to its own research approximation; inspect reported clipping counts.

`ROUND_5/execution_gap_diagnostic.py` separates quote-distance, queue, timing, and strategy-gate causes. See [the Round 5 guide](../ROUND_5/ROUND5_BACKTESTER.md) and its research notes for the calibration workflow.

## Reading results responsibly

Public-day replay can reward overfitting. Perturbation sessions reuse historical structure and do not create independent held-out markets. Participant identities, fitted response coefficients, and option relationships may change on hidden days. Use leave-one-day-out checks, compare execution assumptions, inspect product contribution and drawdown, and keep calibration data separate from strategy-selection evidence.

The generic engine fills against the displayed book first, then optionally against tape. `all` includes equality fills, `worse` excludes equality, and `none` disables tape matching. Its CLI retains `all` as a historical default; the commands above specify `worse`. A complete order-level queue and conversions are not simulated. Generic activity PnL is logged before the current step's fills, preserving the inherited final-step accounting convention.

Dashboards are generated artifacts. The simple HTML dashboards load Plotly from a CDN and require network access for rendering. Save numerical JSON/CSV summaries with the strategy, input days, timeline, fill model, and seed when comparing candidates. Local reconstructed scores must not be presented as official leaderboard outcomes.

## Tutorial research and attribution

See [research-toolkit/README.md](../research-toolkit/README.md) for the separate Rust and React workflow, its source lineage, and retained licenses. The main Python engine is adapted from Jasper van Merle’s MIT-licensed Prosperity 3 backtester; the source license is retained. Original and third-party components are identified separately in the repository attribution notes.
