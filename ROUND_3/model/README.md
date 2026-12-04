# Round 3 model snapshot

This folder is the **canonical place** to review the current walk-forward model work.

## Files
- `train_g1_day01_to_day2.py`
  - fits the lightweight model parts on **day 0 + day 1**
- `trader_veopt_hydro_model_g1_walkforward_day01.py`
  - generated trader using those learned parameters
- `g1_walkforward_day01_params_20260425.json`
  - exact learned parameters
- `g1_walkforward_day01_train_test_20260425.md`
  - training summary
- `g1_walkforward_day01_test2_results_20260425.md`
  - held-out **day 2** test result
- `product_model_review_20260425.md`
  - broader per-product review

## Current alpha focus
The goal is to separate **true alpha factors** from execution/risk-control parameters.

### Most credible alpha candidates so far
1. **VE / Hydro top-of-book imbalance (`imbalance_l1`)**
2. **VE / Hydro microprice deviation (`micro_dev`)**
3. **VEV_4000 fair-value residual vs VE + strip-implied vol**
4. **VE state × option spread regime interaction**

### Important nuance
For **HYDRO** and **VE**, the factors are predictive, but after half-spread they do **not** justify naive directional crossing.
So their value is mainly in:
- quote skew
- selective fill
- inventory shaping

For **VEV_4000**, the strongest monetizable edge so far looks more real.
In the day0-1 -> day2 walk-forward test:
- current G1 day2: `27,068`
- walk-forward model day2: `27,339`
- difference: `+271`

That improvement came mostly from:
- `VEV_4000: +531`
- while `VE: -260`
- `HYDRO: 0`

## Working rule
If a factor only changes sizing / hedge / inventory but does not survive held-out testing, treat it as **execution plumbing**, not alpha.

The next clean step is factor ablation on the walk-forward setup:
- remove one factor at a time
- retest on day 2
- keep only what still improves held-out pnl
