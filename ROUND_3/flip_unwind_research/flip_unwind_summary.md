# Flip / Unwind Trigger Research

Logs analyzed:
- `private_official_logs/393621/393621.log`
- `private_official_logs/395567/395567.log`

## HYDROGEL_PACK
- flip: n=2, book_imb=0.000, queue=0.00, flow5=82.50, d_flow5=9.00, aggr5=0.27, d_aggr5=0.02
- saturation_enter: n=4, book_imb=0.000, queue=0.00, flow5=31.75, d_flow5=-9.75, aggr5=0.50, d_aggr5=0.11
- unwind_start: n=10, book_imb=0.131, queue=2.60, flow5=3.20, d_flow5=4.60, aggr5=0.37, d_aggr5=0.15
- Sample events:
  - 393621 saturation_enter @ 1300: pos -137->-160, imb=0.000, queue=0.00, flow5=-128.0, d_flow5=-11.0, aggr5=0.60, d_aggr5=0.13
  - 393621 unwind_start @ 26800: pos -200->-192, imb=0.304, queue=7.00, flow5=8.0, d_flow5=8.0, aggr5=0.20, d_aggr5=0.20
  - 393621 unwind_start @ 44200: pos -200->-192, imb=0.200, queue=4.00, flow5=8.0, d_flow5=8.0, aggr5=0.20, d_aggr5=0.20
  - 393621 unwind_start @ 45200: pos -184->-178, imb=0.250, queue=4.00, flow5=14.0, d_flow5=6.0, aggr5=0.40, d_aggr5=0.20
  - 393621 unwind_start @ 47000: pos -178->-163, imb=0.000, queue=0.00, flow5=15.0, d_flow5=15.0, aggr5=0.07, d_aggr5=0.07
  - 393621 flip @ 47700: pos -30->3, imb=0.000, queue=0.00, flow5=118.0, d_flow5=0.0, aggr5=0.37, d_aggr5=0.00
  - 393621 saturation_enter @ 48200: pos 154->191, imb=0.000, queue=0.00, flow5=188.0, d_flow5=4.0, aggr5=0.60, d_aggr5=0.10
  - 395567 saturation_enter @ 3600: pos -130->-160, imb=0.000, queue=0.00, flow5=-77.0, d_flow5=-30.0, aggr5=0.40, d_aggr5=0.20

## VELVETFRUIT_EXTRACT
- flip: n=6, book_imb=-0.134, queue=-4.33, flow5=21.33, d_flow5=11.67, aggr5=0.19, d_aggr5=0.06
- saturation_enter: n=6, book_imb=0.011, queue=-7.17, flow5=-32.67, d_flow5=-12.67, aggr5=0.22, d_aggr5=0.08
- unwind_start: n=12, book_imb=0.323, queue=40.25, flow5=4.42, d_flow5=5.08, aggr5=0.08, d_aggr5=0.06
- Sample events:
  - 393621 saturation_enter @ 200: pos -104->-171, imb=0.506, queue=-2.00, flow5=-171.0, d_flow5=-67.0, aggr5=0.67, d_aggr5=0.17
  - 393621 unwind_start @ 42000: pos -200->-192, imb=0.000, queue=50.00, flow5=8.0, d_flow5=8.0, aggr5=0.00, d_aggr5=0.00
  - 393621 unwind_start @ 43000: pos -200->-192, imb=0.589, queue=74.00, flow5=0.0, d_flow5=8.0, aggr5=0.20, d_aggr5=0.00
  - 393621 unwind_start @ 48400: pos -200->-195, imb=0.861, queue=62.00, flow5=5.0, d_flow5=5.0, aggr5=0.10, d_aggr5=0.10
  - 393621 unwind_start @ 55800: pos -200->-192, imb=0.429, queue=12.00, flow5=8.0, d_flow5=8.0, aggr5=0.10, d_aggr5=0.10
  - 393621 unwind_start @ 56600: pos -200->-192, imb=0.758, queue=96.00, flow5=8.0, d_flow5=8.0, aggr5=0.10, d_aggr5=0.10
  - 393621 flip @ 59300: pos -11->51, imb=0.000, queue=43.00, flow5=130.0, d_flow5=62.0, aggr5=0.27, d_aggr5=0.07
  - 393621 saturation_enter @ 60100: pos 135->197, imb=0.531, queue=78.00, flow5=126.0, d_flow5=62.0, aggr5=0.27, d_aggr5=0.13

## Interpretation
- Look for event types whose pre-event features are consistent across both logs, not just one log.
- A useful trigger should show a repeatable shift in flow, aggressiveness, or queue pressure before unwind/flip.
- If the feature means stay near zero or vary a lot across logs, it is probably too weak to hard-code into trader.py.