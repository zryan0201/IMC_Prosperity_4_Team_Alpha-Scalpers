# Tutorial simulator and visualizer research toolkit

Preserved source from the locally modified [Christopher Berman / chrispyroberts Prosperity 4 project](https://github.com/chrispyroberts/imc-prosperity-4). This archive includes the Rust tutorial market simulator, Python worker and Monte Carlo orchestration, market-structure calibration, and React/Vite diagnostics. The historical project README is preserved as [UPSTREAM_README.md](UPSTREAM_README.md); its old clone commands and desktop assumptions are historical context.

## Scope

This toolkit models tutorial `EMERALDS` and `TOMATOES` and includes an earlier Round 1 perturbation path. The team's later Round 1/3/4 replay engine lives in `../imc-prosperity-backtester`; Round 5 has its own standalone engine. Use the [main backtesting guide](../docs/BACKTESTING.md) for final-strategy replay.

## Setup

Use a separate environment because this toolkit and the main engine both expose a module and command named `prosperity4mcbt`.

```bash
cd research-toolkit
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e backtester
```

Tutorial Monte Carlo additionally needs Rust/Cargo with edition 2024 support (Rust 1.85+). From this directory:

```bash
python -m prosperity4mcbt example_trader.py --sessions 2 --sample-sessions 1 \
  --data data/round0 --out outputs/tutorial_smoke/dashboard.json
```

The data folder retains the tutorial calibration inputs. Old Prosperity 3 resources for rounds 1–8 and generated traces are omitted.

For the optional interactive dashboard in a second terminal:

```bash
cd research-toolkit/visualizer
npm ci
npm run dev
```

Then add `--vis` to a Monte Carlo run. `npm run build` checks the TypeScript frontend. The local dashboard file server binds to loopback. Generated outputs, Node modules, Python environments, Rust build targets, and local server state are not repository artifacts.

## Useful components

- `rust_simulator/src/main.rs`: simulated tutorial market and multi-session runner.
- `scripts/python_strategy_worker.py`: standard `Trader.run(state)` worker.
- `backtester/prosperity3bt/monte_carlo.py`: Rust orchestration and dashboard statistics.
- `visualizer/src/pages/montecarlo/`: path, distribution, and session diagnostics.
- `calibration/tomatoes/`: conditional bot-behavior analysis and validation scripts.
- `docs/screenshots/`: saved views of the Monte Carlo dashboard.

The simulator is calibrated to tutorial observations. Its PnL is evidence about behavior under the modeled assumptions, not an official simulator replica or a guarantee for later rounds.

## Attribution and licenses

The upstream project attributes its historical replay and visualizer shell to Jasper van Merle’s [backtester](https://github.com/jmerle/imc-prosperity-3-backtester) and [visualizer](https://github.com/jmerle/imc-prosperity-3-visualizer). Their MIT notices are retained in [backtester/LICENSE](backtester/LICENSE) and [visualizer/LICENSE](visualizer/LICENSE). The upstream README identifies the Rust simulator, Monte Carlo engine, dashboard data model, tutorial analysis, and Monte Carlo visualizer route as additions in the Christopher Berman project. Those authorship distinctions remain part of this archive; no repository-wide relicense of third-party additions is asserted here.

## Publication validation

The optional frontend passed `npm ci --ignore-scripts` and `npm run build` during publication. The retained dependency lock reported 25 npm audit findings (1 low, 10 moderate, 13 high, 1 critical); this historical tool should receive a dependency maintenance pass before deployment. The Rust source could not be compiled on the publication machine because Cargo was not installed.
