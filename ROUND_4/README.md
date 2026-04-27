# Round 4 Backtester + Monte Carlo

This folder contains our `HYDROGEL_PACK / VELVETFRUIT_EXTRACT / VEV_*` Round 4 tooling and the matching public CSVs.

The goal of this setup is not just to get a high public replay score. It is to help us judge whether a trader is likely to generalize better on hidden test-day data.

## What is here

- `Data/`
  The public Round 4 CSVs for this product set.
- `round4_backtester.py`
  Main research CLI. Use this for exact replay, fill sensitivity, generalization, counterparty analysis, and Round 4 Monte Carlo runs.
- `round4_monte_carlo.py`
  Internal Monte Carlo runner used by `round4_backtester.py mc`.

## One-time setup

From the repo root:

```bash
cd backtester
uv venv
uv sync
source .venv/bin/activate
uv pip install -e .
cd ..
```

After that, for normal use:

```bash
source backtester/.venv/bin/activate
```

## The 3 commands we should use most

### 1. Check exact public-day replay

```bash
python "ROUND_4/round4_backtester.py" exact /absolute/path/to/your_trader.py --match-trades worse
```

Use `worse` as the default because it is the most honest local fill mode for decision-making.

### 2. Check generalization

```bash
python "ROUND_4/round4_backtester.py" generalization /absolute/path/to/your_trader.py --with-fills
```

This is the most important command.

It shows:

- `day 1 / day 2 / day 3`
- public `mean`
- public `worst`
- public `std`
- optional fill gaps such as `all - worse` and `worse - none`

If a trader has a flashy mean but a weak worst day or huge fill dependence, we should usually not trust it.

### 3. Run Monte Carlo robustness

```bash
python "ROUND_4/round4_backtester.py" mc /absolute/path/to/your_trader.py --sessions 100 --sample-sessions 10
```

This writes a normal MC bundle plus our Round 4-specific dashboard into `ROUND_4/results/...`

The most useful output files are:

- `dashboard.json`
- `dashboard.html`
- `round4_generalization_dashboard.json`
- `round4_generalization_dashboard.html`
- `session_summary.csv`
- `run_summary.csv`

## Other useful commands

### Fill sensitivity

```bash
python "ROUND_4/round4_backtester.py" fills /absolute/path/to/your_trader.py
```

This runs:

- `all`
- `worse`
- `none`

We should prefer traders whose ranking does not collapse when moving from `all` to `worse`, and especially not from `worse` to `none`.

### Counterparty analysis

```bash
python "ROUND_4/round4_backtester.py" counterparty
```

Or for a smaller slice:

```bash
python "ROUND_4/round4_backtester.py" counterparty --symbols HYDROGEL_PACK,VELVETFRUIT_EXTRACT,VEV_4000
```

This summarizes markouts, pair flow, and which `Mark xx` participants appear more informative in the public data.

### Compare with an official submission log

```bash
python "ROUND_4/round4_backtester.py" compare-official /absolute/path/to/your_trader.py /absolute/path/to/submission.log --timeline official
```

If you want a simple HTML summary for the local and official logs:

```bash
python "ROUND_4/round4_backtester.py" compare-official /absolute/path/to/your_trader.py /absolute/path/to/submission.log --timeline official --dashboard
```

## Recommended workflow

When iterating on a trader:

1. Run `generalization` first.
2. If it looks promising, run `fills`.
3. If the public days are stable enough, run `mc`.
4. Only then compare variants against each other.

That order matters because our Round 3 mistake was over-trusting optimistic public replay improvements that did not hold up well enough.

## Notes on the Monte Carlo design

The MC perturbation is intentionally structure-aware for this Round 4:

- `HYDROGEL_PACK` gets its own smooth offset process.
- `VELVETFRUIT_EXTRACT` gets its own smooth offset process.
- `VEV_*` vouchers are not perturbed independently like unrelated assets.
- Voucher offsets are tied back to the `VELVETFRUIT_EXTRACT` move with a small smile-style component.

That is important because independent perturbations for the voucher chain make the local robustness picture much less realistic.

## Output location

All generated files are written under:

```text
ROUND_4/results/
```

## Quick smoke-test example

```bash
source backtester/.venv/bin/activate
python "ROUND_4/round4_backtester.py" generalization "/absolute/path/to/your_trader.py"
python "ROUND_4/round4_backtester.py" mc "/absolute/path/to/your_trader.py" --sessions 20 --sample-sessions 5
```

If both commands succeed, your local setup is ready.
