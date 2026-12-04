# Round 5 Portfolio Edge Notes

## Headline

A product portfolio can add edge, but only when the products contribute **different kinds of edge** or **help hedge the same structure**.
A portfolio of many weak single-name ideas does not create edge; it usually just creates more bad fills.

## When A Portfolio Helps

- **Structure-sharing portfolios**: multiple legs belong to the same basket or pair relationship, so the portfolio gives better entry/exit flexibility and natural inventory hedging.
- **Execution-diversified portfolios**: one cluster is structural RV, another is event-driven bot-route, another is passive spread capture. This reduces dependence on one market regime.
- **Inventory-netting portfolios**: carrying several related products lets us recycle risk instead of paying spread to flatten each name separately.
- **Opportunity-density portfolios**: if signals are individually sparse but high quality, combining a few orthogonal products increases trade count without forcing marginal setups.

## When A Portfolio Does Not Help

- Many `quote_light` products with no proven live edge.
- Several products from the same weak signal family, where all of them fail together when execution gets harder.
- Portfolio built from public-EDA patterns that decay by the next official decision step.
- Portfolio that increases gross inventory but does not create any internal hedge path.

## Best Portfolio Archetypes Right Now

### 1. Structural RV Portfolio

- `PEBBLES_S`, `PEBBLES_L`, `PEBBLES_M`, `PEBBLES_XS`, `PEBBLES_XL`
- `SNACKPACK_CHOCOLATE`, `SNACKPACK_VANILLA`, `SNACKPACK_PISTACHIO`, `SNACKPACK_RASPBERRY`

Why it can add edge:
- same-structure legs create multiple entry points into one mispricing
- better re-hedging choices than trading a single leg alone
- inventory can rotate inside the basket/pair family

Main risk:
- public structure is strong, but official execution did not validate aggressive deployment yet

### 2. Behavior / Bot-Route Portfolio

- `MICROCHIP_CIRCLE`
- `MICROCHIP_OVAL`
- `MICROCHIP_TRIANGLE`
- `ROBOT_VACUUMING`
- `ROBOT_DISHES`
- `ROBOT_LAUNDRY`

Why it can add edge:
- these are the few products with viable next-tick behavior patterns
- signals are sparse individually, but together create more event density
- can be run with very small caps and short holds

Main risk:
- speed decay is severe; portfolio helps frequency more than raw per-trade edge

### 3. Passive Stabilizer Portfolio

- `SLEEP_POD_COTTON`
- `SLEEP_POD_NYLON`
- `ROBOT_IRONING`
- `TRANSLATOR_VOID_BLUE`
- `TRANSLATOR_ECLIPSE_CHARCOAL`

Why it can add edge:
- does not usually create new alpha by itself
- helps smooth PnL when structural or bot layers are quiet
- useful as a spread-harvest / low-intensity background layer

Main risk:
- this is stability edge, not discovery edge; if fills are adverse, it can quietly leak

## Best Combined Portfolio Shape

If we build a true multi-product portfolio, the most promising shape is:

1. One structural sleeve
   `PEBBLES` or `SNACKPACK`, not both at full aggression initially.
2. One behavior sleeve
   small-size `MICROCHIP/ROBOT` event-driven products only.
3. One passive sleeve
   a very small set of `SLEEP_POD/TRANSLATOR/ROBOT` stabilizers.

This is better than a flat 15-product universe because each sleeve has a different job.

## Practical Conclusion

Yes, portfolio construction can add edge.
But the edge does **not** come from owning more products.
It comes from combining:
- structure that gives hedge paths
- behavior signals that add event density
- passive names that smooth inventory and downtime

The bad version is a wide universe of weak products.
The good version is a narrow portfolio where each product has a clear role.
