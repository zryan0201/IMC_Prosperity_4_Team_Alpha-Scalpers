# Handoff Strategy Rules

这些规则不是“真实 bot 身份”，而是基于公开成交数据识别出来的 **价格点位转手模式**。
它们的目标是把 EDA 里的 handoff map 直接翻译成策略入口层：什么时候跟，什么时候反手，最少要看到多大触发量。

## Ready Rules

| group   | product   | primary_rule_id   | primary_handoff_slot   | primary_mode   | primary_target_side   |   primary_score_abs |   primary_event_count |   primary_event_share |   primary_hold_steps |   primary_min_qty |   primary_limit | primary_tier   |
|:--------|:----------|:------------------|:-----------------------|:---------------|:----------------------|--------------------:|----------------------:|----------------------:|---------------------:|------------------:|----------------:|:---------------|
| PEBBLES | PEBBLES_M | HR_003            | BUY @ ASK_TOUCH        | FOLLOW         | BUY                   |            0.516058 |                   321 |              0.498447 |                   10 |                 4 |               2 | B              |

## Watchlist

| group      | product              | primary_rule_id   | primary_handoff_slot   | primary_mode   |   primary_score_abs |   primary_event_count |   primary_event_share | primary_tier   |
|:-----------|:---------------------|:------------------|:-----------------------|:---------------|--------------------:|----------------------:|----------------------:|:---------------|
| MICROCHIP  | MICROCHIP_SQUARE     | HR_001            | BUY @ ASK_TOUCH        | REVERSE        |            0.344243 |                   300 |              0.527241 | C              |
| SLEEP_POD  | SLEEP_POD_SUEDE      | HR_006            | SELL @ BID_TOUCH       | REVERSE        |            0.283417 |                   375 |              0.511596 | C              |
| TRANSLATOR | TRANSLATOR_VOID_BLUE | HR_007            | BUY @ ASK_TOUCH        | FOLLOW         |            0.266725 |                   358 |              0.488404 | C              |
| PEBBLES    | PEBBLES_XL           | HR_004            | SELL @ BID_TOUCH       | REVERSE        |            0.25002  |                   323 |              0.501553 | C              |
| MICROCHIP  | MICROCHIP_TRIANGLE   | HR_002            | SELL @ BID_TOUCH       | FOLLOW         |            0.24372  |                   269 |              0.472759 | C              |
| ROBOT      | ROBOT_LAUNDRY        | HR_005            | BUY @ ASK_TOUCH        | REVERSE        |            0.234664 |                   358 |              0.488404 | C              |

## Notes

- `FOLLOW` 表示转手后更像延续，`REVERSE` 表示转手后更像陷阱位。
- `primary_min_qty` 是建议的最小触发量，低于它时不建议直接触发。
- `primary_hold_steps` 是在公开数据上最强的 1/5/10-step horizon。
- `primary_limit` 是建议的单产品小仓位上限，不是最终实盘限制。