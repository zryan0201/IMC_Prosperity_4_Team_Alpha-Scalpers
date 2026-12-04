# G1 walk-forward train(day0-1) -> test(day2) results (2026-04-25)

## Goal
Refit the lightweight learned parts of the current G1 strategy on public days 0-1 only, then test on day 2.

## Files
- Base trader:
  - `ROUND_3/trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py`
- Training script:
  - `ROUND_3/train_g1_day01_to_day2.py`
- Generated walk-forward trader:
  - `ROUND_3/trader_veopt_hydro_model_g1_walkforward_day01.py`
- Learned parameter dump:
  - `ROUND_3/results/g1_walkforward_day01_params_20260425.json`
- Training note:
  - `ROUND_3/results/g1_walkforward_day01_train_test_20260425.md`

## What was retrained on days 0-1
- `STATIC_SIGMA`
- `STRIKE_SIGMA_OFFSET`
- `VE_STATE_WEIGHTS`
- `VE_STATE_SCALE`
- `VE_STATE_THRESH_UP / DOWN`
- `OPTION_STATE_EDGE`
- `HYDRO_MODEL_SCALE`

Execution/risk rules were left unchanged from G1.

## Important caveat
Train days 0-1 only contain TTE buckets:
- `long(~8d)`
- `mid(~7d)`

They do **not** contain `short(~6d)`, which is the day-2 test regime.
So for the generated trader, the `short(~6d)` option-state edges were filled from the nearest no-leakage fallback (`mid(~7d)` estimates from day 1).

## Learned parameter snapshot
- `STATIC_SIGMA = 0.241542`
- `STRIKE_SIGMA_OFFSET = {5200: 0.0, 5300: 0.0006589737398545181, 5400: -0.013789392616526647}`
- `VE_STATE_THRESH_UP = 0.039999`
- `VE_STATE_THRESH_DOWN = -0.045972`
- `HYDRO_MODEL_SCALE = {'imbalance_l1': 0.05828254396287735, 'micro_dev': 0.23208065148557258, 'anchor_dev': 32.06755371150098, 'imbalance_l3': 0.016523071909047803}`

## Day-2 exact test
### Current G1 baseline
Command:
- `python3 round3_backtester.py exact 'ROUND_3/trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py' --day 3-2`

Result:
- total: `27,068`
- Hydro: `16,746`
- VE: `8,674`
- VEV_4000: `1,648`

### Walk-forward day0-1 trained variant
Command:
- `python3 round3_backtester.py exact 'ROUND_3/trader_veopt_hydro_model_g1_walkforward_day01.py' --day 3-2`

Result:
- total: `27,339`
- Hydro: `16,746`
- VE: `8,414`
- VEV_4000: `2,179`

### Difference vs current G1 on test day 2
- total: `+271`
- Hydro: `0`
- VE: `-260`
- VEV_4000: `+531`

Interpretation:
- the walk-forward retrain helped almost entirely through `VEV_4000`
- Hydro was unchanged
- VE cash pnl slipped a bit
- net result on the held-out day was still better than current G1

## Reference vs E2 on day 2
Current E2 day-2 exact:
- total: `25,430`
- Hydro: `14,939`
- VE: `9,394`
- VEV_4000: `1,097`

Walk-forward variant vs E2:
- total: `+1,909`
- Hydro: `+1,807`
- VE: `-980`
- VEV_4000: `+1,082`

## All-days sanity check (not the main metric)
Command:
- `python3 round3_backtester.py exact 'ROUND_3/trader_veopt_hydro_model_g1_walkforward_day01.py' --all-days`

Walk-forward all-days summary:
- mean: `35,552.33`
- std: `6,733.40`
- p05: `28,153.70`
- p95: `42,997.40`

Vs current G1 all-days:
- mean: `+0.33`
- std: `-56.91`
- p05: `+202.70`
- p95: `+86.60`

This all-days check is only a sanity check because days 0-1 are train, not test.

## Bottom line
This walk-forward refit did **not** collapse when we removed day-2 leakage.
On the actual held-out day 2 test, it was slightly better than the current G1:
- `27,339` vs `27,068` (`+271`, about `+1.0%`)

The gain came from a better `VEV_4000` leg, while VE cash gave back some pnl.
So the result is positive, but it is **not a huge upgrade**. It is a small, credible walk-forward improvement rather than a step-change.
