> Historical development notes. Some planned work and environment comments describe the original local setup. Use the current README and repository backtesting guide for supported commands.

# Fork Notes, How This Backtester Works, and the Prosperity 4 Path

## What this repo is

This codebase is a small local Python backtester for IMC Prosperity-style `Trader.run(state)` strategies.

At a high level it does four things:

1. loads price / trade / observation CSVs,
2. builds a `TradingState` that looks like the competition runtime,
3. calls your `Trader.run(...)` on each timestamp,
4. simulates fills, positions, PnL, logs, and a visualizer-compatible output file.

## Core files

### `prosperitybt/__main__.py`
CLI entrypoint.

Responsibilities:
- parse arguments,
- choose packaged data vs custom `--data` path,
- parse requested rounds/days,
- load the competition profile,
- call `run_backtest(...)`,
- merge multi-day results,
- optionally write the combined log,
- optionally open the visualizer.

### `prosperitybt/data.py`
Raw CSV loader.

Responsibilities:
- read `prices_round_<round>_day_<day>.csv`,
- read `trades_round_<round>_day_<day>.csv`,
- read `observations_round_<round>_day_<day>.csv`,
- group rows by timestamp/product,
- return a `BacktestData` object.

Important note:
- this layer is still assuming the same CSV layout as the upstream repo,
- but it no longer owns the hardcoded position limits.

### `prosperitybt/datamodel.py`
Competition datamodel mirror.

Responsibilities:
- defines `Order`, `Trade`, `OrderDepth`, `Observation`, `TradingState`, etc.
- this is the compatibility layer your trading algorithm imports and uses.

### `prosperitybt/runner.py`
Main simulation loop.

Responsibilities:
- create order books for each timestamp,
- attach listings,
- attach observation/conversion data,
- run `Trader.run(state)`,
- type-check returned orders,
- enforce position limits,
- match orders against book liquidity first,
- then optionally match against market trades,
- update positions and PnL,
- collect sandbox logs / activity logs / trade history.

This is the real engine.

### `prosperitybt/file_reader.py`
Abstracts where data comes from.

Two modes:
- packaged resources inside the Python package,
- plain filesystem directory via `--data`.

### `prosperitybt/models.py`
Backtester-only result/log models.

Used for:
- activity log rows,
- sandbox rows,
- trade rows,
- `BacktestResult`,
- trade-matching mode enum.

### `prosperitybt/open.py`
Helper to open the visualizer URL with the generated log.

### `prosperitybt/parse_submission_logs.py`
Utility script for harvesting data from submission logs into the local resource structure.

## What was hardcoded upstream

The upstream repo was tightly tied to one competition season.

Main hardcodings were:
- package name and CLI branding,
- environment variable names,
- position limits,
- conversion observation product name,
- assumptions that the packaged data is the canonical data source.

## What I changed in this fork already

### 1. Generic package / CLI naming

Renamed the package and CLI from `prosperity3bt` to `prosperitybt`.

Goal:
- stop baking the season number into the whole codebase,
- make room for `prosperity3`, `prosperity4`, and local custom profiles.

### 2. Added a competition-spec layer

New file:
- `prosperitybt/competition.py`

This now owns:
- season id,
- position limits,
- optional observation product,
- observation field names,
- environment variable prefix.

Right now there are two profiles:
- `prosperity3` (working default)
- `prosperity4` (scaffold, expects config/data)

### 3. Added `--season`, `--config`, and `--limit`

New CLI knobs:
- `--season prosperity3|prosperity4`
- `--config <json>`
- repeated `--limit PRODUCT:LIMIT`

Purpose:
- keep default Prosperity 3 behavior working,
- let us inject our own limits/observation settings without changing code every time,
- let us do fast experiments on a new season before a full config file is finalized.

### 4. Safer limit handling

The engine now supports three levels of limit control:
- explicit product limits from the profile,
- per-run CLI overrides via `--limit`,
- optional season-level default fallback limits.

It also clamps fills during matching so positions cannot drift past the configured limit mid-simulation.

## What is still not Prosperity 4-ready yet

This fork is now *season-aware*, but not fully *Prosperity 4-complete*.

The remaining work depends on the actual Prosperity 4 data/schema.

### Likely remaining changes

1. **Real Prosperity 4 product list and limits**
   - fill in the config once the round specs are known.

2. **Observation schema updates**
   - if Prosperity 4 uses different observation columns or multiple conversion products,
   - `prepare_state(...)` should become more generic than the single-product path we inherited.

3. **CSV format changes**
   - if the round/day filenames or column layouts changed,
   - `data.py` needs a season-specific parser instead of one shared parser.

4. **Conversions logic**
   - upstream already passes through `conversions` from `Trader.run`,
   - but the actual conversion accounting is still not a rich simulator.
   - if Prosperity 4 relies heavily on conversions, this is probably the biggest realism gap.

5. **Packaging polish**
   - URLs and some docs still point back to the upstream repo,
   - dependency/runtime checks still need cleanup for this machine.

## Public Prosperity 4 seed data

I also found a public community Prosperity 4 backtester with round 0 and round 1-style sample data.

I used that carefully in one narrow way:
- to create `configs/prosperity4.public-seed.json` as a convenience seed,
- not as an authoritative claim that the official competition spec is final.

That means we can already smoke-test this fork against public P4-style data, while still treating official IMC materials as the source of truth when we have them.

I also added `examples/p4_public_starter.py`, a simple baseline strategy that trades the public P4-style products so the repo has a real end-to-end example instead of only a no-op smoke test.

To keep that path self-contained, I added `tests/fixtures/public_p4_seed`, a tiny local P4-style dataset that CI can use without depending on any external clone.

Later, I also tuned the file reader so custom data roots can be either nested by round or flat. That was needed for the real local Round 1 dataset under `ROUND_1/ROUND1 Data Set`, which stores the CSVs directly in one folder instead of under `round1/`.

I also added `scripts/summarize_official_log.py` after noticing official-style submission logs in that folder. One useful finding from that: the log price levels do not appear to match the local Round 1 dataset exactly, so those logs are reference material, not a perfect golden-output oracle for the local CSVs.

Separately, I reviewed `chrispyroberts/imc-prosperity-4` and wrote down the reusable ideas in `docs/MONTE_CARLO_ROADMAP.md`. The main takeaway is to copy the architecture, not the tutorial-round assumptions: preserve the normal `Trader.run(state)` contract, keep historical replay and Monte Carlo conceptually separate, and if we add robustness testing for our project, start with a Python-side Round 1 perturbation runner before trying to build a full simulator.

## What I’d do next

### Option A, fastest useful path
Keep this as a local fork and make it custom-first:
- add our actual Prosperity 4 products/limits,
- add our local data folder,
- backtest our trader with `--season prosperity4 --config ... --data ...`.

### Option B, cleaner long-term path
Make the engine properly profile-driven:
- move parsers into season-specific adapters,
- allow multiple conversion products,
- separate data schema from matching engine,
- add tests with tiny fixture datasets.

## My recommendation

Use Option A first.

That gets us a working Prosperity 4/local backtester fastest.
After we confirm the data shape and strategy workflow, then we harden it into Option B.

## Current blocker on this machine

A full CLI smoke run via `uv run` hit a local Python packaging issue while building `orjson` against Python 3.14.

That is a local environment problem, not a logic problem in the refactor.
The source files compile cleanly with `python3 -m compileall prosperitybt`.

If we want, the next step can be either:
- wire in the actual Prosperity 4 products/data schema,
- or clean the Python runtime/dependency situation so the CLI is runnable end-to-end here.
