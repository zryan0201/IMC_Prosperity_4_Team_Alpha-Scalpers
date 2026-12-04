# simplealpha_optionfair_only sanity check (2026-04-25)

## Variant
- `ROUND_3/model/simplealpha/simplealpha_optionfair_only.py`

## Day-2 exact
- total: `28,070`
- Hydro: `16,746`
- VE: `8,572`
- VEV_4000: `2,751`

## Exact all-days sanity
### simplealpha_optionfair_only
- mean: `36,164.67`
- std: `6,790.60`
- p05: `28,836.70`
- p95: `43,792.00`

### Current G1
- mean: `35,552.00`
- std: `6,790.31`
- p05: `27,951.00`
- p95: `42,910.80`

Difference vs current G1:
- mean: `+612.67`
- std: `+0.29`
- p05: `+885.70`
- p95: `+881.20`

### No-option-state-edge ablation baseline
- mean: `35,984.00`
- std: `6,848.06`
- p05: `28,416.80`
- p95: `43,513.40`

Difference vs no-option-state-edge:
- mean: `+180.67`
- std: `-57.46`
- p05: `+419.90`
- p95: `+278.60`

## Caveat
This is only a sanity check.
- days 0-1 are train
- day 2 was already inspected during ablation/model selection

So these numbers are useful for internal ranking, but not pristine out-of-sample proof.
