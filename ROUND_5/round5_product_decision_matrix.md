# Round 5 Product Decision Matrix

This merges structure EDA, behavior feasibility, handoff mapping, and current live-universe decisions.

## Tier Legend

- `LIVE_CORE`: currently strong enough to keep in the live universe.
- `RESEARCH_CORE`: structurally interesting, but not currently trusted in execution.
- `BOT_CANDIDATE`: behavior route looks real enough to keep testing.
- `HANDOFF_CORE`: handoff signal is unusually strong.
- `WATCHLIST`: some evidence, but not enough to force into mainline.
- `SELECTIVE_ONLY`: trade only in narrow conditions, mostly passive/RV.
- `DO_NOT_FORCE`: image exists, but no stable implementation edge yet.

## Group Snapshot

- `GALAXY_SOUNDS`: DO_NOT_FORCE=3, WATCHLIST=2. Core names: none.
- `MICROCHIP`: BOT_CANDIDATE=2, LIVE_CORE=2, WATCHLIST=1. Core names: MICROCHIP_CIRCLE, MICROCHIP_OVAL, MICROCHIP_SQUARE, MICROCHIP_TRIANGLE.
- `OXYGEN_SHAKE`: DO_NOT_FORCE=2, SELECTIVE_ONLY=1, WATCHLIST=2. Core names: none.
- `PANEL`: DO_NOT_FORCE=1, WATCHLIST=4. Core names: none.
- `PEBBLES`: RESEARCH_CORE=5. Core names: PEBBLES_L, PEBBLES_M, PEBBLES_S, PEBBLES_XL, PEBBLES_XS.
- `ROBOT`: BOT_CANDIDATE=4, LIVE_CORE=1. Core names: ROBOT_DISHES, ROBOT_IRONING, ROBOT_LAUNDRY, ROBOT_MOPPING, ROBOT_VACUUMING.
- `SLEEP_POD`: DO_NOT_FORCE=1, LIVE_CORE=2, SELECTIVE_ONLY=1, WATCHLIST=1. Core names: SLEEP_POD_COTTON, SLEEP_POD_NYLON.
- `SNACKPACK`: LIVE_CORE=1, RESEARCH_CORE=4. Core names: SNACKPACK_CHOCOLATE, SNACKPACK_PISTACHIO, SNACKPACK_RASPBERRY, SNACKPACK_STRAWBERRY, SNACKPACK_VANILLA.
- `TRANSLATOR`: LIVE_CORE=2, WATCHLIST=3. Core names: TRANSLATOR_ECLIPSE_CHARCOAL, TRANSLATOR_VOID_BLUE.
- `UV_VISOR`: DO_NOT_FORCE=1, SELECTIVE_ONLY=1, WATCHLIST=3. Core names: none.

## Current Best Interpretation

- We have a usable *profile* for almost every product, but not a live-ready strategy for every product.
- The only products that are currently both understood and execution-trusted are a small subset.
- Structural groups such as `PEBBLES` and `SNACKPACK` still matter, but public-backtest realism keeps us from auto-promoting every structurally clean leg.
- Behavior and handoff layers are better used as filters and accelerators than as standalone market-wide alpha.