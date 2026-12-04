# G1 walk-forward day0-1 -> day2 parameter fit (2026-04-25)

- Train days: `[0, 1]`
- Test day: `2`
- Generated trader: `ROUND_3/model/trader_veopt_hydro_model_g1_walkforward_day01.py`

## Learned parameters
- STATIC_SIGMA: `0.241542`
- STRIKE_SIGMA_OFFSET: `{5200: 0.0, 5300: 0.0006589737398545181, 5400: -0.013789392616526647}`
- VE_STATE_THRESH_UP / DOWN: `0.039999` / `-0.045972`
- HYDRO_MODEL_SCALE: `{'imbalance_l1': 0.05828254396287735, 'micro_dev': 0.23208065148557258, 'anchor_dev': 32.06755371150098, 'imbalance_l3': 0.016523071909047803}`

## Train sample sizes
- VE rows with target: `19990`
- Hydro rows: `20000`
- Option edge rows: `19980`

## VE state counts on train
- mixed: `6796`
- strong_up: `6597`
- strong_down: `6597`
