# Round 3 Backtesting

This folder now has a local helper built on top of:

- Jasper van Merle's Prosperity 3 backtester CLI shape
- our local `imc-prosperity-backtester` fork
- our local `prosperity4mcbt` Monte Carlo / robustness runner

The helper script is:

- [round3_backtester.py](round3_backtester.py)

It automatically uses:

- backtester repo: `imc-prosperity-backtester`
- Round 3 config: `imc-prosperity-backtester/configs/prosperity4.round3.json`
- full Round 3 data: `ROUND_3/ROUND_3_Data`

The helper now supports two timeline modes:

- `--timeline final`
  uses the longer local Round 3 timeline, which is the right default for final-round strategy work
- `--timeline official`
  truncates Round 3 day data to `timestamp <= 99900`, which is better for matching official submission logs

`compare-official` still defaults to the shorter official-style window. `exact`, `mc`, and `scorecard` now default to `--timeline final`.

For official-style calibration, the helper also keeps `--match-trades worse` as the default.

It also works around the current editable-install issue by injecting `PYTHONPATH` for you, so you do not need to rerun `uv pip install -e .` just to use it.

## Exact replay

Single day:

```bash
python3 round3_backtester.py exact r3_trader_v2.py --day 3-0
```

Official-style short replay:

```bash
python3 round3_backtester.py exact r3_trader_v2.py --day 3-2 --timeline official
```

All public Round 3 days:

```bash
python3 round3_backtester.py exact r3_trader_v2.py --all-days
```

Merged round replay through the underlying `prosperitybt` CLI:

```bash
python3 round3_backtester.py exact r3_trader_v2.py --merge
```

Custom cutoff:

```bash
python3 round3_backtester.py exact r3_trader_v2.py --day 3-2 --max-timestamp 299900
```

## Monte Carlo / robustness

Quick run:

```bash
python3 round3_backtester.py mc r3_trader_v2.py --sessions 20 --sample-sessions 2
```

Heavier run:

```bash
python3 round3_backtester.py mc r3_trader_v2.py \
  --sessions 100 \
  --sample-sessions 10 \
  --price-sigma 1.25 \
  --volume-noise 0.18
```

The command prints a JSON summary and writes the full dashboard bundle to `results/...` unless you pass `--out`.

Monte Carlo now defaults to the longer final-style timeline. If you want the shorter submission-like window, pass `--timeline official`.

For Round 3 specifically, Monte Carlo no longer perturbs each `VEV_*` strike independently. It now:

- keeps the replay horizon aligned with official logs
- uses `--match-trades worse` by default
- ties the option chain to `VELVETFRUIT_EXTRACT` with empirical strike betas
- keeps `VEV_6000` and `VEV_6500` effectively pinned, which matches the public data much better

## Multi-strategy scorecard

Compare `v1` and `v2`:

```bash
python3 round3_backtester.py scorecard r3_trader_v1.py r3_trader_v2.py
```

Stress them harder:

```bash
python3 round3_backtester.py scorecard r3_trader_v1.py r3_trader_v2.py \
  --mc-sessions 40 \
  --stress-sessions 40 \
  --stress-price-sigma 2.0 \
  --stress-volume-noise 0.30
```

The scorecard runs:

- exact replay on days `3-0`, `3-1`, `3-2`
- a base Monte Carlo pass
- a stress Monte Carlo pass

and writes a JSON file to `results/..._round3_scorecard.json`.

## Official log support

Summarize an official Prosperity submission log:

```bash
python3 round3_backtester.py official "private_official_logs/382871/382871.log"
```

Build a dashboard directly from the official log:

```bash
python3 round3_backtester.py official "private_official_logs/382871/382871.log" --dashboard
```

Compare a local replay against the official log:

```bash
python3 round3_backtester.py compare-official r3_trader_v3.py "private_official_logs/382871/382871.log"
```

Long-timeline replay against the same strategy, if you want to inspect how the candidate behaves over the full local horizon:

```bash
python3 round3_backtester.py compare-official r3_trader_v3.py "private_official_logs/382871/382871.log" --timeline final
```

This writes:

- `local_exact.log`
- `compare.json`
- and, if you pass `--dashboard`, both `official.dashboard.html` and `local.dashboard.html`

to a fresh folder under `results/...`.

## Suggested validation flow

1. Run `exact --all-days --timeline final` on the current candidate.
2. Run `mc --timeline final` with `20-40` sessions to catch obvious fragility over the long path.
3. Run `scorecard --timeline final` on your candidate set.
4. When you have an official submission log, run `compare-official` in the default official timeline before trusting local replay numbers.
5. Promote the winner into your upload candidate.
