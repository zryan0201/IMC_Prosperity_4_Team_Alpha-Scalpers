# Final candidates (cleaned + low latency)

## What is in this folder
- `submission_final_20260425.py`: recommended final submit file.
- `submission_final_notes_20260425.md`: why the submit file was chosen.
- `stable_no_option_edge.py`: safest promotion candidate from reverse-split work.
- `research_micro_only.py`: simpler research candidate that keeps sigma-strip calibration.
- `low_latency_micro_core.py`: tradable low-latency candidate with the robust core only.
- `low_latency_micro_core_standalone.py`: single-file submission-ready version of the low-latency candidate.
- `reference_full_alltrain.py`: all-public-days fitted reference model for comparison only.
- `final_candidate_build_20260425.json`: machine-readable summary + sanity results.
- `submission_variant_search_20260425.{md,json}`: inventory-policy search over the low-latency core.

## Fit scope
- Fitted on all public days: `[0, 1, 2]`.
- This is for deployment engineering / pattern extraction, not OOS validation.

## Low-latency design choices
- remove `OPTION_STATE_EDGE` entirely
- remove strip implied-vol solve by setting `OPTION_STRIP = []` and using fixed `STATIC_SIGMA`
- keep only `HYDROGEL_PACK`, `VELVETFRUIT_EXTRACT`, `VEV_4000` in the active product list
- reduce VE state scoring to one normalized `micro_dev` feature
- skip VE trade-imbalance scanning in the hot path

## Hard limits / inventory is part of the strategy
- hard position limits remain first-class constraints:
  - `HYDROGEL_PACK`: `200`
  - `VELVETFRUIT_EXTRACT`: `200`
  - each option line (including `VEV_4000`): `300`
- these are not just exchange constraints; sizing, hedge intensity, late-session unwind, and quote aggressiveness should all be designed around them
- current code already respects the hard caps through `POSITION_LIMITS`
- current option targeting still uses softer internal controls like `OPTION4000_SOFT_CAP`, `DELTA_LIMIT`, and `VE_FILL_HEDGE_WEIGHT`; these are part of inventory policy, not separate from the strategy

## Sanity backtest (all public days, in-sample)
- `current_g1`: sum `106656`, mean `35552.00`, std `6790.31`, median runtime `6.8940s`
- `stable_no_option_edge`: sum `108143`, mean `36047.67`, std `6742.43`, median runtime `6.8853s`
- `research_micro_only`: sum `107927`, mean `35975.67`, std `6683.01`, median runtime `6.7055s`
- `low_latency_micro_core`: sum `107912`, mean `35970.67`, std `6675.94`, median runtime `5.2215s`

## Rough runtime effect
- `low_latency_micro_core` vs `stable_no_option_edge`: about `1.32x` faster on local exact-all-days runs.

## Recommendation
- Submit now: `submission_final_20260425.py`
- Backup / safer reference: `stable_no_option_edge.py`
- Keep as low-latency base candidate: `low_latency_micro_core.py`
- Keep as research comparison: `research_micro_only.py`

## Caveat
- Public-day results here are in-sample because the files were fitted on all available public data.
