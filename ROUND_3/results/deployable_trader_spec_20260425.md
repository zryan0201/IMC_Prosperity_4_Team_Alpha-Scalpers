# Deployable Trader Spec (standalone, not merged)

Status: **design only**

Important:
- this spec is **not** merged into `trader.py`
- keep current trader code separate
- use this as the staging document while other products are still being tested

---

## Goal
Define a deployable low-latency, deterministic architecture that can later be merged only after product-by-product validation is complete.

---

## Merge policy
Do **not** merge into `trader.py` until all of the following are true:
- Hydro candidate passes exact + MC
- VE candidate passes exact + MC
- option candidate passes exact + MC
- combined version passes exact + MC
- latency / complexity remains acceptable
- rule interactions are understood

---

## Architecture
### Layer 1 — underlying state score
Purpose:
- classify current underlying state into a small number of stable states

Current planned use:
- VE trend state
- later can add Hydro state score separately if useful

Output states:
- `strong_up`
- `mixed`
- `strong_down`

Implementation shape:
- weighted linear score
- fixed thresholds
- deterministic output

---

### Layer 2 — product response model
Purpose:
- map current state + local book conditions into expected product response

This layer should be **product-specific**.

#### Hydro response block
Inputs:
- anchor deviation
n- micro/book pressure
- persistence features
- spread / inventory state

Outputs:
- favored side
- target inventory intensity
- wrong-side suppression level

#### VE response block
Inputs:
- micro/book pressure
- trade imbalance / burst state
- cross-product option cue (if validated)

Outputs:
- quote skew
- quote edge adjustment
- size adjustment

#### Option response block
Inputs:
- strike
- TTE bucket
- VE trend state
- local option book state
- residual / fair state
- hedge-budget state

Outputs:
- expected edge rank
- candidate action bias
- size multiplier

---

### Layer 3 — policy state machine
Purpose:
- translate scores into actual actions

Canonical states:
- `ACCUMULATE`
- `HOLD`
- `DISTRIBUTE`
- `AVOID`

These states should remain deterministic.

---

## Product-by-product development order
1. Hydro block
2. VE block
3. option block
4. combined integration block

Rationale:
- avoid confounding interactions too early
- preserve interpretability
- make exact/MC attribution easier

---

## Validation protocol
### Single-product validation
For each product block:
- public EDA sanity check
- exact test
- MC test
- compare against current production baseline
- inspect failure regimes

### Combined validation
After single-product validation:
- merge one block at a time
- re-run exact
- re-run MC
- inspect whether one product damages another

---

## Runtime constraints
The final merged architecture must satisfy:
- deterministic behavior
- no online training
- no heavy runtime optimization
- minimal branching
- small feature set
- small lookup tables only

---

## Current implementation stance
Right now we should:
- continue building and validating product-specific rule blocks
- keep the deployable architecture documented here
- avoid premature integration into `trader.py`

This keeps research modular while preserving a clean path to later deployment.
