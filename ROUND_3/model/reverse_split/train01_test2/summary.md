# Split train01_test2

- Train days: `[0, 1]`
- Test day: `2`

## Results
- `simplealpha_pruned_state`: total `27989.0` (vs full `+650`, vs no-opt-edge `+419`, vs G1 `+921`); Hydro `16746.0`, VE `8829.0`, VEV_4000 `2414.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and prune VE state by removing imbalance_l1 and anchor_dev.
- `simplealpha_micro_only`: total `27969.0` (vs full `+630`, vs no-opt-edge `+399`, vs G1 `+901`); Hydro `16746.0`, VE `8731.0`, VEV_4000 `2492.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and use micro_dev as the only VE state factor.
- `simplealpha_optionfair_only`: total `27824.0` (vs full `+485`, vs no-opt-edge `+254`, vs G1 `+756`); Hydro `16746.0`, VE `8591.0`, VEV_4000 `2487.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and switch off VE state scoring entirely.
- `no_option_state_edge`: total `27570.0` (vs full `+231`, vs no-opt-edge `+0`, vs G1 `+502`); Hydro `16746.0`, VE `8638.0`, VEV_4000 `2186.0`
  - Split-specific full walk-forward with option-state-edge removed.
- `full_walkforward`: total `27339.0` (vs full `+0`, vs no-opt-edge `-231`, vs G1 `+271`); Hydro `16746.0`, VE `8414.0`, VEV_4000 `2179.0`
  - Split-specific full walk-forward refit.
- `current_g1`: total `27068.0` (vs full `-271`, vs no-opt-edge `-502`, vs G1 `+0`); Hydro `16746.0`, VE `8674.0`, VEV_4000 `1648.0`
  - Original G1 without split-specific refit.
