# G1 balanced tuning follow-up (2026-04-25)

## Baseline kept
- `ROUND_3/trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py`

## Tuned candidate tested
- `ROUND_3/trader_veopt_hydro_model_g1a_balanced.py`

## What changed in G1A
Goal: keep most of G1 upside while shaving unnecessary volatility.

Small-step changes:
- Hydro cross fill slightly reduced
- VE absorbs a bit more `VEV_4000` delta
- `VEV_4000` needs stronger positive signal before scaling into larger long inventory
- late-session `VEV_4000` target reduced further

## Exact all-days
Baseline G1:
- mean: `35,552.00`
- per-day: `[35,898, 43,690, 27,068]`

G1A balanced:
- mean: `35,412.67`
- per-day: `[35,517, 43,563, 27,158]`

Difference vs G1:
- mean: `-139.33`
- day 0: `-381`
- day 1: `-127`
- day 2: `+90`

## MC (40 sessions)
Baseline G1:
- mean: `40,656.45`
- std: `6,047.30`
- p05: `29,600.60`
- p95: `46,036.42`

G1A balanced:
- mean: `40,519.89`
- std: `6,060.21`
- p05: `29,387.80`
- p95: `45,967.30`

Difference vs G1:
- mean: `-136.56`
- std: `+12.91`
- p05: `-212.80`
- p95: `-69.12`

## Product impact in MC
Difference vs G1:
- Hydro: `+4.58`
- VE: `+11.23`
- VEV_4000: `-152.36`

## Conclusion
This tuning was **not** an upgrade.

Interpretation:
- the attempted volatility-control changes mostly just reduced `VEV_4000` expression
- they did **not** meaningfully reduce total variance
- they slightly hurt mean and p05

## Decision
Keep the original G1 as the current front-runner.

If tuning continues, the next experiment should avoid weakening `VEV_4000` expression and instead target Hydro regime-3 aggression more selectively.
