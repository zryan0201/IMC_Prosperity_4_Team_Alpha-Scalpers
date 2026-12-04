# Tutorial — first two-product research loop

[`trader_round0_two_products.py`](trader_round0_two_products.py) is the preserved local tutorial strategy. The original teammate contribution `lh_r0.py` remains available. These files precede the later round strategies.

[`basic_eda.py`](basic_eda.py) loads the included public prices and trades, engineers spread/imbalance/microprice features, and creates [`basic_eda.md`](basic_eda.md) and `basic_eda_plots.png`.

From the repository root, with pandas and matplotlib installed:

```bash
python TUTORIAL_ROUND_1/basic_eda.py
```

The report is a descriptive research starting point. A predictive correlation does not by itself account for execution costs, queue position, or inventory risk. Continue with the [Round 1 notebook](../ROUND_1/round1_eda.ipynb) and [research journey](../docs/RESEARCH_JOURNEY.md).
