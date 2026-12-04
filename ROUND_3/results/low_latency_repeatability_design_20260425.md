# Low Latency + High Accuracy + Repeatability Design

## Core priority
For the final trading system, the highest priorities are:
1. **low latency**
2. **high accuracy**
3. **repeatability / determinism**

This should dominate model design choices.

---

## What we should avoid
These are risky because they hurt latency, robustness, or reproducibility:
- large models
- online training inside `trader.py`
- complex tree / search logic at runtime
- heavy Monte Carlo or optimization at runtime
- too many fragile branches and hand-tuned nonlinear conditions
- logic that depends on unstable or noisy micro states with weak repeatability

---

## What we want instead
### 1. Deterministic logic
Same input -> same output.

### 2. Small feature set
Only keep the most stable and repeatedly useful features.
Rough target:
- 8-15 features total per decision layer
- product-specific features only

### 3. Lightweight scoring
Use:
- linear scorecards
- fixed thresholds
- small lookup tables
- simple state machines

### 4. Product-specific logic
Do not force one universal model across all products.
Each product should use its own strongest repeatable signals.

---

## Recommended final architecture
### Layer 1 — VE trend scorecard
Purpose:
- classify current VE state into a small number of stable states

Output:
- `strong_up`
- `mixed`
- `strong_down`

Implementation style:
- linear weighted score
- fixed thresholds
- no heavy runtime model inference required

### Layer 2 — option response lookup + small score
Purpose:
- given strike, TTE bucket, VE trend state, and option book state, estimate whether the option is worth trading

Inputs:
- strike
- TTE bucket
- VE trend state
- spread bucket
- residual / fair state
- budget state

Output:
- expected edge rank
- candidate action bias

Implementation style:
- compact lookup table
- small additive score
- deterministic ranking

### Layer 3 — policy state machine
Purpose:
- turn scores into actual trade decisions

States:
- `ACCUMULATE`
- `HOLD`
- `DISTRIBUTE`
- `AVOID`

Implementation style:
- fixed state transitions
- simple thresholds
- deterministic action rules

---

## Why this is the right deployment shape
### Low latency
At runtime we only need to:
1. compute features
2. compute a few scores
3. query a small table
4. output decision

This is fast enough for `trader.py`.

### High accuracy
Accuracy should come from:
- keeping only the most repeatable features
- product-specific logic
- conditioning on state instead of trying to predict exact price points

### Repeatability
Repeatability comes from:
- no online learning
- no randomness
- no expensive runtime optimization
- fixed thresholds and fixed coefficients

---

## Practical design rules
If we continue developing the system, we should enforce these constraints:
- every deployed feature must survive exact + MC style validation
- every deployed rule must be interpretable
- no complicated runtime logic unless it adds clear out-of-sample value
- keep the online system deterministic
- optimize for ranking / state selection rather than exact point prediction

---

## Final principle
We do **not** want the “smartest-looking” model.
We want the model that is:
- fastest
- most stable
- easiest to reproduce
- easiest to trust in live trading

That means the end product should be a **small, deployable, deterministic decision system** rather than a heavy predictive engine.
