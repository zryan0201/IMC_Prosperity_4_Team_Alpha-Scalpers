# Round 3 — cash, options, and validation

[`r3_trader_final.py`](r3_trader_final.py) is the latest local final alias in this archive. It is byte-identical to [`trader.py`](trader.py) and `_tmp_468580_ve_10_60.py`. It trades HYDRO, VE, and `VEV_4000`, with cash limits of 200 and an option limit of 300, while retaining many disabled experimental option settings. Its filename is evidence of local selection, not proof of an official upload.

There is a separate, documented model-research final: [`model/final/submission_final_20260425.py`](model/final/submission_final_20260425.py). Keep these branches distinct. The older top-level `trader_final.py` currently equals `trader_v2.py`; a historical rulebook describing it as v11e became stale. Use this README and the [canonical strategy map](../docs/RESEARCH_JOURNEY.md#canonical-strategy-map) to navigate current files.

## What the research established

Public-data diagnostics found that naive cash directional signals were too small to cover half-spread. Passive spread capture, inventory recycling, and option hedge capacity became the focus. `VEV_4000` stood out in passive markout research, while the 200-lot underlying limit constrained practical option hedging before the 300-lot voucher limit did.

- [`strategy_opportunity_research/`](strategy_opportunity_research/): spread-cost sanity checks and passive markouts.
- [`factor_research_public/`](factor_research_public/): predictive-factor and passive-markout tables.
- [`model/`](model/): train/test parameter fitting, ablations, reverse splits, and all supporting trader dependencies.
- [`model/reverse_split_takeaways_20260425.md`](model/reverse_split_takeaways_20260425.md): a day-2 winner failed cleaner reverse validation. Removing option-state edge was more robust than the larger simplification.
- [`model/final/`](model/final/): low-latency source, standalone submission candidate, inventory-policy search, and fit-scope caveats. All-public-day final fitting is explicitly in-sample.
- [`ROUND3_STRATEGY_RESET.md`](ROUND3_STRATEGY_RESET.md): the historical public-data-only reset and explainable baseline.
- [`flip_unwind_research/`](flip_unwind_research/): exploratory official-log behavior work with small event counts.

The saved results are historical evidence under their original settings. They should not be relabeled as performance of every later file with a similar name.

## Replay and robustness

Install the [shared backtester](../imc-prosperity-backtester/) first. From the repository root:

```bash
python ROUND_3/round3_backtester.py exact ROUND_3/r3_trader_final.py --all-days
python ROUND_3/round3_backtester.py mc ROUND_3/r3_trader_final.py --sessions 20 --sample-sessions 2
python ROUND_3/round3_backtester.py scorecard \
  ROUND_3/r3_trader_final.py ROUND_3/model/final/submission_final_20260425.py
```

The `final` timeline uses the longer public data; `--timeline official` truncates to timestamp 99,900 for submission-log calibration. These horizons are different experiments. The default trade-matching setting is `worse`. [`ROUND3_BACKTESTING.md`](ROUND3_BACKTESTING.md) retains the broader command reference.

## Historical performance evidence

The [`model/final/submission_final_notes_20260425.md`](model/final/submission_final_notes_20260425.md) snapshot reports a **108,186** total over public days 0–2, explicitly **in-sample**. The model's [reverse-split report](model/leave_one_day_out_simplealpha_20260425.md) explains why day 2 was no longer pristine out-of-sample after candidate selection. Neither number is a final competition score.
