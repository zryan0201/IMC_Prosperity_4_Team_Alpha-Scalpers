# Round 3 Final Rulebook

> Historical snapshot: this report describes a v11e selection at the time it was written. In the preserved source tree, `trader_final.py` now equals the older `trader_v2.py`. Use [the current Round 3 README](../README.md) for final aliases and model-branch distinctions. The numbers below remain evidence for the named historical experiments.

## Final selected trader
- file: `ROUND_3/trader_final.py`
- current source: `trader_v11e.py`
- selection rule: **exact + MC dual gate**
- upgrade path:
  - `v8b`: official-log attribution work -> generalized Hydro execution / inventory lessons
  - `v9b`: position-limit / hedge-capacity work -> better `VEV_4000` risk budget under the true `VE=200` bottleneck
  - `v11a`: Hydro MM follow-up -> stronger inventory carry / persistence inside passive MM
  - `v11e`: Hydro frontier follow-up -> a further small increase in Hydro base size, inventory band, and target capacity

## Validation snapshot
### Exact (uniform gate via `round3_backtester.py exact --all-days`)
- `trader_v2.py`
  - day 0: `31,036`
  - day 1: `36,935`
  - day 2: `24,928`
  - total: `92,899`
- `trader_v6a.py` (best VE-only tweak)
  - total: `92,919`
  - only `+20` vs baseline on exact
- `trader_v7_5200.py`: no executable `VEV_5200` contribution
- `trader_v7_5300.py`: no executable `VEV_5300` contribution
- `trader_v8a.py` (Hydro stronger skew / wider carry band)
  - total: `93,017`
- `trader_v8b.py` (Hydro stronger skew + mild generalized Hydro target inventory)
  - day 0: `31,354`
  - day 1: `37,819`
  - day 2: `25,278`
  - total: `94,451`
- `trader_v9b.py` (limit-aware `VEV_4000` sizing: larger base size / soft cap / delta budget)
  - day 0: `31,855`
  - day 1: `38,392`
  - day 2: `25,900`
  - total: `96,147`
- `trader_v10a.py` / `trader_v10b.py` (two-way allocator: give more to 4000, reserve for VE when VE signal strong)
  - exact totals: `95,638` / `95,676`
  - failed to beat `v9b`
- `trader_v10c.py` (asymmetric allocator: only add small extra 4000 budget in rare option-priority states)
  - exact total: `96,197`
  - only `+50` vs `v9b`, so MC decides promotion
- `trader_v11a.py` (Hydro stronger carry / inventory persistence)
  - day 0: `31,759`
  - day 1: `38,955`
  - day 2: `26,020`
  - total: `96,734`
- `trader_v11b.py` (same Hydro carry idea + stronger extreme-state wrong-side suppression)
  - exact total: `96,734`
  - no public exact advantage over `v11a`
- `trader_v11c.py` / `trader_v11d.py` / `trader_v11f.py` (local Hydro frontier points)
  - exact totals: `96,404` / `96,891` / `96,755`
- `trader_v11e.py` (best local Hydro frontier point)
  - day 0: `31,615`
  - day 1: `39,222`
  - day 2: `26,180`
  - total: `97,017`

### Monte Carlo gate
- `trader_v2.py`
  - mean total pnl: `33,657.16`
  - stdev: `4,480.43`
  - p05: `26,547.25`
  - p50: `33,612.0`
  - p95: `38,345.13`
- `trader_v8b.py`
  - mean total pnl: `34,296.72`
  - stdev: `4,922.96`
  - p05: `26,777.0`
  - p50: `33,886.0`
  - p95: `39,734.88`
- `trader_v9b.py`
  - mean total pnl: `34,581.34`
  - stdev: `4,901.78`
  - p05: `27,193.13`
  - p50: `33,964.5`
  - p95: `40,099.63`
- `trader_v10c.py`
  - mean total pnl: `34,571.44`
  - stdev: `4,876.32`
  - p05: `27,203.88`
  - p50: `34,020.5`
  - p95: `39,884.88`
  - verdict: **interesting allocator idea, but not enough to replace `v9b` because MC mean slipped slightly**
- `trader_v11a.py`
  - mean total pnl: `34,850.84`
  - stdev: `5,074.14`
  - p05: `27,414.63`
  - p50: `33,950.0`
  - p95: `40,649.88`
  - verdict: **promoted** — beats `v9b` on exact, MC mean, and MC p05
- `trader_v11e.py`
  - mean total pnl: `34,954.03`
  - stdev: `5,191.78`
  - p05: `27,511.63`
  - p50: `33,832.5`
  - p95: `41,075.63`
  - verdict: **promoted again** — beats `v11a` on exact, MC mean, and MC p05

## Final product-by-product decisions

## 1) `HYDROGEL_PACK`
### Final strategy shape
**Anchor-skew passive market making with stronger inventory carry / persistence**.

### Why
- passive spread capture is the main edge
- directional edge exists but is too small to pay taker cost
- strongest signal is `anchor_dev = mid - 10000`
- `micro_dev` works as confirmation / sizing, not as a standalone driver
- stronger official competitors appear to monetize Hydro mainly by carrying much larger inventory inside the MM loop, not by taking more directional trades

### Implementation guidance
- keep fair conservative
- mild pull toward `10000`
- skew quotes toward anchor-reversion-consistent side
- allow stronger skew only when anchor and micro agree
- allow a **meaningful but still controlled Hydro inventory target** derived from fair-vs-mid deviation
- let favored-side inventory persist longer before forcing symmetry back
- think of Hydro as passive MM with warehouse-risk tolerance, not as pure flat-book spread capture

### Do not do
- do not turn Hydro into a taker alpha strategy
- do not over-parameterize thresholds

## 2) `VELVETFRUIT_EXTRACT`
### Final strategy shape
**Cash-first restrained passive MM**.

### Why
- VE-only prototype tests showed baseline passive MM beat stronger micro/imbalance and option-fed variants
- VE has microstructure signal, but strong skew hurts fills / quote quality
- option residual should not strongly drive VE fair

### Implementation guidance
- stable fair centered on cash market
- only very mild micro / imbalance influence
- inventory and delta control matter more than aggressive signal response

### Do not do
- do not hard-skew VE on short-horizon signals
- do not feed option residual strongly back into VE

## 3) `VEV_4000`
### Final strategy shape
**Core passive option MM with limit-aware risk budget**.

### Why
- this is the only option with clear, robust executable edge
- public EDA showed the strongest markout and near-perfect win rate
- exact and MC both confirm it contributes real pnl in current implementation
- the real bottleneck is usually **`VE=200` hedge capacity**, not the voucher limit of `300`
- once we treated VE hedge budget as the scarce resource, `VEV_4000` capacity could be increased safely and profitably

### Implementation guidance
- quote around BS-style fair with conservative bias adjustment
- use delta pressure and inventory pressure to shape center
- keep it passive-first
- VE is the hedge / underlying reference, not a hard directional trigger
- explicitly think of `VEV_4000` size as consuming scarce **VE hedge budget**
- larger 4000 size is justified, but only so long as the combined VE + option delta stays controlled

### Do not do
- do not convert `VEV_4000` into a directional taker product
- do not overreact to microstate with large skew

## 4) `VEV_5200`
### Research verdict
**Interesting in EDA, not executable in final trader.**

### Why not included
- conditional EDA showed some passive edge under `micro_plus_resid`
- but simple exact feasibility tests produced no realized contribution
- current public data does not justify promoting it into the final main trader

### Status
- keep as future research candidate
- not part of `trader_final.py`

## 5) `VEV_5300`
### Research verdict
**Weak secondary candidate, not final-trader material.**

### Why not included
- residual-related edge exists but is small
- exact feasibility test showed no realized contribution

### Status
- excluded from final main trader

## 6) `VEV_5400+`
### Research verdict
**Low priority / mechanical edge only**.

### Why not included
- little evidence of meaningful incremental executable edge
- not worth complexity budget

## Position-limit / hedge-budget conclusion
- hard limits are:
  - `HYDROGEL_PACK`: `200`
  - `VELVETFRUIT_EXTRACT`: `200`
  - each voucher: `300`
- for `VEV_4000`, delta is effectively near `1`, so the practical neutral capacity is closer to **`200` options**, not `300`
- therefore the main option research problem is **budget allocation of VE hedge capacity**, not “how to use all voucher slots”
- this insight directly produced `v9b`, which improved both exact and MC versus `v8b`

## Hedge-budget allocator follow-up
- tested two-way allocator versions (`v10a`, `v10b`) that tried to reserve more VE space when VE cash alpha looked strong
- those versions lost to `v9b` on exact
- tested asymmetric allocator (`v10c`) that only gave extra 4000 budget in rare option-priority states
- `v10c` slightly improved exact but slightly worsened MC mean
- conclusion: **allocator logic may still have edge, but current evidence is not strong enough to replace the simpler `v9b` static budget**

## Hydro follow-up conclusion
- the biggest remaining Hydro edge came from **inventory carry / persistence**, not from stronger taker alpha
- official stronger Hydro strategies appear to warehouse much more inventory and hold it much longer
- a local Hydro frontier search still found additional gains beyond `v11a`
- the best current point is a slightly stronger Hydro carry setting (`v11e`), which survives exact + MC
- this is now part of the final trader

## Final architecture summary
- `HYDROGEL_PACK` -> anchor-based selective passive MM with even stronger but still controlled inventory carry / persistence
- `VELVETFRUIT_EXTRACT` -> restrained cash-first MM that also supplies hedge capacity
- `VEV_4000` -> core passive option MM with limit-aware delta budget
- other strikes -> excluded from final trader

## Research principles that survived
- prioritize generalized execution/risk logic over single-path fitting
- use exact + MC dual gate
- small, interpretable parameter sets beat complex multi-signal stacking
- EDA edge is not enough; only executable edge gets promoted into the main trader

## Current final answer
> **`trader_final.py` is the Round 3 best current trader.**
> It currently reflects the `trader_v11e.py` upgrade: generalized Hydro improvements, better limit-aware `VEV_4000` sizing, and a further improved Hydro inventory-carry MM layer.  
> Current evidence still says the best next frontier is Hydro MM refinement, but the remaining search should stay local because aggressiveness is now clearly becoming the main tradeoff axis.
