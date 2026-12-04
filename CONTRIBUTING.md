# Contributing

Start with the root README and [backtesting guide](docs/BACKTESTING.md). Keep new experiments reproducible: record the strategy path or checksum, public days used for fitting and evaluation, timeline, fill assumptions, random seed and position limits.

Use a new candidate filename for strategy changes. Keep the published final aliases stable unless the change is intentional and documented. Distinguish an official competition result from local replay, in-sample fitting, held-out evaluation and Monte Carlo execution sensitivity.

Include compact summaries when they explain a result. Regenerate detailed logs locally; do not commit environments, tokens, browser sessions, personal documents, cache files or multi-gigabyte simulation output. Strip notebook outputs before committing when they contain bulky plots or machine-specific execution state.

Run the checks described in the README before proposing changes. Retain third-party license files and attribution when copying or adapting existing code.
