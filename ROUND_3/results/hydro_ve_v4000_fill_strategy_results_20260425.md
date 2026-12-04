# Hydro + VE fill / V4000 long-asymmetric follow-up (2026-04-25)

## User request
- Fill Hydro and VE positions harder when the state really justifies it
- Make `VEV_4000` aggressively long when the signal is positive
- When `VEV_4000` signal is negative, buy less or not at all

## New variant
- `ROUND_3/trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py`

## What changed
### Hydro
- stronger state-conditioned target cap in strong broad-carry regimes
- added explicit state-conditioned cross-toward-target logic
- larger passive size and stronger same-side fill when confidence/persistence is high

### VE
- stronger target coefficient/cap in non-mixed states
- partial rather than full hedge absorption of `VEV_4000` delta
- larger cross step / passive size when VE state is strong enough to justify filling

### VEV_4000
- switched from near-zero inventory MM behavior to asymmetric long-inventory logic
- positive signal -> large positive target, with explicit cross-to-target
- negative signal -> no new buys
- day-2 local replay check: `VEV_4000` position never went negative (`min=0`, `max=33`)

## Exact all-days
Baseline `trader_veopt_hydro_model_e2_regime23push.py`:
- mean: `32,009.00`
- per-day: `[31,089, 39,508, 25,430]`

New `g1_fill_ve_hydro_long4000`:
- mean: `35,552.00`
- per-day: `[35,898, 43,690, 27,068]`

Difference:
- mean: `+3,543.00`
- day 0: `+4,809`
- day 1: `+4,182`
- day 2: `+1,638`

## MC (40 sessions)
Baseline E2:
- mean: `33,992.00`
- std: `5,256.80`
- p05: `26,128.38`
- p95: `41,171.48`

New G1:
- mean: `40,656.45`
- std: `6,047.30`
- p05: `29,600.60`
- p95: `46,036.42`

Difference:
- mean: `+6,664.45`
- p05: `+3,472.23`
- p95: `+4,864.95`

## Product contribution shift in MC
Baseline E2:
- Hydro: `17,236.13`
- VE: `15,120.36`
- VEV_4000: `1,635.51`

New G1:
- Hydro: `22,400.28`
- VE: `15,587.71`
- VEV_4000: `2,668.46`

Interpretation:
- the biggest gain came from Hydro filling better
- VE improved modestly
- `VEV_4000` improved materially and remained a pure long-expression leg

## Day-2 official-style local replay check (same day token as 439290)
Baseline E2 local final:
- `3,409.0`
- by product: Hydro `1,053`, VE `2,271`, VEV_4000 `85`

New G1 local final:
- `4,337.0`
- by product: Hydro `1,845`, VE `2,321`, VEV_4000 `171`

Difference:
- local final: `+928.0`
- Hydro: `+792`
- VE: `+50`
- VEV_4000: `+86`

## Bottom line
This direction worked cleanly.
- Hydro + VE fill logic got more aggressive without blindly maxing at all times
- `VEV_4000` became a one-sided long expression leg, not a symmetric near-flat MM leg
- exact improved on all 3 public days
- MC improved strongly, including p05
