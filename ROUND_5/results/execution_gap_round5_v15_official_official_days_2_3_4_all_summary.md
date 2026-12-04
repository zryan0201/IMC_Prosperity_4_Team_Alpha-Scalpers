# Execution Gap Diagnostic: round5_v15.py

- Days: 2, 3, 4
- Step rows: 150000
- Execution events: 6941
- Gate events: 5166

## Miss Reasons
- `no_opposing_tape`: 6755
- `inside_spread_no_fill`: 16
- `quote_too_far`: 10
- `insufficient_flow_after_costs`: 9
- `queue_blocked`: 5

## Gate Reasons
- `cadence`: 3831
- `cooldown`: 1075
- `pre_open`: 260

## Gate Event Types
- `gate_closed_during_move`: 3687
- `gate_closed_with_activity`: 854
- `late_by_steps`: 625

## Product Readout

| Product | Passive Misses | Miss Qty | Dominant Miss | Avg Signed Move (+3) | Gate Events | Late-by-Steps | Dominant Gate | Suggestion |
|---|---:|---:|---|---:|---:|---:|---|---|
| SNACKPACK_CHOCOLATE | 1692 | 1693 | no_opposing_tape | -1.56 | 419 | 102 | cadence | do_not_force_more_fills |
| MICROCHIP_SQUARE | 1669 | 1669 | no_opposing_tape | -0.54 | 407 | 58 | cadence | do_not_force_more_fills |
| TRANSLATOR_VOID_BLUE | 1269 | 1269 | no_opposing_tape | -3.21 | 616 | 127 | cadence | do_not_force_more_fills |
| SNACKPACK_STRAWBERRY | 1070 | 1070 | no_opposing_tape | -2.86 | 702 | 159 | cadence | do_not_force_more_fills |
| TRANSLATOR_ECLIPSE_CHARCOAL | 541 | 541 | no_opposing_tape | -6.32 | 173 | 25 | cooldown | do_not_force_more_fills |
| SLEEP_POD_NYLON | 359 | 359 | no_opposing_tape | -0.99 | 941 | 2 | cadence | do_not_force_more_fills |
| SNACKPACK_VANILLA | 195 | 195 | no_opposing_tape | -2.56 | 842 | 152 | cadence | do_not_force_more_fills |
| ROBOT_IRONING | 0 | 0 | - |  | 1066 | 0 | cadence | inspect_manually |

## How To Read It
- `quote_too_far`: our side and timing may be right, but the quote sat one or more ticks away from the touch.
- `queue_blocked`: we were near the touch, but the official-style fill model says queue/hidden size ate the opportunity first.
- `late_by_steps`: the product had tape activity while the gate was closed, and we only opened later.
- `avg signed move (+3)`: positive means missing the order usually hurt us three steps later; negative means the miss may have saved us.
