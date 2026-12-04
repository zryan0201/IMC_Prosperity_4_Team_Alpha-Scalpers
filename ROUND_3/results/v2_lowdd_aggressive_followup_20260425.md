# v2 low-drawdown aggressive follow-up (2026-04-25)

## User intent
Keep the lower-drawdown feel of `trader_veopt_hydro_model_v2.py`, but stop being too conservative:
- scale Hydro / VE inventory harder when the model is aligned
- shrink faster when the signal weakens
- let `VEV_4000` behave like a true positive-expression leg instead of staying too close to flat

## New variant
- `ROUND_3/trader_veopt_hydro_model_v2a_fill_ve_hydro_long4000.py`

## Main structural changes
### Hydro
- add explicit `hydro_force_fill` state
- larger target cap in aligned states
- stronger same-side passive size
- explicit cross-toward-target when confidence / persistence is high

### VE
- partial instead of full hedge absorption of `VEV_4000` delta (`0.70x`)
- higher alpha target coefficient / cap in strong non-mixed states
- larger cross step and passive size when the VE state is strong enough to justify filling

### VEV_4000
- move from near-flat MM to asymmetric long-expression behavior
- positive signal -> target 50% to 100% of live cap
- negative signal -> stop adding buys
- late session -> taper target rather than force full size all the way to the close

## Exact all-days
Baseline `v2`:
- mean: `31,780.67`
- day 0: `31,089`
- day 1: `38,736`
- day 2: `25,517`

New `v2a_fill_ve_hydro_long4000`:
- mean: `35,475.67`
- day 0: `37,849`
- day 1: `40,954`
- day 2: `27,624`

Difference:
- mean: `+3,695.00`
- day 0: `+6,760`
- day 1: `+2,218`
- day 2: `+2,107`

## MC (40 sessions)
Baseline `v2`:
- mean: `33,753.05`
- std: `4,963.84`
- p05: `26,128.38`
- p50: `33,525.00`
- p95: `40,482.75`

New `v2a`:
- mean: `39,325.65`
- std: `7,139.11`
- p05: `29,166.12`
- p50: `37,904.50`
- p95: `50,401.98`

Difference:
- mean: `+5,572.60`
- std: `+2,175.28`
- p05: `+3,037.75`
- p95: `+9,919.22`

## Product contribution shift in MC
Baseline `v2` mean pnl:
- Hydro: `16,997.18`
- VE: `15,120.36`
- VEV_4000: `1,635.51`

New `v2a` mean pnl:
- Hydro: `21,439.00`
- VE: `15,333.98`
- VEV_4000: `2,552.68`

Difference:
- Hydro: `+4,441.83`
- VE: `+213.61`
- VEV_4000: `+917.16`

## Interpretation
This worked, but not for free.

What improved:
- Hydro is used much more effectively
- `VEV_4000` contributes materially more
- the left tail proxy (`p05`) also improved, so this is not just a reckless mean-up / tail-down change

What got riskier:
- MC std increased from `4,963.84` to `7,139.11`
- so this is still higher-return / higher-variance than plain `v2`

## Bottom line
If the goal is:
- keep the `v2` model logic
- but stop leaving too much PnL on the table because inventory is too timid

then `v2a_fill_ve_hydro_long4000` is a successful direction.

It is not the same risk profile as raw `v2`, but it is a controlled aggression upgrade rather than a blind max-limit hack.
