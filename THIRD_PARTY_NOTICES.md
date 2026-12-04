# Attribution and component licenses

This repository combines the team’s competition strategies and research with adapted community tools. Publication does not change the authorship or license terms of those components.

| Component | Source and attribution | Retained notice |
|---|---|---|
| Season-aware historical backtester | Adapted from [Jasper van Merle’s IMC Prosperity 3 backtester](https://github.com/jmerle/imc-prosperity-3-backtester); team changes add configuration, Prosperity 4 workflows, robustness sessions, and dashboards | [imc-prosperity-backtester/LICENSE](imc-prosperity-backtester/LICENSE), MIT, copyright 2024 Jasper van Merle |
| Tutorial package and replay lineage | Local fork of [Christopher Berman / chrispyroberts’ Prosperity 4 project](https://github.com/chrispyroberts/imc-prosperity-4), itself adapted in part from Jasper van Merle’s backtester | [research-toolkit/backtester/LICENSE](research-toolkit/backtester/LICENSE), inherited MIT notice |
| React/Vite visualizer shell | Adapted via the Christopher Berman project from [Jasper van Merle’s Prosperity 3 visualizer](https://github.com/jmerle/imc-prosperity-3-visualizer) | [research-toolkit/visualizer/LICENSE](research-toolkit/visualizer/LICENSE), MIT, copyright 2024 Jasper van Merle |
| Tutorial Rust simulator, Monte Carlo orchestration, dashboard schema and route, tutorial bot calibration | Identified as original additions of the Christopher Berman project in its [preserved README](research-toolkit/UPSTREAM_README.md#attribution); the archive includes local modifications | Original attribution retained; no separate repository-wide license for these additions was present in the local source. The inherited MIT notices are not asserted to license every addition. |
| Competition data and datamodel mirrors | IMC Prosperity public competition materials and derived local fixtures; some small seed fixtures came through community tooling | Source context retained in the relevant guides. No new license grant over IMC materials is asserted. |
| Strategy variants, EDA, calibration results and research notes | Team Alpha Scalpers’ local competition workspace; historical repository tooling retained in context | No blanket repository-wide license has been added. |

Python, npm and Cargo dependencies retain their own licenses; their manifests and lock files identify them. Generated dependencies and build outputs are excluded. The public source archive is a record of research and implementation; component-specific permissions continue to apply.
