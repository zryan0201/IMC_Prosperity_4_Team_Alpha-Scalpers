# Round 1 — anchor, trend, and execution

The preserved final alias is [`Round1_final.py`](Round1_final.py). It combines ASH execution and PEPPER entry/carry ideas, with product limits of 80. The filename identifies the local final selection; this archive does not independently prove which file was uploaded to the competition.

`ASH_COATED_OSMIUM` uses a 10,000 fair-value anchor, book-shape signals, inventory-aware quoting, and selective aggressive execution. `INTARIAN_PEPPER_ROOT` uses a rising fair-value path, residual reversion, and flow-aware inventory decisions. [`Best_Round1_trader.py`](Best_Round1_trader.py) is an earlier reference. Existing teammate files `lh_r1_v3.py` and `lh_r1_v4.py` remain available.

## Explore the evidence

- [`round1_eda.ipynb`](round1_eda.ipynb): reproducible source notebook covering prices, fitted fairs, imbalance, queue changes, residuals, and trade behavior. Outputs are removed to keep the repository readable.
- [`ROUND1 Data Set/`](ROUND1%20Data%20Set/): the three original public price/trade days.
- `round1_*_plots.png`: selected visual research outputs.
- [`historical_repository/`](historical_repository/): prior repository notebook contribution, preserved separately.

The EDA identifies candidate signals; correlations and markouts alone do not establish achievable PnL. The backtest fill assumptions and inventory path affect the result.

## Replay

After installing the [shared backtester](../imc-prosperity-backtester/), run from the repository root:

```bash
python -m prosperitybt ROUND_1/Round1_final.py 1 \
  --season prosperity4 \
  --config imc-prosperity-backtester/configs/prosperity4.round1.json \
  --data "ROUND_1/ROUND1 Data Set" --no-out --no-progress
```

Open the notebook with the working directory set to `ROUND_1`, or from the repository root. See the [research journey](../docs/RESEARCH_JOURNEY.md) for the progression across rounds.
