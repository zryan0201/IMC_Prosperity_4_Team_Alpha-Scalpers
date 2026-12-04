# Reverse split takeaways (2026-04-25)

## What survived the reverse split?
Cleaner reverse splits:
- train `[1,2]` -> test `0`
- train `[0,2]` -> test `1`

### Reverse-only aggregate mean total
- `no_option_state_edge`: `39,884.0`
- `full_walkforward`: `39,815.0`
- `current_g1`: `39,794.0`
- `simplealpha_micro_only`: `39,775.0`
- `simplealpha_pruned_state`: `39,623.5`
- `simplealpha_optionfair_only`: `39,542.5`

## Interpretation
### 1) The strongest robust simplification is still:
- **remove `OPTION_STATE_EDGE`**

It does not win any single day, but it has the best reverse-only average and stays consistently near the top.

### 2) The day-2 winner did **not** survive clean reverse validation
- `simplealpha_pruned_state` won on test day 2
- but it was the **worst** simplified version on test day 0
- and still below full / no-option-edge on test day 1

So it is **not** robust enough to promote as the main model.

### 3) If we keep one simplified candidate alive, it should be:
- `simplealpha_micro_only`

Reason:
- on reverse-only it is only slightly below full / no-option-edge
- across all 3 held-out days it has the best overall mean (`35,839.67`)
- it is simpler than full walk-forward without collapsing as badly as `pruned_state`

But this is still **research candidate**, not confirmed upgrade.

## Practical recommendation
### Promote now
- `no_option_state_edge`

### Keep researching
- `simplealpha_micro_only`

### Do not promote yet
- `simplealpha_pruned_state`
- `simplealpha_optionfair_only`

## Important caveat
Test day 0 is structurally the harshest reverse split because train `[1,2]` does not include the `long(~8d)` regime. So that split is a real stress test of extrapolation, not just a normal interpolation check.
