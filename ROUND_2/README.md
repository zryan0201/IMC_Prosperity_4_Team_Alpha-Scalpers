# Round 2 — access bid and ASH inventory research

Start with [`Round2_final_v2.py`](Round2_final_v2.py), the most recent explicitly named local final alias. It differs from `Round2_v41.py` only in the market-access bid: **1,702** instead of **2,000**. [`Round2_final_v1.py`](Round2_final_v1.py) preserves a different ASH execution branch. Filenames and source comparisons identify these selections; an official upload is not independently established here.

The strategy continues the ASH/PEPPER framework from Round 1. This round's additional research concentrates on inventory occupancy, deep-value ASH buys, rich-level exits, one-sided book distortions, and the trade-off between more fills and preserving inventory capacity.

## Research worth reading

- [`ash_behavior_notes.md`](ash_behavior_notes.md): templated books, transient missing-side states, slow-moving center, and reversion around extreme prints.
- `ash_behavior_scan.py`, `ash_quote_placement_audit.py`, `ash_bucket_optimizer.py`: book and quote diagnostics.
- `ash_occupancy_debugger.py`, `ash_marginal_inventory_analysis.py`, `ash_top_to_dip_analysis.py`: inventory usage and opportunity cost.
- [`results/`](results/): compact version-comparison scorecards. Raw execution logs remain outside the public archive.
- `Round2_v*.py`, `trader_ash_*.py`: retained experiment branches.

Some diagnostic scripts require original private submission logs or the earlier local Monte Carlo checkout; they are preserved research tools, and are not all standalone entry points. Public-data-only scripts use the included Round 1 dataset. The standalone replay below is the supported entry point for the selected strategy.

## Replay the cash strategy

After installing the [shared backtester](../imc-prosperity-backtester/), run from the repository root:

```bash
python -m prosperitybt ROUND_2/Round2_final_v2.py 1 \
  --season prosperity4 \
  --config imc-prosperity-backtester/configs/prosperity4.round1.json \
  --data "ROUND_1/ROUND1 Data Set" --no-out --no-progress
```

This evaluates the cash-trading logic on the included public days. It does not reproduce the access-bidding stage or a competition leaderboard result.
