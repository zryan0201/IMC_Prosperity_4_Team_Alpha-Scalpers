# Round 5 EDA Coverage Checklist

这张表回答四件事：
- 50 个产品在 EDA 里有没有被覆盖
- 我们看到了什么交易形态
- 这些形态能不能转成策略
- 它们现在处于 `v15` 的什么状态

## Coverage
- Total products: 50
- Price path covered: 50
- Trade route covered: 50
- Behavior map covered: 46
- Handoff map covered: 7
- Regime map covered: 50
- Linkage map covered: 50

## Translation Status
- `YES_CONDITIONAL`: 18
- `PARTIAL_RESEARCH`: 16
- `NO_CLEAR_EDGE`: 8
- `YES_LIVE`: 8

## Current Status
- `NOT_IN_V15_BUT_ACTIONABLE`: 18
- `RESEARCH_ONLY`: 16
- `DO_NOT_FORCE`: 8
- `ACTIVE_IN_V15`: 8

## Linkage Roles
- `SELF_CONTAINED`: 36
- `MUTUAL_CLUSTER`: 5
- `STRUCTURE_NET`: 5
- `PAIR_LINK`: 4

## Strongest Actionable Names

| Product | Group | Shape Strength | Strategy Translation | Current Status | Linkage Role | Source -> This | This -> Target | Shape Summary | Best Regime Plan |
|---|---|---|---|---|---|---|---|---|---|
| MICROCHIP_OVAL | MICROCHIP | STRONG | YES_LIVE | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | MICROCHIP_CIRCLE (lag 9) | MICROCHIP_CIRCLE (lag 9) | group-relative shape ; quote-light ; high-vol uncertain ; behavior viable: follow on buy @ ask_touch ; no handoff edge | no strong regime plan |
| MICROCHIP_SQUARE | MICROCHIP | STRONG | YES_LIVE | ACTIVE_IN_V15 | SELF_CONTAINED | MICROCHIP_TRIANGLE (lag 1) | MICROCHIP_TRIANGLE (lag 1) | group-relative shape ; quote-light ; range/revert candidate ; behavior weak ; handoff partial: reverse via buy @ ask_touch | no strong regime plan |
| ROBOT_IRONING | ROBOT | STRONG | YES_LIVE | ACTIVE_IN_V15 | MUTUAL_CLUSTER | ROBOT_VACUUMING (lag 10) | ROBOT_VACUUMING (lag 10) | group-relative shape ; RV-first ; mixed regime ; behavior weak ; no handoff edge | no strong regime plan |
| SLEEP_POD_COTTON | SLEEP_POD | STRONG | YES_LIVE | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | SLEEP_POD_SUEDE (lag 1) | SLEEP_POD_SUEDE (lag 1) | group-relative shape ; quote-light ; range/revert candidate ; behavior watchlist: follow on sell @ bid_touch ; no handoff edge | range:revert_selective; mixed:follow_selective |
| SLEEP_POD_NYLON | SLEEP_POD | STRONG | YES_LIVE | ACTIVE_IN_V15 | SELF_CONTAINED | SLEEP_POD_POLYESTER (lag 8) | SLEEP_POD_POLYESTER (lag 8) | group-relative shape ; quote-light ; mixed regime ; behavior viable: follow on sell @ bid_touch ; no handoff edge | mixed:mixed_selective |
| SNACKPACK_STRAWBERRY | SNACKPACK | STRONG | YES_LIVE | ACTIVE_IN_V15 | MUTUAL_CLUSTER | SNACKPACK_PISTACHIO (lag 10) | SNACKPACK_PISTACHIO (lag 10) | group RV plus pair shadow ; shadow leg ; range/revert candidate ; behavior weak ; no handoff edge | trend:follow_ready; range:revert_ready; mixed:mixed_selective |
| TRANSLATOR_ECLIPSE_CHARCOAL | TRANSLATOR | STRONG | YES_LIVE | ACTIVE_IN_V15 | SELF_CONTAINED | TRANSLATOR_SPACE_GRAY (lag 10) | TRANSLATOR_SPACE_GRAY (lag 10) | group-relative shape ; RV-first ; range/revert candidate ; behavior viable: follow on buy @ ask_touch ; no handoff edge | mixed:mixed_selective |
| TRANSLATOR_VOID_BLUE | TRANSLATOR | STRONG | YES_LIVE | ACTIVE_IN_V15 | SELF_CONTAINED | TRANSLATOR_GRAPHITE_MIST (lag 10) | TRANSLATOR_GRAPHITE_MIST (lag 10) | group-relative shape ; quote-light ; mixed regime ; behavior weak ; handoff partial: follow via buy @ ask_touch | mixed:mixed_selective |
| MICROCHIP_CIRCLE | MICROCHIP | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | MUTUAL_CLUSTER | MICROCHIP_RECTANGLE (lag 6) | MICROCHIP_RECTANGLE (lag 6) | group-relative shape ; RV-first ; mixed regime ; behavior viable: follow on sell @ bid_touch ; no handoff edge | trend:follow_selective; mixed:mixed_selective |
| MICROCHIP_TRIANGLE | MICROCHIP | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | MICROCHIP_SQUARE (lag 1) | MICROCHIP_SQUARE (lag 1) | group-relative shape ; RV-first ; high-vol uncertain ; behavior viable: reverse on buy @ ask_touch ; handoff partial: follow via sell @ bid_touch | no strong regime plan |
| PEBBLES_L | PEBBLES | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | STRUCTURE_NET | PEBBLES_XS,PEBBLES_S,PEBBLES_M,PEBBLES_XL (lag 0) | PEBBLES_XS,PEBBLES_S,PEBBLES_M,PEBBLES_XL (lag 0) | hard basket identity ; basket core ; high-vol uncertain ; no behavior lens ; no handoff edge | mixed:revert_selective |
| PEBBLES_M | PEBBLES | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | STRUCTURE_NET | PEBBLES_XS,PEBBLES_S,PEBBLES_L,PEBBLES_XL (lag 0) | PEBBLES_XS,PEBBLES_S,PEBBLES_L,PEBBLES_XL (lag 0) | hard basket identity ; rebalance leg ; trend candidate ; no behavior lens ; handoff ready: follow via buy @ ask_touch | trend:follow_selective |
| PEBBLES_S | PEBBLES | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | STRUCTURE_NET | PEBBLES_XS,PEBBLES_M,PEBBLES_L,PEBBLES_XL (lag 0) | PEBBLES_XS,PEBBLES_M,PEBBLES_L,PEBBLES_XL (lag 0) | hard basket identity ; basket core ; mixed regime ; no behavior lens ; no handoff edge | mixed:mixed_selective; high-vol:small_revert |
| PEBBLES_XL | PEBBLES | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | STRUCTURE_NET | PEBBLES_XS,PEBBLES_S,PEBBLES_M,PEBBLES_L (lag 0) | PEBBLES_XS,PEBBLES_S,PEBBLES_M,PEBBLES_L (lag 0) | hard basket identity ; basket absorber ; trend candidate ; no behavior lens ; handoff partial: reverse via sell @ bid_touch | no strong regime plan |
| PEBBLES_XS | PEBBLES | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | STRUCTURE_NET | PEBBLES_S,PEBBLES_M,PEBBLES_L,PEBBLES_XL (lag 0) | PEBBLES_S,PEBBLES_M,PEBBLES_L,PEBBLES_XL (lag 0) | hard basket identity ; basket absorber ; trend candidate ; behavior watchlist: reverse on buy @ ask_touch ; no handoff edge | no strong regime plan |
| ROBOT_DISHES | ROBOT | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | ROBOT_MOPPING (lag 3) | ROBOT_MOPPING (lag 3) | group-relative shape ; RV-first ; mixed regime ; behavior viable: follow on sell @ bid_touch ; no handoff edge | no strong regime plan |
| ROBOT_LAUNDRY | ROBOT | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | ROBOT_MOPPING (lag 4) | ROBOT_MOPPING (lag 4) | group-relative shape ; RV-first ; mixed regime ; behavior viable: follow on buy @ ask_touch ; handoff partial: reverse via buy @ ask_touch | no strong regime plan |
| ROBOT_MOPPING | ROBOT | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | ROBOT_IRONING (lag 1) | ROBOT_IRONING (lag 1) | group-relative shape ; quote-light ; mixed regime ; behavior viable: reverse on sell @ bid_touch ; no handoff edge | no strong regime plan |
| ROBOT_VACUUMING | ROBOT | STRONG | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | MUTUAL_CLUSTER | ROBOT_IRONING (lag 10) | ROBOT_IRONING (lag 10) | group-relative shape ; RV-first ; mixed regime ; behavior viable: reverse on buy @ ask_touch ; no handoff edge | no strong regime plan |
| SNACKPACK_CHOCOLATE | SNACKPACK | STRONG | YES_CONDITIONAL | ACTIVE_IN_V15 | PAIR_LINK | SNACKPACK_VANILLA (lag 0) | SNACKPACK_VANILLA (lag 0) | strong pair relation ; pair core ; range/revert candidate ; behavior weak ; no handoff edge | trend:follow_ready; range:revert_ready; mixed:follow_selective |
| SNACKPACK_VANILLA | SNACKPACK | STRONG | YES_CONDITIONAL | ACTIVE_IN_V15 | PAIR_LINK | SNACKPACK_CHOCOLATE (lag 0) | SNACKPACK_CHOCOLATE (lag 0) | strong pair relation ; pair core ; range/revert candidate ; behavior weak ; no handoff edge | trend:follow_selective; range:revert_ready; mixed:follow_selective |
| OXYGEN_SHAKE_EVENING_BREATH | OXYGEN_SHAKE | MEDIUM | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | OXYGEN_SHAKE_CHOCOLATE (lag 1) | OXYGEN_SHAKE_CHOCOLATE (lag 1) | group-relative shape ; RV-first ; range/revert candidate ; behavior weak ; no handoff edge | trend:follow_selective; mixed:mixed_selective |
| SLEEP_POD_LAMB_WOOL | SLEEP_POD | MEDIUM | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | SLEEP_POD_POLYESTER (lag 2) | SLEEP_POD_POLYESTER (lag 2) | group-relative shape ; RV-first ; trend candidate ; behavior weak ; no handoff edge | no strong regime plan |
| SNACKPACK_PISTACHIO | SNACKPACK | MEDIUM | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | PAIR_LINK | SNACKPACK_RASPBERRY (lag 0) | SNACKPACK_RASPBERRY (lag 0) | medium pair relation ; pair secondary ; range/revert candidate ; behavior weak ; no handoff edge | trend:follow_selective; mixed:follow_selective |
| SNACKPACK_RASPBERRY | SNACKPACK | MEDIUM | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | PAIR_LINK | SNACKPACK_PISTACHIO (lag 0) | SNACKPACK_PISTACHIO (lag 0) | medium pair relation ; pair secondary ; range/revert candidate ; behavior weak ; no handoff edge | trend:follow_selective; mixed:revert_selective |
| UV_VISOR_RED | UV_VISOR | MEDIUM | YES_CONDITIONAL | NOT_IN_V15_BUT_ACTIONABLE | SELF_CONTAINED | UV_VISOR_MAGENTA (lag 10) | UV_VISOR_MAGENTA (lag 10) | group-relative shape ; RV-first ; mixed regime ; behavior weak ; no handoff edge | mixed:follow_selective |
| GALAXY_SOUNDS_DARK_MATTER | GALAXY_SOUNDS | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | GALAXY_SOUNDS_PLANETARY_RINGS (lag 5) | GALAXY_SOUNDS_PLANETARY_RINGS (lag 5) | group-relative shape ; RV-first ; mixed regime ; behavior watchlist: reverse on sell @ bid_touch ; no handoff edge | mixed:mixed_selective |
| GALAXY_SOUNDS_SOLAR_WINDS | GALAXY_SOUNDS | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | GALAXY_SOUNDS_PLANETARY_RINGS (lag 7) | GALAXY_SOUNDS_PLANETARY_RINGS (lag 7) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on sell @ bid_touch ; no handoff edge | mixed:follow_selective |
| MICROCHIP_RECTANGLE | MICROCHIP | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | MUTUAL_CLUSTER | MICROCHIP_CIRCLE (lag 6) | MICROCHIP_CIRCLE (lag 6) | group-relative shape ; RV-first ; trend candidate ; behavior watchlist: follow on buy @ ask_touch ; no handoff edge | range:revert_ready; mixed:revert_selective; high-vol:small_revert |
| OXYGEN_SHAKE_GARLIC | OXYGEN_SHAKE | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | OXYGEN_SHAKE_MORNING_BREATH (lag 8) | OXYGEN_SHAKE_MORNING_BREATH (lag 8) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on sell @ bid_touch ; no handoff edge | range:revert_selective; mixed:follow_selective |
| OXYGEN_SHAKE_MINT | OXYGEN_SHAKE | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | OXYGEN_SHAKE_GARLIC (lag 6) | OXYGEN_SHAKE_GARLIC (lag 6) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on sell @ bid_touch ; no handoff edge | mixed:follow_selective |
| PANEL_1X2 | PANEL | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | PANEL_4X4 (lag 10) | PANEL_4X4 (lag 10) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: follow on sell @ bid_touch ; no handoff edge | trend:follow_selective; mixed:follow_selective |
| PANEL_1X4 | PANEL | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | PANEL_2X2 (lag 1) | PANEL_2X2 (lag 1) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on buy @ ask_touch ; no handoff edge | mixed:mixed_selective |
| PANEL_2X2 | PANEL | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | PANEL_1X2 (lag 8) | PANEL_1X2 (lag 8) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on sell @ bid_touch ; no handoff edge | no strong regime plan |
| PANEL_4X4 | PANEL | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | PANEL_1X2 (lag 10) | PANEL_1X2 (lag 10) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on buy @ ask_touch ; no handoff edge | range:revert_ready; high-vol:small_revert |
| SLEEP_POD_POLYESTER | SLEEP_POD | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | SLEEP_POD_NYLON (lag 8) | SLEEP_POD_NYLON (lag 8) | group-relative shape ; RV-first ; mixed regime ; behavior watchlist: follow on sell @ bid_touch ; no handoff edge | no strong regime plan |
| TRANSLATOR_ASTRO_BLACK | TRANSLATOR | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | TRANSLATOR_SPACE_GRAY (lag 1) | TRANSLATOR_SPACE_GRAY (lag 1) | group-relative shape ; quote-light ; trend candidate ; behavior watchlist: follow on buy @ ask_touch ; no handoff edge | no strong regime plan |
| TRANSLATOR_GRAPHITE_MIST | TRANSLATOR | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | TRANSLATOR_VOID_BLUE (lag 10) | TRANSLATOR_VOID_BLUE (lag 10) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: follow on sell @ bid_touch ; no handoff edge | trend:follow_selective |
| TRANSLATOR_SPACE_GRAY | TRANSLATOR | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | TRANSLATOR_ASTRO_BLACK (lag 1) | TRANSLATOR_ASTRO_BLACK (lag 1) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on sell @ bid_touch ; no handoff edge | trend:follow_ready; range:revert_selective |
| UV_VISOR_MAGENTA | UV_VISOR | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | UV_VISOR_RED (lag 10) | UV_VISOR_RED (lag 10) | group-relative shape ; RV-first ; mixed regime ; behavior watchlist: follow on sell @ bid_touch ; no handoff edge | range:revert_selective; mixed:follow_selective; high-vol:small_revert |
| UV_VISOR_ORANGE | UV_VISOR | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | UV_VISOR_RED (lag 8) | UV_VISOR_RED (lag 8) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: follow on sell @ bid_touch ; no handoff edge | trend:follow_ready; range:revert_selective; high-vol:small_revert |
| UV_VISOR_YELLOW | UV_VISOR | MEDIUM | PARTIAL_RESEARCH | RESEARCH_ONLY | SELF_CONTAINED | UV_VISOR_MAGENTA (lag 2) | UV_VISOR_MAGENTA (lag 2) | group-relative shape ; quote-light ; mixed regime ; behavior watchlist: reverse on sell @ bid_touch ; no handoff edge | trend:follow_selective; range:revert_selective; mixed:follow_selective |

## Reading Guide
- `YES_LIVE`: 形态已经比较明确，而且我们已经有过较明确的策略落地。
- `YES_CONDITIONAL`: 有 edge，但更适合 pair / basket / bot-route / selective regime。
- `PARTIAL_RESEARCH`: 看得到形态，但还没被验证成稳定实盘规则。
- `DO_NOT_FORCE`: 图能看，但不值得逼自己每天都做。