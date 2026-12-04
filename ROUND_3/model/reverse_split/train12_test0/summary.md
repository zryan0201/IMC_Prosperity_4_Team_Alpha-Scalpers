# Split train12_test0

- Train days: `[1, 2]`
- Test day: `0`

## Results
- `current_g1`: total `35898.0` (vs full `+346`, vs no-opt-edge `+192`, vs G1 `+0`); Hydro `17910.0`, VE `14910.0`, VEV_4000 `3078.0`
  - Original G1 without split-specific refit.
- `no_option_state_edge`: total `35706.0` (vs full `+154`, vs no-opt-edge `+0`, vs G1 `-192`); Hydro `17838.0`, VE `14996.0`, VEV_4000 `2872.0`
  - Split-specific full walk-forward with option-state-edge removed.
- `simplealpha_micro_only`: total `35558.0` (vs full `+6`, vs no-opt-edge `-148`, vs G1 `-340`); Hydro `17838.0`, VE `15038.0`, VEV_4000 `2682.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and use micro_dev as the only VE state factor.
- `full_walkforward`: total `35552.0` (vs full `+0`, vs no-opt-edge `-154`, vs G1 `-346`); Hydro `17838.0`, VE `14606.0`, VEV_4000 `3108.0`
  - Split-specific full walk-forward refit.
- `simplealpha_optionfair_only`: total `35411.0` (vs full `-141`, vs no-opt-edge `-295`, vs G1 `-487`); Hydro `17838.0`, VE `14563.0`, VEV_4000 `3010.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and switch off VE state scoring entirely.
- `simplealpha_pruned_state`: total `35281.0` (vs full `-271`, vs no-opt-edge `-425`, vs G1 `-617`); Hydro `17838.0`, VE `14970.0`, VEV_4000 `2473.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and prune VE state by removing imbalance_l1 and anchor_dev.
