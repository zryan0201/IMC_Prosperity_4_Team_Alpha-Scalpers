# Public-Data Predictive Factor Research

Method:
- only Round 3 public prices
- per-day IC, not single pooled correlation only
- leave-one-day-out sign check
- half-spread sanity check for crossing

## HYDROGEL_PACK
- imbalance h=1: IC=0.2628, t_day=120.51, OOS_IC=0.2628, sign_folds=3/3, gross=0.129, net=-7.731, robust=True
- micro_dev h=1: IC=0.2628, t_day=120.67, OOS_IC=0.2628, sign_folds=3/3, gross=0.129, net=-7.731, robust=True
- imbalance h=5: IC=0.1435, t_day=21.85, OOS_IC=0.1435, sign_folds=3/3, gross=0.120, net=-7.740, robust=True
- micro_dev h=5: IC=0.1435, t_day=21.85, OOS_IC=0.1435, sign_folds=3/3, gross=0.120, net=-7.740, robust=True
- imbalance h=10: IC=0.1055, t_day=15.44, OOS_IC=0.1055, sign_folds=3/3, gross=0.120, net=-7.740, robust=True
- micro_dev h=10: IC=0.1055, t_day=15.44, OOS_IC=0.1055, sign_folds=3/3, gross=0.120, net=-7.740, robust=True
- imbalance h=20: IC=0.0764, t_day=14.88, OOS_IC=0.0764, sign_folds=3/3, gross=0.119, net=-7.742, robust=True
- micro_dev h=20: IC=0.0764, t_day=14.89, OOS_IC=0.0764, sign_folds=3/3, gross=0.119, net=-7.742, robust=True
- Robust candidates:
  - imbalance h=1 (IC=0.2628, OOS_IC=0.2628)
  - micro_dev h=1 (IC=0.2628, OOS_IC=0.2628)
  - imbalance h=5 (IC=0.1435, OOS_IC=0.1435)
  - micro_dev h=5 (IC=0.1435, OOS_IC=0.1435)
  - imbalance h=10 (IC=0.1055, OOS_IC=0.1055)
- Passive markout factors (for quote skew / quote suppression):
  - side_micro_dev: IC=0.1517, topQ=8.032, botQ=7.829, delta=0.203
  - side_imbalance: IC=0.1517, topQ=8.032, botQ=7.829, delta=0.203
  - side_ret_1: IC=-0.0441, topQ=7.110, botQ=8.073, delta=-0.963
  - side_value_dev: IC=-0.0833, topQ=7.587, botQ=8.984, delta=-1.398

## VELVETFRUIT_EXTRACT
- imbalance h=1: IC=0.2655, t_day=391.12, OOS_IC=0.2655, sign_folds=3/3, gross=0.236, net=-2.258, robust=True
- micro_dev h=1: IC=0.2329, t_day=335.05, OOS_IC=0.2329, sign_folds=3/3, gross=0.236, net=-2.258, robust=True
- imbalance h=5: IC=0.1347, t_day=279.42, OOS_IC=0.1347, sign_folds=3/3, gross=0.233, net=-2.261, robust=True
- micro_dev h=5: IC=0.1157, t_day=48.12, OOS_IC=0.1157, sign_folds=3/3, gross=0.233, net=-2.261, robust=True
- imbalance h=10: IC=0.0986, t_day=24.77, OOS_IC=0.0986, sign_folds=3/3, gross=0.237, net=-2.257, robust=True
- micro_dev h=10: IC=0.0841, t_day=22.60, OOS_IC=0.0841, sign_folds=3/3, gross=0.237, net=-2.257, robust=True
- imbalance h=20: IC=0.0767, t_day=12.44, OOS_IC=0.0767, sign_folds=3/3, gross=0.248, net=-2.246, robust=True
- micro_dev h=20: IC=0.0673, t_day=9.87, OOS_IC=0.0673, sign_folds=3/3, gross=0.248, net=-2.246, robust=True
- Robust candidates:
  - imbalance h=1 (IC=0.2655, OOS_IC=0.2655)
  - micro_dev h=1 (IC=0.2329, OOS_IC=0.2329)
  - imbalance h=5 (IC=0.1347, OOS_IC=0.1347)
  - micro_dev h=5 (IC=0.1157, OOS_IC=0.1157)
  - imbalance h=10 (IC=0.0986, OOS_IC=0.0986)
- Passive markout factors (for quote skew / quote suppression):
  - side_imbalance: IC=0.2727, topQ=2.711, botQ=0.804, delta=1.907
  - side_micro_dev: IC=0.1924, topQ=2.711, botQ=1.994, delta=0.717
  - side_value_dev: IC=-0.0683, topQ=1.623, botQ=2.245, delta=-0.622
  - side_ret_1: IC=-0.1953, topQ=1.115, botQ=2.458, delta=-1.343

## VEV_4000
- imbalance h=1: IC=0.2318, t_day=103.22, OOS_IC=0.2318, sign_folds=3/3, gross=0.097, net=-10.310, robust=True
- micro_dev h=1: IC=0.2318, t_day=103.20, OOS_IC=0.2318, sign_folds=3/3, gross=0.097, net=-10.310, robust=True
- micro_dev h=5: IC=0.2101, t_day=37.22, OOS_IC=0.2101, sign_folds=3/3, gross=0.094, net=-10.312, robust=True
- imbalance h=5: IC=0.2101, t_day=37.23, OOS_IC=0.2101, sign_folds=3/3, gross=0.094, net=-10.312, robust=True
- imbalance h=10: IC=0.1769, t_day=52.54, OOS_IC=0.1769, sign_folds=3/3, gross=0.092, net=-10.315, robust=True
- micro_dev h=10: IC=0.1769, t_day=52.50, OOS_IC=0.1769, sign_folds=3/3, gross=0.092, net=-10.315, robust=True
- micro_dev h=20: IC=0.1383, t_day=47.13, OOS_IC=0.1383, sign_folds=3/3, gross=0.093, net=-10.313, robust=True
- imbalance h=20: IC=0.1383, t_day=47.10, OOS_IC=0.1383, sign_folds=3/3, gross=0.093, net=-10.313, robust=True
- Robust candidates:
  - imbalance h=1 (IC=0.2318, OOS_IC=0.2318)
  - micro_dev h=1 (IC=0.2318, OOS_IC=0.2318)
  - micro_dev h=5 (IC=0.2101, OOS_IC=0.2101)
  - imbalance h=5 (IC=0.2101, OOS_IC=0.2101)
  - imbalance h=10 (IC=0.1769, OOS_IC=0.1769)
- Passive markout factors (for quote skew / quote suppression):
  - side_imbalance: IC=-0.0011, topQ=10.221, botQ=10.214, delta=0.007
  - side_micro_dev: IC=-0.0011, topQ=10.221, botQ=10.214, delta=0.007
  - side_ret_1: IC=-0.0024, topQ=10.230, botQ=10.285, delta=-0.055
  - side_value_dev: IC=-0.0489, topQ=10.192, botQ=10.284, delta=-0.093

## Reading guide
- IC tells you rank predictiveness, not tradability.
- net<0 after half-spread means the factor may still help quote skew, but should not be crossed aggressively.
- Passive markout factors are more actionable for market making than directional crossing factors.
- With only 3 public days, anything not stable across all day folds should be treated as suspect.