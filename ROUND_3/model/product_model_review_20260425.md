# Product model review (2026-04-25)

## Scope
Review the currently deployed Round 3 product models before further edits.

Main candidate reviewed:
- `ROUND_3/trader_veopt_hydro_model_g1_fill_ve_hydro_long4000.py`

Research sources used:
- `research_predictive_factors.py`
- `research_strategy_opportunities.py`
- `factor_research_public/predictive_factor_summary.md`
- `strategy_opportunity_research/strategy_opportunity_summary.md`

## Important caveat
We only have the 3 public Round 3 days locally.
So the current review is **not true out-of-sample hidden-day validation**.
It is mainly:
- public-data factor research
- leave-one-day-out directional sanity checks on factors
- exact replay / MC fit on the same public-data environment

That means the results are useful for ranking ideas, but should not be treated as fully clean OOS proof.

## Model inventory by product

### HYDROGEL_PACK
Deployed model type:
- rule-based market making engine
- lightweight state score from public-data microstructure
- inputs mainly: imbalance_l1, micro_dev, anchor_dev, imbalance_l3, short-term return persistence
- used mostly for quote skew, target sizing, and stronger fill in favorable regimes

Research verdict:
- predictive IC is real and sign-stable across all 3 days
- but direct crossing edge is negative after half-spread
- conclusion: good for MM skew / selective fill, not for pure directional crossing

Fit result in current G1:
- exact all-days mean: `20,305.33`
- MC mean: `22,400.28`
- share of G1 total pnl: ~`55-57%`

Vs baseline E2:
- exact: `+2,794.33` per day average
- MC: `+5,164.15`

Interpretation:
- Hydro is the main engine of the current improvement
- the fitted Hydro state is pulling its weight

### VELVETFRUIT_EXTRACT
Deployed model type:
- linear VE state score with thresholds -> `{strong_up, mixed, strong_down}`
- features: imbalance_l1, micro_dev, anchor_dev, imbalance_l3, continuation flag, ret_1/ret_5, trade_imbalance_5
- used for VE target sizing and to coordinate with option budget / hedge usage

Research verdict:
- predictive IC is also real and sign-stable across all 3 days
- but direct crossing edge is still negative after spread
- conclusion: VE should be used as a selective MM / hedge receiver, not as a pure directional cash predictor

Fit result in current G1:
- exact all-days mean: `12,770.33`
- MC mean: `15,587.71`
- share of G1 total pnl: ~`36-38%`

Vs baseline E2:
- exact: `-201.67` per day average
- MC: `+467.35`

Interpretation:
- VE is useful, but not the main source of the recent uplift
- its bigger role is coordination with vouchers rather than standalone alpha

### VEV_4000
Deployed model type:
- Black-Scholes fair from VE spot + strip-estimated base sigma
- strip currently uses `VEV_5200 / 5300 / 5400` to estimate base IV
- add lightweight bias memory and state-conditioned option desirability
- final execution is asymmetric: positive signal -> build long inventory, negative signal -> stop adding buys

Research verdict:
- raw directional factors exist but are not enough to justify naive crossing after spread
- the big edge in public data is wide-spread passive capture / inventory recycling
- VEV_4000 is the best monetizable option product in the public set

Fit result in current G1:
- exact all-days mean: `2,476.00`
- MC mean: `2,668.46`
- share of G1 total pnl: ~`7%`

Vs baseline E2:
- exact: `+949.67` per day average
- MC: `+1,032.95`

Interpretation:
- VEV_4000 is small in absolute pnl versus Hydro/VE, but it is the cleanest incremental add-on
- the long-asymmetric redesign clearly helped

### Other strikes (`4500/5000/5100/5200/5300/5400/5500/6000/6500`)
Current status in G1:
- no direct trading pnl contribution
- `5200/5300/5400` are used as IV sensors for the 4000 model
- the rest are effectively inactive in the current front-runner

Research verdict:
- some strikes have decent passive markout or structural simplicity
- but public evidence was not strong enough to justify promoting them into the current production branch

## Overall fit on the 3 public trading days
Current G1 exact all-days:
- total mean: `35,552.00`
- day 0: `35,898`
- day 1: `43,690`
- day 2: `27,068`

Current G1 MC (40 sessions):
- mean: `40,656.45`
- std: `6,047.30`
- p05: `29,600.60`
- p95: `46,036.42`

## Bottom line
If we review the product models one by one:
- **Hydro model**: strongest current contributor; definitely worth keeping
- **VE model**: useful, but more as state/hedge allocator than pure alpha engine
- **VEV_4000 model**: good incremental add-on; the asymmetric long expression is working
- **other strikes**: not yet proven enough for current deployable branch

## Recommendation before more edits
Do not make broad multi-product changes yet.
If we want cleaner evidence next, run a stricter walk-forward review:
- freeze a product model on 2 public days
- test on the held-out 1 day
- rotate all 3 folds

That would be a much cleaner answer than continuing to tune in-sample on the full 3-day set.
