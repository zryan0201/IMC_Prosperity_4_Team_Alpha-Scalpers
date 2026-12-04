# Day-2 factor ablation on the walk-forward model (2026-04-25)

## Baselines
- Full walk-forward model: total `27339.0`, Hydro `16746.0`, VE `8414.0`, VEV_4000 `2179.0`
- Current G1: total `27068.0`, Hydro `16746.0`, VE `8674.0`, VEV_4000 `1648.0`

## Ablation results (sorted by damage vs full walk-forward)
- `no_option_fair_residual`: total `26776.0` (vs full `-563`), Hydro `16746.0` (+0), VE `9014.0` (+600), VEV_4000 `1016.0` (-1163)
  - Treat VEV_4000 market mid as fair, removing the model fair residual from the option leg.
- `ve_state_off`: total `27142.0` (vs full `-197`), Hydro `16746.0` (+0), VE `8304.0` (-110), VEV_4000 `2091.0` (-88)
  - Zero all VE state weights so the model stays effectively mixed / scoreless.
- `no_ve_micro_dev`: total `27248.0` (vs full `-91`), Hydro `16746.0` (+0), VE `8426.0` (+12), VEV_4000 `2075.0` (-104)
  - Remove VE microprice deviation from the VE state score.
- `no_bias_memory`: total `27309.0` (vs full `-30`), Hydro `16746.0` (+0), VE `8414.0` (+0), VEV_4000 `2149.0` (-30)
  - Disable adaptive VEV_4000 bias memory and use raw Black-Scholes fair only.
- `no_iv_strip`: total `27334.0` (vs full `-5`), Hydro `16746.0` (+0), VE `8409.0` (-5), VEV_4000 `2179.0` (+0)
  - Disable dynamic strip-implied vol sensing; fall back to static sigma only.
- `no_ve_imbalance_l1`: total `27360.0` (vs full `+21`), Hydro `16746.0` (+0), VE `8586.0` (+172), VEV_4000 `2028.0` (-151)
  - Remove top-of-book imbalance from the VE state score.
- `no_ve_anchor_dev`: total `27396.0` (vs full `+57`), Hydro `16746.0` (+0), VE `8426.0` (+12), VEV_4000 `2224.0` (+45)
  - Remove VE anchor deviation from the VE state score.
- `no_option_state_edge`: total `27570.0` (vs full `+231`), Hydro `16746.0` (+0), VE `8638.0` (+224), VEV_4000 `2186.0` (+7)
  - Zero the VE-state / spread / TTE option edge lookup table.

## Reading rule
- If removing a piece hurts held-out day-2 pnl materially, that piece is probably carrying real signal.
- If removing a piece barely changes pnl, it is probably calibration / execution plumbing rather than core alpha.
