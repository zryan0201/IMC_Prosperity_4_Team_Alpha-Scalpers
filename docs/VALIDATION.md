# Publication validation

Validated on 2026-12-03 using the isolated release checkout. Original workspace folders were left intact.

## Main Python paths

- `make check PYTHON=.venv/bin/python`: all published round Python source, both primary Python packages, MarkMirror source and the earlier Python toolkit compile successfully.
- `make test PYTHON=.venv/bin/python`: all five existing CLI path/configuration tests pass.
- A fresh Python 3.13 environment installed the shared package and research dependencies; imports and the self-contained season-aware CLI smoke passed.
- Round 3's current final alias completed an exact day-0 smoke replay.
- Round 4's current final alias completed an official-window generalization run across all three supplied days.
- The earlier Round 1 Monte Carlo path completed a two-session smoke and produced dashboard data. This is a functionality check, not a positive-return claim.
- MarkMirror completed a Round 4 final-strategy simulator-window replay for day 1 using `queue_risk` fills and the included data.

## Final Round 5 reproduction

```bash
make replay
```

The saved [replay result](results/round5_final_replay.json) records the strategy and backtester SHA-256 values, command, timeline, fill preset and per-product contributions. Public days 2/3/4 produce local PnL of 61,265.00 / 8,383.50 / 31,215.50, totaling 100,864.00, with 896 passive trades and zero clipped orders. A two-session day-2 Monte Carlo smoke also completed. These results are local public-data simulations.

The root GitHub Actions workflow installs the Python package, compiles source, runs the existing CLI tests, replays the final Round 5 strategy and compares the numerical result with the published artifact. Workflow success is visible in GitHub Actions after publication.

## Content review

The release review checked source/data inventory, final-file alias relationships, notebook JSON, relative documentation links and credential patterns in the release tree and reachable repository history. No high-signal credentials or private keys were found. Four published notebooks have no executed output blocks. Third-party MIT notices are retained. Private auth/browser files, cache files, virtual environments, unrelated personal documents and generated multi-gigabyte paths are excluded from the current tree.

Historical commits retain old generated output and contributor metadata. The current release does not rewrite existing team history. The [source manifest](ROUND_SOURCE_MANIFEST.json) records the original and published hashes of imported round files.

## Historical frontend

The preserved visualizer passed `npm ci --ignore-scripts` and `npm run build`. Its inherited dependency audit reported 25 findings; details are documented in the [research toolkit guide](../research-toolkit/README.md). The archive preserves this frontend for research and does not claim that its dependencies are current.

## Limits

The Rust simulator requires a Rust/Cargo toolchain. Its source is included, but Cargo was unavailable for this publication check. Historical exploratory scripts can require local official logs or regenerated intermediate artifacts. Use the supported commands in the root README and [backtesting guide](BACKTESTING.md) as the reproduction entry points.
