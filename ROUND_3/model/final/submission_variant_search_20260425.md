# Submission variant search (inventory policy)

## Reference sums
- `current_g1`: sum `106656`, mean `35552.00`, std `6790.31`, p05 `27951.00`
- `stable_no_option_edge`: sum `108143`, mean `36047.67`, std `6742.43`, p05 `28686.10`
- `low_latency_micro_core`: sum `107912`, mean `35970.67`, std `6675.94`, p05 `28736.00`

## Top 10 variants by downside-aware composite score
- rank `1` `sub_sc260_dl190_hw60_lf40_oe5p5_bs18`: sum `108186`, mean `36062.00`, std `6639.00`, p05 `28864.80`, min `28102`, composite `37216.40`
  - params: `{'OPTION4000_SOFT_CAP': 260, 'DELTA_LIMIT': 190.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 18}`
  - diff vs stable sum `+43`, diff vs low-lat sum `+274`
- rank `2` `sub_sc260_dl180_hw60_lf40_oe5p5_bs18`: sum `108144`, mean `36048.00`, std `6640.60`, p05 `28860.40`, min `28102`, composite `37208.34`
  - params: `{'OPTION4000_SOFT_CAP': 260, 'DELTA_LIMIT': 180.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 18}`
  - diff vs stable sum `+1`, diff vs low-lat sum `+232`
- rank `3` `sub_sc240_dl180_hw60_lf40_oe5p5_bs18`: sum `108157`, mean `36052.33`, std `6690.48`, p05 `28827.40`, min `28070`, composite `37171.44`
  - params: `{'OPTION4000_SOFT_CAP': 240, 'DELTA_LIMIT': 180.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 18}`
  - diff vs stable sum `+14`, diff vs low-lat sum `+245`
- rank `4` `sub_sc260_dl190_hw60_lf40_oe5p5_bs14`: sum `108159`, mean `36053.00`, std `6681.39`, p05 `28808.30`, min `28040`, composite `37153.41`
  - params: `{'OPTION4000_SOFT_CAP': 260, 'DELTA_LIMIT': 190.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 14}`
  - diff vs stable sum `+16`, diff vs low-lat sum `+247`
- rank `5` `sub_sc260_dl180_hw60_lf40_oe5p5_bs14`: sum `108115`, mean `36038.33`, std `6682.14`, p05 `28803.90`, min `28040`, composite `37145.27`
  - params: `{'OPTION4000_SOFT_CAP': 260, 'DELTA_LIMIT': 180.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 14}`
  - diff vs stable sum `-28`, diff vs low-lat sum `+203`
- rank `6` `sub_sc260_dl190_hw60_lf40_oe5p9_bs18`: sum `107663`, mean `35887.67`, std `6562.34`, p05 `28798.10`, min `28054`, composite `37113.78`
  - params: `{'OPTION4000_SOFT_CAP': 260, 'DELTA_LIMIT': 190.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.9, 'OPTION4000_BASE_SIZE': 18}`
  - diff vs stable sum `-480`, diff vs low-lat sum `-249`
- rank `7` `sub_sc240_dl180_hw60_lf40_oe5p5_bs14`: sum `108118`, mean `36039.33`, std `6739.45`, p05 `28755.40`, min `27990`, composite `37091.29`
  - params: `{'OPTION4000_SOFT_CAP': 240, 'DELTA_LIMIT': 180.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 14}`
  - diff vs stable sum `-25`, diff vs low-lat sum `+206`
- rank `8` `sub_sc220_dl190_hw60_lf40_oe5p5_bs18`: sum `107986`, mean `35995.33`, std `6674.77`, p05 `28743.40`, min `27970`, composite `37074.76`
  - params: `{'OPTION4000_SOFT_CAP': 220, 'DELTA_LIMIT': 190.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 18}`
  - diff vs stable sum `-157`, diff vs low-lat sum `+74`
- rank `9` `sub_sc220_dl180_hw60_lf40_oe5p5_bs18`: sum `107903`, mean `35967.67`, std `6679.54`, p05 `28727.90`, min `27961`, composite `37051.86`
  - params: `{'OPTION4000_SOFT_CAP': 220, 'DELTA_LIMIT': 180.0, 'VE_FILL_HEDGE_WEIGHT': 0.6, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 18}`
  - diff vs stable sum `-240`, diff vs low-lat sum `-9`
- rank `10` `sub_sc260_dl190_hw70_lf40_oe5p5_bs18`: sum `108085`, mean `36028.33`, std `6729.54`, p05 `28717.50`, min `27938`, composite `37051.63`
  - params: `{'OPTION4000_SOFT_CAP': 260, 'DELTA_LIMIT': 190.0, 'VE_FILL_HEDGE_WEIGHT': 0.7, 'OPTION4000_LATE_TARGET_FRAC': 0.4, 'OPTION4000_EDGE': 5.5, 'OPTION4000_BASE_SIZE': 18}`
  - diff vs stable sum `-58`, diff vs low-lat sum `+173`
