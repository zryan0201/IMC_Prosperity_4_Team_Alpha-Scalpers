# Split train02_test1

- Train days: `[0, 2]`
- Test day: `1`

## Results
- `full_walkforward`: total `44078.0` (vs full `+0`, vs no-opt-edge `+16`, vs G1 `+388`); Hydro `25923.0`, VE `14714.0`, VEV_4000 `3442.0`
  - Split-specific full walk-forward refit.
- `no_option_state_edge`: total `44062.0` (vs full `-16`, vs no-opt-edge `+0`, vs G1 `+372`); Hydro `25923.0`, VE `14829.0`, VEV_4000 `3310.0`
  - Split-specific full walk-forward with option-state-edge removed.
- `simplealpha_micro_only`: total `43992.0` (vs full `-86`, vs no-opt-edge `-70`, vs G1 `+302`); Hydro `25923.0`, VE `14586.0`, VEV_4000 `3482.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and use micro_dev as the only VE state factor.
- `simplealpha_pruned_state`: total `43966.0` (vs full `-112`, vs no-opt-edge `-96`, vs G1 `+276`); Hydro `25923.0`, VE `14525.0`, VEV_4000 `3518.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and prune VE state by removing imbalance_l1 and anchor_dev.
- `current_g1`: total `43690.0` (vs full `-388`, vs no-opt-edge `-372`, vs G1 `+0`); Hydro `26260.0`, VE `14727.0`, VEV_4000 `2702.0`
  - Original G1 without split-specific refit.
- `simplealpha_optionfair_only`: total `43674.0` (vs full `-404`, vs no-opt-edge `-388`, vs G1 `-16`); Hydro `25923.0`, VE `14322.0`, VEV_4000 `3429.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and switch off VE state scoring entirely.
