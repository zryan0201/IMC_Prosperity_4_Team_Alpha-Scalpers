# Simplified alpha variants on day 2 (2026-04-25)

## Baselines
- Full walk-forward: total `27339.0`, Hydro `16746.0`, VE `8414.0`, VEV_4000 `2179.0`
- No option-state-edge ablation: total `27570.0`, Hydro `16746.0`, VE `8638.0`, VEV_4000 `2186.0`
- Current G1: total `27068.0`, Hydro `16746.0`, VE `8674.0`, VEV_4000 `1648.0`

## Simplified variants (sorted by total pnl)
- `simplealpha_pruned_state`: total `27989.0` (vs full `+650`, vs no-opt-edge `+419`, vs G1 `+921`); Hydro `16746.0`, VE `8829.0`, VEV_4000 `2414.0`
  - Keep option fair residual, zero option state edge, and prune VE state by removing imbalance_l1 and anchor_dev.
  - train state counts: `{'strong_up': 6597, 'mixed': 6796, 'strong_down': 6597}`
- `simplealpha_micro_only`: total `27969.0` (vs full `+630`, vs no-opt-edge `+399`, vs G1 `+901`); Hydro `16746.0`, VE `8731.0`, VEV_4000 `2492.0`
  - Keep option fair residual, zero option state edge, and use micro_dev as the only VE state factor.
  - train state counts: `{'strong_up': 14084, 'mixed': 0, 'strong_down': 5906}`
- `simplealpha_optionfair_only`: total `27824.0` (vs full `+485`, vs no-opt-edge `+254`, vs G1 `+756`); Hydro `16746.0`, VE `8591.0`, VEV_4000 `2487.0`
  - Keep the VEV_4000 fair-residual core, zero option state edge, and switch off VE state scoring entirely.
  - train state counts: `{'strong_up': 0, 'mixed': 19990, 'strong_down': 0}`

## Caveat
- These variants were chosen after looking at day-2 ablations, so treat day-2 comparisons here as research guidance, not pristine OOS proof.
