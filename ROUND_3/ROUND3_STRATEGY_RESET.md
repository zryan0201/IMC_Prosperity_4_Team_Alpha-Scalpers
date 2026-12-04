# Round 3 Strategy Reset

## Hard rules
- Ignore all official submission logs and opponent-behavior conclusions.
- Use only Round 3 public `prices_*` and `trades_*` data.
- Prefer low-parameter, explainable strategies.
- Every alpha claim must first survive a simple spread / cost sanity check.
- Build in layers: base cash MM -> option MM -> hedge / risk control.

## Public-data facts we keep
1. Cash directional prediction is weak after costs.
   - HYDRO and VE both show mean reversion, but gross edge is much smaller than crossing costs.
   - So cash should be treated primarily as market-making / inventory-control products, not prediction products.
2. The option chain is mostly dynamically clean.
   - Static arb is limited.
   - Edge is more likely in quoting, inventory recycling, and liquid strike selection.
3. VEV_4000 is the strongest underexploited passive product in public data.
   - Wide spread, meaningful trade count, strong passive markout.
4. 6000 / 6500 look structurally simple, but queue capture is uncertain.
   - They are secondary, not primary.

## Reset architecture
### Layer 1: cash products
- HYDRO: anchor + adaptive fair + two-sided MM + inventory skew
- VE: anchor + adaptive fair + two-sided MM + option delta hedge receiver

### Layer 2: options
- Start with a small set of liquid / high-quality products only.
- Primary candidate: VEV_4000 passive MM.
- Secondary candidates: selected active strikes after baseline is stable.
- No opponent triggers, no official-log overlays.

### Layer 3: risk
- Delta cap across VE + options
- Smaller inventory caps on optional layers
- Late-session inventory compression only if needed

## Implementation order
1. Create a clean reset baseline candidate.
2. Validate on all 3 public days.
3. Only then add one new layer at a time.
4. Keep every change reversible and evidence-driven.
