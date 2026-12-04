# Strategy Opportunity Research

- Estimated base IV from active option strip: **0.2333**

## Cash directional edge vs spread
- HYDROGEL_PACK h=5: beta=-0.0092, gross=0.222, half-spread=7.860, net=-7.638
- HYDROGEL_PACK h=10: beta=-0.0176, gross=0.440, half-spread=7.860, net=-7.420
- HYDROGEL_PACK h=20: beta=-0.0339, gross=0.854, half-spread=7.860, net=-7.006
- VELVETFRUIT_EXTRACT h=5: beta=-0.0090, gross=0.085, half-spread=2.494, net=-2.409
- VELVETFRUIT_EXTRACT h=10: beta=-0.0172, gross=0.162, half-spread=2.494, net=-2.332
- VELVETFRUIT_EXTRACT h=20: beta=-0.0339, gross=0.330, half-spread=2.494, net=-2.164

## Passive liquidity pool by product (best-quote trade markout)
- VEV_4000: trades=464, spread=20.86, markout10=10.20, win10=0.998
- HYDROGEL_PACK: trades=1010, spread=15.74, markout10=7.86, win10=0.892
- VELVETFRUIT_EXTRACT: trades=1372, spread=4.53, markout10=1.98, win10=0.718
- VEV_5200: trades=18, spread=1.94, markout10=0.97, win10=0.778
- VEV_5300: trades=121, spread=1.96, markout10=0.70, win10=0.608
- VEV_5400: trades=225, spread=1.26, markout10=0.55, win10=0.724
- VEV_5500: trades=267, spread=1.09, markout10=0.52, win10=0.910
- VEV_4500: trades=1, spread=7.00, markout10=0.50, win10=1.000
- VEV_6000: trades=284, spread=1.00, markout10=0.50, win10=1.000
- VEV_6500: trades=284, spread=1.00, markout10=0.50, win10=1.000
- VEV_5000: trades=1, spread=2.00, markout10=0.00, win10=0.000
- VEV_5100: trades=1, spread=2.00, markout10=0.00, win10=0.000

## Option cross-section snapshot
- VEV_4000: spread=20.81, resid_std=0.83, resid_mean=0.01
- VEV_4500: spread=15.85, resid_std=0.76, resid_mean=0.01
- VEV_5000: spread=6.04, resid_std=0.70, resid_mean=0.02
- VEV_5100: spread=4.30, resid_std=1.39, resid_mean=-0.37
- VEV_5200: spread=2.89, resid_std=1.64, resid_mean=0.02
- VEV_5300: spread=2.11, resid_std=1.51, resid_mean=0.69
- VEV_5400: spread=1.38, resid_std=1.47, resid_mean=-2.37
- VEV_5500: spread=1.15, resid_std=0.66, resid_mean=0.71
- VEV_6000: spread=1.00, resid_std=0.00, resid_mean=0.50
- VEV_6500: spread=1.00, resid_std=0.00, resid_mean=0.50

## Interpretation
- Pure cash mean reversion exists, but it is far too small to pay crossing costs.
- The biggest monetizable pool appears to be passive spread capture, not more directional prediction.
- The standout underexploited products are VEV_4000 and the pinned VEV_6000/VEV_6500 strikes.
- This suggests the next strategy upgrade should focus on extra-strike market making / inventory recycling, ideally delta-aware for VEV_4000.