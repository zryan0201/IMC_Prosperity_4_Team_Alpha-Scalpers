# Historical replay and robustness engine

Team Alpha Scalpers' season-aware fork of [Jasper van Merle’s Prosperity 3 backtester](https://github.com/jmerle/imc-prosperity-3-backtester). The original MIT license is preserved in [LICENSE](LICENSE).

This package powers the Round 1 and Round 3/4 research workflow. Round 5 uses its own interval and queue engine in `../ROUND_5/round5_backtester.py`. The tutorial simulator in `../research-toolkit/` is a separate environment with a different `prosperity4mcbt` command.

## Install from this repository

From the repository root, using Python 3.10–3.13 (3.13 was used for publication checks):

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e 'imc-prosperity-backtester[research]'
```

Windows activation is `.venv\Scripts\activate`. The `research` extra adds pandas and NumPy for the round research wrappers. Core dependencies are declared in `pyproject.toml`. Install this checkout; the package name on PyPI is not a distribution of this team's code.

## Self-contained smoke check

From this directory after activating the repository environment:

```bash
python -m unittest discover -s tests -v
python -m prosperitybt examples/p4_public_starter.py 0 1-0 \
  --season prosperity4 --config configs/prosperity4.public-seed.json \
  --data tests/fixtures/public_p4_seed --no-out --no-progress
```

A small upstream Prosperity 3 round 0 dataset remains for compatibility checks. Other old-season datasets were omitted from this public archive; use `--data` for those. The bundled `data/local_round1` snapshot supports the Round 1 defaults.

## Replay a strategy

From this directory:

```bash
python -m prosperitybt strategies/round1_two_products.py 1 \
  --season prosperity4 --config configs/prosperity4.round1.json \
  --data data/local_round1 --match-trades worse --no-out --no-progress
```

Round/day tokens use `3-0` for round 3 day 0, `1--2` for round 1 day -2, and `1` for every available day in round 1. Flat and `roundN/`-nested CSV folders both work. Always pass the relevant season config to set position limits.

`--match-trades all` fills equality quotes from the tape and is optimistic; `worse` requires a strictly better quote than the tape; `none` permits only displayed-book crossing. The CLI retains its historical `all` default, so pass `worse` explicitly for conservative comparisons.

## Perturbed replay

```bash
python -m prosperity4mcbt strategies/round1_two_products.py --round 1 \
  --data data/local_round1 --config configs/prosperity4.round1.json \
  --sessions 20 --sample-sessions 3 --match-trades worse \
  --out ../outputs/round1_mc/dashboard.json
```

The output includes `dashboard.html`, `dashboard.json`, session and run summaries, and saved sample paths. The HTML uses Plotly from a CDN. Open the HTML directly in a browser; the richer Vite dashboard is optional.

For rounds 3 and 4, offsets preserve an estimated underlier/voucher relationship instead of independently shocking every option. This remains a perturbation of observed days, not an independent model of unseen markets.

## Tools and limitations

- `prosperitybt/runner.py`: replay, matching, position limits, and accounting.
- `prosperitybt/competition.py`: season configuration.
- `scripts/run_round1_robustness.py`: seeded multi-session perturbation engine.
- `scripts/build_backtest_dashboard.py`: HTML diagnostics from a saved replay log.
- `scripts/summarize_official_log.py`: official-format log summaries.

Conversions are not simulated. Tape matching approximates execution without a complete order-level queue. Activity PnL is recorded before that step's fills; replay results therefore inherit the upstream end-of-timeline convention. Public-day fits and Monte Carlo perturbations can overstate generalization. Compare fill modes, leave days out, and keep official-log calibration separate from strategy tuning.

See [the repository backtesting guide](../docs/BACKTESTING.md) for round-specific commands and simulator distinctions.

## macOS setup note

If an editable install succeeds but its packages cannot be imported, check whether macOS marked the environment’s `.pth` files hidden. Python 3.13 skips hidden `.pth` files. Clear that flag with `chflags nohidden .venv/lib/python3.13/site-packages/*.pth` from the repository root, or use a normal non-editable install. This was a local publication-machine issue, not a package requirement.
