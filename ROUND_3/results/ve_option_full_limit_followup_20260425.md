# VE + voucher full-limit follow-up (2026-04-25)

## Request
Based on the `438575.log` / `439290.log` VE+option family, build a version that pushes legal max inventory harder:
- `VELVETFRUIT_EXTRACT`: 200
- vouchers: 300 each

## Shared max-limit variant created
- `ROUND_3/r3_trader_v13_full_limit.py`
- `ROUND_3/r3_trader_v13_compact_full_limit.py`

## Main changes
- set all voucher `POSITION_LIMITS` to `300`
- raise VE target expression / cap toward full `200`
- raise active voucher target caps to `300`
- relax option-vs-VE same-side shrink
- raise `DELTA_LIMIT` from `145` to `260`
- make `VEV_4000` directional instead of near-zero-target only
- reduce VE hedge absorption of option delta from full to partial (`0.35x`)

## Exact all-days
Baseline `r3_trader_v13.py`:
- mean: `56,770.67`

Full-limit variant:
- mean: `57,135.33`

Difference:
- `+364.67`

## Day-2 local replay (same local replay used in compare-official against both 438575 and 439290)
Baseline local final:
- `9,524.0`

Full-limit local final:
- `8,951.0`

Difference:
- `-573.0`

## Day-2 position usage vs baseline
Baseline local replay:
- VE max abs position: `200`
- VE mean abs position: `189.77`
- VEV_4000 max abs: `8`
- VEV_5300 max abs: `6`
- VEV_5400 max abs: `12`

Full-limit local replay:
- VE max abs position: `200`
- VE mean abs position: `189.80`
- VEV_4000 max abs: `6`
- VEV_5300 max abs: `108`
- VEV_5400 max abs: `51`

## Interpretation
- VE was already effectively using the full `200` in the v13 family.
- The real effect of the full-limit push was on vouchers, especially `VEV_5300` / `VEV_5400`.
- That extra voucher inventory clearly became much larger.
- But on day 2 it hurt local PnL materially:
  - baseline voucher PnL: `VEV_4000 +95`, `VEV_5300 -18`, `VEV_5400 -4`
  - full-limit voucher PnL: `VEV_4000 +134`, `VEV_5300 -559`, `VEV_5400 -80`

## Bottom line
Blindly pushing VE+voucher positions toward the legal max does **not** look clean.
- VE was already near-max.
- The incremental risk comes from larger voucher inventory.
- That bigger voucher expression improved all-days exact slightly, but it made the day-2 local replay worse.
