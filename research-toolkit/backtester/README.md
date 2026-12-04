# Tutorial Monte Carlo Python package

This is the historical community tutorial package, preserved separately from the team’s later season-aware engine.

From the repository root, follow [research-toolkit/README.md](../README.md) to create a separate environment and install this package. Both engines expose `prosperity4mcbt`, so they should not share an environment.

The commands are `prosperity4mcbt` (Rust tutorial Monte Carlo or earlier Round 1 perturbation) and `prosperity3bt` (legacy replay). Tutorial Monte Carlo needs Rust/Cargo; the optional dashboard needs Node/npm. Retained data under `../data/round0` supports the tutorial path. Other old-season bundled CSVs are omitted.

After activating the toolkit environment, run from `research-toolkit/`:

```bash
python -m prosperity4mcbt example_trader.py --sessions 2 --sample-sessions 1 --data data/round0 --out outputs/tutorial_smoke/dashboard.json
```

The simulator preserves the usual `Trader.run(state)` contract. It does not simulate conversions. The earlier Round 1 path is a perturbed historical replay; use the main backtesting guide for final round workflows and explicit fill assumptions.

The inherited replay source remains subject to the retained [MIT license](LICENSE). See the repository attribution notice for the separate authorship of the tutorial and dashboard additions.
