# Round 5 Regime Strategy Action Map

## Summary

- This sheet validates signal families product-by-product, conditioned on regime state.
- It does not run a combined portfolio backtest yet.
- The default high-vol policy is still `AVOID_OR_DE-RISK` unless a product has unusually strong conditional evidence.

## Action Counts

- `WATCH_ONLY`: 93
- `AVOID_OR_DE-RISK`: 44
- `FOLLOW_SELECTIVE`: 26
- `REVERT_SELECTIVE`: 11
- `MIXED_SELECTIVE`: 10
- `SMALL_REVERT`: 6
- `REVERT_READY`: 5
- `FOLLOW_READY`: 5

## Follow-Ready Candidates

- `TRANSLATOR_SPACE_GRAY` (TREND) -> `FOLLOW_READY`, signal=`imbalance_follow`, horizon=`20`, edge10=`0.3182`, hit10=`0.566`, quality=`7.065`
- `SNACKPACK_CHOCOLATE` (TREND) -> `FOLLOW_READY`, signal=`imbalance_follow`, horizon=`10`, edge10=`0.3068`, hit10=`0.631`, quality=`4.647`
- `OXYGEN_SHAKE_CHOCOLATE` (TREND) -> `FOLLOW_READY`, signal=`imbalance_follow`, horizon=`20`, edge10=`0.2054`, hit10=`0.567`, quality=`4.558`
- `SNACKPACK_STRAWBERRY` (TREND) -> `FOLLOW_READY`, signal=`imbalance_follow`, horizon=`20`, edge10=`0.2891`, hit10=`0.551`, quality=`4.422`
- `UV_VISOR_ORANGE` (TREND) -> `FOLLOW_READY`, signal=`imbalance_follow`, horizon=`10`, edge10=`0.3380`, hit10=`0.633`, quality=`4.348`

## Revert-Ready Candidates

- `MICROCHIP_RECTANGLE` (RANGE) -> `REVERT_READY`, signal=`revert_group_z`, horizon=`20`, edge10=`0.7330`, hit10=`0.632`, quality=`16.219`
- `SNACKPACK_VANILLA` (RANGE) -> `REVERT_READY`, signal=`revert_group_z`, horizon=`20`, edge10=`0.3860`, hit10=`0.562`, quality=`6.623`
- `SNACKPACK_CHOCOLATE` (RANGE) -> `REVERT_READY`, signal=`revert_group_z`, horizon=`20`, edge10=`0.2653`, hit10=`0.567`, quality=`5.864`
- `PANEL_4X4` (RANGE) -> `REVERT_READY`, signal=`revert_group_z`, horizon=`10`, edge10=`0.2846`, hit10=`0.589`, quality=`5.041`
- `SNACKPACK_STRAWBERRY` (RANGE) -> `REVERT_READY`, signal=`revert_ma50_atr`, horizon=`10`, edge10=`0.1754`, hit10=`0.557`, quality=`4.609`

## High-Vol Risk Control Names

- `PEBBLES_S` (HIGH_VOL_UNCERTAIN) -> `SMALL_REVERT`, signal=`revert_group_z`, horizon=`20`, edge10=`1.6756`, hit10=`0.738`, quality=`22.139`
- `SLEEP_POD_COTTON` (HIGH_VOL_UNCERTAIN) -> `AVOID_OR_DE-RISK`, signal=`revert_group_z`, horizon=`20`, edge10=`0.6926`, hit10=`0.596`, quality=`21.988`
- `ROBOT_DISHES` (HIGH_VOL_UNCERTAIN) -> `AVOID_OR_DE-RISK`, signal=`revert_ma50_atr`, horizon=`10`, edge10=`0.4704`, hit10=`0.455`, quality=`16.403`
- `OXYGEN_SHAKE_MORNING_BREATH` (HIGH_VOL_UNCERTAIN) -> `SMALL_REVERT`, signal=`revert_group_z`, horizon=`20`, edge10=`1.0625`, hit10=`0.718`, quality=`14.988`
- `UV_VISOR_RED` (HIGH_VOL_UNCERTAIN) -> `AVOID_OR_DE-RISK`, signal=`revert_group_z`, horizon=`20`, edge10=`0.4363`, hit10=`0.608`, quality=`13.080`
- `UV_VISOR_MAGENTA` (HIGH_VOL_UNCERTAIN) -> `SMALL_REVERT`, signal=`revert_group_z`, horizon=`20`, edge10=`0.6155`, hit10=`0.611`, quality=`12.807`
- `UV_VISOR_ORANGE` (HIGH_VOL_UNCERTAIN) -> `SMALL_REVERT`, signal=`revert_group_z`, horizon=`20`, edge10=`1.1914`, hit10=`0.741`, quality=`12.136`
- `PANEL_4X4` (HIGH_VOL_UNCERTAIN) -> `SMALL_REVERT`, signal=`revert_group_z`, horizon=`20`, edge10=`0.6616`, hit10=`0.563`, quality=`11.083`
- `TRANSLATOR_VOID_BLUE` (HIGH_VOL_UNCERTAIN) -> `AVOID_OR_DE-RISK`, signal=`revert_ma50_atr`, horizon=`20`, edge10=`0.2128`, hit10=`0.531`, quality=`10.891`
- `ROBOT_IRONING` (HIGH_VOL_UNCERTAIN) -> `AVOID_OR_DE-RISK`, signal=`revert_ma50_atr`, horizon=`20`, edge10=`0.3157`, hit10=`0.451`, quality=`10.178`
- `OXYGEN_SHAKE_CHOCOLATE` (HIGH_VOL_UNCERTAIN) -> `AVOID_OR_DE-RISK`, signal=`revert_ma50_atr`, horizon=`20`, edge10=`0.2209`, hit10=`0.476`, quality=`9.214`
- `TRANSLATOR_ECLIPSE_CHARCOAL` (HIGH_VOL_UNCERTAIN) -> `AVOID_OR_DE-RISK`, signal=`revert_ma50_atr`, horizon=`20`, edge10=`0.1605`, hit10=`0.534`, quality=`8.322`

## Mixed-State Watchlist

- `MICROCHIP_RECTANGLE` -> `revert_group_z` (REVERT), edge10=`0.6611`, hit10=`0.606`, quality=`31.289`, coverage=`0.071`
- `SLEEP_POD_SUEDE` -> `revert_group_z` (REVERT), edge10=`0.3246`, hit10=`0.561`, quality=`16.480`, coverage=`0.090`
- `PANEL_1X4` -> `revert_group_z` (REVERT), edge10=`0.2441`, hit10=`0.528`, quality=`15.375`, coverage=`0.178`
- `UV_VISOR_ORANGE` -> `trend_mom20` (FOLLOW), edge10=`0.1727`, hit10=`0.526`, quality=`15.017`, coverage=`0.384`
- `PEBBLES_S` -> `trend_breakout_ma50` (FOLLOW), edge10=`0.2271`, hit10=`0.538`, quality=`14.543`, coverage=`0.296`
- `PEBBLES_S` -> `trend_mom20` (FOLLOW), edge10=`0.1785`, hit10=`0.527`, quality=`14.356`, coverage=`0.388`
- `TRANSLATOR_ECLIPSE_CHARCOAL` -> `trend_breakout_ma50` (FOLLOW), edge10=`0.1835`, hit10=`0.531`, quality=`13.652`, coverage=`0.268`
- `OXYGEN_SHAKE_MINT` -> `imbalance_follow` (FOLLOW), edge10=`0.4157`, hit10=`0.562`, quality=`12.089`, coverage=`0.030`
- `ROBOT_LAUNDRY` -> `trend_mom20` (FOLLOW), edge10=`0.1666`, hit10=`0.528`, quality=`12.085`, coverage=`0.388`
- `UV_VISOR_ORANGE` -> `trend_breakout_ma50` (FOLLOW), edge10=`0.1851`, hit10=`0.520`, quality=`11.812`, coverage=`0.269`
- `UV_VISOR_MAGENTA` -> `imbalance_follow` (FOLLOW), edge10=`0.4182`, hit10=`0.571`, quality=`11.403`, coverage=`0.029`
- `UV_VISOR_MAGENTA` -> `revert_group_z` (REVERT), edge10=`0.3565`, hit10=`0.581`, quality=`10.966`, coverage=`0.038`
