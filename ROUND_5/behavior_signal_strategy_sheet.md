# Behavior Signal Feasibility

这份报告测试的是：把 EDA 里的行为编号直接当信号，是否在 **扣掉跨价成本** 且 **允许 only-next-tick 反应** 的前提下，仍然有交易价值。

## Headline

- `same_tick` 候选数: 46 个产品，正净 PnL 候选 154 个
- `next_tick` 候选数: 46 个产品，正净 PnL 候选 121 个
- `VIABLE` 产品数: 6
- `WATCHLIST` 产品数: 5
- `WEAK` 产品数: 35

## Viable Products

| group     | product            | next_tick_best_local_id   | next_tick_best_mode   |   next_tick_best_net_pnl_total |   next_tick_best_net_hit_rate |   accepted_trades | touch_bucket   | aggressor_side   |   day2_pnl |   day3_pnl |   day4_pnl |
|:----------|:-------------------|:--------------------------|:----------------------|-------------------------------:|------------------------------:|------------------:|:---------------|:-----------------|-----------:|-----------:|-----------:|
| MICROCHIP | MICROCHIP_CIRCLE   | B06                       | FOLLOW                |                            134 |                      0.6      |                15 | BID_TOUCH      | SELL             |         76 |         96 |        -38 |
| ROBOT     | ROBOT_VACUUMING    | B15                       | REVERSE               |                            130 |                      0.705882 |                17 | ASK_TOUCH      | BUY              |         43 |         13 |         74 |
| ROBOT     | ROBOT_DISHES       | B17                       | FOLLOW                |                             75 |                      0.7      |                10 | BID_TOUCH      | SELL             |         31 |        -47 |         91 |
| MICROCHIP | MICROCHIP_TRIANGLE | B05                       | REVERSE               |                             73 |                      0.555556 |                18 | ASK_TOUCH      | BUY              |         68 |         44 |        -39 |
| MICROCHIP | MICROCHIP_OVAL     | B11                       | FOLLOW                |                             53 |                      0.5      |                12 | ASK_TOUCH      | BUY              |         53 |         51 |        -51 |
| ROBOT     | ROBOT_LAUNDRY      | B15                       | FOLLOW                |                             41 |                      0.6      |                15 | ASK_TOUCH      | BUY              |         -3 |         30 |         14 |

## Watchlist Products

| group      | product                     | next_tick_best_local_id   | next_tick_best_mode   |   next_tick_best_net_pnl_total |   next_tick_best_net_hit_rate |   accepted_trades | touch_bucket   | aggressor_side   |   speed_decay |
|:-----------|:----------------------------|:--------------------------|:----------------------|-------------------------------:|------------------------------:|------------------:|:---------------|:-----------------|--------------:|
| PANEL      | PANEL_1X4                   | B10                       | REVERSE               |                            102 |                      0.818182 |                11 | ASK_TOUCH      | BUY              |           -27 |
| UV_VISOR   | UV_VISOR_ORANGE             | B07                       | FOLLOW                |                             83 |                      0.714286 |                 7 | BID_TOUCH      | SELL             |           -23 |
| TRANSLATOR | TRANSLATOR_SPACE_GRAY       | B13                       | REVERSE               |                             60 |                      0.666667 |                 6 | BID_TOUCH      | SELL             |             9 |
| TRANSLATOR | TRANSLATOR_ECLIPSE_CHARCOAL | B09                       | FOLLOW                |                             56 |                      0.75     |                 8 | ASK_TOUCH      | BUY              |            -3 |
| SLEEP_POD  | SLEEP_POD_NYLON             | B07                       | FOLLOW                |                             45 |                      0.416667 |                12 | ASK_TOUCH      | BUY              |           -18 |

## Fast-Decay Cases

| group         | product                       | same_tick_best_local_id   | same_tick_best_mode   |   same_tick_best_net_pnl_total | next_tick_best_local_id   | next_tick_best_mode   |   next_tick_best_net_pnl_total |   speed_decay |
|:--------------|:------------------------------|:--------------------------|:----------------------|-------------------------------:|:--------------------------|:----------------------|-------------------------------:|--------------:|
| MICROCHIP     | MICROCHIP_TRIANGLE            | B05                       | REVERSE               |                            169 | B05                       | REVERSE               |                             73 |            96 |
| PANEL         | PANEL_1X2                     | B07                       | FOLLOW                |                             93 | B10                       | FOLLOW                |                             12 |            81 |
| GALAXY_SOUNDS | GALAXY_SOUNDS_SOLAR_FLAMES    | B09                       | REVERSE               |                             86 | B09                       | REVERSE               |                             35 |            51 |
| SLEEP_POD     | SLEEP_POD_SUEDE               | B09                       | FOLLOW                |                             98 | B09                       | FOLLOW                |                             47 |            51 |
| GALAXY_SOUNDS | GALAXY_SOUNDS_PLANETARY_RINGS | B13                       | FOLLOW                |                             58 | B13                       | FOLLOW                |                             11 |            47 |
| ROBOT         | ROBOT_LAUNDRY                 | B15                       | FOLLOW                |                             84 | B15                       | FOLLOW                |                             41 |            43 |
| UV_VISOR      | UV_VISOR_RED                  | B09                       | REVERSE               |                             46 | B14                       | FOLLOW                |                             10 |            36 |
| SNACKPACK     | SNACKPACK_VANILLA             | B11                       | FOLLOW                |                             36 | B11                       | FOLLOW                |                              1 |            35 |
| SLEEP_POD     | SLEEP_POD_LAMB_WOOL           | B11                       | FOLLOW                |                             52 | B11                       | FOLLOW                |                             22 |            30 |
| ROBOT         | ROBOT_MOPPING                 | B12                       | REVERSE               |                             23 | B14                       | REVERSE               |                             -5 |            28 |
| OXYGEN_SHAKE  | OXYGEN_SHAKE_MINT             | B12                       | FOLLOW                |                             41 | B11                       | REVERSE               |                             15 |            26 |
| SNACKPACK     | SNACKPACK_RASPBERRY           | B09                       | FOLLOW                |                             33 | B10                       | REVERSE               |                              8 |            25 |

## Initial Read

- 如果一个产品 `same_tick` 很强，但 `next_tick` 明显掉光，说明这条路对执行速度过于敏感，更像 observation 工具，不适合裸跟单。
- 如果 `next_tick` 还能保留正净值，才值得真的接进策略。
- `FOLLOW`/`REVERSE` 的最终方向以 `next_tick_best_mode` 为准，而不是只看 EDA 的静态标签。
