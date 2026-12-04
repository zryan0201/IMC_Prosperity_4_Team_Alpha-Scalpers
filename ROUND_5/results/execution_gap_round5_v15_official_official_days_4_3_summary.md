# Execution Gap Diagnostic: round5_v15.py

- Days: 4
- Step rows: 3000
- Execution events: 820
- Gate events: 497

## Miss Reasons
- `no_opposing_tape`: 794
- `inside_spread_no_fill`: 3
- `quote_too_far`: 2
- `insufficient_flow_after_costs`: 1
- `queue_blocked`: 1

## Gate Reasons
- `cooldown`: 297
- `cadence`: 173
- `pre_open`: 27

## Gate Event Types
- `gate_closed_during_move`: 306
- `late_by_steps`: 131
- `gate_closed_with_activity`: 60

## Product Readout

| Product | Passive Misses | Miss Qty | Dominant Miss | Avg Signed Move (+3) | Gate Events | Late-by-Steps | Dominant Gate | Suggestion |
|---|---:|---:|---|---:|---:|---:|---|---|
| SNACKPACK_CHOCOLATE | 599 | 599 | no_opposing_tape | -0.36 | 133 | 28 | cadence | do_not_force_more_fills |
| TRANSLATOR_ECLIPSE_CHARCOAL | 143 | 143 | no_opposing_tape | -13.62 | 53 | 12 | cooldown | do_not_force_more_fills |
| MICROCHIP_SQUARE | 59 | 59 | no_opposing_tape | 2.49 | 311 | 91 | cooldown | loosen_gate_or_cadence |

## How To Read It
- `quote_too_far`: our side and timing may be right, but the quote sat one or more ticks away from the touch.
- `queue_blocked`: we were near the touch, but the official-style fill model says queue/hidden size ate the opportunity first.
- `late_by_steps`: the product had tape activity while the gate was closed, and we only opened later.
- `avg signed move (+3)`: positive means missing the order usually hurt us three steps later; negative means the miss may have saved us.
