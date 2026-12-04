# VE + Option Hedge Model Spec (low-latency / high-repeatability)

Status: standalone research spec, not merged into trader.

## Core objective
Use a lightweight, deterministic model to improve:
- VE trading decisions
- option timing / sizing decisions
- VE-option hedge coordination

Primary goals:
1. low latency
2. high repeatability
3. high accuracy in state/ranking decisions
4. lower drawdown through coordinated hedge usage
5. higher realized profit through better allocation of VE risk budget

---

## Key design principle
Do **not** build a heavy black-box model.
Build a **small deployable decision system**.

The model should predict:
- VE state quality
- option response quality
- whether VE should carry risk directly or via option inventory

This is not a point-price forecasting contest.
This is a **state selection + hedge allocation** problem.

---

## Why VE is different
VE is special because it is:
- directly tradable as cash
- also the underlying / hedge anchor for all vouchers

So VE should not be modeled in isolation.
It should be modeled as part of a **joint VE-option system**.

That means the decision problem is:
- should we express the current edge through VE cash?
- should we express it through options?
- should VE be used mostly as hedge inventory instead?

---

## Proposed architecture

### Layer A — VE state model
Purpose:
- estimate whether VE currently offers a tradable passive/MM edge
- estimate whether VE trend quality is strong enough to support option accumulation

Inputs:
- VE microstructure features
  - micro_dev
  - imbalance_l1 / l3
  - ret_1 / ret_5
  - trade_imbalance_5
  - trade_volume_5_z
  - continuation_flag / absorption_flag
  - run-length features
- mild option cue features
  - opt4000 residual proxy
  - opt4000 spread regime

Outputs:
- VE state score
- VE trend state: {strong_up, mixed, strong_down}
- VE quote quality state: {favorable_bid, neutral, favorable_ask}

Model type:
- linear/logistic scorecard only

---

### Layer B — Option response model
Purpose:
- estimate whether current option opportunity is worth spending VE hedge budget on

Inputs:
- strike
- TTE bucket
- VE trend state
- option own book features
- spread regime
- residual/fair state
- budget occupancy

Outputs:
- expected edge rank
- expected response class
- option desirability score

Model type:
- small linear score or lookup table

---

### Layer C — Hedge allocator
Purpose:
- decide how much VE exposure should remain in cash
- decide how much VE capacity should be allocated to option inventory

This is the most important new piece for VE.

Inputs:
- VE state score
- option desirability score
- current net delta / hedge usage
- current inventory
- spread regime
- late-session shrink state

Outputs:
- VE cash target
- option budget multiplier
- hedge reserve level

---

## Hedge allocator logic

### Case 1: VE state strong, option weak
If:
- VE passive selection signals are strong
- option residual is weak / spread is unattractive

Then:
- keep more risk budget in VE cash
- reduce option accumulation
- let VE express more of the edge directly

### Case 2: VE state strong, option also strong
If:
- VE trend quality is strong
- option residual and option book state are also favorable

Then:
- use VE partly as hedge inventory
- allow option accumulation
- but cap VE direct risk so option budget is not crowded out

### Case 3: VE weak, option strong
If:
- VE direct edge is weak
- but option opportunity is attractive because of residual / spread / state interaction

Then:
- use VE mainly as hedge tool
- reduce VE direct alpha expression
- spend budget on options instead

### Case 4: both weak / conflicting
Then:
- shrink both
- preserve budget
- avoid overtrading

---

## What the model should optimize
Not exact price prediction.
Optimize for:
- correct ranking of attractive states
- correct allocation between VE cash and option inventory
- lower drawdown through better hedge usage
- better realized pnl from spending budget where response is strongest

---

## Validation plan

### 1. Layer A (VE state model)
Validate on leave-one-day-out splits.
Metrics:
- balanced accuracy
- IC
- top-bottom separation
- stability across days

### 2. Layer B (option response model)
Validate by:
- day holdout
- strike bucket
- TTE bucket
- spread bucket

Metrics:
- directional accuracy
- expected option move / return
- calibration by state bucket

### 3. Layer C (hedge allocator)
This is the real PnL test.
Validate with:
- exact backtest
- MC backtest
- drawdown comparison
- VE pnl / option pnl attribution
- hedge-budget usage diagnostics

Required success condition:
- higher total pnl OR similar pnl with lower drawdown
- no major degradation in left tail

---

## Runtime constraints
To preserve low latency and repeatability:
- no runtime training
- no large model inference
- no Monte Carlo in trader
- no large tree ensembles
- use only:
  - fixed weights
  - fixed thresholds
  - compact lookup tables
  - deterministic state machine

---

## Recommended development order
1. build a stronger VE state score
2. build a simple option desirability score for VEV_4000 first
3. build a VE-option hedge allocator
4. validate on exact + MC
5. only then consider extending to secondary strikes

---

## Practical interpretation
Hydro should mostly remain a rule-based MM engine.
VE is the product where trying a lightweight model makes the most sense, because:
- it has richer microstructure
- it sits at the center of the option hedge system
- better VE understanding improves both cash trading and option deployment

So if we try model-based MM / selection anywhere first, VE is the right place.
