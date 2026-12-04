# Round 4 — participant signals and option allocation

The final local alias [`round4_final.py`](round4_final.py) is byte-identical to `round4_v50.py`. [`round4_final_v1.py`](round4_final_v1.py) is an earlier final branch. The archive preserves filename-based selections without asserting an independently verified upload history.

The strategy combines VE cash market making, a smaller HYDRO sleeve, option fair-value signals, participant-flow features, and coordinated option targets. The 5000/5100 pair receives explicit attack/hedge treatment, with smaller 5200/5300/5400 sleeves and inventory penalties. Participant names such as `Mark 14` are the labels in the competition trade data, not identified real-world traders.

## Tools and evidence

- [`round4_backtester.py`](round4_backtester.py): latest exact replay, Monte Carlo, scorecard, generalization, counterparty analysis, and official-log comparison CLI.
- [`round4_monte_carlo.py`](round4_monte_carlo.py): prior repository Monte Carlo toolkit, retained.
- [`round4_data_eda.ipynb`](round4_data_eda.ipynb), [`round4_eda_utils.py`](round4_eda_utils.py), and [`build_round4_eda_notebook.py`](build_round4_eda_notebook.py): source-only notebook and reusable analysis.
- [`Data/`](Data/): original public days 1–3.
- [`results/`](results/): compact historical scorecards and one retained local/official comparison.
- [`historical_repository/round4_backtester.py`](historical_repository/round4_backtester.py): previous repository wrapper preserved when the newer local wrapper was added.

## Run

Install the [shared backtester](../imc-prosperity-backtester/) first. Run from the repository root:

```bash
python ROUND_4/round4_backtester.py exact ROUND_4/round4_final.py --all-days
python ROUND_4/round4_backtester.py mc ROUND_4/round4_final.py --sessions 20 --sample-sessions 2
python ROUND_4/round4_backtester.py counterparty --top 5
```

For direct submission-log calibration, use a log you supply locally:

```bash
python ROUND_4/round4_backtester.py compare-official \
  ROUND_4/round4_final.py /path/to/official.log --timeline official
```

Run the EDA notebook with `ROUND_4` as the working directory. Exact/MC default to the longer `final` horizon; official-log comparisons default to the shorter calibration window. Keep fill policy, timeline, strategy snapshot, and day fixed when comparing results.

The saved comparison with submission 532533 records official PnL **31,595.08** and local replay PnL **30,745.00** for a historical snapshot. Later parameter changes under the same final filename mean this is calibration evidence, not an asserted score for the current file.
