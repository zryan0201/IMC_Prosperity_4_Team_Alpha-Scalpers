# IMC Prosperity 4 · Alpha Scalpers

Our strategies, backtesting tools and research from IMC Prosperity 4, covering the tutorial and Rounds 1–5. This repository follows the work from two-product market making through options and counterparty signals to the final round's multi-product relative-value portfolio.

**Start here:** [Final Round 5 solution](ROUND_5/round5_final_submit.py) · [Run the backtester](#run-the-final-solution) · [Research journey](docs/RESEARCH_JOURNEY.md) · [Backtesting guide](docs/BACKTESTING.md)

## Final solution

The final Round 5 selection is [`round5_final_submit.py`](ROUND_5/round5_final_submit.py), a single-file `Trader` implementation. It combines:

- **Relative-value signals:** sums and differences between related products, standardized deviations and raw price dislocations.
- **Regime-aware entry:** separate treatment for structural mean reversion, large raw edges and range scouting; reduce or block trades when the relation continues moving away.
- **Execution-aware sizing:** passive-first orders, selective aggressive entries, product-specific sizing and a small confirmed directional scout in `GALAXY_SOUNDS_BLACK_HOLES`.
- **Portfolio controls:** product, tier and family caps, persistent state in `traderData`, and weaker inventory targets reduced late in the session.

The final alias matches the `v48_blackholes_ultra_safe` candidate. The safer baseline and later balanced/pruned experiments are also retained. See the [Round 5 guide](ROUND_5/README.md) for the selection evidence and alternatives. A filename records the local selection; it does not independently prove an official upload or leaderboard result.

## Run the final solution

Clone the repository and run the standalone Round 5 replay. It uses Python's standard library and the included market data.

```bash
git clone https://github.com/zryan0201/IMC_Prosperity_4_Team_Alpha-Scalpers.git
cd IMC_Prosperity_4_Team_Alpha-Scalpers

python3 ROUND_5/round5_backtester.py replay ROUND_5/round5_final_submit.py \
  --days 2 3 4 --timeline official --fill-model official \
  --json-out backtests/round5_final_replay.json
```

Test sensitivity to passive-fill and queue assumptions:

```bash
python3 ROUND_5/round5_backtester.py mc ROUND_5/round5_final_submit.py \
  --days 2 3 4 --timeline official --sessions 40 --seed 20260428 \
  --json-out backtests/round5_final_mc.json
```

Here, `official` is the **name of a reconstructed timeline/fill configuration**. The replay is a local research estimate. The timeline maps public raw snapshots to 1,000 decision steps (`0..99900`), and the fill model estimates queue depletion, hidden liquidity and participation. It cannot reproduce hidden exchange state exactly.

### Reproduced local result

Using the deterministic command above on the included public data:

| Public day | Local replay PnL |
| --- | ---: |
| 2 | 61,265.00 |
| 3 | 8,383.50 |
| 4 | 31,215.50 |
| **Total** | **100,864.00** |

The run produced **896 passive trades**, **1,120 units filled**, and **0 clipped orders**. The [saved replay summary](docs/results/round5_final_replay.json) records the settings and per-product breakdown. These are public-data local replay results, not an official competition score or an out-of-sample claim. Parameters were developed using the available public days.

## Round-by-round strategies

| Stage | Entry point | Main work |
| --- | --- | --- |
| [Tutorial](TUTORIAL_ROUND_1/README.md) | [Two-product trader](TUTORIAL_ROUND_1/trader_round0_two_products.py) | Initial EDA, fair-value estimates and market-making mechanics |
| [Round 1](ROUND_1/README.md) | [Round1_final.py](ROUND_1/Round1_final.py) | ASH anchor and PEPPER trend, inventory-aware quotes and execution tuning |
| [Round 2](ROUND_2/README.md) | [Round2_final_v2.py](ROUND_2/Round2_final_v2.py) | ASH behavioral research and revised execution; market-access bid logic |
| [Round 3](ROUND_3/README.md) | [r3_trader_final.py](ROUND_3/r3_trader_final.py) / [documented low-latency candidate](ROUND_3/model/final/submission_final_20260425.py) | Cash/options models, microstructure factors, ablations, split validation and inventory policy |
| [Round 4](ROUND_4/README.md) | [round4_final.py](ROUND_4/round4_final.py) | Counterparty flow, option-family roles, portfolio budgets and calibrated replay |
| [Round 5](ROUND_5/README.md) | [round5_final_submit.py](ROUND_5/round5_final_submit.py) | Relative value, regime filters, fill-aware sizing and execution-gap diagnostics |

The Round 3 folder contains multiple historical “final” names with different meanings. Its README separates the top-level alias, an older `trader_final.py`, and the model research team's explicitly documented recommendation. Version numbers and local aliases alone do not establish submission provenance.

## Backtesting toolkit

| Tool | Use it for |
| --- | --- |
| [Round 5 standalone engine](ROUND_5/ROUND5_BACKTESTER.md) | Deterministic public-data replay, queue/fill Monte Carlo and comparison with supplied official logs |
| [Season-aware Python engine](imc-prosperity-backtester/README.md) | Replays for earlier rounds, configurations, robustness runs and dashboards |
| [Round 3 wrapper](ROUND_3/ROUND3_BACKTESTING.md) / [Round 4 wrapper](ROUND_4/README.md) | Round-specific orchestration, timing comparisons, scoring and Monte Carlo research |
| [MarkMirror Round 4 engine](MarkMirror_R4_Backtester/README.md) | Independent fill-model sensitivity, counterparty diagnostics and simulator/long-horizon comparisons |
| [Research toolkit](research-toolkit/README.md) | Earlier Monte Carlo simulator, calibration utilities, Rust simulator and visualizer source |

For the earlier-round Python tools and research dependencies, use **Python 3.13**:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e './imc-prosperity-backtester[research]'
```

See [BACKTESTING.md](docs/BACKTESTING.md) for exact commands, data layouts, dashboard generation, test instructions and limitations of each engine.

## Research worth reading

- [Research journey](docs/RESEARCH_JOURNEY.md): the decisions, experiments and limitations behind the solution.
- [Round 2 ASH behavior](ROUND_2/ash_behavior_notes.md): observed order-flow and execution behavior.
- [Round 3 model research](ROUND_3/model/README.md): factor tests, walk-forward/reverse splits, ablations and low-latency candidates. All-public-day fits are explicitly marked in-sample.
- [Round 3 opportunity research](ROUND_3/strategy_opportunity_research/strategy_opportunity_summary.md): tradable opportunities and their constraints.
- [Round 5 product strategy book](ROUND_5/round5_product_strategy_book.md), [decision matrix](ROUND_5/round5_product_decision_matrix.md), and [regime action map](ROUND_5/round5_regime_action_map.md): how signals became product-level decisions.
- [Round 5 execution-gap diagnostic](ROUND_5/execution_gap_diagnostic.py): quote distance, queue blocking, missed fills and delayed gates.

Source notebooks and compact research tables are included alongside the round code. Newly imported notebooks have their outputs cleared; rerun them locally to regenerate figures.

## Repository map

```text
ROUND_1/ … ROUND_5/       Strategies, round data, notebooks and research
TUTORIAL_ROUND_1/         Initial two-product experiments
imc-prosperity-backtester/ Season-aware Python replay engine and tests
MarkMirror_R4_Backtester/ Independent Round 4 research engine
research-toolkit/         Earlier simulation and visualization tools
docs/                     Research narrative, runbook and saved evidence
.github/workflows/        Reproducibility checks
```

Detailed generated logs and multi-gigabyte simulation paths are excluded from the current tree. Compact historical evidence is retained, and earlier team commits remain in Git history. See the [repository guide](docs/REPOSITORY_GUIDE.md) for the curation policy.

## Reproducibility checks

After installing the Python package:

```bash
make check
make test
make replay
```

The [GitHub Actions workflow](.github/workflows/reproducibility.yml) repeats the Python checks and verifies the saved Round 5 result. See the [validation record](docs/VALIDATION.md) for the checks completed during publication and the remaining toolchain limits.

## Attribution and use

This repository includes team strategy/research work and adapted community tooling. The Python backtester derives from Jasper van Merle's MIT-licensed Prosperity backtester; component license files are retained. See [third-party notices](THIRD_PARTY_NOTICES.md) for the full provenance boundaries. Publication does not add a blanket license to components without an explicit license.

For changes, see [CONTRIBUTING.md](CONTRIBUTING.md). This is a competition research archive; simulated profitability is sensitive to public-day fitting, timeline choices and execution assumptions.
