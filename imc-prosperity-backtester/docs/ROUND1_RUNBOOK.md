# Round 1 runbook

From the repository root after installing the backtester:

```bash
cd imc-prosperity-backtester
python -m prosperitybt strategies/round1_two_products.py 1 --season prosperity4 --config configs/prosperity4.round1.json --data data/local_round1 --match-trades worse --no-out --no-progress
python -m prosperity4mcbt --round 1 --sessions 20 --sample-sessions 3 --match-trades worse --out ../outputs/round1_mc/dashboard.json
```

This is the historical two-product strategy snapshot. The Round 1 archive contains additional variants and exploratory work. Treat local PnL as execution-model-dependent research evidence.
