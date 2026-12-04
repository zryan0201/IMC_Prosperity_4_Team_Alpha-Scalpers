# Round 5 Research Gap Map

## 1. What We Have Already Done

- **Structure-first classification**: done. We already separated basket / pair / group-RV / microstructure-heavy names through the EDA and strategy map.
- **Static correlation analysis**: done. We have full-universe level and return correlation heatmaps, plus group-level return correlation heatmaps.
- **Mean-reversion diagnostics**: partially done. We have return autocorrelation, group-deviation mean reversion, and group-regression residual quality.
- **Behavior / handoff analysis**: partially done. We built behavior-ID, handoff-slot, and next-tick feasibility layers.
- **Execution-aware validation**: done in spirit. We built a new official-style backtester and compare-official workflow.
- **Thresholded trading**: partially done. Current live strategies already use spread floors, trigger sizes, and residual-extreme filters rather than trading everything all the time.

## 2. What Is Still Missing From Your New Framework

- **Trend strength panel**: not done. No systematic long-MA slope, ADX, momentum percentile ranking yet.
- **Volatility regime panel**: not done. No realized volatility ladder, ATR, or jump/gap frequency table yet.
- **Hurst / regime persistence**: not done. We have autocorrelation, but not Hurst exponent.
- **Rolling correlation and false-diversification control**: not done. We have static correlation, not rolling correlation based gross-downscaling.
- **State-based trading layer**: not done. Current strategies are still mostly product-role based, not explicit regime-switch models.
- **Universal signal standardization**: only partial. We use some z-score style relative-value logic, but not a full cross-product signal normalization stack.
- **Risk-parity / volatility-targeted sizing**: not done. Current sizing is mainly per-product caps, not `signal / volatility` risk budgeting.
- **Ensemble signal weights**: not done. We do not yet blend short momentum, medium trend, long reversal, breakout, and liquidity shock into one weighted signal stack.

## 3. Current Product Classification

### A. Structure Products
- `PEBBLES_L` (PEBBLES): basket_leg_only
- `PEBBLES_M` (PEBBLES): basket_leg_only
- `PEBBLES_S` (PEBBLES): basket_leg_only
- `PEBBLES_XL` (PEBBLES): basket_leg_only
- `PEBBLES_XS` (PEBBLES): basket_leg_only
- `SNACKPACK_CHOCOLATE` (SNACKPACK): pair_leg_only
- `SNACKPACK_PISTACHIO` (SNACKPACK): pair_leg_only
- `SNACKPACK_RASPBERRY` (SNACKPACK): pair_leg_only
- `SNACKPACK_VANILLA` (SNACKPACK): pair_leg_only

### B. Behavior / Event Products
- `MICROCHIP_CIRCLE` (MICROCHIP): bot_route_candidate, behavior=VIABLE
- `MICROCHIP_TRIANGLE` (MICROCHIP): bot_route_candidate, behavior=VIABLE
- `ROBOT_DISHES` (ROBOT): bot_route_candidate, behavior=VIABLE
- `ROBOT_LAUNDRY` (ROBOT): bot_route_candidate, behavior=VIABLE
- `ROBOT_MOPPING` (ROBOT): bot_route_candidate, behavior=VIABLE
- `ROBOT_VACUUMING` (ROBOT): bot_route_candidate, behavior=VIABLE

### C. Passive / RV / Stabilizer Products
- `GALAXY_SOUNDS_DARK_MATTER` (GALAXY_SOUNDS): watchlist_filter, tier=WATCHLIST
- `GALAXY_SOUNDS_SOLAR_WINDS` (GALAXY_SOUNDS): watchlist_filter, tier=WATCHLIST
- `MICROCHIP_OVAL` (MICROCHIP): current_live, tier=LIVE_CORE
- `MICROCHIP_RECTANGLE` (MICROCHIP): watchlist_filter, tier=WATCHLIST
- `MICROCHIP_SQUARE` (MICROCHIP): current_live, tier=LIVE_CORE
- `OXYGEN_SHAKE_EVENING_BREATH` (OXYGEN_SHAKE): selective_passive_or_rv, tier=SELECTIVE_ONLY
- `OXYGEN_SHAKE_GARLIC` (OXYGEN_SHAKE): watchlist_filter, tier=WATCHLIST
- `OXYGEN_SHAKE_MINT` (OXYGEN_SHAKE): watchlist_filter, tier=WATCHLIST
- `PANEL_1X2` (PANEL): watchlist_filter, tier=WATCHLIST
- `PANEL_1X4` (PANEL): watchlist_filter, tier=WATCHLIST
- `PANEL_2X2` (PANEL): watchlist_filter, tier=WATCHLIST
- `PANEL_4X4` (PANEL): watchlist_filter, tier=WATCHLIST
- `ROBOT_IRONING` (ROBOT): current_live, tier=LIVE_CORE
- `SLEEP_POD_COTTON` (SLEEP_POD): current_live, tier=LIVE_CORE
- `SLEEP_POD_LAMB_WOOL` (SLEEP_POD): selective_passive_or_rv, tier=SELECTIVE_ONLY
- `SLEEP_POD_NYLON` (SLEEP_POD): current_live, tier=LIVE_CORE
- `SLEEP_POD_POLYESTER` (SLEEP_POD): watchlist_filter, tier=WATCHLIST
- `SNACKPACK_STRAWBERRY` (SNACKPACK): current_live, tier=LIVE_CORE
- `TRANSLATOR_ASTRO_BLACK` (TRANSLATOR): watchlist_filter, tier=WATCHLIST
- `TRANSLATOR_ECLIPSE_CHARCOAL` (TRANSLATOR): current_live, tier=LIVE_CORE
- `TRANSLATOR_GRAPHITE_MIST` (TRANSLATOR): watchlist_filter, tier=WATCHLIST
- `TRANSLATOR_SPACE_GRAY` (TRANSLATOR): watchlist_filter, tier=WATCHLIST
- `TRANSLATOR_VOID_BLUE` (TRANSLATOR): current_live, tier=LIVE_CORE
- `UV_VISOR_MAGENTA` (UV_VISOR): watchlist_filter, tier=WATCHLIST
- `UV_VISOR_ORANGE` (UV_VISOR): watchlist_filter, tier=WATCHLIST
- `UV_VISOR_RED` (UV_VISOR): selective_passive_or_rv, tier=SELECTIVE_ONLY
- `UV_VISOR_YELLOW` (UV_VISOR): watchlist_filter, tier=WATCHLIST

### D. Low-Priority / Do-Not-Force Products
- `GALAXY_SOUNDS_BLACK_HOLES` (GALAXY_SOUNDS): avoid_or_quote_light
- `GALAXY_SOUNDS_PLANETARY_RINGS` (GALAXY_SOUNDS): avoid_or_quote_light
- `GALAXY_SOUNDS_SOLAR_FLAMES` (GALAXY_SOUNDS): avoid_or_quote_light
- `OXYGEN_SHAKE_CHOCOLATE` (OXYGEN_SHAKE): avoid_or_quote_light
- `OXYGEN_SHAKE_MORNING_BREATH` (OXYGEN_SHAKE): avoid_or_quote_light
- `PANEL_2X4` (PANEL): avoid_or_quote_light
- `SLEEP_POD_SUEDE` (SLEEP_POD): avoid_or_quote_light
- `UV_VISOR_AMBER` (UV_VISOR): avoid_or_quote_light

## 4. Best Candidates For The Next Regime Workflow

- **Trend/regime candidates**: `SLEEP_POD_*`, `TRANSLATOR_*`, `OXYGEN_SHAKE_*`. These groups showed day-level drift or changing group behavior in the EDA, so they are the best place to build trend vs range state logic.
- **Range / mean-reversion candidates**: `PEBBLES_*`, core `SNACKPACK` pairs, `MICROCHIP_RECTANGLE`, `MICROCHIP_TRIANGLE`, `ROBOT_LAUNDRY`, `ROBOT_DISHES`, `UV_VISOR_MAGENTA`.
- **Microstructure/event candidates**: `MICROCHIP_CIRCLE`, `MICROCHIP_OVAL`, `MICROCHIP_TRIANGLE`, `ROBOT_VACUUMING`, `ROBOT_DISHES`, `ROBOT_LAUNDRY`, `TRANSLATOR_ECLIPSE_CHARCOAL`.
- **Likely avoid for first regime pass**: most `GALAXY_SOUNDS`, many `PANEL` names, weaker `UV_VISOR` legs, because execution noise still dominates the signal story.

## 5. Recommended Order Of Work

1. Add per-product trend/volatility/regime features to the EDA: MA slope, momentum percentile, realized vol, ATR proxy, jump frequency, Hurst.
2. Tag each product-timepoint into simple regimes: trend / range / high-vol-uncertain.
3. Test signals per product first, not portfolio first.
4. Only after that, build a portfolio layer with volatility-targeted sizing and rolling-correlation gross exposure control.
5. Keep thresholded trading: do not force daily trades for all products.