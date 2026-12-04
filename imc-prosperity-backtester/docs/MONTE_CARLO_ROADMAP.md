# Monte Carlo Roadmap Notes

Reference learned from:
- `https://github.com/chrispyroberts/imc-prosperity-4`

## What is worth copying

### 1. Keep the normal `Trader.run(state)` contract
The biggest win in that repo is that Monte Carlo mode still accepts a normal Prosperity trader file.

That is the right design for us too.

If we add Monte Carlo later, the user should still be able to run:
- the same trader file,
- without rewriting strategy code,
- against either historical replay or simulated sessions.

### 2. Separate historical replay from Monte Carlo
That repo keeps a clean conceptual split:
- historical replay CLI for CSV playback
- Monte Carlo CLI for simulated sessions

That is a good pattern.

For this project, we should keep:
- `prosperitybt` as the replay / compatibility path
- a future separate Monte Carlo mode or CLI for robustness testing

### 3. Dashboard / output bundle is more useful than a single PnL number
Their output bundle includes:
- summary JSON/CSV
- session-level results
- sample paths
- a dashboard view

That is a strong idea.

If we build Monte Carlo for our own round, the output should include at least:
- mean total PnL
- standard deviation
- P05 / P95
- win rate / profitability ratio
- path snapshots
- per-product contribution

### 4. No special strategy logger should be required
Another good design choice:
- Monte Carlo should not force the trader to emit special visualization logs.

The simulator should own:
- accounting
- path tracing
- summary stats
- dashboard bundle generation

### 5. Be explicit that simulation is not the official market
Their README is good about saying:
- Monte Carlo is for robustness testing,
- not a claim of exact market reconstruction.

We should keep that same discipline.

## What we should NOT copy blindly

### 1. Their market assumptions
That repo is tuned for tutorial-round products:
- `EMERALDS`
- `TOMATOES`

Our current real focus is Round 1:
- `ASH_COATED_OSMIUM`
- `INTARIAN_PEPPER_ROOT`

So we should copy the architecture, not the fair-value processes or book-generation assumptions.

### 2. Their specific simulator model
Their Monte Carlo engine uses tutorial-round generative assumptions.
Those may be reasonable for that round and still be wrong for ours.

For our Round 1, any future simulator should be learned from:
- the real local Round 1 CSVs,
- and optionally compared against the official-style submission logs only as a rough reference.

## Recommended implementation order for our project

### Phase 1, keep what already works
- historical replay CLI
- real local Round 1 data support
- exact Round 1 config
- real trader compatibility

### Phase 2, add a lightweight robustness layer
Build a simple Monte Carlo wrapper around the current Python engine:
- bootstrap / shuffle daily slices
- perturb spreads and queue sizes
- perturb market trade arrival timing/sizes
- run many sessions with the same trader
- export session summaries to JSON/CSV

This would give us robustness testing without rewriting the whole project in Rust.

### Phase 3, add a proper Round 1 simulator
Only after Phase 2 is useful:
- estimate latent fair-value behavior for ASH and PEPPER
- estimate spread states / depth states
- estimate trade-arrival distributions
- simulate one-day or multi-day sessions
- add dashboard-ready outputs

## Suggested future CLI shape

Option A, single CLI with subcommands:
- `python -m prosperitybt replay ...`
- `python -m prosperitybt montecarlo ...`

Option B, separate entrypoints:
- `prosperitybt` for replay
- `prosperitymc` for Monte Carlo

I slightly prefer Option A for our repo because it keeps one tool family and one mental model.

## Practical next step

If we want to act on this soon, the best first build is not a full Rust simulator.
It is a Python-side robustness runner for Round 1 that:
- repeatedly runs the same trader,
- with controlled perturbations,
- and writes a summary bundle.

That gets most of the research value quickly and fits the current repo much better.
