# Round 5 Product Strategy Book

## Global position rules

- Hard cap for every product: `10`.
- `working_band`: inside this band we can still quote both sides normally.
- `active_cap`: above this level we stop adding same-side inventory and only quote to reduce.
- `primary_basket_mm`: cross when exact-basket gap is about `0.9x` spread or larger; keep size full until `working_band`, then skew hard to flatten.
- `shock_absorber_leg`: only cross when gap is about `1.3x` spread or larger; quote wider than core legs.
- `primary_pair_mm`: cross when pair gap is about `1.0x` spread and top-of-book imbalance agrees; otherwise lean passive.
- `secondary_pair_mm`: cross when pair gap is about `1.2x` spread; let the primary pair carry most inventory.
- `rv_first`: fair is group-regression residual; cross when residual is about `1.25x` spread or residual z-score is about `1.5`; otherwise post around fair.
- `hybrid_mm_rv`: run two-sided quotes by default, but allow aggressive takes when residual and imbalance align.
- `passive_mm_first`: do not initiate large directional inventory; earn spread and recycle risk.
- `quote_light`: quote wide, small, and mostly only when dislocation is obvious.

## PEBBLES

- `PEBBLES_XS`: shock absorber outer leg. Fair = `50000 - sum(other 4 mids)`. `working_band=5`, `active_cap=7`. Use only when basket gap is stretched; do not let it become the inventory sink.
- `PEBBLES_S`: primary basket leg. Same exact-basket fair. `working_band=6`, `active_cap=8`. This is one of the cleanest execution legs for aggressive basket reversion.
- `PEBBLES_M`: balancer leg. Same fair. `working_band=4`, `active_cap=6`. Prefer this for re-hedging an existing basket rather than as the first entry leg.
- `PEBBLES_L`: primary basket leg. Same fair. `working_band=6`, `active_cap=8`. Treat similarly to `PEBBLES_S`: quote close to fair and cross when exact-basket edge opens.
- `PEBBLES_XL`: shock absorber outer leg. Same fair. `working_band=5`, `active_cap=7`. Higher volatility and wider spread mean it should only fire on larger basket distortions.

## SNACKPACK

- `SNACKPACK_CHOCOLATE`: primary pair leg against `VANILLA`. Fair from partner using pair constant near `19940.674`. `working_band=6`, `active_cap=8`. Core rule: be aggressive when pair residual and imbalance point the same way.
- `SNACKPACK_VANILLA`: primary pair leg against `CHOCOLATE`. Same fair family. `working_band=6`, `active_cap=8`. This is the other half of the cleanest pair in the universe.
- `SNACKPACK_PISTACHIO`: secondary pair leg against `RASPBERRY`. Pair constant near `19573.656`. `working_band=4`, `active_cap=6`. Trade selectively; do not let it compete with the `CHOCOLATE/VANILLA` budget.
- `SNACKPACK_RASPBERRY`: secondary pair leg against `PISTACHIO`. Same fair family. `working_band=4`, `active_cap=6`. Good relative-value leg, but inventory should stay lighter than the primary pair.
- `SNACKPACK_STRAWBERRY`: shadow leg. Fair = snackpack group regression plus light shadow from pair structure. `working_band=2`, `active_cap=4`. Passive only unless the whole group is dislocated.

## ROBOT

- `ROBOT_VACUUMING`: hybrid MM/RV leg. Fair = group regression fair plus slow anchor. `working_band=5`, `active_cap=7`. Best execution in the group, so it can carry more of the active inventory.
- `ROBOT_MOPPING`: passive MM leg. Same fair family. `working_band=3`, `active_cap=5`. Keep quotes on both sides, but avoid forcing entries because residual reversion is weaker here.
- `ROBOT_DISHES`: RV-first leg. Same fair family. `working_band=4`, `active_cap=6`. Use mainly for residual fades rather than continuous aggressive market making.
- `ROBOT_LAUNDRY`: RV-first leg. Same fair family. `working_band=4`, `active_cap=6`. Strong residual reversion; good candidate for cross-on-extreme and flatten-on-reversion.
- `ROBOT_IRONING`: hybrid MM/RV leg. Same fair family. `working_band=4`, `active_cap=6`. Tight spread makes it suitable for quoting, but inventory should still be governed by residual signal.

## SLEEP_POD

- `SLEEP_POD_SUEDE`: quote-light drift follower. Fair = group regression fair with a slightly slower anchor because the whole group moves together. `working_band=2`, `active_cap=3`. Quote wide and avoid leading turns.
- `SLEEP_POD_LAMB_WOOL`: hybrid MM/RV core leg. Same fair family. `working_band=5`, `active_cap=7`. One of the better sleep-pod legs for active reversion.
- `SLEEP_POD_POLYESTER`: RV-first leg. Same fair family. `working_band=4`, `active_cap=6`. Strongest mean-reversion signature in the group; let this one take the cleaner fades.
- `SLEEP_POD_NYLON`: passive MM leg. Same fair family. `working_band=3`, `active_cap=5`. Good support leg when the group is trending but less compelling for hard crossing.
- `SLEEP_POD_COTTON`: quote-light outer leg. Same fair family. `working_band=2`, `active_cap=3`. High volatility relative to edge, so keep risk budget small.

## GALAXY_SOUNDS

- `GALAXY_SOUNDS_DARK_MATTER`: RV-first core leg. Fair = group regression fair plus mild imbalance tilt. `working_band=4`, `active_cap=6`. This is the cleanest relative-value leg in the group.
- `GALAXY_SOUNDS_BLACK_HOLES`: quote-light high-vol leg. Same fair family. `working_band=2`, `active_cap=3`. Use as a late hedge or only on unusually large residuals.
- `GALAXY_SOUNDS_PLANETARY_RINGS`: passive micro-tilt leg. Same fair family. `working_band=3`, `active_cap=4`. Let imbalance shape the quotes, but avoid large outright inventory.
- `GALAXY_SOUNDS_SOLAR_WINDS`: passive MM/RV support leg. Same fair family. `working_band=3`, `active_cap=5`. Useful as a support hedge when `DARK_MATTER` is already full.
- `GALAXY_SOUNDS_SOLAR_FLAMES`: RV-first secondary leg. Same fair family. `working_band=4`, `active_cap=6`. Good secondary fade product after `DARK_MATTER`.

## TRANSLATOR

- `TRANSLATOR_ASTRO_BLACK`: passive MM leg. Fair = group regression fair plus slow anchor. `working_band=3`, `active_cap=5`. Tight enough to quote often, but not strong enough to force large active bets.
- `TRANSLATOR_ECLIPSE_CHARCOAL`: RV-first core leg. Same fair family. `working_band=4`, `active_cap=6`. Best translator leg for residual fades.
- `TRANSLATOR_GRAPHITE_MIST`: quote-light leg. Same fair family. `working_band=2`, `active_cap=3`. Keep it wide and small unless the group residual is extreme.
- `TRANSLATOR_SPACE_GRAY`: quote-light leg. Same fair family. `working_band=2`, `active_cap=3`. Use mainly as an optional hedge outlet.
- `TRANSLATOR_VOID_BLUE`: hybrid MM/RV leg. Same fair family with a slightly stronger imbalance tilt. `working_band=5`, `active_cap=7`. This is the best place in the group to combine residual and microstructure.

## PANEL

- `PANEL_1X2`: RV-first leg. Fair = group regression fair plus slow anchor. `working_band=4`, `active_cap=6`. Wider spread but enough residual reversion to justify selective crossing.
- `PANEL_2X2`: passive MM/RV support leg. Same fair family. `working_band=3`, `active_cap=5`. Good recycler when `1X2` or `2X4` already hold inventory.
- `PANEL_1X4`: quote-light leg. Same fair family. `working_band=2`, `active_cap=3`. Weakest residual behavior in the group, so do not spend much risk budget here.
- `PANEL_2X4`: RV-first core leg. Same fair family. `working_band=4`, `active_cap=6`. Best panel product for cross-on-extreme residuals.
- `PANEL_4X4`: passive MM leg. Same fair family. `working_band=3`, `active_cap=5`. Lower residual noise makes it a decent stabilizer leg.

## OXYGEN_SHAKE

- `OXYGEN_SHAKE_MORNING_BREATH`: quote-light leg. Fair = group regression fair plus slow anchor. `working_band=2`, `active_cap=3`. Weak imbalance signal means it should not hold much inventory.
- `OXYGEN_SHAKE_EVENING_BREATH`: RV-first core leg. Same fair family. `working_band=4`, `active_cap=6`. Best oxygen product for mean-reversion entries.
- `OXYGEN_SHAKE_MINT`: passive MM support leg. Same fair family. `working_band=3`, `active_cap=5`. Let it collect spread and help rebalance the group.
- `OXYGEN_SHAKE_CHOCOLATE`: hybrid MM/RV leg. Same fair family with stronger imbalance tilt. `working_band=5`, `active_cap=7`. This is the best oxygen name for combining residual and microstructure.
- `OXYGEN_SHAKE_GARLIC`: quote-light outer leg. Same fair family. `working_band=2`, `active_cap=3`. High noise and wide spread mean it should stay small.

## UV_VISOR

- `UV_VISOR_YELLOW`: quote-light leg. Fair = group regression fair plus mild imbalance tilt. `working_band=2`, `active_cap=3`. Use only on large group deviations.
- `UV_VISOR_AMBER`: passive MM leg. Same fair family. `working_band=3`, `active_cap=5`. Tight enough to quote, but not a strong active residual leg.
- `UV_VISOR_ORANGE`: quote-light leg. Same fair family. `working_band=2`, `active_cap=3`. Keep size small because reversion quality is weaker.
- `UV_VISOR_RED`: RV-first leg. Same fair family. `working_band=4`, `active_cap=6`. Good secondary fade product in the visor group.
- `UV_VISOR_MAGENTA`: RV-first core leg. Same fair family. `working_band=4`, `active_cap=6`. Strongest visor product for residual mean reversion.

## MICROCHIP

- `MICROCHIP_CIRCLE`: RV-first leg. Fair = group regression fair with wider quote width because microchip fills are sparse. `working_band=4`, `active_cap=6`. Cross only on clear residual extremes.
- `MICROCHIP_OVAL`: quote-light leg. Same fair family. `working_band=2`, `active_cap=3`. Narrow spread helps execution, but signal quality is still mediocre.
- `MICROCHIP_SQUARE`: quote-light volatile leg. Same fair family. `working_band=2`, `active_cap=3`. Large noise, wide spread, and weaker structure make it low priority.
- `MICROCHIP_RECTANGLE`: RV-first core leg. Same fair family. `working_band=4`, `active_cap=6`. One of the best microchip products for residual fades.
- `MICROCHIP_TRIANGLE`: RV-first core leg. Same fair family. `working_band=4`, `active_cap=6`. Similar to `RECTANGLE`: good reversion, but avoid overtrading because the group is sparse.
