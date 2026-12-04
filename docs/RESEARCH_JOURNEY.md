# Research journey

This repository preserves the working process behind the local final solutions: exploratory data analysis, strategy revisions, execution diagnostics, replay engines, Monte Carlo perturbations, and validation reports. The strongest recurring lesson was to promote ideas only after accounting for spread, fill probability, inventory capacity, and a consistent evaluation horizon.

The archive does not contain a verified final competition ranking or a complete official upload ledger. File aliases and saved reports establish what was selected locally; they do not establish every official submission. Published strategy code preserves the original logic. Infrastructure and research paths were made portable, notebook outputs were stripped, and private local paths were normalized. The [source manifest](ROUND_SOURCE_MANIFEST.json) records original and publication hashes for curated files; a few subsequent portability edits are documented in repository history.

## Canonical strategy map

| Round | Local final / starting point | Evidence and alternatives |
|---|---|---|
| Tutorial | [`trader_round0_two_products.py`](../TUTORIAL_ROUND_1/trader_round0_two_products.py) | Earlier two-product implementation; teammate `lh_r0.py` retained. |
| 1 | [`Round1_final.py`](../ROUND_1/Round1_final.py) | Explicit final filename and source comment combining ASH execution with PEPPER carry/entry. `Best_Round1_trader.py` and teammate variants remain. |
| 2 | [`Round2_final_v2.py`](../ROUND_2/Round2_final_v2.py) | Latest explicitly named local final; same trading logic as v41, with access bid changed from 2,000 to 1,702. v1 is a separate branch. |
| 3 | [`r3_trader_final.py`](../ROUND_3/r3_trader_final.py) | Byte-identical to `trader.py` and `_tmp_468580_ve_10_60.py`. The independent model branch has [`model/final/submission_final_20260425.py`](../ROUND_3/model/final/submission_final_20260425.py). |
| 4 | [`round4_final.py`](../ROUND_4/round4_final.py) | Byte-identical to v50. `round4_final_v1.py` preserves the prior final branch. |
| 5 | [`round5_final_submit.py`](../ROUND_5/round5_final_submit.py) | Byte-identical to v48 ultra-safe. `round5_final_safe.py` equals v35 stacked passive liquidity; v49–v51 remain alternate experiments. |

**Round 3 naming trap:** top-level `trader_final.py` now equals the old `trader_v2.py`. The historical `round3_final_rulebook_20260425.md` describes an earlier intended v11e selection and should be read as a dated process record. The later `r3_trader_final.py` alias and the model branch are preserved separately.

## Tutorial and Round 1: turn descriptive EDA into executable decisions

The tutorial established data loading, spread diagnostics, imbalance, and microprice. [Round 1 EDA](../ROUND_1/round1_eda.ipynb) then separated a stable ASH anchor near 10,000 from PEPPER's rising intraday fair path. Later diagnostics examined residuals, second-level book shape, changes in queue pressure, frozen-book states, and conditional trade flow.

The useful design distinction was product-specific execution: anchored ASH quotes and inventory recycling versus PEPPER residual/flow confirmation and adverse-selection control. The final source combines execution and carry ideas instead of treating all predictive features as independent taker signals.

## Round 2: inventory capacity has an opportunity cost

The [ASH behavior notes](../ROUND_2/ash_behavior_notes.md) identified templated book states and transient missing-side distortions. A bid-only snapshot could be a consumed ask rather than a lasting bullish regime. Deep cheap buys and rich exits were valuable, but an already full inventory could prevent participation.

The occupancy, marginal-inventory, top-to-dip, and quote-placement tools explain why the research moved beyond total PnL toward where capacity was spent. The final aliases also preserve the access-bid decision separately from the cash strategy.

## Round 3: spread checks, hedge budgets, and cleaner validation

The [opportunity report](../ROUND_3/strategy_opportunity_research/strategy_opportunity_summary.md) estimated cash directional gross effects far below half-spread. Passive spread capture was the more plausible executable pool. Its best-quote markouts were hypothetical diagnostics, not guaranteed fills.

The work then focused on HYDRO inventory carry, restrained VE market making, and `VEV_4000` option quoting. A voucher limit of 300 did not imply 300 lots could be neutrally hedged: the 200-lot VE limit was often the scarce resource. [Inventory-policy notes](../ROUND_3/model/final/submission_final_notes_20260425.md) show how soft caps and a delta buffer became part of the strategy.

The [model snapshot](../ROUND_3/model/README.md) preserves parameter fitting and factor ablation. Initial day-0/1 → day-2 results were followed by [reverse splits](../ROUND_3/model/leave_one_day_out_simplealpha_20260425.md). The day-2 winner did not remain strongest on the cleaner reverse tests, and the report explicitly notes that day 2 stopped being pristine out-of-sample after candidate selection. [Reverse-split takeaways](../ROUND_3/model/reverse_split_takeaways_20260425.md) favor removing option-state edge while keeping more aggressive simplifications as research candidates.

The model final's reported 108,186 total is an **all-public-days, in-sample** sanity result. It is not an official competition score or a result for every later top-level final alias.

## Round 4: participant information and coordinated option risk

The [Round 4 notebook](../ROUND_4/round4_data_eda.ipynb) covers price structure, participant labels, cross-product links, execution, and regimes. The strategy layers participant-flow features onto cash fairs, utility-based inventory targets, and coordinated option attack/hedge sleeves.

The replay toolkit adds scorecards, perturbation tests, generalization analysis, and local/official attribution. A retained historical comparison records 31,595.08 official PnL versus 30,745.00 locally for submission 532533. Files with a final alias were revised during this process, so the saved comparison is a calibration snapshot rather than a verified result for the current final source.

## Round 5: correct the clock before refining the signals

The [Round 5 engine notes](../ROUND_5/ROUND5_BACKTESTER.md) document the mismatch between 10,000 public raw snapshots and 1,000 official decision timestamps. The local `official` preset resamples the clock, delays interval trade visibility, and models prior-step passive orders with queue/participation assumptions. That preset remains an approximation of the official exchange.

The [detailed EDA](../ROUND_5/round5_detailed_eda.ipynb) covers data quality, product groups, trade routes, behavior patterns, handoffs, event studies, and structure discovery. [Behavior feasibility](../ROUND_5/behavior_signal_strategy_sheet.md) applies crossing costs and next-tick reaction, exposing decay that same-tick analysis hid. Behavior IDs describe inferred patterns in the tape, not proven bot identities.

The final strategy uses relation-based residuals, regime filters, tiered product sizing, group caps, and conservative execution. The many product-role documents are successive research snapshots; the final Python settings determine what is actually enabled.

The [early v3 official comparison](../ROUND_5/round5_v3_553229_breakdown.md) records a sizable gap: 1,552.97 official PnL against 3,616.00 replay. The [v15 execution-gap diagnostic](../ROUND_5/results/execution_gap_round5_v15_official_official_days_2_3_4_all_summary.md) further shows why missed fills should not automatically be forced: many had negative subsequent signed moves. Those reports are evidence about execution uncertainty, not final-strategy leaderboard results.

## What is retained and what stays local

- All top-level Python strategy variants and tooling from the five round folders, including temporary ablations whose filenames preserve the search history.
- Original public price/trade CSVs needed for the supported replays.
- Source-only EDA notebooks, selected plots, compact reports/tables, model parameters, and supporting model modules.
- Existing teammate contributions and prior repository variants. Where a newer local file replaced a different remote file, the previous contribution is retained under that round's `historical_repository/` directory.

Generated multi-gigabyte run directories, raw submission logs, virtual environments, caches, and an unrelated brokerage report were not imported. Some historical scripts still require locally supplied official logs or an earlier research environment. Supported reproduction starts with the per-round READMEs and the shared backtester documentation.

## How to read a result

Always identify the exact strategy snapshot, public day, timeline, fill policy, perturbation seed/session count, and whether the parameters were selected on those same observations. Public replay, Monte Carlo robustness, a historical official-log comparison, and final competition performance answer different questions. This archive preserves enough evidence to inspect those distinctions instead of presenting one inflated aggregate score.
