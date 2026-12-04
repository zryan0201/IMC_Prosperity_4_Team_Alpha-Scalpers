# Round 5 — relative value with execution-aware sizing

Start with [`round5_final_submit.py`](round5_final_submit.py). It is byte-identical to `round5_v48_blackholes_ultra_safe.py`. The conservative backup [`round5_final_safe.py`](round5_final_safe.py) equals `round5_v35_stacked_passive_liquidity.py`. `round5_v49_final_balanced.py`, v50, and v51 preserve alternate late experiments. Names identify local final aliases; an official final upload is not independently established by the archive.

The final-submit branch combines relation-based targets, regime filters, product tiers, group exposure caps, late-session risk reduction, passive sizing, and a tightly limited `GALAXY_SOUNDS_BLACK_HOLES` directional scout. It distinguishes structural mean reversion, large raw residuals, and passive range scouting. The exchange-style cap is 10 per product; lower internal caps apply to weaker sleeves.

## Replay

The Round 5 engine is standalone and uses only the Python standard library plus the included `datamodel.py`. From the repository root:

```bash
python ROUND_5/round5_backtester.py replay ROUND_5/round5_final_submit.py \
  --days 2 3 4 --timeline official --fill-model official

python ROUND_5/round5_backtester.py mc ROUND_5/round5_final_submit.py \
  --days 2 3 4 --timeline official --sessions 20

python ROUND_5/execution_gap_diagnostic.py ROUND_5/round5_final_submit.py \
  --days 2 3 4 --timeline official --fill-model official
```

`official` is the name of a local timeline/fill preset. It is **not** a guarantee of matching the official simulator. Public data has 10,000 raw timestamps; this preset keeps every tenth snapshot and rescales to 1,000 decisions. Tape from each intervening interval becomes visible at the next decision, and passive orders from the preceding step are matched using queue and participation assumptions. See [`ROUND5_BACKTESTER.md`](ROUND5_BACKTESTER.md) for strict/tape/official/MC modes and calibration.

## Research map

- [`round5_detailed_eda.ipynb`](round5_detailed_eda.ipynb): schema coverage, universe/group views, trade routes, behavioral labels, handoffs, event studies, and detected structures. Outputs are stripped from the 92 MB executed notebook; use `ROUND_5` as its working directory.
- [`round5_product_strategy_book.md`](round5_product_strategy_book.md), [`round5_product_decision_matrix.md`](round5_product_decision_matrix.md): product-role design and hypotheses.
- [`round5_regime_action_map.md`](round5_regime_action_map.md): later regime research.
- [`behavior_signal_strategy_sheet.md`](behavior_signal_strategy_sheet.md), [`handoff_strategy_rules.md`](handoff_strategy_rules.md): cost/latency feasibility and inferred tape patterns.
- [`round5_portfolio_edge_notes.md`](round5_portfolio_edge_notes.md): complementary sleeves, hedge paths, and false diversification.
- [`results/`](results/): compact replay/MC JSON, signal tables, regime tables, and execution-gap summaries. Large step-level logs are omitted.
- `build_*.py`, `behavior_signal_feasibility.py`, `execution_gap_diagnostic.py`: reproducible research tooling.

These documents reflect successive stages and may recommend different products. The final Python configuration determines actual activity. Static relation fits and data-mined behavior candidates were selected using the same small public dataset; treat them as research hypotheses.

## Execution lessons

The historical v3 comparison with official submission 553229 recorded **1,552.97** official PnL against **3,616.00** local replay. This is an early-strategy calibration example, not the final-submit result. The v15 execution-gap summary also found many nonfills with negative subsequent signed markout: increasing fill count indiscriminately could have made performance worse. See the [v3 breakdown](round5_v3_553229_breakdown.md) and [execution-gap summary](results/execution_gap_round5_v15_official_official_days_2_3_4_all_summary.md).
