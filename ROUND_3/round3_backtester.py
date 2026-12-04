#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
BACKTESTER_ROOT = ROOT.parent / "imc-prosperity-backtester"
BACKTESTER_PYTHON = Path(os.environ.get("IMC_BACKTESTER_PYTHON", sys.executable))
CONFIG_PATH = BACKTESTER_ROOT / "configs" / "prosperity4.round3.json"
FULL_DATA_ROOT = ROOT / "ROUND_3_Data"
RESULTS_DIR = ROOT / "results"
DASHBOARD_SCRIPT = BACKTESTER_ROOT / "scripts" / "build_backtest_dashboard.py"

ROUND_NUM = 3
DAY_SPECS = [("3-0", 0), ("3-1", 1), ("3-2", 2)]
LOCAL_ACTIVITIES_START = "Activities log:\n"
LOCAL_TRADE_HISTORY_START = "\n\n\n\n\nTrade History:\n"
OFFICIAL_MAX_TIMESTAMP = 99_900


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
    env["PYTHONPATH"] = repo_path if not current else f"{repo_path}{os.pathsep}{current}"
    return env


def ensure_paths() -> None:
    if not BACKTESTER_ROOT.is_dir():
        raise SystemExit(f"Backtester repo not found: {BACKTESTER_ROOT}")
    if not BACKTESTER_PYTHON.is_file():
        raise SystemExit(f"Backtester Python interpreter not found: {BACKTESTER_PYTHON}")
    if not CONFIG_PATH.is_file():
        raise SystemExit(f"Round 3 config not found: {CONFIG_PATH}")
    if not FULL_DATA_ROOT.is_dir():
        raise SystemExit(f"Round 3 data dir not found: {FULL_DATA_ROOT}")
    if not DASHBOARD_SCRIPT.is_file():
        raise SystemExit(f"Dashboard builder not found: {DASHBOARD_SCRIPT}")


def default_strategies() -> list[Path]:
    candidates = [
        ROOT / "r3_trader_final.py",
        ROOT / "r3_trader_v2.py",
        ROOT / "r3_trader_v1.py",
        ROOT / "trader.py",
    ]
    return [path for path in candidates if path.is_file()]


def resolve_strategy(path_str: str | None) -> Path:
    if path_str is None:
        defaults = default_strategies()
        if defaults:
            return defaults[0]
        raise SystemExit("No default Round 3 trader found. Pass a trader path explicitly.")
    path = Path(path_str).expanduser()
    if not path.is_absolute():
        path = path.resolve() if path.is_file() else (ROOT / path).resolve()
    if not path.is_file():
        raise SystemExit(f"Trader file not found: {path}")
    return path


def resolve_strategies(path_list: list[str]) -> list[Path]:
    if path_list:
        return [resolve_strategy(item) for item in path_list]
    defaults = default_strategies()
    if defaults:
        return defaults
    raise SystemExit("No traders supplied and no default Round 3 traders found.")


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
    return ROOT / f"tmp_round3_raw_t{max_timestamp}"


def ensure_subset_data_root(max_timestamp: int) -> Path:
    data_root = subset_data_root(max_timestamp)
    data_root.mkdir(parents=True, exist_ok=True)
    wanted = [
        "prices_round_3_day_0.csv",
        "prices_round_3_day_1.csv",
        "prices_round_3_day_2.csv",
        "trades_round_3_day_0.csv",
        "trades_round_3_day_1.csv",
        "trades_round_3_day_2.csv",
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
        raise SystemExit("Could not infer a unique day from official log. Pass --day explicitly, like 3-2.")
    return f"{ROUND_NUM}-{days[0]}"


def build_dashboard(log_path: Path, output_path: Path, title: str) -> None:
    run_command(
        [
            str(BACKTESTER_PYTHON),
            str(DASHBOARD_SCRIPT),
            str(log_path),
            "--output",
            str(output_path),
            "--title",
            title,
        ],
        cwd=ROOT,
    )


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


def exact_cmd(
    strategy: Path,
    day_token: str,
    *,
    data_root: Path,
    match_trades: str,
    no_out: bool = True,
    merge_pnl: bool = False,
    vis: bool = False,
    out: Path | None = None,
) -> list[str]:
    cmd = [
        str(BACKTESTER_PYTHON),
        "-m",
        "prosperitybt",
        str(strategy),
        day_token,
        "--season",
        "prosperity4",
        "--config",
        str(CONFIG_PATH),
        "--data",
        str(data_root),
        "--no-progress",
        "--match-trades",
        match_trades,
    ]
    if merge_pnl:
        cmd.append("--merge-pnl")
    if no_out:
        cmd.append("--no-out")
    if vis:
        cmd.append("--vis")
    if out is not None:
        cmd.extend(["--out", str(out)])
    return cmd


def run_exact_day(strategy: Path, day_token: str, *, data_root: Path, match_trades: str) -> ExactDayResult:
    return parse_exact_stdout(run_command(exact_cmd(strategy, day_token, data_root=data_root, match_trades=match_trades), cwd=ROOT))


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


def run_exact_merged(strategy: Path, *, data_root: Path, match_trades: str, out: Path | None = None, vis: bool = False) -> str:
    return run_command(
        exact_cmd(
            strategy,
            "3",
            data_root=data_root,
            match_trades=match_trades,
            no_out=out is None and not vis,
            merge_pnl=True,
            vis=vis,
            out=out,
        ),
        cwd=ROOT,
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
    out_json: Path,
    match_trades: str,
) -> list[str]:
    return [
        str(BACKTESTER_PYTHON),
        "-m",
        "prosperity4mcbt",
        "--round",
        str(ROUND_NUM),
        str(strategy),
        "--data",
        str(data_root),
        "--config",
        str(CONFIG_PATH),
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
        "--out",
        str(out_json),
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
    out_json = output_dir / "dashboard.json"
    run_command(
        mc_cmd(
            strategy,
            data_root=data_root,
            sessions=sessions,
            sample_sessions=sample_sessions,
            seed=seed,
            price_sigma=price_sigma,
            volume_noise=volume_noise,
            out_json=out_json,
            match_trades=match_trades,
        ),
        cwd=ROOT,
    )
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


def heuristic_score(exact: dict[str, Any], base_mc: dict[str, Any], stress_mc: dict[str, Any]) -> float:
    exact_mean = exact["total"]["mean"]
    base_p05 = base_mc["overall"].get("p05", 0.0)
    stress_p05 = stress_mc["overall"].get("p05", 0.0)
    return 0.4 * exact_mean + 0.6 * min(base_p05, stress_p05)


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
    exact = run_exact_suite(strategy, data_root=data_root, match_trades=match_trades)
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
    return {
        "strategy": str(strategy),
        "exact": exact,
        "baseMonteCarlo": base_mc,
        "stressMonteCarlo": stress_mc,
        "derived": {
            "exactDaySpread": exact["total"]["max"] - exact["total"]["min"],
            "stressPenaltyMean": max(0.0, base_mc["overall"].get("mean", 0.0) - stress_mc["overall"].get("mean", 0.0)),
            "stressPenaltyP05": max(0.0, base_mc["overall"].get("p05", 0.0) - stress_mc["overall"].get("p05", 0.0)),
            "heuristicScore": heuristic_score(exact, base_mc, stress_mc),
        },
    }


def fmt(value: float) -> str:
    return f"{value:,.0f}"


def print_scorecard_table(results: list[dict[str, Any]]) -> None:
    print(
        "strategy".ljust(20),
        "exact_mean".rjust(11),
        "exact_sum".rjust(11),
        "base_mean".rjust(11),
        "base_p05".rjust(11),
        "stress_mean".rjust(12),
        "stress_p05".rjust(12),
        "score".rjust(11),
    )
    for result in sorted(results, key=lambda item: item["derived"]["heuristicScore"], reverse=True):
        exact_days = result["exact"]["perDay"]
        exact_sum = sum(row["total"] for row in exact_days)
        print(
            Path(result["strategy"]).name.ljust(20),
            fmt(result["exact"]["total"]["mean"]).rjust(11),
            fmt(exact_sum).rjust(11),
            fmt(result["baseMonteCarlo"]["overall"].get("mean", 0.0)).rjust(11),
            fmt(result["baseMonteCarlo"]["overall"].get("p05", 0.0)).rjust(11),
            fmt(result["stressMonteCarlo"]["overall"].get("mean", 0.0)).rjust(12),
            fmt(result["stressMonteCarlo"]["overall"].get("p05", 0.0)).rjust(12),
            fmt(result["derived"]["heuristicScore"]).rjust(11),
        )


def default_scorecard_out() -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    return RESULTS_DIR / f"{timestamp_slug()}_round3_scorecard.json"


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

    day_token = args.day or "3-0"
    result = run_exact_day(strategy, day_token, data_root=data_root, match_trades=args.match_trades)
    print(json.dumps({"day": result.day, "total": result.total, "products": result.products}, indent=2))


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
    print(json.dumps(summary, indent=2))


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
        "configPath": str(CONFIG_PATH),
        "backtesterRoot": str(BACKTESTER_ROOT),
        "generatedAt": datetime.now().isoformat(),
        "results": results,
    }

    out_path = Path(args.out).expanduser().resolve() if args.out else default_scorecard_out()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved scorecard to {out_path}")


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
    run_command(
        exact_cmd(
            strategy,
            day_token,
            data_root=data_root,
            match_trades=args.match_trades,
            no_out=False,
            out=local_log_path,
        ),
        cwd=ROOT,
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
        description="Round 3 helper around the local prosperitybt / prosperity4mcbt setup."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    exact = subparsers.add_parser("exact", help="Run exact historical replay")
    exact.add_argument("strategy", nargs="?", help="Trader file path (defaults to r3_trader_v2.py if present)")
    exact.add_argument("--day", help="Single day token like 3-0 or 3-2")
    exact.add_argument("--all-days", action="store_true", help="Run exact replay on 3-0, 3-1, 3-2 and print JSON summary")
    exact.add_argument("--merge", action="store_true", help="Run prosperitybt on the whole round with --merge-pnl")
    exact.add_argument("--vis", action="store_true", help="Forward --vis to prosperitybt in merge mode")
    exact.add_argument("--out", help="Optional prosperitybt log path in merge mode")
    exact.add_argument("--match-trades", default="worse", choices=["all", "worse", "none"], help="Official-like default is worse")
    exact.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    exact.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    exact.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    exact.set_defaults(func=command_exact)

    mc = subparsers.add_parser("mc", help="Run Monte Carlo / robustness")
    mc.add_argument("strategy", nargs="?", help="Trader file path (defaults to r3_trader_v2.py if present)")
    mc.add_argument("--label", default="mc", help="Output label used when auto-creating a results folder")
    mc.add_argument("--sessions", type=int, default=40, help="Number of Monte Carlo sessions")
    mc.add_argument("--sample-sessions", type=int, default=5, help="Number of sample sessions to save")
    mc.add_argument("--seed", type=int, default=20260424, help="Monte Carlo RNG seed")
    mc.add_argument("--price-sigma", type=float, default=1.25, help="Price perturbation sigma")
    mc.add_argument("--volume-noise", type=float, default=0.18, help="Volume perturbation noise")
    mc.add_argument("--out", help="Output directory for the dashboard bundle")
    mc.add_argument("--match-trades", default="worse", choices=["all", "worse", "none"], help="Official-like default is worse")
    mc.add_argument("--timeline", default="final", choices=["final", "official"], help="Use the longer final-style timeline or the official-log calibration window")
    mc.add_argument("--max-timestamp", type=int, help="Optional custom timestamp cutoff. Overrides --timeline.")
    mc.add_argument("--full-data", action="store_true", help="Legacy alias for --timeline final")
    mc.set_defaults(func=command_mc)

    scorecard = subparsers.add_parser("scorecard", help="Compare one or more Round 3 traders")
    scorecard.add_argument("strategies", nargs="*", help="Trader files to compare (defaults to discovered Round 3 traders)")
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
    compare.add_argument("--day", help="Replay day token like 3-2. If omitted, infer from official log day.")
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
