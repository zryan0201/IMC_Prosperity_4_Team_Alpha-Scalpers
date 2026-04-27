from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_report(path: Path, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, indent=2)
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>IMC Backtest Report</title>
  <style>
    body {{ font-family: Menlo, monospace; margin: 24px; background: #f6f1e8; color: #1d1b19; }}
    h1 {{ margin-top: 0; }}
    pre {{ white-space: pre-wrap; background: #fffdf8; padding: 16px; border: 1px solid #d8cfbf; }}
  </style>
</head>
<body>
  <h1>IMC Backtest Report</h1>
  <pre>{body}</pre>
</body>
</html>
"""
    path.write_text(html, encoding="utf-8")
