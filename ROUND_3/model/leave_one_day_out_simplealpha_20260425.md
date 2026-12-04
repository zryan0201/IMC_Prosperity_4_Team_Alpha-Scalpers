# Leave-one-day-out simplealpha validation (2026-04-25)

## Method note
- The simplified candidates were proposed after inspecting day-2 ablations.
- So the cleaner robustness check is reverse split only: train 1+2 -> test 0 and train 0+2 -> test 1.
- The full three-split view is still useful, but day 2 is no longer pristine OOS.

## Split-by-split results
### train12_test0
- Train days: `[1, 2]`
- Test day: `0`
- `current_g1`: total `35898.0` (rank `1`, vs full `+346`, vs no-opt-edge `+192`, vs G1 `+0`); Hydro `17910.0`, VE `14910.0`, VEV_4000 `3078.0`
- `no_option_state_edge`: total `35706.0` (rank `2`, vs full `+154`, vs no-opt-edge `+0`, vs G1 `-192`); Hydro `17838.0`, VE `14996.0`, VEV_4000 `2872.0`
- `simplealpha_micro_only`: total `35558.0` (rank `3`, vs full `+6`, vs no-opt-edge `-148`, vs G1 `-340`); Hydro `17838.0`, VE `15038.0`, VEV_4000 `2682.0`
- `full_walkforward`: total `35552.0` (rank `4`, vs full `+0`, vs no-opt-edge `-154`, vs G1 `-346`); Hydro `17838.0`, VE `14606.0`, VEV_4000 `3108.0`
- `simplealpha_optionfair_only`: total `35411.0` (rank `5`, vs full `-141`, vs no-opt-edge `-295`, vs G1 `-487`); Hydro `17838.0`, VE `14563.0`, VEV_4000 `3010.0`
- `simplealpha_pruned_state`: total `35281.0` (rank `6`, vs full `-271`, vs no-opt-edge `-425`, vs G1 `-617`); Hydro `17838.0`, VE `14970.0`, VEV_4000 `2473.0`

### train02_test1
- Train days: `[0, 2]`
- Test day: `1`
- `full_walkforward`: total `44078.0` (rank `1`, vs full `+0`, vs no-opt-edge `+16`, vs G1 `+388`); Hydro `25923.0`, VE `14714.0`, VEV_4000 `3442.0`
- `no_option_state_edge`: total `44062.0` (rank `2`, vs full `-16`, vs no-opt-edge `+0`, vs G1 `+372`); Hydro `25923.0`, VE `14829.0`, VEV_4000 `3310.0`
- `simplealpha_micro_only`: total `43992.0` (rank `3`, vs full `-86`, vs no-opt-edge `-70`, vs G1 `+302`); Hydro `25923.0`, VE `14586.0`, VEV_4000 `3482.0`
- `simplealpha_pruned_state`: total `43966.0` (rank `4`, vs full `-112`, vs no-opt-edge `-96`, vs G1 `+276`); Hydro `25923.0`, VE `14525.0`, VEV_4000 `3518.0`
- `current_g1`: total `43690.0` (rank `5`, vs full `-388`, vs no-opt-edge `-372`, vs G1 `+0`); Hydro `26260.0`, VE `14727.0`, VEV_4000 `2702.0`
- `simplealpha_optionfair_only`: total `43674.0` (rank `6`, vs full `-404`, vs no-opt-edge `-388`, vs G1 `-16`); Hydro `25923.0`, VE `14322.0`, VEV_4000 `3429.0`

### train01_test2
- Train days: `[0, 1]`
- Test day: `2`
- `simplealpha_pruned_state`: total `27989.0` (rank `1`, vs full `+650`, vs no-opt-edge `+419`, vs G1 `+921`); Hydro `16746.0`, VE `8829.0`, VEV_4000 `2414.0`
- `simplealpha_micro_only`: total `27969.0` (rank `2`, vs full `+630`, vs no-opt-edge `+399`, vs G1 `+901`); Hydro `16746.0`, VE `8731.0`, VEV_4000 `2492.0`
- `simplealpha_optionfair_only`: total `27824.0` (rank `3`, vs full `+485`, vs no-opt-edge `+254`, vs G1 `+756`); Hydro `16746.0`, VE `8591.0`, VEV_4000 `2487.0`
- `no_option_state_edge`: total `27570.0` (rank `4`, vs full `+231`, vs no-opt-edge `+0`, vs G1 `+502`); Hydro `16746.0`, VE `8638.0`, VEV_4000 `2186.0`
- `full_walkforward`: total `27339.0` (rank `5`, vs full `+0`, vs no-opt-edge `-231`, vs G1 `+271`); Hydro `16746.0`, VE `8414.0`, VEV_4000 `2179.0`
- `current_g1`: total `27068.0` (rank `6`, vs full `-271`, vs no-opt-edge `-502`, vs G1 `+0`); Hydro `16746.0`, VE `8674.0`, VEV_4000 `1648.0`

## Aggregate ranking — reverse split only (test 0 & 1)
- `no_option_state_edge`: mean `39884.00`, sum `79768`, min `35706`, max `44062`, wins `0`/2
- `full_walkforward`: mean `39815.00`, sum `79630`, min `35552`, max `44078`, wins `1`/2
- `current_g1`: mean `39794.00`, sum `79588`, min `35898`, max `43690`, wins `1`/2
- `simplealpha_micro_only`: mean `39775.00`, sum `79550`, min `35558`, max `43992`, wins `0`/2
- `simplealpha_pruned_state`: mean `39623.50`, sum `79247`, min `35281`, max `43966`, wins `0`/2
- `simplealpha_optionfair_only`: mean `39542.50`, sum `79085`, min `35411`, max `43674`, wins `0`/2

## Aggregate ranking — all three held-out days
- `simplealpha_micro_only`: mean `35839.67`, sum `107519`, min `27969`, max `43992`, wins `0`/3
- `no_option_state_edge`: mean `35779.33`, sum `107338`, min `27570`, max `44062`, wins `0`/3
- `simplealpha_pruned_state`: mean `35745.33`, sum `107236`, min `27989`, max `43966`, wins `1`/3
- `full_walkforward`: mean `35656.33`, sum `106969`, min `27339`, max `44078`, wins `1`/3
- `simplealpha_optionfair_only`: mean `35636.33`, sum `106909`, min `27824`, max `43674`, wins `0`/3
- `current_g1`: mean `35552.00`, sum `106656`, min `27068`, max `43690`, wins `1`/3

