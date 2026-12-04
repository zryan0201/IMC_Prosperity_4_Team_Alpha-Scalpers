#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = (Path(__file__).resolve().parent / '..')
ROUND1_DATA = ROOT / "ROUND_1" / "ROUND1 Data Set"

EXACT_ROOT = ROOT / "imc-prosperity-backtester"
EXACT_PYTHON = EXACT_ROOT / ".venv/bin/python"
EXACT_CONFIG = EXACT_ROOT / "configs/prosperity4.round1.json"

MC_ROOT = ROOT / "imc-prosperity-4"
MC_BIN = MC_ROOT / "backtester/.venv/bin/prosperity4mcbt"

DAY_SPECS = [("1--2", -2), ("1--1", -1), ("1-0", 0)]
PRODUCTS = ("ASH_COATED_OSMIUM", "INTARIAN_PEPPER_ROOT")


@dataclass
class ExactDayResult:
    day: int
    total: float
    ash: float
    pepper: float


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return ordered[lo]
    weight = pos - lo
    return ordered[lo] * (1.0 - weight) + ordered[hi] * weight


def summarize(values: list[float]) -> dict[str, float]:
    if not values:
        return {"count": 0.0, "mean": 0.0, "std": 0.0, "min": 0.0, "p05": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0}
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


def run_command(cmd: list[str], cwd: Path) -> str:
    completed = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if completed.returncode != 0:
        raise RuntimeError(
            f"Command failed ({completed.returncode}): {' '.join(cmd)}\n"
            f"stdout:\n{completed.stdout}\n"
            f"stderr:\n{completed.stderr}"
        )
    return completed.stdout


def parse_exact_stdout(stdout: str) -> ExactDayResult:
    totals: dict[str, float] = {}
    day_match = re.search(r"day\s+(-?\d+)", stdout)
    if day_match is None:
        raise RuntimeError(f"Could not parse day from exact replay output:\n{stdout}")
    for product in PRODUCTS:
        match = re.search(rf"{re.escape(product)}:\s*([0-9,\-.]+)", stdout)
        if match is None:
            raise RuntimeError(f"Could not parse {product} from exact replay output:\n{stdout}")
        totals[product] = float(match.group(1).replace(",", ""))
    total_match = re.search(r"Total profit:\s*([0-9,\-.]+)", stdout)
    if total_match is None:
        raise RuntimeError(f"Could not parse total profit from exact replay output:\n{stdout}")
    return ExactDayResult(
        day=int(day_match.group(1)),
        total=float(total_match.group(1).replace(",", "")),
        ash=totals["ASH_COATED_OSMIUM"],
        pepper=totals["INTARIAN_PEPPER_ROOT"],
    )


def run_exact_suite(strategy: Path) -> dict[str, Any]:
    rows: list[ExactDayResult] = []
    for day_token, _ in DAY_SPECS:
        stdout = run_command(
            [
                str(EXACT_PYTHON),
                "-m",
                "prosperitybt",
                str(strategy),
                day_token,
                "--season",
                "prosperity4",
                "--config",
                str(EXACT_CONFIG),
                "--data",
                str(ROUND1_DATA),
                "--no-out",
                "--no-progress",
            ],
            cwd=EXACT_ROOT,
        )
        rows.append(parse_exact_stdout(stdout))

    rows.sort(key=lambda row: row.day)
    return {
        "perDay": [row.__dict__ for row in rows],
        "total": summarize([row.total for row in rows]),
        "ash": summarize([row.ash for row in rows]),
        "pepper": summarize([row.pepper for row in rows]),
    }


def actual_slot(meta: dict[str, Any], actual_product: str, fallback: str) -> str:
    aliases = meta.get("productAliases", {}) or {}
    for slot, product in aliases.items():
        if product == actual_product:
            return slot
    return fallback


def run_mc_suite(
    strategy: Path,
    *,
    sessions: int,
    price_sigma: float,
    volume_noise: float,
    label: str,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="round1_scorecard_") as tmp_dir:
        out_path = Path(tmp_dir) / "dashboard.json"
        run_command(
            [
                str(MC_BIN),
                str(strategy),
                "--data",
                str(ROUND1_DATA),
                "--round1",
                "--sessions",
                str(sessions),
                "--sample-sessions",
                "1",
                "--price-sigma",
                str(price_sigma),
                "--volume-noise",
                str(volume_noise),
                "--out",
                str(out_path),
            ],
            cwd=MC_ROOT,
        )
        dashboard = json.loads(out_path.read_text(encoding="utf-8"))

    meta = dashboard.get("meta", {})
    products = dashboard.get("products", {})
    ash_slot = actual_slot(meta, "ASH_COATED_OSMIUM", "EMERALDS")
    pepper_slot = actual_slot(meta, "INTARIAN_PEPPER_ROOT", "TOMATOES")

    return {
        "label": label,
        "sessions": sessions,
        "priceSigma": price_sigma,
        "volumeNoise": volume_noise,
        "total": dashboard["overall"]["totalPnl"],
        "ash": products.get(ash_slot, {}).get("pnl", {}),
        "pepper": products.get(pepper_slot, {}).get("pnl", {}),
    }


def heuristic_score(exact: dict[str, Any], base_mc: dict[str, Any], stress_mc: dict[str, Any]) -> float:
    exact_mean = exact["total"]["mean"]
    base_p05 = base_mc["total"]["p05"]
    stress_p05 = stress_mc["total"]["p05"]
    return 0.4 * exact_mean + 0.6 * min(base_p05, stress_p05)


def build_scorecard(
    strategy: Path,
    *,
    mc_sessions: int,
    stress_sessions: int,
    base_price_sigma: float,
    base_volume_noise: float,
    stress_price_sigma: float,
    stress_volume_noise: float,
) -> dict[str, Any]:
    exact = run_exact_suite(strategy)
    base_mc = run_mc_suite(
        strategy,
        sessions=mc_sessions,
        price_sigma=base_price_sigma,
        volume_noise=base_volume_noise,
        label="base",
    )
    stress_mc = run_mc_suite(
        strategy,
        sessions=stress_sessions,
        price_sigma=stress_price_sigma,
        volume_noise=stress_volume_noise,
        label="stress",
    )

    return {
        "strategy": str(strategy),
        "exact": exact,
        "baseMonteCarlo": base_mc,
        "stressMonteCarlo": stress_mc,
        "derived": {
            "exactDaySpread": exact["total"]["max"] - exact["total"]["min"],
            "exactAshSpread": exact["ash"]["max"] - exact["ash"]["min"],
            "stressPenaltyMean": max(0.0, base_mc["total"]["mean"] - stress_mc["total"]["mean"]),
            "stressPenaltyP05": max(0.0, base_mc["total"]["p05"] - stress_mc["total"]["p05"]),
            "heuristicScore": heuristic_score(exact, base_mc, stress_mc),
        },
    }


def fmt(value: float) -> str:
    return f"{value:,.0f}"


def print_summary(results: list[dict[str, Any]]) -> None:
    header = (
        "strategy",
        "exact_mean",
        "exact_min",
        "ash_exact_mean",
        "base_mean",
        "base_p05",
        "stress_mean",
        "stress_p05",
        "stress_penalty",
        "score",
    )
    rows = []
    for result in sorted(results, key=lambda item: item["derived"]["heuristicScore"], reverse=True):
        rows.append(
            (
                Path(result["strategy"]).name,
                fmt(result["exact"]["total"]["mean"]),
                fmt(result["exact"]["total"]["min"]),
                fmt(result["exact"]["ash"]["mean"]),
                fmt(result["baseMonteCarlo"]["total"]["mean"]),
                fmt(result["baseMonteCarlo"]["total"]["p05"]),
                fmt(result["stressMonteCarlo"]["total"]["mean"]),
                fmt(result["stressMonteCarlo"]["total"]["p05"]),
                fmt(result["derived"]["stressPenaltyMean"]),
                fmt(result["derived"]["heuristicScore"]),
            )
        )

    widths = [len(col) for col in header]
    for row in rows:
        for idx, value in enumerate(row):
            widths[idx] = max(widths[idx], len(value))

    def line(values: tuple[str, ...]) -> str:
        return "  ".join(value.ljust(widths[idx]) for idx, value in enumerate(values))

    print(line(header))
    print(line(tuple("-" * width for width in widths)))
    for row in rows:
        print(line(row))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Round 1 scorecard for Prosperity Round 2 strategy tuning.")
    parser.add_argument("strategies", nargs="+", help="One or more strategy files to evaluate.")
    parser.add_argument("--mc-sessions", type=int, default=60, help="Sessions for the base Monte Carlo pass.")
    parser.add_argument("--stress-sessions", type=int, default=60, help="Sessions for the stress Monte Carlo pass.")
    parser.add_argument("--base-price-sigma", type=float, default=1.25)
    parser.add_argument("--base-volume-noise", type=float, default=0.18)
    parser.add_argument("--stress-price-sigma", type=float, default=2.25)
    parser.add_argument("--stress-volume-noise", type=float, default=0.35)
    parser.add_argument("--json-out", help="Optional path to save the raw scorecard JSON.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    strategies = [Path(path).resolve() for path in args.strategies]
    missing = [path for path in strategies if not path.exists()]
    if missing:
        missing_list = "\n".join(str(path) for path in missing)
        raise SystemExit(f"Missing strategy files:\n{missing_list}")

    results = [
        build_scorecard(
            strategy,
            mc_sessions=args.mc_sessions,
            stress_sessions=args.stress_sessions,
            base_price_sigma=args.base_price_sigma,
            base_volume_noise=args.base_volume_noise,
            stress_price_sigma=args.stress_price_sigma,
            stress_volume_noise=args.stress_volume_noise,
        )
        for strategy in strategies
    ]

    print_summary(results)

    if args.json_out:
        out_path = Path(args.json_out).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"\nSaved scorecard JSON to {out_path}")


if __name__ == "__main__":
    main()
