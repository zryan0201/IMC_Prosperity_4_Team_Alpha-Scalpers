# Repository guide

This release consolidates the team's local competition workspace into the existing Alpha Scalpers repository. It preserves earlier team contributions and adds the later-round strategies, reusable analysis, research notes, backtesting engines and compact evidence.

## Where to start

- The root README links the designated final strategy for each round.
- Each `ROUND_*` README explains its candidate names and useful research.
- [Research journey](RESEARCH_JOURNEY.md) connects the experiments to the final choices.
- [Backtesting](BACKTESTING.md) explains the engines, commands and simulation limits.
- [Third-party notices](../THIRD_PARTY_NOTICES.md) describes provenance and licensing boundaries.

## What was curated

The original workspace contains many variants and tens of gigabytes of generated replay and Monte Carlo output. The public tree favors runnable source, market-data inputs used by that source, source notebooks, small result tables, model artifacts and research notes. Intermediate source variants remain available to inspect the development process; a larger version number alone does not establish that a strategy was submitted.

Notebook cell outputs and execution counts are cleared in the newly imported notebooks. This keeps the research readable and avoids publishing bulky execution state. Run them locally to regenerate plots.

The existing MarkMirror backtester source is retained. Compact historical examples are retained, while large generated paths, fill tables and duplicate HTML reports were removed from the current tree. Previous repository commits remain available in Git history. Original local workspace folders were left intact; the publication was prepared in an isolated checkout.

## Interpreting evidence

Public-day replay is a model of execution against observed data. It cannot recover hidden exchange liquidity or exact queue priority. Monte Carlo perturbs assumptions; it is not an independent new market sample or proof of future profitability. Model artifacts fitted to all public days are in-sample evidence unless their notes explicitly describe a held-out split.

A filename such as `final_submit` records the local selection. Without a matching official upload record, it does not independently verify what was submitted or the final competition rank. No final leaderboard placement is asserted in this repository.
