# Simple alpha follow-up (2026-04-25)

## Day-2 exact
Baselines:
- Full walk-forward: `27,339`
- No option-state-edge: `27,570`
- Current G1: `27,068`

Simplified variants:
- `simplealpha_pruned_state.py`: `27,989`
- `simplealpha_micro_only.py`: `27,969`
- `simplealpha_optionfair_only.py`: `27,824`

## Exact all-days sanity
### simplealpha_pruned_state
- mean: `35,892.67`
- std: `6,626.02`
- p05: `28,738.60`
- p95: `43,332.10`

### simplealpha_micro_only
- mean: `35,973.67`
- std: `6,680.51`
- p05: `28,735.10`
- p95: `43,452.80`

### simplealpha_optionfair_only
- mean: `35,772.00`
- std: `6,610.66`
- p05: `28,589.90`
- p95: `43,156.40`

### Current G1
- mean: `35,552.00`
- std: `6,790.31`
- p05: `27,951.00`
- p95: `42,910.80`

## Working interpretation
- The core alpha still looks like `VEV_4000` fair residual.
- `OPTION_STATE_EDGE` should stay removed.
- A lighter VE state still helps a bit.
- Best held-out day-2 result: `simplealpha_pruned_state.py`
- Best all-days mean: `simplealpha_micro_only.py`
- Best balance of day-2 strength + lower volatility + better p05: `simplealpha_pruned_state.py`

## Caveat
Day 2 has now been used for ablation/model selection, so these are research rankings, not pristine OOS proof.
