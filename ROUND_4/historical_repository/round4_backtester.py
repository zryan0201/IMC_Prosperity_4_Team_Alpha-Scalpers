#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from functools import reduce
from importlib import reload
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parent
BACKTESTER_ROOT = ROOT.parent / "backtester"
BACKTESTER_PYTHON = BACKTESTER_ROOT / ".venv" / "bin" / "python"
FULL_DATA_ROOT = ROOT / "Data"
RESULTS_DIR = ROOT / "results"
MONTE_CARLO_SCRIPT = ROOT / "round4_monte_carlo.py"

ROUND_NUM = 4
DAY_SPECS = [("4-1", 1), ("4-2", 2), ("4-3", 3)]
LOCAL_ACTIVITIES_START = "Activities log:\n"
LOCAL_TRADE_HISTORY_START = "\n\n\n\n\nTrade History:\n"
OFFICIAL_MAX_TIMESTAMP = 99_900

if str(BACKTESTER_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKTESTER_ROOT))

from prosperity3bt.__main__ import merge_results, parse_algorithm, write_output
import prosperity3bt.data as prosperity3bt_data
from prosperity3bt.file_reader import FileSystemReader
from prosperity3bt.models import BacktestResult, TradeMatchingMode
from prosperity3bt.open import open_visualizer
from prosperity3bt.runner import run_backtest

ROUND4_LIMITS = {
    "HYDROGEL_PACK": 200,
    "VELVETFRUIT_EXTRACT": 200,
    "VEV_4000": 300,
    "VEV_4500": 300,
    "VEV_5000": 300,
    "VEV_5100": 300,
    "VEV_5200": 300,
    "VEV_5300": 300,
    "VEV_5400": 300,
    "VEV_5500": 300,
    "VEV_6000": 300,
    "VEV_6500": 300,
}
prosperity3bt_data.LIMITS.update(ROUND4_LIMITS)


@dataclass
class ExactDayResult:
    day: int
    total: float
    products: dict[str, float]
    stdout: str


def timestamp_slug() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return ordered[lo]
    weight = pos - lo
    return ordered[lo] * (1.0 - weight) + ordered[hi] * weight


def summarize(values: list[float]) -> dict[str, float]:
    if not values:
        return {
            "count": 0.0,
            "mean": 0.0,
            "std": 0.0,
            "min": 0.0,
            "p05": 0.0,
            "p50": 0.0,
            "p95": 0.0,
            "max": 0.0,
        }
    return {
        "count": float(len(values)),
        "mean": float(statistics.mean(values)),
        "std": float(statistics.pstdev(values)) if len(values) > 1 else 0.0,
        "min": float(min(values)),
        "p05": float(percentile(values, 0.05)),
        "p50": float(percentile(values, 0.50)),
        "p95": float(percentile(values, 0.95)),
        "max": float(max(values)),
    }


def build_env() -> dict[str, str]:
    env = dict(**subprocess.os.environ)
    repo_path = str(BACKTESTER_ROOT.resolve())
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = repo_path if not current else f"{repo_path}:{current}"
    return env


def ensure_paths() -> None:
    if not BACKTESTER_ROOT.is_dir():
        raise SystemExit(f"Backtester repo not found: {BACKTESTER_ROOT}")
    if not BACKTESTER_PYTHON.is_file():
        raise SystemExit(f"Backtester venv python not found: {BACKTESTER_PYTHON}")
    if not FULL_DATA_ROOT.is_dir():
        raise SystemExit(f"Round 4 data dir not found: {FULL_DATA_ROOT}")
    if not MONTE_CARLO_SCRIPT.is_file():
        raise SystemExit(f"Round 4 Monte Carlo script not found: {MONTE_CARLO_SCRIPT}")


def default_strategies() -> list[Path]:
    candidates = [
        ROOT / "round4_v2.py",
        ROOT / "round4_v1.py",
        ROOT / "trader.py",
    ]
    return [path for path in candidates if path.is_file()]


def resolve_strategy(path_str: str | None) -> Path:
    if path_str is None:
        defaults = default_strategies()
        if defaults:
            return defaults[0]
        raise SystemExit("No default Round 4 trader found. Pass a trader path explicitly.")
    path = Path(path_str).expanduser()
    if not path.is_absolute():
        path = (ROOT / path).resolve()
    if not path.is_file():
        raise SystemExit(f"Trader file not found: {path}")
    return path


def resolve_strategies(path_list: list[str]) -> list[Path]:
    if path_list:
        return [resolve_strategy(item) for item in path_list]
    defaults = default_strategies()
    if defaults:
        return defaults
    raise SystemExit("No traders supplied and no default Round 4 traders found.")


def run_command(cmd: list[str], cwd: Path) -> str:
    completed = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, env=build_env())
    if completed.returncode != 0:
        raise RuntimeError(
            f"Command failed ({completed.returncode}): {' '.join(cmd)}\n"
            f"stdout:\n{completed.stdout}\n"
            f"stderr:\n{completed.stderr}"
        )
    return completed.stdout


def subset_data_root(max_timestamp: int) -> Path:
    return ROOT / f"tmp_round4_raw_t{max_timestamp}"


def ensure_subset_data_root(max_timestamp: int) -> Path:
    data_root = subset_data_root(max_timestamp)
    data_root.mkdir(parents=True, exist_ok=True)
    wanted = [
        "prices_round_4_day_1.csv",
        "prices_round_4_day_2.csv",
        "prices_round_4_day_3.csv",
        "trades_round_4_day_1.csv",
        "trades_round_4_day_2.csv",
        "trades_round_4_day_3.csv",
    ]
    for name in wanted:
        src = FULL_DATA_ROOT / name
        if not src.is_file():
            continue
        dst = data_root / name
        src_text = src.read_text(encoding="utf-8").splitlines()
        if not src_text:
            continue
        header = src_text[0]
        time_idx = 1 if name.startswith("prices_") else 0
        kept = [header]
        for line in src_text[1:]:
            if not line.strip():
                continue
            parts = line.split(";")
            if len(parts) <= time_idx:
                continue
            try:
                timestamp = int(float(parts[time_idx]))
            except ValueError:
                continue
            if timestamp <= max_timestamp:
                kept.append(line)
        dst.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return data_root


def selected_data_root(*, timeline: str, max_timestamp: int | None) -> Path:
    if max_timestamp is not None:
        return ensure_subset_data_root(max_timestamp)
    if timeline == "final":
        return FULL_DATA_ROOT
    if timeline == "official":
        return ensure_subset_data_root(OFFICIAL_MAX_TIMESTAMP)
    raise ValueError(f"Unsupported timeline: {timeline}")


def effective_timeline(args: argparse.Namespace, *, default_timeline: str) -> str:
    if getattr(args, "full_data", False):
        return "final"
    return getattr(args, "timeline", default_timeline)


def parse_activity_rows(text: str) -> list[dict[str, str]]:
    rows = [line for line in text.splitlines() if line.strip()]
    return list(csv.DictReader(rows, delimiter=";"))


def max_drawdown(values: list[float]) -> float:
    if not values:
        return 0.0
    peak = values[0]
    worst = 0.0
    for value in values:
        peak = max(peak, value)
        drawdown = value - peak
        worst = min(worst, drawdown)
    return worst


def summarize_activity_rows(
    rows: list[dict[str, str]],
    *,
    trade_count: int,
    source: str,
    source_path: Path,
    submission_id: str | None = None,
) -> dict[str, Any]:
    by_timestamp: dict[int, dict[str, float]] = defaultdict(dict)
    products: set[str] = set()
    days: set[int] = set()

    for row in rows:
        day = int(row["day"])
        timestamp = int(row["timestamp"])
        product = row["product"]
        pnl = float(row["profit_and_loss"])
        by_timestamp[timestamp][product] = pnl
        products.add(product)
        days.add(day)

    product_list = sorted(products)
    timestamps = sorted(by_timestamp)
    if not timestamps:
        raise RuntimeError(f"No activity rows found in {source_path}")

    last_by_product = {product: 0.0 for product in product_list}
    total_curve: list[dict[str, float]] = []
    for timestamp in timestamps:
        current = by_timestamp[timestamp]
        total = 0.0
        for product in product_list:
            if product in current:
                last_by_product[product] = current[product]
            total += last_by_product[product]
        total_curve.append({"timestamp": timestamp, "value": total})

    final_timestamp = timestamps[-1]
    final_by_product = dict(sorted(last_by_product.items(), key=lambda item: item[1], reverse=True))
    total_values = [point["value"] for point in total_curve]
    summary = {
        "source": source,
        "path": str(source_path),
        "days": sorted(days),
        "products": product_list,
        "tradeCount": trade_count,
        "nRows": len(rows),
        "nTimestamps": len(timestamps),
        "finalTimestamp": final_timestamp,
        "finalTotal": total_values[-1],
        "maxTotal": max(total_values),
        "minTotal": min(total_values),
        "maxDrawdownAbs": max_drawdown(total_values),
        "finalByProduct": final_by_product,
        "totalCurve": total_curve,
    }
    if submission_id is not None:
        summary["submissionId"] = submission_id
    return summary


def load_local_log_summary(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if LOCAL_ACTIVITIES_START not in text or LOCAL_TRADE_HISTORY_START not in text:
        raise RuntimeError(f"Could not find local prosperitybt sections in {path}")
    section = text.split(LOCAL_ACTIVITIES_START, 1)[1].split(LOCAL_TRADE_HISTORY_START, 1)[0].strip()
    rows = parse_activity_rows(section)
    trade_count = text.count('"symbol":')
    return summarize_activity_rows(rows, trade_count=trade_count, source="local", source_path=path)


def load_official_log_summary(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    activities_log = str(payload.get("activitiesLog", "")).strip()
    if not activities_log:
        raise RuntimeError(f"Official log has no activitiesLog: {path}")
    trade_history = payload.get("tradeHistory", [])
    if isinstance(trade_history, str):
        trade_history = json.loads(trade_history)
    rows = parse_activity_rows(activities_log)
    return summarize_activity_rows(
        rows,
        trade_count=len(trade_history),
        source="official",
        source_path=path,
        submission_id=str(payload.get("submissionId", "")) or None,
    )


def infer_day_token(official_summary: dict[str, Any], explicit_day: str | None) -> str:
    if explicit_day:
        return explicit_day
    days = official_summary.get("days", [])
    if len(days) != 1:
        raise SystemExit("Could not infer a unique day from official log. Pass --day explicitly, like 4-2.")
    return f"{ROUND_NUM}-{days[0]}"


def build_dashboard(log_path: Path, output_path: Path, title: str) -> None:
    try:
        summary = load_official_log_summary(log_path)
    except Exception:
        summary = load_local_log_summary(log_path)

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <style>
    body {{ font-family: ui-sans-serif, system-ui, sans-serif; margin: 0; background: #f4efe7; color: #1f1a16; }}
    .wrap {{ max-width: 1100px; margin: 0 auto; padding: 28px; }}
    .cards {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }}
    .card, .panel {{ background: #fffaf3; border: 1px solid #dccfbb; border-radius: 16px; box-shadow: 0 10px 28px rgba(56, 40, 24, 0.08); }}
    .card {{ padding: 14px 16px; }}
    .label {{ font-size: 11px; color: #6b6257; text-transform: uppercase; letter-spacing: .08em; }}
    .value {{ font-size: 24px; font-weight: 700; margin-top: 4px; }}
    .panel {{ padding: 16px; }}
    .sub {{ color: #6b6257; margin-bottom: 18px; }}
    .chart {{ width: 100%; height: 300px; background: rgba(140, 94, 60, 0.04); border-radius: 12px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ padding: 8px; border-bottom: 1px solid #e2d7c7; text-align: left; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>{title}</h1>
    <div class="sub">{summary["source"]} log summary for {Path(summary["path"]).name}</div>
    <div class="cards">
      <div class="card"><div class="label">Final Total</div><div class="value">{summary["finalTotal"]:,.0f}</div></div>
      <div class="card"><div class="label">Max Drawdown</div><div class="value">{summary["maxDrawdownAbs"]:,.0f}</div></div>
      <div class="card"><div class="label">Trades</div><div class="value">{summary["tradeCount"]}</div></div>
      <div class="card"><div class="label">Timestamps</div><div class="value">{summary["nTimestamps"]}</div></div>
    </div>
    <div class="panel">
      <h2>Total Curve</h2>
      <svg class="chart" id="curve"></svg>
    </div>
    <div class="panel" style="margin-top:16px">
      <h2>Final PnL By Product</h2>
      <table>
        <thead><tr><th>Product</th><th>Final PnL</th></tr></thead>
        <tbody id="rows"></tbody>
      </table>
    </div>
  </div>
  <script>
    const DATA = {json.dumps(summary)};
    const rows = document.getElementById('rows');
    Object.entries(DATA.finalByProduct).forEach(([product, pnl]) => {{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${{product}}</td><td>${{Number(pnl).toLocaleString()}}</td>`;
      rows.appendChild(tr);
    }});

    const svg = document.getElementById('curve');
    const width = svg.clientWidth || 960;
    const height = svg.clientHeight || 300;
    const pad = {{ l: 48, r: 18, t: 20, b: 34 }};
    svg.setAttribute('viewBox', `0 0 ${{width}} ${{height}}`);
    const points = DATA.totalCurve || [];
    if (points.length) {{
      const minX = points[0].timestamp;
      const maxX = points[points.length - 1].timestamp;
      const ys = points.map((p) => p.value);
      const minY = Math.min(...ys);
      const maxY = Math.max(...ys);
      const innerW = width - pad.l - pad.r;
      const innerH = height - pad.t - pad.b;
      const x = (t) => pad.l + ((t - minX) / Math.max(1, maxX - minX)) * innerW;
      const y = (v) => pad.t + innerH - ((v - minY) / Math.max(1, maxY - minY)) * innerH;
      const d = points.map((p, i) => `${{i === 0 ? 'M' : 'L'}}${{x(p.timestamp)}},${{y(p.value)}}`).join(' ');
      svg.innerHTML = `<path d="${{d}}" fill="none" stroke="#2f6f62" stroke-width="3" />`;
    }}
  </script>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")


def compare_total_curves(local_summary: dict[str, Any], official_summary: dict[str, Any]) -> dict[str, Any]:
    local_points = list(local_summary["totalCurve"])
    official_points = list(official_summary["totalCurve"])

    alignment = "timestamp"
    if len(local_points) == len(official_points):
        aligned_local = local_points
        aligned_official = official_points
        alignment = "index"
    elif len(local_points) > len(official_points) and len(local_points) % len(official_points) == 0:
        ratio = len(local_points) // len(official_points)
        aligned_local = local_points[::ratio][: len(official_points)]
        aligned_official = official_points
        alignment = f"downsample_local_{ratio}x"
    elif len(official_points) > len(local_points) and len(official_points) % len(local_points) == 0:
        ratio = len(official_points) // len(local_points)
        aligned_local = local_points
        aligned_official = official_points[::ratio][: len(local_points)]
        alignment = f"downsample_official_{ratio}x"
    else:
        aligned_local = []
        aligned_official = []

    if aligned_local and len(aligned_local) == len(aligned_official):
        max_abs = -1.0
        max_point: dict[str, Any] = {
            "index": None,
            "localTimestamp": None,
            "officialTimestamp": None,
            "local": 0.0,
            "official": 0.0,
            "diff": 0.0,
        }
        top_points: list[dict[str, Any]] = []
        for index, (local_point, official_point) in enumerate(zip(aligned_local, aligned_official)):
            diff = float(local_point["value"]) - float(official_point["value"])
            point = {
                "index": index,
                "localTimestamp": int(local_point["timestamp"]),
                "officialTimestamp": int(official_point["timestamp"]),
                "local": round(float(local_point["value"]), 6),
                "official": round(float(official_point["value"]), 6),
                "diff": round(diff, 6),
            }
            top_points.append(point)
            if abs(diff) > max_abs:
                max_abs = abs(diff)
                max_point = point

        top_points.sort(key=lambda item: abs(item["diff"]), reverse=True)
        return {
            "alignment": alignment,
            "maxAbsDiff": round(max_abs, 6),
            "worstPoint": max_point,
            "topAbsDiffs": top_points[:10],
        }

    local_curve = {int(point["timestamp"]): float(point["value"]) for point in local_points}
    official_curve = {int(point["timestamp"]): float(point["value"]) for point in official_points}
    timestamps = sorted(set(local_curve) | set(official_curve))

    local_last = 0.0
    official_last = 0.0
    max_abs = -1.0
    max_point = {"timestamp": None, "local": 0.0, "official": 0.0, "diff": 0.0}
    top_points: list[dict[str, float]] = []

    for timestamp in timestamps:
        if timestamp in local_curve:
            local_last = local_curve[timestamp]
        if timestamp in official_curve:
            official_last = official_curve[timestamp]
        diff = local_last - official_last
        point = {
            "timestamp": timestamp,
            "local": round(local_last, 6),
            "official": round(official_last, 6),
            "diff": round(diff, 6),
        }
        top_points.append(point)
        if abs(diff) > max_abs:
            max_abs = abs(diff)
            max_point = point

    top_points.sort(key=lambda item: abs(item["diff"]), reverse=True)
    return {
        "alignment": "timestamp",
        "maxAbsDiff": round(max_abs, 6),
        "worstPoint": max_point,
        "topAbsDiffs": top_points[:10],
    }


def compare_summaries(local_summary: dict[str, Any], official_summary: dict[str, Any]) -> dict[str, Any]:
    products = sorted(set(local_summary["finalByProduct"]) | set(official_summary["finalByProduct"]))
    product_diffs = {
        product: round(local_summary["finalByProduct"].get(product, 0.0) - official_summary["finalByProduct"].get(product, 0.0), 6)
        for product in products
    }
    return {
        "finalTotalDiff": round(local_summary["finalTotal"] - official_summary["finalTotal"], 6),
        "tradeCountDiff": int(local_summary["tradeCount"] - official_summary["tradeCount"]),
        "productFinalDiff": dict(sorted(product_diffs.items(), key=lambda item: abs(item[1]), reverse=True)),
        "curve": compare_total_curves(local_summary, official_summary),
    }


def load_prices_frame(data_root: Path) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for _, day in DAY_SPECS:
        path = data_root / f"prices_round_{ROUND_NUM}_day_{day}.csv"
        if not path.is_file():
            continue
        frame = pd.read_csv(path, sep=";")
        if "day" not in frame.columns:
            frame["day"] = day
        frames.append(frame)
    if not frames:
        raise RuntimeError(f"No round {ROUND_NUM} price files found in {data_root}")
    return pd.concat(frames, ignore_index=True)


def load_trades_frame(data_root: Path) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for _, day in DAY_SPECS:
        path = data_root / f"trades_round_{ROUND_NUM}_day_{day}.csv"
        if not path.is_file():
            continue
        frame = pd.read_csv(path, sep=";")
        frame["day"] = day
        frames.append(frame)
    if not frames:
        raise RuntimeError(f"No round {ROUND_NUM} trade files found in {data_root}")
    return pd.concat(frames, ignore_index=True)


def parse_csv_arg(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split(",") if part.strip()]


def _weighted_mean(frame: pd.DataFrame, value_col: str, weight_col: str) -> float:
    subset = frame[[value_col, weight_col]].dropna()
    if subset.empty:
        return 0.0
    weights = subset[weight_col].astype(float)
    total = float(weights.sum())
    if total <= 0.0:
        return 0.0
    return float((subset[value_col].astype(float) * weights).sum() / total)


def build_counterparty_report(
    *,
    data_root: Path,
    symbols: list[str] | None,
    horizons: list[int],
    top_n: int,
    min_qty: int,
) -> dict[str, Any]:
    prices = load_prices_frame(data_root)
    trades = load_trades_frame(data_root)

    if symbols is None:
        symbols = sorted(prices["product"].dropna().unique().tolist())

    price_cols = ["day", "timestamp", "product", "mid_price", "bid_price_1", "ask_price_1"]
    price_view = prices[price_cols].copy().rename(columns={"product": "symbol"})
    price_view = price_view[price_view["symbol"].isin(symbols)].sort_values(["symbol", "day", "timestamp"]).reset_index(drop=True)
    for horizon in horizons:
        price_view[f"fwd_mid_{horizon}"] = price_view.groupby(["symbol", "day"], sort=False)["mid_price"].shift(-horizon)

    merged = trades[trades["symbol"].isin(symbols)].merge(price_view, on=["day", "timestamp", "symbol"], how="left")
    merged["at_bid"] = merged["price"] <= merged["bid_price_1"]
    merged["at_ask"] = merged["price"] >= merged["ask_price_1"]
    merged["buyer_aggr"] = merged["at_ask"] | (~merged["at_bid"] & (merged["price"] >= merged["mid_price"]))
    merged["seller_aggr"] = merged["at_bid"] | (~merged["at_ask"] & (merged["price"] <= merged["mid_price"]))

    buyer_events = merged[["day", "timestamp", "symbol", "buyer", "price", "quantity", "buyer_aggr"] + [f"fwd_mid_{h}" for h in horizons]].copy()
    buyer_events = buyer_events.rename(columns={"buyer": "participant", "buyer_aggr": "aggressive"})
    buyer_events["side"] = "buy"
    buyer_events["signed_qty"] = buyer_events["quantity"]
    for horizon in horizons:
        buyer_events[f"edge_{horizon}"] = buyer_events[f"fwd_mid_{horizon}"] - buyer_events["price"]

    seller_events = merged[["day", "timestamp", "symbol", "seller", "price", "quantity", "seller_aggr"] + [f"fwd_mid_{h}" for h in horizons]].copy()
    seller_events = seller_events.rename(columns={"seller": "participant", "seller_aggr": "aggressive"})
    seller_events["side"] = "sell"
    seller_events["signed_qty"] = -seller_events["quantity"]
    for horizon in horizons:
        seller_events[f"edge_{horizon}"] = seller_events["price"] - seller_events[f"fwd_mid_{horizon}"]

    events = pd.concat([buyer_events, seller_events], ignore_index=True)
    events = events[events["participant"].notna() & (events["participant"] != "")]

    longest = max(horizons)
    report: dict[str, Any] = {
        "round": ROUND_NUM,
        "dataRoot": str(data_root),
        "symbols": symbols,
        "horizons": horizons,
        "generatedAt": datetime.now().isoformat(),
        "perSymbol": {},
    }

    for symbol in symbols:
        symbol_events = events[events["symbol"] == symbol].copy()
        symbol_trades = merged[merged["symbol"] == symbol].copy()
        if symbol_events.empty:
            report["perSymbol"][symbol] = {"participants": [], "topPairs": [], "note": "no trades"}
            continue

        participants: list[dict[str, Any]] = []
        for participant, group in symbol_events.groupby("participant", sort=False):
            qty = int(group["quantity"].sum())
            buy_qty = int(group.loc[group["side"] == "buy", "quantity"].sum())
            sell_qty = int(group.loc[group["side"] == "sell", "quantity"].sum())
            row: dict[str, Any] = {
                "participant": str(participant),
                "events": int(len(group)),
                "qty": qty,
                "buyQty": buy_qty,
                "sellQty": sell_qty,
                "netQty": int(group["signed_qty"].sum()),
                "aggressiveShare": round(float(group["aggressive"].mean()), 4),
            }
            for horizon in horizons:
                row[f"markout_{horizon}"] = round(_weighted_mean(group, f"edge_{horizon}", "quantity"), 4)
            participants.append(row)

        eligible = [row for row in participants if row["qty"] >= min_qty]
        scale = max((abs(row[f"markout_{longest}"]) for row in eligible), default=0.0)
        suggested_priors: dict[str, float] = {}
        if scale > 1e-9:
            for row in eligible:
                suggested_priors[row["participant"]] = round(max(-1.25, min(1.25, row[f"markout_{longest}"] / scale)), 3)

        participants_sorted = sorted(
            participants,
            key=lambda row: (row[f"markout_{longest}"], row["qty"]),
            reverse=True,
        )
        adverse_sorted = sorted(participants, key=lambda row: (row[f"markout_{longest}"], -row["qty"]))

        pair_summary = (
            symbol_trades.groupby(["buyer", "seller"], dropna=False)
            .agg(trades=("quantity", "size"), qty=("quantity", "sum"), avg_price=("price", "mean"))
            .reset_index()
            .sort_values(["qty", "trades"], ascending=[False, False])
        )

        report["perSymbol"][symbol] = {
            "nTrades": int(len(symbol_trades)),
            "nParticipants": int(symbol_events["participant"].nunique()),
            "atBidShare": round(float(symbol_trades["at_bid"].mean()), 4),
            "atAskShare": round(float(symbol_trades["at_ask"].mean()), 4),
            "suggestedPriors": suggested_priors,
            "bestParticipants": participants_sorted[:top_n],
            "worstParticipants": adverse_sorted[:top_n],
            "topPairs": [
                {
                    "buyer": row["buyer"],
                    "seller": row["seller"],
                    "trades": int(row["trades"]),
                    "qty": int(row["qty"]),
                    "avgPrice": round(float(row["avg_price"]), 4),
                }
                for _, row in pair_summary.head(top_n).iterrows()
            ],
        }

    return report


def parse_exact_stdout(stdout: str) -> ExactDayResult:
    day_match = re.search(r"day\s+(-?\d+)", stdout)
    if day_match is None:
        raise RuntimeError(f"Could not parse day from exact replay output:\n{stdout}")

    product_matches = re.findall(r"^([A-Z0-9_]+):\s*([0-9,\-.]+)$", stdout, flags=re.MULTILINE)
    if not product_matches:
        raise RuntimeError(f"Could not parse product PnL from exact replay output:\n{stdout}")

    total_match = re.search(r"^Total profit:\s*([0-9,\-.]+)$", stdout, flags=re.MULTILINE)
    if total_match is None:
        raise RuntimeError(f"Could not parse total profit from exact replay output:\n{stdout}")

    products = {product: float(value.replace(",", "")) for product, value in product_matches}
    total = float(total_match.group(1).replace(",", ""))
    return ExactDayResult(day=int(day_match.group(1)), total=total, products=products, stdout=stdout)


def parse_day_token(day_token: str) -> int:
    if "-" in day_token:
        round_num_str, day_num_str = day_token.split("-", 1)
        if int(round_num_str) != ROUND_NUM:
            raise SystemExit(f"Expected round token {ROUND_NUM}-<day>, got {day_token}")
        return int(day_num_str)
    if int(day_token) != ROUND_NUM:
        raise SystemExit(f"Expected round token {ROUND_NUM} or {ROUND_NUM}-<day>, got {day_token}")
    raise SystemExit("Whole-round tokens are only supported in merge mode.")


def final_product_pnls(result: BacktestResult) -> dict[str, float]:
    final_timestamp = result.activity_logs[-1].timestamp
    return {
        str(row.columns[2]): float(row.columns[-1])
        for row in result.activity_logs
        if int(row.columns[1]) == final_timestamp
    }


def run_exact_backtest(strategy: Path, day_num: int, *, data_root: Path, match_trades: str) -> BacktestResult:
    trader_module = parse_algorithm(strategy.resolve())
    reloaded_module = reload(trader_module)
    return run_backtest(
        reloaded_module.Trader(),
        FileSystemReader(data_root),
        ROUND_NUM,
        day_num,
        print_output=False,
        trade_matching_mode=TradeMatchingMode(match_trades),
        no_names=False,
        show_progress_bar=False,
    )


def run_exact_day(strategy: Path, day_token: str, *, data_root: Path, match_trades: str) -> ExactDayResult:
    day_num = parse_day_token(day_token)
    result = run_exact_backtest(strategy, day_num, data_root=data_root, match_trades=match_trades)
    products = final_product_pnls(result)
    return ExactDayResult(day=day_num, total=float(sum(products.values())), products=products, stdout="")


def run_exact_suite(strategy: Path, *, data_root: Path, match_trades: str) -> dict[str, Any]:
    rows = [run_exact_day(strategy, day_token, data_root=data_root, match_trades=match_trades) for day_token, _ in DAY_SPECS]
    rows.sort(key=lambda row: row.day)

    product_names = sorted({product for row in rows for product in row.products})
    product_summary = {
        product: summarize([row.products.get(product, 0.0) for row in rows])
        for product in product_names
    }

    return {
        "perDay": [
            {
                "day": row.day,
                "total": row.total,
                "products": row.products,
            }
            for row in rows
        ],
        "total": summarize([row.total for row in rows]),
        "products": product_summary,
    }


def write_exact_log(strategy: Path, day_tokens: list[str], *, data_root: Path, match_trades: str, out: Path) -> BacktestResult:
    results = [run_exact_backtest(strategy, parse_day_token(day_token), data_root=data_root, match_trades=match_trades) for day_token in day_tokens]
    merged = reduce(lambda left, right: merge_results(left, right, True, True), results)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_output(out, merged)
    return merged


def run_exact_merged(strategy: Path, *, data_root: Path, match_trades: str, out: Path | None = None, vis: bool = False) -> str:
    output_path = out if out is not None else RESULTS_DIR / f"{timestamp_slug()}_{strategy.stem}_round4_exact.log"
    write_exact_log(
        strategy,
        [day_token for day_token, _ in DAY_SPECS],
        data_root=data_root,
        match_trades=match_trades,
        out=output_path,
    )
    summary = load_local_log_summary(output_path)
    if vis:
        open_visualizer(output_path)
    return json.dumps(
        {
            "logPath": str(output_path),
            "finalTotal": summary["finalTotal"],
            "finalByProduct": summary["finalByProduct"],
            "tradeCount": summary["tradeCount"],
            "days": summary["days"],
        },
        indent=2,
    )


def mc_output_dir(strategy: Path, label: str) -> Path:
    return RESULTS_DIR / f"{timestamp_slug()}_{strategy.stem}_{label}"


def mc_cmd(
    strategy: Path,
    *,
    data_root: Path,
    sessions: int,
    sample_sessions: int,
    seed: int,
    price_sigma: float,
    volume_noise: float,
    output_dir: Path,
    match_trades: str,
) -> list[str]:
    return [
        str(BACKTESTER_PYTHON),
        str(MONTE_CARLO_SCRIPT),
        str(strategy),
        "--data",
        str(data_root),
        "--round",
        str(ROUND_NUM),
        "--sessions",
        str(sessions),
        "--sample-sessions",
        str(sample_sessions),
        "--seed",
        str(seed),
        "--price-sigma",
        str(price_sigma),
        "--volume-noise",
        str(volume_noise),
        "--output",
        str(output_dir),
        "--match-trades",
        match_trades,
    ]


def load_mc_dashboard(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def extract_mc_summary(dashboard: dict[str, Any], *, label: str, sessions: int, sample_sessions: int, price_sigma: float, volume_noise: float, output_dir: Path) -> dict[str, Any]:
    product_stats = dashboard.get("productStats", {})
    return {
        "label": label,
        "sessions": sessions,
        "sampleSessions": sample_sessions,
        "priceSigma": price_sigma,
        "volumeNoise": volume_noise,
        "outputDir": str(output_dir),
        "overall": dashboard.get("overall", {}).get("totalPnl", {}),
        "products": {
            product: product_stats.get(product, {}).get("pnl", {})
            for product in dashboard.get("products", [])
        },
    }


def run_mc_suite(
    strategy: Path,
    *,
    data_root: Path,
    match_trades: str,
    label: str,
    sessions: int,
    sample_sessions: int,
    seed: int,
    price_sigma: float,
    volume_noise: float,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    if output_dir is None:
        output_dir = mc_output_dir(strategy, label)
    output_dir.mkdir(parents=True, exist_ok=True)
    run_command(
        mc_cmd(
            strategy,
            data_root=data_root,
            sessions=sessions,
            sample_sessions=sample_sessions,
            seed=seed,
            price_sigma=price_sigma,
            volume_noise=volume_noise,
            output_dir=output_dir,
            match_trades=match_trades,
        ),
        cwd=ROOT,
    )
    out_json = output_dir / "dashboard.json"
    dashboard = load_mc_dashboard(out_json)
    return extract_mc_summary(
        dashboard,
        label=label,
        sessions=sessions,
        sample_sessions=sample_sessions,
        price_sigma=price_sigma,
        volume_noise=volume_noise,
        output_dir=output_dir,
    )


def run_fill_mode_suite(strategy: Path, *, data_root: Path) -> dict[str, dict[str, Any]]:
    return {mode: run_exact_suite(strategy, data_root=data_root, match_trades=mode) for mode in ("worse", "all", "none")}


def heuristic_score(fill_modes: dict[str, dict[str, Any]], base_mc: dict[str, Any], stress_mc: dict[str, Any]) -> float:
    worse_total = fill_modes["worse"]["total"]
    exact_mean = worse_total["mean"]
    exact_worst = worse_total["min"]
    exact_spread = worse_total["max"] - worse_total["min"]
    exact_none = fill_modes["none"]["total"]["mean"]
    fill_optimism = max(0.0, fill_modes["all"]["total"]["mean"] - exact_mean)
    base_p05 = base_mc["overall"].get("p05", 0.0)
    stress_p05 = stress_mc["overall"].get("p05", 0.0)
    hidden_proxy = min(base_p05, stress_p05)
    return (
        0.30 * exact_mean
        + 0.25 * exact_worst
        + 0.15 * exact_none
        + 0.30 * hidden_proxy
        - 0.10 * fill_optimism
        - 0.03 * exact_spread
    )


def build_scorecard(
    strategy: Path,
    *,
    data_root: Path,
    match_trades: str,
    mc_sessions: int,
    stress_sessions: int,
    base_sample_sessions: int,
    stress_sample_sessions: int,
    base_price_sigma: float,
    base_volume_noise: float,
    stress_price_sigma: float,
    stress_volume_noise: float,
    seed: int,
) -> dict[str, Any]:
    fill_modes = run_fill_mode_suite(strategy, data_root=data_root)
    exact = fill_modes["worse"]
    base_mc = run_mc_suite(
        strategy,
        data_root=data_root,
        match_trades=match_trades,
        label="base_mc",
        sessions=mc_sessions,
        sample_sessions=base_sample_sessions,
        seed=seed,
        price_sigma=base_price_sigma,
        volume_noise=base_volume_noise,
    )
    stress_mc = run_mc_suite(
        strategy,
        data_root=data_root,
        match_trades=match_trades,
        label="stress_mc",
        sessions=stress_sessions,
        sample_sessions=stress_sample_sessions,
        seed=seed + 1,
        price_sigma=stress_price_sigma,
        volume_noise=stress_volume_noise,
    )
    worse_mean = fill_modes["worse"]["total"]["mean"]
    all_mean = fill_modes["all"]["total"]["mean"]
    none_mean = fill_modes["none"]["total"]["mean"]
    worse_min = fill_modes["worse"]["total"]["min"]
    worse_max = fill_modes["worse"]["total"]["max"]
    return {
        "strategy": str(strategy),
        "fillModes": fill_modes,
        "exact": exact,
        "baseMonteCarlo": base_mc,
        "stressMonteCarlo": stress_mc,
        "derived": {
            "exactDaySpread": exact["total"]["max"] - exact["total"]["min"],
            "officialLikeMean": worse_mean,
            "officialLikeWorstDay": worse_min,
            "officialLikeBestDay": worse_max,
            "passiveOnlyMean": none_mean,
            "fillOptimismGap": all_mean - worse_mean,
            "fillDependenceGap": worse_mean - none_mean,
            "stressPenaltyMean": max(0.0, base_mc["overall"].get("mean", 0.0) - stress_mc["overall"].get("mean", 0.0)),
            "stressPenaltyP05": max(0.0, base_mc["overall"].get("p05", 0.0) - stress_mc["overall"].get("p05", 0.0)),
            "selectionScore": heuristic_score(fill_modes, base_mc, stress_mc),
        },
    }


def build_generalization_profile(
    strategy: Path,
    *,
    data_root: Path,
    include_fills: bool,
) -> dict[str, Any]:
    fill_modes = run_fill_mode_suite(strategy, data_root=data_root) if include_fills else None
    exact = fill_modes["worse"] if fill_modes is not None else run_exact_suite(strategy, data_root=data_root, match_trades="worse")
    per_day = sorted(exact["perDay"], key=lambda row: int(row["day"]))
    day_pnls = {int(row["day"]): float(row["total"]) for row in per_day}
    total = exact["total"]
    worst_day = min(per_day, key=lambda row: float(row["total"]))
    best_day = max(per_day, key=lambda row: float(row["total"]))

    profile: dict[str, Any] = {
        "strategy": str(strategy),
        "dayPnls": day_pnls,
        "mean": float(total["mean"]),
        "std": float(total["std"]),
        "worst": float(total["min"]),
        "best": float(total["max"]),
        "spread": float(total["max"] - total["min"]),
        "worstDay": int(worst_day["day"]),
        "bestDay": int(best_day["day"]),
        "worstOverMean": float(total["min"] / total["mean"]) if abs(float(total["mean"])) > 1e-9 else 0.0,
    }

    if fill_modes is not None:
        profile["fills"] = {
            "worseMean": float(fill_modes["worse"]["total"]["mean"]),
            "allMean": float(fill_modes["all"]["total"]["mean"]),
            "noneMean": float(fill_modes["none"]["total"]["mean"]),
            "allMinusWorse": float(fill_modes["all"]["total"]["mean"] - fill_modes["worse"]["total"]["mean"]),
            "worseMinusNone": float(fill_modes["worse"]["total"]["mean"] - fill_modes["none"]["total"]["mean"]),
        }

    return profile


def _generalization_sort_key(profile: dict[str, Any], include_fills: bool) -> tuple[float, float, float, float]:
    fill_penalty = float(profile.get("fills", {}).get("worseMinusNone", 0.0)) if include_fills else 0.0
    return (
        -float(profile["worst"]),
        float(profile["std"]),
        -float(profile["mean"]),
        fill_penalty,
    )


def print_generalization_table(profiles: list[dict[str, Any]], *, include_fills: bool) -> None:
    day_headers = [str(day) for _, day in DAY_SPECS]
    headers = [
        "strategy".ljust(20),
        *(header.rjust(10) for header in day_headers),
        "mean".rjust(10),
        "worst".rjust(10),
        "std".rjust(10),
    ]
    if include_fills:
        headers.extend(["all-w".rjust(10), "w-n".rjust(10)])
    print(*headers)

    for profile in sorted(profiles, key=lambda item: _generalization_sort_key(item, include_fills)):
        row = [Path(profile["strategy"]).name.ljust(20)]
        for _, day in DAY_SPECS:
            row.append(fmt(profile["dayPnls"].get(day, 0.0)).rjust(10))
        row.extend(
            [
                fmt(profile["mean"]).rjust(10),
                fmt(profile["worst"]).rjust(10),
                fmt(profile["std"]).rjust(10),
            ]
        )
        if include_fills:
            row.extend(
                [
                    fmt(profile["fills"]["allMinusWorse"]).rjust(10),
                    fmt(profile["fills"]["worseMinusNone"]).rjust(10),
                ]
            )
        print(*row)


def build_leave_one_day_out_selection(profiles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(profiles) < 2:
        return []

    day_ids = [day for _, day in DAY_SPECS]
    report: list[dict[str, Any]] = []
    for holdout_day in day_ids:
        train_days = [day for day in day_ids if day != holdout_day]
        rows: list[dict[str, Any]] = []
        for profile in profiles:
            train_values = [float(profile["dayPnls"][day]) for day in train_days]
            train_mean = float(statistics.mean(train_values))
            train_worst = float(min(train_values))
            train_std = float(statistics.pstdev(train_values)) if len(train_values) > 1 else 0.0
            holdout_pnl = float(profile["dayPnls"][holdout_day])
            rows.append(
                {
                    "strategy": profile["strategy"],
                    "trainDays": train_days,
                    "trainMean": train_mean,
                    "trainWorst": train_worst,
                    "trainStd": train_std,
                    "holdoutDay": holdout_day,
                    "holdoutPnl": holdout_pnl,
                }
            )

        ranked = sorted(rows, key=lambda row: (-row["trainWorst"], -row["trainMean"], row["trainStd"], -row["holdoutPnl"]))
        selected = ranked[0]
        best_holdout = max(rows, key=lambda row: row["holdoutPnl"])
        report.append(
            {
                "holdoutDay": holdout_day,
                "selectedStrategy": selected["strategy"],
                "trainDays": train_days,
                "selectedTrainWorst": selected["trainWorst"],
                "selectedTrainMean": selected["trainMean"],
                "selectedHoldoutPnl": selected["holdoutPnl"],
                "bestHoldoutStrategy": best_holdout["strategy"],
                "bestHoldoutPnl": best_holdout["holdoutPnl"],
                "regret": best_holdout["holdoutPnl"] - selected["holdoutPnl"],
            }
        )
    return report


def print_leave_one_day_out_selection(report: list[dict[str, Any]]) -> None:
    if not report:
        return
    print("\nleave-one-day-out selection")
    print(
        "holdout".rjust(8),
        "selected".ljust(20),
        "train_worst".rjust(12),
        "train_mean".rjust(11),
        "holdout".rjust(10),
        "best_holdout".ljust(20),
        "best_pnl".rjust(10),
        "regret".rjust(10),
    )
    for row in report:
        print(
            str(row["holdoutDay"]).rjust(8),
            Path(row["selectedStrategy"]).name.ljust(20),
            fmt(row["selectedTrainWorst"]).rjust(12),
            fmt(row["selectedTrainMean"]).rjust(11),
            fmt(row["selectedHoldoutPnl"]).rjust(10),
            Path(row["bestHoldoutStrategy"]).name.ljust(20),
            fmt(row["bestHoldoutPnl"]).rjust(10),
            fmt(row["regret"]).rjust(10),
        )


def mc_distribution_stats(values: list[float]) -> dict[str, float | int]:
    if not values:
        return {
            "count": 0,
            "mean": 0.0,
            "std": 0.0,
            "min": 0.0,
            "p05": 0.0,
            "p50": 0.0,
            "p95": 0.0,
            "max": 0.0,
            "positiveRate": 0.0,
        }
    return {
        "count": len(values),
        "mean": float(statistics.mean(values)),
        "std": float(statistics.pstdev(values)) if len(values) > 1 else 0.0,
        "min": float(min(values)),
        "p05": float(percentile(values, 0.05)),
        "p50": float(percentile(values, 0.50)),
        "p95": float(percentile(values, 0.95)),
        "max": float(max(values)),
        "positiveRate": float(sum(1 for value in values if value > 0) / len(values)),
    }


def build_mc_base_day_stats(session_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_day: dict[int, list[float]] = defaultdict(list)
    for row in session_rows:
        by_day[int(row["base_day"])].append(float(row["total_pnl"]))
    stats = []
    for day, values in sorted(by_day.items()):
        summary = mc_distribution_stats(values)
        stats.append(
            {
                "day": day,
                "count": int(summary["count"]),
                "mean": float(summary["mean"]),
                "std": float(summary["std"]),
                "min": float(summary["min"]),
                "p05": float(summary["p05"]),
                "p50": float(summary["p50"]),
                "p95": float(summary["p95"]),
                "max": float(summary["max"]),
                "positiveRate": float(summary["positiveRate"]),
            }
        )
    return stats


def build_active_product_rows(mc_dashboard: dict[str, Any], *, limit: int = 6) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for product in mc_dashboard.get("products", []):
        pnl = mc_dashboard.get("productStats", {}).get(product, {}).get("pnl", {})
        mean_value = float(pnl.get("mean", 0.0))
        std_value = float(pnl.get("std", 0.0))
        max_abs = max(abs(mean_value), abs(float(pnl.get("p05", 0.0))), abs(float(pnl.get("p95", 0.0))))
        if max_abs <= 1e-9 and std_value <= 1e-9:
            continue
        rows.append(
            {
                "product": product,
                "mean": mean_value,
                "std": std_value,
                "p05": float(pnl.get("p05", 0.0)),
                "p95": float(pnl.get("p95", 0.0)),
                "positiveRate": float(pnl.get("positiveRate", 0.0)),
            }
        )
    rows.sort(key=lambda row: (abs(row["mean"]) + row["std"]), reverse=True)
    return rows[:limit]


def trimmed_session_rows(rows: list[dict[str, Any]], *, limit: int = 5) -> list[dict[str, Any]]:
    out = []
    for row in rows[:limit]:
        out.append(
            {
                "session_id": int(row["session_id"]),
                "base_day": int(row["base_day"]),
                "total_pnl": float(row["total_pnl"]),
            }
        )
    return out


def build_round4_mc_visualization_payload(
    *,
    strategy: Path,
    mc_dashboard: dict[str, Any],
    generalization: dict[str, Any],
    match_trades: str,
    price_sigma: float,
    volume_noise: float,
) -> dict[str, Any]:
    session_rows = list(mc_dashboard.get("sessionRows", []))
    base_day_stats = build_mc_base_day_stats(session_rows)
    active_products = build_active_product_rows(mc_dashboard)
    public_days = [
        {"day": int(day), "pnl": float(pnl)}
        for day, pnl in sorted(generalization["dayPnls"].items())
    ]
    fills = generalization.get("fills", {})
    overall = mc_dashboard.get("overall", {}).get("totalPnl", {})
    weakest_base_day = min(base_day_stats, key=lambda row: row["p05"]) if base_day_stats else None
    readouts: list[str] = [
        f"Public worst day is {fmt(generalization['worst'])} against a public mean of {fmt(generalization['mean'])}.",
        f"Monte Carlo p05 is {fmt(overall.get('p05', 0.0))} with mean {fmt(overall.get('mean', 0.0))}.",
    ]
    if weakest_base_day is not None:
        readouts.append(
            f"Weakest perturbed base day is day {weakest_base_day['day']} with MC p05 {fmt(weakest_base_day['p05'])}."
        )
    if fills:
        readouts.append(
            f"Fill dependence gap (worse - none) is {fmt(fills.get('worseMinusNone', 0.0))}; lower is easier to trust."
        )

    sample_paths = []
    for sample in mc_dashboard.get("samplePaths", [])[:4]:
        sample_paths.append(
            {
                "session_id": int(sample["session_id"]),
                "base_day": int(sample["base_day"]),
                "total_pnl": float(sample["total_pnl"]),
                "total_curve": sample["total_curve"],
            }
        )

    return {
        "title": f"Round 4 Generalization Monte Carlo, {strategy.stem}",
        "strategy": strategy.name,
        "generatedAt": datetime.now().isoformat(),
        "matchTrades": match_trades,
        "priceSigma": price_sigma,
        "volumeNoise": volume_noise,
        "publicDays": public_days,
        "publicSummary": {
            "mean": float(generalization["mean"]),
            "worst": float(generalization["worst"]),
            "best": float(generalization["best"]),
            "std": float(generalization["std"]),
            "spread": float(generalization["spread"]),
            "worstDay": int(generalization["worstDay"]),
            "bestDay": int(generalization["bestDay"]),
            "worstOverMean": float(generalization["worstOverMean"]),
        },
        "fills": fills,
        "mcOverall": {
            key: float(value) if isinstance(value, (int, float)) else value
            for key, value in overall.items()
        },
        "mcHistogram": mc_dashboard.get("histograms", {}).get("totalPnl", []),
        "mcBaseDayStats": base_day_stats,
        "mcSessionPoints": [
            {"day": int(row["base_day"]), "total_pnl": float(row["total_pnl"])}
            for row in session_rows
        ],
        "mcBandTotal": mc_dashboard.get("bandSeries", {}).get("total", {}),
        "mcSamplePaths": sample_paths,
        "activeProducts": active_products,
        "bestSessions": trimmed_session_rows(mc_dashboard.get("bestSessions", [])),
        "worstSessions": trimmed_session_rows(mc_dashboard.get("worstSessions", [])),
        "readouts": readouts,
    }


ROUND4_MC_HTML_TEMPLATE = """<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>{title}</title>
  <style>
    :root {{
      --bg: #f4f0e8;
      --panel: rgba(255,255,255,0.88);
      --panel-strong: #fffaf2;
      --text: #1f1a16;
      --muted: #6b6257;
      --line: #d6cdbf;
      --accent: #8c5e3c;
      --accent-2: #2f6f62;
      --accent-3: #b85c38;
      --bad: #b33f3f;
      --bg-wash: radial-gradient(circle at top left, #fff9ef 0%, #f4f0e8 45%, #ece5d8 100%);
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; background: var(--bg-wash); color: var(--text); font-family: \"Iowan Old Style\", \"Palatino Linotype\", Georgia, serif; }}
    .wrap {{ max-width: 1380px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; font-size: 32px; letter-spacing: .01em; }}
    .sub {{ color: var(--muted); margin-bottom: 22px; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; }}
    .cards {{ display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }}
    .card, .panel {{
      background: linear-gradient(180deg, var(--panel), var(--panel-strong));
      border: 1px solid var(--line);
      border-radius: 18px;
      box-shadow: 0 10px 30px rgba(64, 48, 36, 0.08);
    }}
    .card {{ padding: 14px 16px; }}
    .label {{ color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .09em; margin-bottom: 6px; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; }}
    .value {{ font-size: 24px; font-weight: 700; }}
    .grid2 {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; margin-bottom: 16px; }}
    .grid3 {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 16px; }}
    .panel {{ padding: 16px; }}
    .panel h2 {{ margin: 0 0 10px; font-size: 18px; }}
    .note {{ color: var(--muted); font-size: 13px; margin-bottom: 10px; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; }}
    .chart {{ width: 100%; height: 320px; border-radius: 12px; background: rgba(140,94,60,0.03); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; }}
    th, td {{ padding: 9px 8px; border-bottom: 1px solid var(--line); text-align: left; }}
    th {{ color: var(--muted); font-weight: 600; }}
    .readouts {{ margin: 0; padding-left: 18px; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; color: var(--text); }}
    .readouts li {{ margin: 8px 0; }}
    .footer {{ color: var(--muted); font-size: 12px; margin-top: 18px; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; }}
    @media (max-width: 1250px) {{ .cards {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }} .grid3 {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 950px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 700px) {{ .cards {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .wrap {{ padding: 16px; }} }}
  </style>
</head>
<body>
  <div class=\"wrap\">
    <h1>{title}</h1>
    <div class=\"sub\">Round 4 Monte Carlo view tuned for trader generalization: public-day stability first, perturbation robustness second, fill dependence always visible.</div>

    <div class=\"cards\">
      <div class=\"card\"><div class=\"label\">Public Mean</div><div class=\"value\" id=\"public-mean\"></div></div>
      <div class=\"card\"><div class=\"label\">Public Worst</div><div class=\"value\" id=\"public-worst\"></div></div>
      <div class=\"card\"><div class=\"label\">Public Std</div><div class=\"value\" id=\"public-std\"></div></div>
      <div class=\"card\"><div class=\"label\">MC Mean</div><div class=\"value\" id=\"mc-mean\"></div></div>
      <div class=\"card\"><div class=\"label\">MC P05</div><div class=\"value\" id=\"mc-p05\"></div></div>
      <div class=\"card\"><div class=\"label\">MC Worst</div><div class=\"value\" id=\"mc-worst\"></div></div>
      <div class=\"card\"><div class=\"label\">All - Worse</div><div class=\"value\" id=\"fill-optimism\"></div></div>
      <div class=\"card\"><div class=\"label\">Worse - None</div><div class=\"value\" id=\"fill-dependence\"></div></div>
    </div>

    <div class=\"grid2\">
      <div class=\"panel\">
        <h2>Public Day Profile</h2>
        <div class=\"note\">This is the first sanity check for generalization. A trader that collapses on one public day is less likely to survive hidden data.</div>
        <svg class=\"chart\" id=\"public-bar\"></svg>
      </div>
      <div class=\"panel\">
        <h2>Monte Carlo Distribution</h2>
        <div class=\"note\">Histogram of perturbed-session total PnL. Vertical markers show public mean, public worst, and MC p05.</div>
        <svg class=\"chart\" id=\"mc-hist\"></svg>
      </div>
    </div>

    <div class=\"grid2\">
      <div class=\"panel\">
        <h2>Session Outcomes By Base Day</h2>
        <div class=\"note\">Each point is one MC session, colored by which public day it perturbed from. This helps surface day-specific fragility.</div>
        <svg class=\"chart\" id=\"base-day-strip\"></svg>
      </div>
      <div class=\"panel\">
        <h2>Base Day Robustness Table</h2>
        <table>
          <thead><tr><th>Base Day</th><th>Count</th><th>Mean</th><th>P05</th><th>Worst</th><th>Positive</th></tr></thead>
          <tbody id=\"base-day-table\"></tbody>
        </table>
      </div>
    </div>

    <div class=\"grid3\">
      <div class=\"panel\">
        <h2>Readouts</h2>
        <ul class=\"readouts\" id=\"readouts\"></ul>
      </div>
      <div class=\"panel\">
        <h2>Active Product MC Stats</h2>
        <table>
          <thead><tr><th>Product</th><th>Mean</th><th>P05</th><th>P95</th><th>Pos</th></tr></thead>
          <tbody id=\"product-table\"></tbody>
        </table>
      </div>
      <div class=\"panel\">
        <h2>Extreme Sessions</h2>
        <table>
          <thead><tr><th>Type</th><th>Session</th><th>Day</th><th>Total</th></tr></thead>
          <tbody id=\"extreme-table\"></tbody>
        </table>
      </div>
    </div>

    <div class=\"panel\">
      <h2>Total Path Board</h2>
      <div class=\"note\">Mean mark-to-market path with 1 sigma envelope, plus a few sample sessions. Smooth mean with tight band is easier to trust.</div>
      <svg class=\"chart\" id=\"band-total\"></svg>
    </div>

    <div class=\"footer\">Strategy: {strategy_name} | Match trades: {match_trades} | price_sigma={price_sigma} | volume_noise={volume_noise}</div>
  </div>

  <script>
    const DATA = {data_json};
    const COLORS = ['#8c5e3c', '#2f6f62', '#b85c38', '#5c7cfa'];
    const fmt0 = new Intl.NumberFormat('en-US', {{ maximumFractionDigits: 0 }});
    const pct = (v) => (100 * Number(v || 0)).toFixed(1) + '%';
    const money = (v) => (Number(v || 0) < 0 ? '-' : '') + fmt0.format(Math.abs(Number(v || 0)));

    function setText(id, value) {{
      document.getElementById(id).textContent = value;
    }}

    setText('public-mean', money(DATA.publicSummary.mean));
    setText('public-worst', money(DATA.publicSummary.worst));
    setText('public-std', money(DATA.publicSummary.std));
    setText('mc-mean', money(DATA.mcOverall.mean));
    setText('mc-p05', money(DATA.mcOverall.p05));
    setText('mc-worst', money(DATA.mcOverall.min));
    setText('fill-optimism', money(DATA.fills.allMinusWorse || 0));
    setText('fill-dependence', money(DATA.fills.worseMinusNone || 0));

    const readouts = document.getElementById('readouts');
    DATA.readouts.forEach((text) => {{
      const li = document.createElement('li');
      li.textContent = text;
      readouts.appendChild(li);
    }});

    const productTable = document.getElementById('product-table');
    DATA.activeProducts.forEach((row) => {{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${{row.product}}</td><td>${{money(row.mean)}}</td><td>${{money(row.p05)}}</td><td>${{money(row.p95)}}</td><td>${{pct(row.positiveRate)}}</td>`;
      productTable.appendChild(tr);
    }});

    const baseDayTable = document.getElementById('base-day-table');
    DATA.mcBaseDayStats.forEach((row) => {{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${{row.day}}</td><td>${{row.count}}</td><td>${{money(row.mean)}}</td><td>${{money(row.p05)}}</td><td>${{money(row.min)}}</td><td>${{pct(row.positiveRate)}}</td>`;
      baseDayTable.appendChild(tr);
    }});

    const extremeTable = document.getElementById('extreme-table');
    (DATA.bestSessions || []).slice(0, 3).forEach((row) => {{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>Best</td><td>${{row.session_id}}</td><td>${{row.base_day}}</td><td>${{money(row.total_pnl)}}</td>`;
      extremeTable.appendChild(tr);
    }});
    (DATA.worstSessions || []).slice(0, 3).forEach((row) => {{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>Worst</td><td>${{row.session_id}}</td><td>${{row.base_day}}</td><td>${{money(row.total_pnl)}}</td>`;
      extremeTable.appendChild(tr);
    }});

    function renderPublicBars() {{
      const svg = document.getElementById('public-bar');
      const width = svg.clientWidth || 760;
      const height = svg.clientHeight || 320;
      const pad = {{ l: 48, r: 18, t: 20, b: 38 }};
      svg.setAttribute('viewBox', `0 0 ${{width}} ${{height}}`);
      const values = DATA.publicDays.map((row) => row.pnl);
      const minV = Math.min(0, ...values);
      const maxV = Math.max(...values);
      const span = (maxV - minV) || 1;
      const innerW = width - pad.l - pad.r;
      const innerH = height - pad.t - pad.b;
      const y = (v) => pad.t + innerH - ((v - minV) / span) * innerH;
      const barW = innerW / Math.max(1, DATA.publicDays.length * 1.8);
      let html = '';
      html += `<line x1="${{pad.l}}" y1="${{y(0)}}" x2="${{width - pad.r}}" y2="${{y(0)}}" stroke="#c8bdaa" stroke-width="1.5"/>`;
      DATA.publicDays.forEach((row, idx) => {{
        const x = pad.l + (idx + 0.5) * (innerW / DATA.publicDays.length) - barW / 2;
        const top = Math.min(y(row.pnl), y(0));
        const h = Math.abs(y(row.pnl) - y(0));
        html += `<rect x="${{x}}" y="${{top}}" width="${{barW}}" height="${{Math.max(2, h)}}" rx="8" fill="${{COLORS[idx % COLORS.length]}}" opacity="0.9"/>`;
        html += `<text x="${{x + barW / 2}}" y="${{height - 12}}" text-anchor="middle" fill="#6b6257" font-size="12">Day ${{row.day}}</text>`;
        html += `<text x="${{x + barW / 2}}" y="${{top - 6}}" text-anchor="middle" fill="#1f1a16" font-size="12">${{money(row.pnl)}}</text>`;
      }});
      const meanY = y(DATA.publicSummary.mean);
      const worstY = y(DATA.publicSummary.worst);
      html += `<line x1="${{pad.l}}" y1="${{meanY}}" x2="${{width - pad.r}}" y2="${{meanY}}" stroke="#2f6f62" stroke-width="2" stroke-dasharray="6 6"/>`;
      html += `<line x1="${{pad.l}}" y1="${{worstY}}" x2="${{width - pad.r}}" y2="${{worstY}}" stroke="#b33f3f" stroke-width="2" stroke-dasharray="4 4"/>`;
      html += `<text x="${{width - pad.r}}" y="${{meanY - 6}}" text-anchor="end" fill="#2f6f62" font-size="12">public mean</text>`;
      html += `<text x="${{width - pad.r}}" y="${{worstY - 6}}" text-anchor="end" fill="#b33f3f" font-size="12">public worst</text>`;
      svg.innerHTML = html;
    }}

    function renderHistogram() {{
      const svg = document.getElementById('mc-hist');
      const bins = DATA.mcHistogram;
      const width = svg.clientWidth || 760;
      const height = svg.clientHeight || 320;
      const pad = {{ l: 40, r: 18, t: 20, b: 36 }};
      svg.setAttribute('viewBox', `0 0 ${{width}} ${{height}}`);
      if (!bins.length) {{
        svg.innerHTML = '';
        return;
      }}
      const minX = Math.min(...bins.map((b) => b.x0));
      const maxX = Math.max(...bins.map((b) => b.x1));
      const maxC = Math.max(...bins.map((b) => b.count), 1);
      const innerW = width - pad.l - pad.r;
      const innerH = height - pad.t - pad.b;
      const x = (v) => pad.l + ((v - minX) / Math.max(1, maxX - minX)) * innerW;
      const y = (v) => pad.t + innerH - (v / maxC) * innerH;
      let html = `<line x1="${{pad.l}}" y1="${{pad.t + innerH}}" x2="${{width - pad.r}}" y2="${{pad.t + innerH}}" stroke="#c8bdaa" stroke-width="1.5"/>`;
      bins.forEach((bin) => {{
        const x0 = x(bin.x0);
        const x1 = x(bin.x1);
        const top = y(bin.count);
        html += `<rect x="${{x0 + 1}}" y="${{top}}" width="${{Math.max(1, x1 - x0 - 2)}}" height="${{pad.t + innerH - top}}" fill="#8c5e3c" opacity="0.82"/>`;
      }});
      const markers = [
        {{ value: DATA.publicSummary.mean, label: 'public mean', color: '#2f6f62' }},
        {{ value: DATA.publicSummary.worst, label: 'public worst', color: '#b33f3f' }},
        {{ value: DATA.mcOverall.p05, label: 'mc p05', color: '#8c5e3c' }},
      ];
      markers.forEach((m, idx) => {{
        const xx = x(m.value);
        html += `<line x1="${{xx}}" y1="${{pad.t}}" x2="${{xx}}" y2="${{pad.t + innerH}}" stroke="${{m.color}}" stroke-width="2" stroke-dasharray="${{idx === 2 ? '3 4' : '6 6'}}"/>`;
        html += `<text x="${{xx + 4}}" y="${{pad.t + 14 + 14 * idx}}" fill="${{m.color}}" font-size="12">${{m.label}}</text>`;
      }});
      svg.innerHTML = html;
    }}

    function renderBaseDayStrip() {{
      const svg = document.getElementById('base-day-strip');
      const points = DATA.mcSessionPoints;
      const days = [...new Set(points.map((p) => p.day))].sort((a, b) => a - b);
      const width = svg.clientWidth || 760;
      const height = svg.clientHeight || 320;
      const pad = {{ l: 44, r: 18, t: 20, b: 42 }};
      svg.setAttribute('viewBox', `0 0 ${{width}} ${{height}}`);
      if (!points.length) {{
        svg.innerHTML = '';
        return;
      }}
      const minY = Math.min(...points.map((p) => p.total_pnl));
      const maxY = Math.max(...points.map((p) => p.total_pnl));
      const innerW = width - pad.l - pad.r;
      const innerH = height - pad.t - pad.b;
      const yy = (v) => pad.t + innerH - ((v - minY) / Math.max(1, maxY - minY)) * innerH;
      const xx = (day) => pad.l + ((days.indexOf(day) + 0.5) / days.length) * innerW;
      let html = '';
      days.forEach((day) => {{
        const x = xx(day);
        html += `<line x1="${{x}}" y1="${{pad.t}}" x2="${{x}}" y2="${{pad.t + innerH}}" stroke="#e3d9ca" stroke-width="1"/>`;
        html += `<text x="${{x}}" y="${{height - 12}}" text-anchor="middle" fill="#6b6257" font-size="12">Day ${{day}}</text>`;
      }});
      points.forEach((point, idx) => {{
        const jitter = ((idx % 11) - 5) * 3;
        html += `<circle cx="${{xx(point.day) + jitter}}" cy="${{yy(point.total_pnl)}}" r="4.2" fill="${{COLORS[(point.day - days[0]) % COLORS.length]}}" opacity="0.78"/>`;
      }});
      DATA.mcBaseDayStats.forEach((row) => {{
        const x = xx(row.day);
        const top = yy(row.p95);
        const bottom = yy(row.p05);
        const median = yy(row.p50);
        html += `<line x1="${{x}}" y1="${{top}}" x2="${{x}}" y2="${{bottom}}" stroke="#1f1a16" stroke-width="2"/>`;
        html += `<line x1="${{x - 16}}" y1="${{median}}" x2="${{x + 16}}" y2="${{median}}" stroke="#1f1a16" stroke-width="3"/>`;
      }});
      svg.innerHTML = html;
    }}

    function renderBand() {{
      const svg = document.getElementById('band-total');
      const band = DATA.mcBandTotal;
      const width = svg.clientWidth || 1280;
      const height = svg.clientHeight || 320;
      const pad = {{ l: 44, r: 18, t: 20, b: 34 }};
      svg.setAttribute('viewBox', `0 0 ${{width}} ${{height}}`);
      const ts = band.timestamps || [];
      if (!ts.length) {{
        svg.innerHTML = '';
        return;
      }}
      const values = [].concat(band.std1Low || [], band.std1High || []);
      const minV = Math.min(...values);
      const maxV = Math.max(...values);
      const innerW = width - pad.l - pad.r;
      const innerH = height - pad.t - pad.b;
      const x = (t) => pad.l + ((t - ts[0]) / Math.max(1, ts[ts.length - 1] - ts[0])) * innerW;
      const y = (v) => pad.t + innerH - ((v - minV) / Math.max(1, maxV - minV)) * innerH;
      function pathFrom(xs, ys) {{
        return xs.map((t, idx) => `${{idx === 0 ? 'M' : 'L'}}${{x(t)}},${{y(ys[idx])}}`).join(' ');
      }}
      const bandPath = pathFrom(ts, band.std1High) + ' ' + [...ts].reverse().map((t, idx) => `L${{x(t)}},${{y(band.std1Low[band.std1Low.length - 1 - idx])}}`).join(' ') + ' Z';
      let html = `<path d="${{bandPath}}" fill="#d7e8e3" opacity="0.75"/>`;
      html += `<path d="${{pathFrom(ts, band.mean)}}" fill="none" stroke="#2f6f62" stroke-width="3"/>`;
      (DATA.mcSamplePaths || []).forEach((sample, idx) => {{
        const points = sample.total_curve || [];
        const d = points.map((point, j) => `${{j === 0 ? 'M' : 'L'}}${{x(point.timestamp)}},${{y(point.value)}}`).join(' ');
        html += `<path d="${{d}}" fill="none" stroke="${{COLORS[idx % COLORS.length]}}" stroke-width="1.4" opacity="0.6"/>`;
      }});
      svg.innerHTML = html;
    }}

    renderPublicBars();
    renderHistogram();
    renderBaseDayStrip();
    renderBand();
  </script>
</body>
</html>
"""


def write_round4_mc_visualization(
    *,
    strategy: Path,
    data_root: Path,
    mc_output_dir: Path,
    match_trades: str,
    price_sigma: float,
    volume_noise: float,
    output_path: Path | None = None,
) -> Path:
    dashboard_path = mc_output_dir / "dashboard.json"
    mc_dashboard = json.loads(dashboard_path.read_text(encoding="utf-8"))
    generalization = build_generalization_profile(strategy, data_root=data_root, include_fills=True)
    payload = build_round4_mc_visualization_payload(
        strategy=strategy,
        mc_dashboard=mc_dashboard,
        generalization=generalization,
        match_trades=match_trades,
        price_sigma=price_sigma,
        volume_noise=volume_noise,
    )
    html = ROUND4_MC_HTML_TEMPLATE.format(
        title=payload["title"],
        strategy_name=strategy.name,
        match_trades=match_trades,
        price_sigma=price_sigma,
        volume_noise=volume_noise,
        data_json=json.dumps(payload, separators=(",", ":")),
    )
    viz_path = output_path if output_path is not None else mc_output_dir / "round4_generalization_dashboard.html"
    viz_path.write_text(html, encoding="utf-8")
    (viz_path.with_suffix(".json")).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return viz_path


def fmt(value: float) -> str:
    return f"{value:,.0f}"


def print_scorecard_table(results: list[dict[str, Any]]) -> None:
    print(
        "strategy".ljust(20),
        "worse".rjust(10),
        "worst".rjust(10),
        "none".rjust(10),
        "fill_gap".rjust(10),
        "spread".rjust(10),
        "base_p05".rjust(11),
        "stress_p05".rjust(12),
        "score".rjust(11),
    )
    for result in sorted(results, key=lambda item: item["derived"]["selectionScore"], reverse=True):
        fill_modes = result["fillModes"]
        print(
            Path(result["strategy"]).name.ljust(20),
            fmt(fill_modes["worse"]["total"]["mean"]).rjust(10),
            fmt(result["derived"]["officialLikeWorstDay"]).rjust(10),
            fmt(fill_modes["none"]["total"]["mean"]).rjust(10),
            fmt(result["derived"]["fillOptimismGap"]).rjust(10),
            fmt(result["derived"]["exactDaySpread"]).rjust(10),
            fmt(result["baseMonteCarlo"]["overall"].get("p05", 0.0)).rjust(11),
            fmt(result["stressMonteCarlo"]["overall"].get("p05", 0.0)).rjust(12),
            fmt(result["derived"]["selectionScore"]).rjust(11),
        )


def default_scorecard_out() -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    return RESULTS_DIR / f"{timestamp_slug()}_round4_scorecard.json"


def default_official_dir(log_path: Path) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    return RESULTS_DIR / f"{timestamp_slug()}_{log_path.stem}_official"


def default_compare_dir(strategy: Path, log_path: Path) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    return RESULTS_DIR / f"{timestamp_slug()}_{strategy.stem}_vs_{log_path.stem}"


def command_exact(args: argparse.Namespace) -> None:
    strategy = resolve_strategy(args.strategy)
    data_root = selected_data_root(
        timeline=effective_timeline(args, default_timeline="final"),
        max_timestamp=args.max_timestamp,
    )
    if args.all_days:
        summary = run_exact_suite(strategy, data_root=data_root, match_trades=args.match_trades)
        print(json.dumps(summary, indent=2))
        return

    if args.merge:
        stdout = run_exact_merged(
            strategy,
            data_root=data_root,
            match_trades=args.match_trades,
            out=Path(args.out).resolve() if args.out else None,
            vis=args.vis,
        )
        print(stdout)
        return

    day_token = args.day or "4-1"
    result = run_exact_day(strategy, day_token, data_root=data_root, match_trades=args.match_trades)
    print(json.dumps({"day": result.day, "total": result.total, "products": result.products}, indent=2))


def command_fills(args: argparse.Namespace) -> None:
    strategy = resolve_strategy(args.strategy)
    data_root = selected_data_root(
        timeline=effective_timeline(args, default_timeline="final"),
        max_timestamp=args.max_timestamp,
    )
    fill_modes = run_fill_mode_suite(strategy, data_root=data_root)
    payload = {
        "strategy": str(strategy),
        "dataRoot": str(data_root),
        "fillModes": {
            mode: {
                "mean": summary["total"]["mean"],
                "min": summary["total"]["min"],
                "max": summary["total"]["max"],
                "perDay": summary["perDay"],
            }
            for mode, summary in fill_modes.items()
        },
        "gaps": {
            "allMinusWorse": fill_modes["all"]["total"]["mean"] - fill_modes["worse"]["total"]["mean"],
            "worseMinusNone": fill_modes["worse"]["total"]["mean"] - fill_modes["none"]["total"]["mean"],
        },
    }
    print(json.dumps(payload, indent=2))


def command_generalization(args: argparse.Namespace) -> None:
    strategies = resolve_strategies(args.strategies)
    data_root = selected_data_root(
        timeline=effective_timeline(args, default_timeline="final"),
        max_timestamp=args.max_timestamp,
    )
    profiles = [
        build_generalization_profile(
            strategy,
            data_root=data_root,
            include_fills=args.with_fills,
        )
        for strategy in strategies
    ]
    loo_report = build_leave_one_day_out_selection(profiles)

    print_generalization_table(profiles, include_fills=args.with_fills)
    print_leave_one_day_out_selection(loo_report)

    payload = {
        "round": ROUND_NUM,
        "dataRoot": str(data_root),
        "withFills": bool(args.with_fills),
        "generatedAt": datetime.now().isoformat(),
        "profiles": profiles,
        "leaveOneDayOut": loo_report,
    }
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"\nSaved generalization report to {out_path}")


def command_mc(args: argparse.Namespace) -> None:
    strategy = resolve_strategy(args.strategy)
    data_root = selected_data_root(
        timeline=effective_timeline(args, default_timeline="final"),
        max_timestamp=args.max_timestamp,
    )
    out_dir = Path(args.out).expanduser().resolve() if args.out else None
    summary = run_mc_suite(
        strategy,
        data_root=data_root,
        match_trades=args.match_trades,
        label=args.label,
        sessions=args.sessions,
        sample_sessions=args.sample_sessions,
        seed=args.seed,
        price_sigma=args.price_sigma,
        volume_noise=args.volume_noise,
        output_dir=out_dir,
    )
    viz_path = None
    if not args.no_round4_viz:
        viz_out = Path(args.viz_out).expanduser().resolve() if args.viz_out else None
        viz_path = write_round4_mc_visualization(
            strategy=strategy,
            data_root=data_root,
            mc_output_dir=Path(summary["outputDir"]).resolve(),
            match_trades=args.match_trades,
            price_sigma=args.price_sigma,
            volume_noise=args.volume_noise,
            output_path=viz_out,
        )
    print(json.dumps(summary, indent=2))
    if viz_path is not None:
        print(f"\nSaved Round 4 MC visualization to {viz_path}")


def command_scorecard(args: argparse.Namespace) -> None:
    strategies = resolve_strategies(args.strategies)
    data_root = selected_data_root(
        timeline=effective_timeline(args, default_timeline="final"),
        max_timestamp=args.max_timestamp,
    )
    results = [
        build_scorecard(
            strategy,
            data_root=data_root,
            match_trades=args.match_trades,
            mc_sessions=args.mc_sessions,
            stress_sessions=args.stress_sessions,
            base_sample_sessions=args.base_sample_sessions,
            stress_sample_sessions=args.stress_sample_sessions,
            base_price_sigma=args.base_price_sigma,
            base_volume_noise=args.base_volume_noise,
            stress_price_sigma=args.stress_price_sigma,
            stress_volume_noise=args.stress_volume_noise,
            seed=args.seed + index * 1000,
        )
        for index, strategy in enumerate(strategies)
    ]
    print_scorecard_table(results)

    payload = {
        "round": ROUND_NUM,
        "dataRoot": str(data_root),
        "monteCarloScript": str(MONTE_CARLO_SCRIPT),
        "backtesterRoot": str(BACKTESTER_ROOT),
        "generatedAt": datetime.now().isoformat(),
        "results": results,
    }

    out_path = Path(args.out).expanduser().resolve() if args.out else default_scorecard_out()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved scorecard to {out_path}")


def command_counterparty(args: argparse.Namespace) -> None:
    data_root = selected_data_root(
        timeline=effective_timeline(args, default_timeline="final"),
        max_timestamp=args.max_timestamp,
    )
    symbols = [item.strip() for item in args.symbols.split(",")] if args.symbols else None
    horizons = parse_csv_arg(args.horizons)
    payload = build_counterparty_report(
        data_root=data_root,
        symbols=symbols,
        horizons=horizons,
        top_n=args.top,
        min_qty=args.min_qty,
    )
    text = json.dumps(payload, indent=2)
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Saved counterparty report to {out_path}\n")
    print(text)


def command_official(args: argparse.Namespace) -> None:
    log_path = Path(args.log).expanduser().resolve()
    if not log_path.is_file():
        raise SystemExit(f"Official log not found: {log_path}")

    summary = load_official_log_summary(log_path)
    compact = dict(summary)
    compact.pop("totalCurve", None)
    print(json.dumps(compact, indent=2))

    if not args.dashboard and not args.vis:
        return

    output_dir = Path(args.out).expanduser().resolve() if args.out else default_official_dir(log_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "official.summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    dashboard_path = output_dir / "official.dashboard.html"
    title = args.title or f"Official Log Dashboard, {log_path.stem}"
    build_dashboard(log_path, dashboard_path, title)
    print(f"\nWrote dashboard to {dashboard_path}")
    if args.vis:
        subprocess.run(["open", str(dashboard_path)], check=False)


def command_compare_official(args: argparse.Namespace) -> None:
    strategy = resolve_strategy(args.strategy)
    log_path = Path(args.log).expanduser().resolve()
    if not log_path.is_file():
        raise SystemExit(f"Official log not found: {log_path}")

    official_summary = load_official_log_summary(log_path)
    day_token = infer_day_token(official_summary, args.day)
    data_root = selected_data_root(
        timeline=effective_timeline(args, default_timeline="official"),
        max_timestamp=args.max_timestamp,
    )

    output_dir = Path(args.out).expanduser().resolve() if args.out else default_compare_dir(strategy, log_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    local_log_path = output_dir / "local_exact.log"
    write_exact_log(
        strategy,
        [day_token],
        data_root=data_root,
        match_trades=args.match_trades,
        out=local_log_path,
    )
    local_summary = load_local_log_summary(local_log_path)

    payload = {
        "strategy": str(strategy),
        "officialLog": str(log_path),
        "localLog": str(local_log_path),
        "dayToken": day_token,
        "dataRoot": str(data_root),
        "matchTrades": args.match_trades,
        "official": official_summary,
        "local": local_summary,
        "diff": compare_summaries(local_summary, official_summary),
    }

    compare_path = output_dir / "compare.json"
    compare_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["diff"], indent=2))
    print(f"\nSaved comparison to {compare_path}")

    if args.dashboard or args.vis:
        official_dashboard = output_dir / "official.dashboard.html"
        local_dashboard = output_dir / "local.dashboard.html"
        build_dashboard(log_path, official_dashboard, f"Official Log Dashboard, {log_path.stem}")
        build_dashboard(local_log_path, local_dashboard, f"Local Replay Dashboard, {strategy.stem} {day_token}")
        print(f"Wrote official dashboard to {official_dashboard}")
        print(f"Wrote local dashboard to {local_dashboard}")
        if args.vis:
            subprocess.run(["open", str(official_dashboard)], check=False)
            subprocess.run(["open", str(local_dashboard)], check=False)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Round 4 research backtester with public-day replay, generalization checks, counterparty analytics, and Monte Carlo robustness."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    exact = subparsers.add_parser("exact", help="Run exact historical replay")
    exact.add_argument("strategy", nargs="?", help="Trader file path (defaults to round4_v2.py if present)")
    exact.add_argument("--day", help="Single day token like 4-1 or 4-3")
    exact.add_argument("--all-days", action="store_true", help="Run exact replay on 4-1, 4-2, 4-3 and print JSON summary")
    exact.add_argument("--merge", action="store_true", help="Run prosperity3bt on the whole round with --merge-pnl")
    exact.add_argument("--vis", action="store_true", help="Forward --vis to prosperity3bt in merge mode")
    exact.add_argument("--out", help="Optional prosperity3bt log path in merge mode")
    exact.add_argument("--match-trades", default="worse", choices=["all", "worse", "none"], help="Official-like default is worse")
    exact.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    exact.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    exact.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    exact.set_defaults(func=command_exact)

    fills = subparsers.add_parser("fills", help="Run all/worse/none exact replays to measure fill sensitivity")
    fills.add_argument("strategy", nargs="?", help="Trader file path (defaults to round4_v2.py if present)")
    fills.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    fills.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    fills.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    fills.set_defaults(func=command_fills)

    generalization = subparsers.add_parser("generalization", help="See whether a strategy is stable across public days and simple holdout splits")
    generalization.add_argument("strategies", nargs="*", help="Trader files to compare (defaults to discovered Round 4 traders)")
    generalization.add_argument("--with-fills", action="store_true", help="Also show all/worse/none fill dependence")
    generalization.add_argument("--out", help="Optional JSON output path")
    generalization.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    generalization.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    generalization.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    generalization.set_defaults(func=command_generalization)

    mc = subparsers.add_parser("mc", help="Run Monte Carlo / robustness")
    mc.add_argument("strategy", nargs="?", help="Trader file path (defaults to round4_v2.py if present)")
    mc.add_argument("--label", default="mc", help="Output label used when auto-creating a results folder")
    mc.add_argument("--sessions", type=int, default=40, help="Number of Monte Carlo sessions")
    mc.add_argument("--sample-sessions", type=int, default=5, help="Number of sample sessions to save")
    mc.add_argument("--seed", type=int, default=20260424, help="Monte Carlo RNG seed")
    mc.add_argument("--price-sigma", type=float, default=1.25, help="Price perturbation sigma")
    mc.add_argument("--volume-noise", type=float, default=0.18, help="Volume perturbation noise")
    mc.add_argument("--out", help="Output directory for the dashboard bundle")
    mc.add_argument("--viz-out", help="Optional output path for the Round 4 generalization-focused HTML")
    mc.add_argument("--no-round4-viz", action="store_true", help="Skip the extra Round 4 generalization visualization")
    mc.add_argument("--match-trades", default="worse", choices=["all", "worse", "none"], help="Official-like default is worse")
    mc.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    mc.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    mc.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    mc.set_defaults(func=command_mc)

    scorecard = subparsers.add_parser("scorecard", help="Compare one or more Round 4 traders")
    scorecard.add_argument("strategies", nargs="*", help="Trader files to compare (defaults to discovered Round 4 traders)")
    scorecard.add_argument("--mc-sessions", type=int, default=20, help="Base Monte Carlo session count")
    scorecard.add_argument("--stress-sessions", type=int, default=20, help="Stress Monte Carlo session count")
    scorecard.add_argument("--base-sample-sessions", type=int, default=2, help="Saved sample sessions for the base MC pass")
    scorecard.add_argument("--stress-sample-sessions", type=int, default=2, help="Saved sample sessions for the stress MC pass")
    scorecard.add_argument("--base-price-sigma", type=float, default=1.25, help="Base MC price sigma")
    scorecard.add_argument("--base-volume-noise", type=float, default=0.18, help="Base MC volume noise")
    scorecard.add_argument("--stress-price-sigma", type=float, default=2.0, help="Stress MC price sigma")
    scorecard.add_argument("--stress-volume-noise", type=float, default=0.30, help="Stress MC volume noise")
    scorecard.add_argument("--seed", type=int, default=20260424, help="Base RNG seed for scorecard runs")
    scorecard.add_argument("--out", help="Where to save the JSON scorecard")
    scorecard.add_argument("--match-trades", default="worse", choices=["all", "worse", "none"], help="Official-like default is worse")
    scorecard.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    scorecard.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    scorecard.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    scorecard.set_defaults(func=command_scorecard)

    counterparty = subparsers.add_parser("counterparty", help="Analyze Round 4 participant behavior from public trades")
    counterparty.add_argument("--symbols", help="Comma-separated symbol list. Defaults to all public products.")
    counterparty.add_argument("--horizons", default="100,500,1000", help="Comma-separated forward markout horizons in book rows")
    counterparty.add_argument("--top", type=int, default=8, help="Top participants / pairs per symbol")
    counterparty.add_argument("--min-qty", type=int, default=20, help="Minimum total qty before a participant gets a suggested prior")
    counterparty.add_argument("--out", help="Optional JSON output path")
    counterparty.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    counterparty.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    counterparty.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    counterparty.set_defaults(func=command_counterparty)

    official = subparsers.add_parser("official", help="Summarize an official submission log and optionally build a dashboard")
    official.add_argument("log", help="Path to the official submission .log JSON file")
    official.add_argument("--dashboard", action="store_true", help="Build an HTML dashboard from the official log")
    official.add_argument("--vis", action="store_true", help="Open the generated official dashboard")
    official.add_argument("--out", help="Output directory for the official dashboard bundle")
    official.add_argument("--title", help="Optional dashboard title override")
    official.set_defaults(func=command_official)

    compare = subparsers.add_parser("compare-official", help="Replay a trader locally and compare it against an official submission log")
    compare.add_argument("strategy", help="Trader file path")
    compare.add_argument("log", help="Path to the official submission .log JSON file")
    compare.add_argument("--day", help="Replay day token like 4-2. If omitted, infer from official log day.")
    compare.add_argument("--dashboard", action="store_true", help="Build local and official HTML dashboards in the output folder")
    compare.add_argument("--vis", action="store_true", help="Open the generated dashboards")
    compare.add_argument("--out", help="Output directory for comparison artifacts")
    compare.add_argument("--match-trades", default="worse", choices=["all", "worse", "none"], help="Official-like default is worse")
    compare.add_argument("--timeline", default="official", choices=["final", "official"], help="Use the official-log calibration window or the longer final-style timeline")
    compare.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    compare.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    compare.set_defaults(func=command_compare_official)

    return parser


def main() -> None:
    ensure_paths()
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
