# Submission final notes (2026-04-25)

## Recommended submit file
- `ROUND_3/model/final/submission_final_20260425.py`

## Why this is the submit version
Base:
- low-latency micro-core
- no `OPTION_STATE_EDGE`
- no strip implied-vol solve
- only trade `HYDROGEL_PACK`, `VELVETFRUIT_EXTRACT`, `VEV_4000`
- VE state reduced to `micro_dev`

Inventory-policy hardening:
- hard caps remain:
  - Hydro `200`
  - VE `200`
  - option line `300`
- policy buffers chosen under those hard caps:
  - `OPTION4000_SOFT_CAP = 260`
  - `DELTA_LIMIT = 190`

Interpretation:
- option soft cap leaves `40` lots of headroom under the hard option cap
- delta budget leaves a small hedge/inventory buffer under the `200` cash limits
- this treats inventory policy as part of the alpha design, not as a wrapper after the fact

## Public-day sanity (in-sample)
### submission_final_20260425
- day 0: `35,730`
- day 1: `44,354`
- day 2: `28,102`
- sum: `108,186`
- mean: `36,062.00`
- std: `6,639.00`
- p05: `28,864.80`
- runtime: about `5.50s` on local exact all-days

### Comparison
- `stable_no_option_edge.py`: sum `108,143`, mean `36,047.67`, std `6,742.43`, p05 `28,686.10`
- `low_latency_micro_core.py`: sum `107,912`, mean `35,970.67`, std `6,675.94`, p05 `28,736.00`

## Final call
If you want one file to submit now, this is the one.
