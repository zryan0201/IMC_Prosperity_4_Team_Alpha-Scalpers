from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from importlib import reload
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKTESTER_ROOT = REPO_ROOT / "backtester"
if str(BACKTESTER_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKTESTER_ROOT))

from prosperity3bt.__main__ import parse_algorithm
import prosperity3bt.data as prosperity3bt_data
from prosperity3bt.file_reader import FileSystemReader
from prosperity3bt.models import BacktestResult, TradeMatchingMode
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
class SessionResult:
    session_id: int
    base_day: int
    total_pnl: float
    final_product_pnl: dict[str, float]
    total_curve: list[dict[str, float | int]]
    product_curves: dict[str, list[dict[str, float | int]]]


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    idx = (len(ordered) - 1) * q
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return ordered[lo]
    weight = idx - lo
    return ordered[lo] * (1 - weight) + ordered[hi] * weight


def detect_days(data_root: Path, round_num: int) -> list[int]:
    days = []
    for file in sorted(data_root.glob(f"prices_round_{round_num}_day_*.csv")):
        suffix = file.stem.split("_day_", 1)[1]
        days.append(int(suffix))
    if not days:
        nested = data_root / f"round{round_num}"
        for file in sorted(nested.glob(f"prices_round_{round_num}_day_*.csv")):
            suffix = file.stem.split("_day_", 1)[1]
            days.append(int(suffix))
    return sorted(set(days))


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as file:
        return list(csv.DictReader(file, delimiter=";" if path.suffix == ".csv" else ","))


def find_source_file(data_root: Path, round_num: int, filename: str) -> Path:
    nested = data_root / f"round{round_num}" / filename
    if nested.is_file():
        return nested
    flat = data_root / filename
    if flat.is_file():
        return flat
    raise FileNotFoundError(filename)


def load_day_data(data_root: Path, round_num: int, day_num: int) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    prices = read_csv_rows(find_source_file(data_root, round_num, f"prices_round_{round_num}_day_{day_num}.csv"))
    try:
        trades = read_csv_rows(find_source_file(data_root, round_num, f"trades_round_{round_num}_day_{day_num}.csv"))
    except FileNotFoundError:
        trades = []
    return prices, trades


def build_independent_offsets(
    prices_rows: list[dict[str, str]],
    rng: random.Random,
    sigma: float,
) -> dict[str, dict[int, int]]:
    by_product_ts: dict[str, list[int]] = {}
    for row in prices_rows:
        by_product_ts.setdefault(row["product"], []).append(int(row["timestamp"]))

    offsets: dict[str, dict[int, int]] = {}
    for product, timestamps in by_product_ts.items():
        state = 0.0
        offsets[product] = {}
        for timestamp in sorted(set(timestamps)):
            state = 0.85 * state + rng.gauss(0.0, sigma)
            offsets[product][timestamp] = int(round(state))
    return offsets


def parse_round3_option_strike(product: str) -> int | None:
    if not product.startswith("VEV_"):
        return None
    try:
        return int(product.split("_", 1)[1])
    except ValueError:
        return None


def build_round3_option_betas(prices_rows: list[dict[str, str]]) -> dict[str, float]:
    by_product_ts: dict[str, dict[int, float]] = {}
    for row in prices_rows:
        mid_price = row.get("mid_price", "")
        if not mid_price:
            continue
        by_product_ts.setdefault(row["product"], {})[int(row["timestamp"])] = float(mid_price)

    ve_series = by_product_ts.get("VELVETFRUIT_EXTRACT", {})
    if not ve_series:
        return {}

    betas: dict[str, float] = {}
    for product, option_series in by_product_ts.items():
        strike = parse_round3_option_strike(product)
        if strike is None:
            continue
        timestamps = sorted(set(option_series) & set(ve_series))
        if len(timestamps) < 2:
            betas[product] = 0.0
            continue

        underlier_changes: list[float] = []
        option_changes: list[float] = []
        prev_ve = ve_series[timestamps[0]]
        prev_opt = option_series[timestamps[0]]
        for timestamp in timestamps[1:]:
            current_ve = ve_series[timestamp]
            current_opt = option_series[timestamp]
            underlier_changes.append(current_ve - prev_ve)
            option_changes.append(current_opt - prev_opt)
            prev_ve = current_ve
            prev_opt = current_opt

        denom = sum(change * change for change in underlier_changes)
        if denom <= 1e-9:
            raw_beta = 0.0
        else:
            raw_beta = sum(
                underlier * option
                for underlier, option in zip(underlier_changes, option_changes)
            ) / denom

        # Clamp to a call-like response so the perturbed chain stays monotone.
        if strike >= 6000:
            raw_beta = 0.0
        betas[product] = max(0.0, min(1.0, raw_beta))
    return betas


def build_round3_offsets(
    prices_rows: list[dict[str, str]],
    rng: random.Random,
    sigma: float,
) -> dict[str, dict[int, int]]:
    by_product_ts: dict[str, list[int]] = {}
    for row in prices_rows:
        by_product_ts.setdefault(row["product"], []).append(int(row["timestamp"]))

    by_product_ts_set = {product: set(timestamps) for product, timestamps in by_product_ts.items()}
    timestamps = sorted({timestamp for items in by_product_ts.values() for timestamp in items})
    option_betas = build_round3_option_betas(prices_rows)
    offsets: dict[str, dict[int, int]] = {product: {} for product in by_product_ts}

    hydro_state = 0.0
    ve_state = 0.0
    smile_state = 0.0
    for timestamp in timestamps:
        hydro_state = 0.88 * hydro_state + rng.gauss(0.0, sigma)
        ve_state = 0.88 * ve_state + rng.gauss(0.0, sigma)
        smile_state = 0.72 * smile_state + rng.gauss(0.0, sigma * 0.18)

        for product in by_product_ts:
            if timestamp not in by_product_ts_set[product]:
                continue
            if product == "HYDROGEL_PACK":
                offset = hydro_state
            elif product == "VELVETFRUIT_EXTRACT":
                offset = ve_state
            else:
                strike = parse_round3_option_strike(product)
                if strike is None:
                    offset = 0.0
                elif strike >= 6000:
                    offset = 0.0
                else:
                    beta = option_betas.get(product, 0.0)
                    smile_weight = max(0.0, min(1.0, abs(strike - 5250) / 1500))
                    offset = beta * ve_state + smile_weight * smile_state
            offsets[product][timestamp] = int(round(offset))
    return offsets


def build_offsets(
    prices_rows: list[dict[str, str]],
    round_num: int,
    rng: random.Random,
    sigma: float,
) -> dict[str, dict[int, int]]:
    if round_num in (3, 4):
        return build_round3_offsets(prices_rows, rng, sigma)
    return build_independent_offsets(prices_rows, rng, sigma)


def adjust_price_row(row: dict[str, str], offset: int, rng: random.Random, volume_noise: float) -> dict[str, str]:
    adjusted = dict(row)
    price_fields = [
        "bid_price_1",
        "bid_price_2",
        "bid_price_3",
        "ask_price_1",
        "ask_price_2",
        "ask_price_3",
    ]
    volume_fields = [
        "bid_volume_1",
        "bid_volume_2",
        "bid_volume_3",
        "ask_volume_1",
        "ask_volume_2",
        "ask_volume_3",
    ]

    for field in price_fields:
        if adjusted.get(field, ""):
            adjusted[field] = str(max(0, int(float(adjusted[field])) + offset))

    for field in volume_fields:
        if adjusted.get(field, ""):
            base = max(1, int(float(adjusted[field])))
            mult = max(0.4, rng.gauss(1.0, volume_noise))
            adjusted[field] = str(max(1, int(round(base * mult))))

    best_bid = adjusted.get("bid_price_1", "")
    best_ask = adjusted.get("ask_price_1", "")
    if best_bid and best_ask:
        adjusted["mid_price"] = str((int(best_bid) + int(best_ask)) / 2.0)
    else:
        adjusted["mid_price"] = str(float(row["mid_price"]) + offset)
    adjusted["profit_and_loss"] = "0.0"
    return adjusted


def adjust_trade_row(row: dict[str, str], offset: int, rng: random.Random, volume_noise: float) -> dict[str, str]:
    adjusted = dict(row)
    adjusted["price"] = str(max(0.0, float(row["price"]) + offset))
    base_qty = max(1, int(float(row["quantity"])))
    mult = max(0.4, rng.gauss(1.0, volume_noise))
    adjusted["quantity"] = str(max(1, int(round(base_qty * mult))))
    return adjusted


def write_rows(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def create_session_data(
    data_root: Path,
    round_num: int,
    day_num: int,
    rng: random.Random,
    price_sigma: float,
    volume_noise: float,
    output_root: Path,
) -> None:
    prices_rows, trades_rows = load_day_data(data_root, round_num, day_num)
    offsets = build_offsets(prices_rows, round_num, rng, price_sigma)

    adjusted_prices = []
    for row in prices_rows:
        product = row["product"]
        timestamp = int(row["timestamp"])
        adjusted_prices.append(adjust_price_row(row, offsets[product][timestamp], rng, volume_noise))

    adjusted_trades = []
    for row in trades_rows:
        product = row["symbol"]
        timestamp = int(row["timestamp"])
        offset = offsets.get(product, {}).get(timestamp, 0)
        adjusted_trades.append(adjust_trade_row(row, offset, rng, volume_noise))

    prices_fields = list(prices_rows[0].keys())
    write_rows(output_root / f"prices_round_{round_num}_day_{day_num}.csv", adjusted_prices, prices_fields)

    if adjusted_trades:
        trade_fields = list(trades_rows[0].keys())
        write_rows(output_root / f"trades_round_{round_num}_day_{day_num}.csv", adjusted_trades, trade_fields)


def curves_from_result(result: BacktestResult) -> tuple[list[dict[str, float | int]], dict[str, list[dict[str, float | int]]]]:
    by_timestamp: dict[int, dict[str, float]] = {}
    products: set[str] = set()
    for row in result.activity_logs:
        timestamp = int(row.columns[1])
        product = str(row.columns[2])
        pnl = float(row.columns[-1])
        by_timestamp.setdefault(timestamp, {})[product] = pnl
        products.add(product)

    product_curves = {product: [] for product in sorted(products)}
    total_curve = []
    for timestamp in sorted(by_timestamp):
        total = 0.0
        for product in sorted(products):
            pnl = by_timestamp[timestamp].get(product)
            if pnl is None:
                pnl = product_curves[product][-1]["value"] if product_curves[product] else 0.0
            product_curves[product].append({"timestamp": timestamp, "value": pnl})
            total += pnl
        total_curve.append({"timestamp": timestamp, "value": total})
    return total_curve, product_curves


def session_from_result(session_id: int, base_day: int, result: BacktestResult) -> SessionResult:
    total_curve, product_curves = curves_from_result(result)
    final_timestamp = max(int(row.columns[1]) for row in result.activity_logs)
    final_product_pnl = {
        str(row.columns[2]): float(row.columns[-1])
        for row in result.activity_logs
        if int(row.columns[1]) == final_timestamp
    }
    return SessionResult(
        session_id=session_id,
        base_day=base_day,
        total_pnl=sum(final_product_pnl.values()),
        final_product_pnl=final_product_pnl,
        total_curve=total_curve,
        product_curves=product_curves,
    )


def histogram(values: list[float], bins: int = 20) -> list[dict[str, float | int]]:
    if not values:
        return []
    lo = min(values)
    hi = max(values)
    if lo == hi:
        return [{"x0": lo, "x1": hi, "count": len(values)}]
    width = (hi - lo) / bins
    counts = [0 for _ in range(bins)]
    for value in values:
        idx = min(bins - 1, int((value - lo) / width))
        counts[idx] += 1
    return [
        {"x0": lo + idx * width, "x1": lo + (idx + 1) * width, "count": count}
        for idx, count in enumerate(counts)
    ]


def curve_values(curve: list[dict[str, float | int]]) -> list[float]:
    return [float(point["value"]) for point in curve]


def linear_fit_stats(curve: list[dict[str, float | int]]) -> dict[str, float]:
    values = curve_values(curve)
    n = len(values)
    if n <= 1:
        return {"slope": 0.0, "r2": 1.0}

    xs = list(range(n))
    mean_x = mean(xs)
    mean_y = mean(values)
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    slope = cov / var_x if var_x else 0.0
    intercept = mean_y - slope * mean_x

    ss_tot = sum((y - mean_y) ** 2 for y in values)
    ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, values))
    r2 = 1.0 if ss_tot == 0 else max(0.0, 1.0 - ss_res / ss_tot)
    return {"slope": slope, "r2": r2}


def correlation(xs: list[float], ys: list[float]) -> float:
    if len(xs) != len(ys) or len(xs) <= 1:
        return 0.0
    mx = mean(xs)
    my = mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    var_x = sum((x - mx) ** 2 for x in xs)
    var_y = sum((y - my) ** 2 for y in ys)
    denom = math.sqrt(var_x * var_y)
    return cov / denom if denom else 0.0


def distribution_stats(values: list[float]) -> dict[str, float | int]:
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
            "negativeRate": 0.0,
            "zeroRate": 1.0,
        }
    return {
        "count": len(values),
        "mean": mean(values),
        "std": pstdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "p05": percentile(values, 0.05),
        "p50": percentile(values, 0.50),
        "p95": percentile(values, 0.95),
        "max": max(values),
        "positiveRate": sum(1 for value in values if value > 0) / len(values),
        "negativeRate": sum(1 for value in values if value < 0) / len(values),
        "zeroRate": sum(1 for value in values if value == 0) / len(values),
    }


def build_band_series(curves: list[list[dict[str, float | int]]]) -> dict[str, list[float | int]]:
    if not curves:
        return {"timestamps": [], "mean": [], "std1Low": [], "std1High": [], "std3Low": [], "std3High": []}

    timestamps = [int(point["timestamp"]) for point in curves[0]]
    matrix = [curve_values(curve) for curve in curves]
    mean_values: list[float] = []
    std1_low: list[float] = []
    std1_high: list[float] = []
    std3_low: list[float] = []
    std3_high: list[float] = []
    for idx in range(len(timestamps)):
        values = [series[idx] for series in matrix]
        mu = mean(values)
        sigma = pstdev(values) if len(values) > 1 else 0.0
        mean_values.append(mu)
        std1_low.append(mu - sigma)
        std1_high.append(mu + sigma)
        std3_low.append(mu - 3 * sigma)
        std3_high.append(mu + 3 * sigma)

    return {
        "timestamps": timestamps,
        "mean": mean_values,
        "std1Low": std1_low,
        "std1High": std1_high,
        "std3Low": std3_low,
        "std3High": std3_high,
    }


def build_dashboard_payload(
    title: str,
    round_num: int,
    sessions: list[SessionResult],
    sample_sessions: list[SessionResult],
    seed: int,
) -> dict[str, Any]:
    totals = [session.total_pnl for session in sessions]
    products = sorted({product for session in sessions for product in session.final_product_pnl})
    session_rows = []
    for session in sessions:
        total_fit = linear_fit_stats(session.total_curve)
        row = {
            "session_id": session.session_id,
            "base_day": session.base_day,
            "total_pnl": session.total_pnl,
            "total_slope_per_step": total_fit["slope"],
            "total_r2": total_fit["r2"],
        }
        for product in products:
            curve = session.product_curves.get(product, [])
            fit = linear_fit_stats(curve)
            row[f"pnl_{product}"] = session.final_product_pnl.get(product, 0.0)
            row[f"slope_{product}"] = fit["slope"]
            row[f"r2_{product}"] = fit["r2"]
        session_rows.append(row)

    overall = {
        "totalPnl": distribution_stats(totals),
        "productCorrelation": correlation(
            [row.get(f"pnl_{products[0]}", 0.0) for row in session_rows] if len(products) >= 2 else [0.0],
            [row.get(f"pnl_{products[1]}", 0.0) for row in session_rows] if len(products) >= 2 else [0.0],
        ),
    }
    product_stats = {
        product: {
            "pnl": distribution_stats([row[f"pnl_{product}"] for row in session_rows]),
            "profitability": distribution_stats([row[f"slope_{product}"] for row in session_rows]),
            "stability": distribution_stats([row[f"r2_{product}"] for row in session_rows]),
        }
        for product in products
    }
    trend_fits = {
        "total": {
            "profitability": distribution_stats([row["total_slope_per_step"] for row in session_rows]),
            "stability": distribution_stats([row["total_r2"] for row in session_rows]),
        },
        **{
            product: {
                "profitability": distribution_stats([row[f"slope_{product}"] for row in session_rows]),
                "stability": distribution_stats([row[f"r2_{product}"] for row in session_rows]),
            }
            for product in products
        },
    }

    ordered = sorted(session_rows, key=lambda row: row["total_pnl"])
    band_series = {
        "total": build_band_series([session.total_curve for session in sessions]),
        "products": {
            product: build_band_series([session.product_curves[product] for session in sessions if product in session.product_curves])
            for product in products
        },
    }
    histograms = {
        "totalPnl": histogram(totals),
        "products": {product: histogram([row[f"pnl_{product}"] for row in session_rows]) for product in products},
        "totalProfitability": histogram([row["total_slope_per_step"] for row in session_rows]),
        "totalStability": histogram([row["total_r2"] for row in session_rows]),
    }

    return {
        "title": title,
        "round": round_num,
        "seed": seed,
        "session_count": len(sessions),
        "products": products,
        "overall": overall,
        "productStats": product_stats,
        "trendFits": trend_fits,
        "histograms": histograms,
        "bandSeries": band_series,
        "bestSessions": ordered[-5:][::-1],
        "worstSessions": ordered[:5],
        "samplePaths": [
            {
                "session_id": session.session_id,
                "base_day": session.base_day,
                "total_pnl": session.total_pnl,
                "total_curve": session.total_curve,
                "product_curves": session.product_curves,
            }
            for session in sample_sessions
        ],
        "sessionRows": session_rows,
    }


DASHBOARD_HTML = """<!doctype html>
<html lang=\"en\">
<head>
<meta charset=\"utf-8\" />
<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
<title>{title}</title>
<style>
:root {{ --bg:#0b1020; --panel:#121931; --panel2:#19213d; --text:#e8ecf8; --muted:#97a3c6; --grid:#2a3357; --blue:#6ea8fe; --green:#41d392; --gold:#f7c948; --red:#ff7a7a; --violet:#d291ff; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font-family:Inter,ui-sans-serif,system-ui,-apple-system,sans-serif; }}
.wrap {{ max-width:1380px; margin:0 auto; padding:28px; }}
h1 {{ margin:0 0 8px; font-size:30px; }}
.sub {{ color:var(--muted); margin-bottom:24px; }}
.cards {{ display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:12px; margin-bottom:18px; }}
.card,.panel {{ background:linear-gradient(180deg,var(--panel),var(--panel2)); border:1px solid #20284a; border-radius:16px; box-shadow:0 8px 30px rgba(0,0,0,.18); }}
.card {{ padding:16px; }}
.label {{ color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.08em; margin-bottom:6px; }}
.value {{ font-size:24px; font-weight:700; }}
.grid {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px; margin-bottom:16px; }}
.triple {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; margin-bottom:16px; }}
.stack {{ display:grid; gap:16px; }}
.panel {{ padding:16px; }}
.panel h2 {{ margin:0 0 12px; font-size:18px; }}
.note {{ color:var(--muted); font-size:13px; margin-bottom:12px; }}
.chart {{ width:100%; height:320px; background:rgba(255,255,255,.01); border-radius:12px; }}
table {{ width:100%; border-collapse:collapse; font-size:14px; }}
th,td {{ padding:10px 8px; border-bottom:1px solid #222b4e; text-align:left; vertical-align:top; }}
th {{ color:var(--muted); font-weight:600; }}
.footer {{ color:var(--muted); font-size:12px; margin-top:18px; }}
@media (max-width:1200px) {{ .cards {{ grid-template-columns:repeat(3,minmax(0,1fr)); }} .triple {{ grid-template-columns:1fr; }} }}
@media (max-width:900px) {{ .grid {{ grid-template-columns:1fr; }} }}
@media (max-width:700px) {{ .cards {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} .wrap {{ padding:16px; }} }}
</style>
</head>
<body>
<div class=\"wrap\">
  <h1>{title}</h1>
  <div class=\"sub\">Round {round_num} Monte Carlo style robustness dashboard for repeated perturbed sessions of the same trader.</div>

  <div class=\"cards\">
    <div class=\"card\"><div class=\"label\">Sessions</div><div class=\"value\" id=\"sessions\"></div></div>
    <div class=\"card\"><div class=\"label\">Mean Total PnL</div><div class=\"value\" id=\"mean-total\"></div></div>
    <div class=\"card\"><div class=\"label\">Total PnL 1σ</div><div class=\"value\" id=\"std-total\"></div></div>
    <div class=\"card\"><div class=\"label\">P05 / P95</div><div class=\"value\" id=\"tail-range\"></div></div>
    <div class=\"card\"><div class=\"label\">Positive Rate</div><div class=\"value\" id=\"positive\"></div></div>
    <div class=\"card\"><div class=\"label\">Cross Product Corr</div><div class=\"value\" id=\"product-corr\"></div></div>
  </div>

  <div class=\"grid\">
    <div class=\"panel\">
      <h2>Total PnL Distribution</h2>
      <div class=\"note\">Final total PnL across Monte Carlo sessions.</div>
      <svg class=\"chart\" id=\"hist-total\"></svg>
    </div>
    <div class=\"panel\">
      <h2 id=\"scatter-title\">Cross Product Scatter</h2>
      <div class=\"note\">Each point is one session. This makes product coupling visible fast.</div>
      <svg class=\"chart\" id=\"scatter-products\"></svg>
    </div>
  </div>

  <div class=\"grid\">
    <div class=\"panel\">
      <h2>Profitability And Stability</h2>
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            <th>Meaning</th>
            <th>Total</th>
            <th id=\"trend-col-a\"></th>
            <th id=\"trend-col-b\"></th>
          </tr>
        </thead>
        <tbody id=\"trend-table\"></tbody>
      </table>
    </div>
    <div class=\"panel\">
      <h2>Best Sessions</h2>
      <table>
        <thead>
          <tr>
            <th>Session</th>
            <th>Day</th>
            <th>Total</th>
            <th id=\"best-col-a\"></th>
            <th id=\"best-col-b\"></th>
            <th>Total $/step</th>
            <th>Total R²</th>
          </tr>
        </thead>
        <tbody id=\"best-table\"></tbody>
      </table>
      <h2 style=\"margin-top:18px\">Worst Sessions</h2>
      <table>
        <thead>
          <tr>
            <th>Session</th>
            <th>Day</th>
            <th>Total</th>
            <th id=\"worst-col-a\"></th>
            <th id=\"worst-col-b\"></th>
            <th>Total $/step</th>
            <th>Total R²</th>
          </tr>
        </thead>
        <tbody id=\"worst-table\"></tbody>
      </table>
    </div>
  </div>

  <div class=\"triple\" id=\"summary-grid\"></div>

  <div class=\"stack\">
    <div class=\"panel\">
      <h2>Total Path Board</h2>
      <div class=\"note\">Mean MTM path with ±1σ and ±3σ envelopes across all sessions.</div>
      <svg class=\"chart\" id=\"band-total\"></svg>
    </div>
    <div class=\"panel\">
      <h2 id=\"band-a-title\"></h2>
      <div class=\"note\">Per-product MTM path board.</div>
      <svg class=\"chart\" id=\"band-a\"></svg>
    </div>
    <div class=\"panel\">
      <h2 id=\"band-b-title\"></h2>
      <div class=\"note\">Per-product MTM path board.</div>
      <svg class=\"chart\" id=\"band-b\"></svg>
    </div>
  </div>

  <div class=\"footer\">Dashboard bundle generated from repeated perturbation sessions. This is still Python-backed today, but the presentation now tracks the GitHub-style Monte Carlo layout more closely.</div>
</div>

<script>
const DATA = {data_json};
const PRODUCT_A = DATA.products[0] || 'Product A';
const PRODUCT_B = DATA.products[1] || 'Product B';
const fmt0 = new Intl.NumberFormat('en-US', {{ maximumFractionDigits: 0 }});
const fmt2 = new Intl.NumberFormat('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
const fmt3 = new Intl.NumberFormat('en-US', {{ minimumFractionDigits: 3, maximumFractionDigits: 3 }});
const fmt4 = new Intl.NumberFormat('en-US', {{ minimumFractionDigits: 4, maximumFractionDigits: 4 }});

function money(value) {{
  const abs = Math.abs(Number(value || 0));
  return (value < 0 ? '-' : '') + fmt0.format(abs);
}}

function num2(value) {{
  return fmt2.format(Number(value || 0));
}}

function num3(value) {{
  return fmt3.format(Number(value || 0));
}}

function slope(value) {{
  return fmt4.format(Number(value || 0));
}}

function pct(value) {{
  return num2(100 * Number(value || 0)) + '%';
}}

function setText(id, value) {{
  document.getElementById(id).textContent = value;
}}

function summaryCardFill() {{
  const total = DATA.overall.totalPnl;
  setText('sessions', fmt0.format(DATA.session_count));
  setText('mean-total', money(total.mean));
  setText('std-total', money(total.std));
  setText('tail-range', money(total.p05) + ' / ' + money(total.p95));
  setText('positive', pct(total.positiveRate));
  setText('product-corr', num3(DATA.overall.productCorrelation));
}}

function fillHeaders() {{
  setText('scatter-title', PRODUCT_A + ' vs ' + PRODUCT_B + ' Scatter');
  setText('trend-col-a', PRODUCT_A);
  setText('trend-col-b', PRODUCT_B);
  setText('best-col-a', PRODUCT_A);
  setText('best-col-b', PRODUCT_B);
  setText('worst-col-a', PRODUCT_A);
  setText('worst-col-b', PRODUCT_B);
  setText('band-a-title', PRODUCT_A + ' Path Board');
  setText('band-b-title', PRODUCT_B + ' Path Board');
}}

function appendSummaryTable(title, stats) {{
  const wrap = document.createElement('div');
  wrap.className = 'panel';
  let html = '<h2>' + title + '</h2>';
  html += '<table><tbody>';
  html += '<tr><th>Mean</th><td>' + money(stats.mean) + '</td></tr>';
  html += '<tr><th>1σ</th><td>' + money(stats.std) + '</td></tr>';
  html += '<tr><th>P05</th><td>' + money(stats.p05) + '</td></tr>';
  html += '<tr><th>Median</th><td>' + money(stats.p50) + '</td></tr>';
  html += '<tr><th>P95</th><td>' + money(stats.p95) + '</td></tr>';
  html += '<tr><th>Positive Rate</th><td>' + pct(stats.positiveRate) + '</td></tr>';
  html += '</tbody></table>';
  wrap.innerHTML = html;
  document.getElementById('summary-grid').appendChild(wrap);
}}

function fillTrendTable() {{
  const tbody = document.getElementById('trend-table');
  const total = DATA.trendFits.total;
  const a = DATA.trendFits[PRODUCT_A] || {{ profitability: {{}}, stability: {{}} }};
  const b = DATA.trendFits[PRODUCT_B] || {{ profitability: {{}}, stability: {{}} }};
  const rows = [
    ['Profitability', 'Mean fitted MTM slope in dollars per step.', slope(total.profitability.mean), slope(a.profitability.mean), slope(b.profitability.mean)],
    ['Stability', 'Mean linear-fit R². Higher means steadier PnL paths.', num3(total.stability.mean), num3(a.stability.mean), num3(b.stability.mean)],
    ['Profitability 1σ', 'Cross-session spread of profitability.', slope(total.profitability.std), slope(a.profitability.std), slope(b.profitability.std)],
    ['Stability 1σ', 'Cross-session spread of stability.', num3(total.stability.std), num3(a.stability.std), num3(b.stability.std)],
  ];
  rows.forEach(function(row) {{
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>' + row[0] + '</td><td>' + row[1] + '</td><td>' + row[2] + '</td><td>' + row[3] + '</td><td>' + row[4] + '</td>';
    tbody.appendChild(tr);
  }});
}}

function fillRankTable(id, rows) {{
  const body = document.getElementById(id);
  rows.forEach(function(row) {{
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>' + row.session_id + '</td>' +
      '<td>' + row.base_day + '</td>' +
      '<td>' + money(row.total_pnl) + '</td>' +
      '<td>' + money(row['pnl_' + PRODUCT_A]) + '</td>' +
      '<td>' + money(row['pnl_' + PRODUCT_B]) + '</td>' +
      '<td>' + slope(row.total_slope_per_step) + '</td>' +
      '<td>' + num3(row.total_r2) + '</td>';
    body.appendChild(tr);
  }});
}}

function withSvgBase(svg) {{
  const width = svg.clientWidth || 900;
  const height = svg.clientHeight || 320;
  svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
  return {{ width, height, padding: 28 }};
}}

function valueRange(values, fallbackMin, fallbackMax) {{
  const nums = values.filter(function(v) {{ return Number.isFinite(v); }});
  if (!nums.length) {{
    return {{ min: fallbackMin, max: fallbackMax }};
  }}
  let min = Math.min.apply(null, nums);
  let max = Math.max.apply(null, nums);
  if (min === max) {{
    max = min + 1;
  }}
  return {{ min, max }};
}}

function linePath(xs, ys, xMap, yMap) {{
  const parts = [];
  for (let i = 0; i < xs.length; i += 1) {{
    parts.push((i === 0 ? 'M' : 'L') + xMap(xs[i]).toFixed(1) + ' ' + yMap(ys[i]).toFixed(1));
  }}
  return parts.join(' ');
}}

function areaPath(xs, lows, highs, xMap, yMap) {{
  const top = [];
  const bottom = [];
  for (let i = 0; i < xs.length; i += 1) {{
    top.push((i === 0 ? 'M' : 'L') + xMap(xs[i]).toFixed(1) + ' ' + yMap(highs[i]).toFixed(1));
  }}
  for (let i = xs.length - 1; i >= 0; i -= 1) {{
    bottom.push('L' + xMap(xs[i]).toFixed(1) + ' ' + yMap(lows[i]).toFixed(1));
  }}
  return top.join(' ') + ' ' + bottom.join(' ') + ' Z';
}}

function renderHistogram(svgId, bins, color) {{
  const svg = document.getElementById(svgId);
  const base = withSvgBase(svg);
  if (!bins.length) {{
    return;
  }}
  const counts = bins.map(function(bin) {{ return bin.count; }});
  const xs = bins.flatMap(function(bin) {{ return [bin.x0, bin.x1]; }});
  const yr = valueRange(counts, 0, 1);
  const xr = valueRange(xs, 0, 1);
  const xMap = function(x) {{ return base.padding + ((x - xr.min) / (xr.max - xr.min)) * (base.width - base.padding * 2); }};
  const yMap = function(y) {{ return base.height - base.padding - ((y - 0) / (yr.max || 1)) * (base.height - base.padding * 2); }};
  const bars = bins.map(function(bin) {{
    const x = xMap(bin.x0);
    const x2 = xMap(bin.x1);
    const h = base.height - base.padding - yMap(bin.count);
    const y = yMap(bin.count);
    return '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + Math.max(1, x2 - x - 2).toFixed(1) + '" height="' + h.toFixed(1) + '" fill="' + color + '" rx="2" />';
  }}).join('');
  svg.innerHTML = '<line x1="' + base.padding + '" y1="' + (base.height - base.padding) + '" x2="' + (base.width - base.padding) + '" y2="' + (base.height - base.padding) + '" stroke="#2a3357" stroke-width="1" />' + bars;
}}

function renderScatter(svgId, rows, color) {{
  const svg = document.getElementById(svgId);
  const base = withSvgBase(svg);
  const xs = rows.map(function(row) {{ return row['pnl_' + PRODUCT_A] || 0; }});
  const ys = rows.map(function(row) {{ return row['pnl_' + PRODUCT_B] || 0; }});
  const xr = valueRange(xs.concat([0]), -1, 1);
  const yr = valueRange(ys.concat([0]), -1, 1);
  const xMap = function(x) {{ return base.padding + ((x - xr.min) / (xr.max - xr.min)) * (base.width - base.padding * 2); }};
  const yMap = function(y) {{ return base.height - base.padding - ((y - yr.min) / (yr.max - yr.min)) * (base.height - base.padding * 2); }};
  const dots = rows.map(function(row) {{
    return '<circle cx="' + xMap(row['pnl_' + PRODUCT_A] || 0).toFixed(1) + '" cy="' + yMap(row['pnl_' + PRODUCT_B] || 0).toFixed(1) + '" r="4" fill="' + color + '" fill-opacity="0.8" />';
  }}).join('');
  const zeroX = xMap(0);
  const zeroY = yMap(0);
  svg.innerHTML = '<line x1="' + zeroX.toFixed(1) + '" y1="' + base.padding + '" x2="' + zeroX.toFixed(1) + '" y2="' + (base.height - base.padding) + '" stroke="#2a3357" stroke-width="1" />' +
    '<line x1="' + base.padding + '" y1="' + zeroY.toFixed(1) + '" x2="' + (base.width - base.padding) + '" y2="' + zeroY.toFixed(1) + '" stroke="#2a3357" stroke-width="1" />' + dots;
}}

function renderBandChart(svgId, band, color) {{
  const svg = document.getElementById(svgId);
  const base = withSvgBase(svg);
  if (!band || !band.timestamps || !band.timestamps.length) {{
    return;
  }}
  const xs = band.timestamps;
  const ys = [].concat(band.std3Low, band.std3High, [0]);
  const xr = valueRange(xs, 0, 1);
  const yr = valueRange(ys, -1, 1);
  const xMap = function(x) {{ return base.padding + ((x - xr.min) / (xr.max - xr.min || 1)) * (base.width - base.padding * 2); }};
  const yMap = function(y) {{ return base.height - base.padding - ((y - yr.min) / (yr.max - yr.min || 1)) * (base.height - base.padding * 2); }};
  const zeroY = yMap(0);
  const area3 = areaPath(xs, band.std3Low, band.std3High, xMap, yMap);
  const area1 = areaPath(xs, band.std1Low, band.std1High, xMap, yMap);
  const meanLine = linePath(xs, band.mean, xMap, yMap);
  svg.innerHTML = '<path d="' + area3 + '" fill="' + color + '" fill-opacity="0.10" stroke="none" />' +
    '<path d="' + area1 + '" fill="' + color + '" fill-opacity="0.22" stroke="none" />' +
    '<path d="' + meanLine + '" fill="none" stroke="' + color + '" stroke-width="3" />' +
    '<line x1="' + base.padding + '" y1="' + zeroY.toFixed(1) + '" x2="' + (base.width - base.padding) + '" y2="' + zeroY.toFixed(1) + '" stroke="#2a3357" stroke-width="1" />';
}}

summaryCardFill();
fillHeaders();
appendSummaryTable('Total PnL Summary', DATA.overall.totalPnl);
appendSummaryTable(PRODUCT_A + ' PnL Summary', DATA.productStats[PRODUCT_A].pnl);
appendSummaryTable(PRODUCT_B + ' PnL Summary', DATA.productStats[PRODUCT_B].pnl);
fillTrendTable();
fillRankTable('best-table', DATA.bestSessions);
fillRankTable('worst-table', DATA.worstSessions);
renderHistogram('hist-total', DATA.histograms.totalPnl, '#6ea8fe');
renderScatter('scatter-products', DATA.sessionRows, '#41d392');
renderBandChart('band-total', DATA.bandSeries.total, '#6ea8fe');
renderBandChart('band-a', DATA.bandSeries.products[PRODUCT_A], '#41d392');
renderBandChart('band-b', DATA.bandSeries.products[PRODUCT_B], '#f7c948');
</script>
</body>
</html>
"""


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_round4_robustness_bundle(
    strategy_path: Path,
    data_root: Path,
    round_num: int = 4,
    sessions_count: int = 40,
    sample_sessions_count: int = 8,
    seed: int = 20260414,
    price_sigma: float = 1.25,
    volume_noise: float = 0.18,
    output_dir: Path | None = None,
    title: str | None = None,
    open_dashboard: bool = False,
    print_progress: bool = True,
    trade_matching_mode: TradeMatchingMode = TradeMatchingMode.all,
) -> Path:
    root = Path.cwd()
    strategy_path = strategy_path.expanduser().resolve()
    data_root = data_root.expanduser().resolve()
    rng = random.Random(seed)

    available_days = detect_days(data_root, round_num)
    if not available_days:
        raise SystemExit(f"No day files found in {data_root} for round {round_num}")

    if output_dir is None:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_dir = root / "results" / f"{timestamp}_round{round_num}_robustness"
    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "sample_paths").mkdir(parents=True, exist_ok=True)

    trader_module = parse_algorithm(strategy_path)

    sessions: list[SessionResult] = []
    for session_id in range(1, sessions_count + 1):
        base_day = rng.choice(available_days)
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            create_session_data(
                data_root=data_root,
                round_num=round_num,
                day_num=base_day,
                rng=rng,
                price_sigma=price_sigma,
                volume_noise=volume_noise,
                output_root=temp_root,
            )
            reload(trader_module)
            result = run_backtest(
                trader_module.Trader(),
                FileSystemReader(temp_root),
                round_num,
                base_day,
                print_output=False,
                trade_matching_mode=trade_matching_mode,
                no_names=False,
                show_progress_bar=False,
            )
        sessions.append(session_from_result(session_id, base_day, result))
        if print_progress:
            print(f"session {session_id}/{sessions_count}: day {base_day}, total {sessions[-1].total_pnl:,.0f}")

    sample_count = min(sample_sessions_count, len(sessions))
    sampled = sessions[:sample_count]
    if len(sessions) > sample_count:
        sampled = (
            sorted(sessions, key=lambda s: s.total_pnl)[:1]
            + sorted(sessions, key=lambda s: s.total_pnl)[-1:]
            + rng.sample(sessions, max(0, sample_count - 2))
        )
        sampled = sampled[:sample_count]

    dashboard = build_dashboard_payload(
        title=title or f"Round {round_num} Robustness Dashboard",
        round_num=round_num,
        sessions=sessions,
        sample_sessions=sampled,
        seed=seed,
    )

    session_rows = dashboard["sessionRows"]
    write_csv(output_dir / "session_summary.csv", session_rows)
    run_summary_rows = [
        {"metric": "mean_total_pnl", "value": dashboard["overall"]["totalPnl"]["mean"]},
        {"metric": "stdev_total_pnl", "value": dashboard["overall"]["totalPnl"]["std"]},
        {"metric": "p05_total_pnl", "value": dashboard["overall"]["totalPnl"]["p05"]},
        {"metric": "p50_total_pnl", "value": dashboard["overall"]["totalPnl"]["p50"]},
        {"metric": "p95_total_pnl", "value": dashboard["overall"]["totalPnl"]["p95"]},
        {"metric": "positive_ratio", "value": dashboard["overall"]["totalPnl"]["positiveRate"]},
        {"metric": "best_total_pnl", "value": dashboard["overall"]["totalPnl"]["max"]},
        {"metric": "worst_total_pnl", "value": dashboard["overall"]["totalPnl"]["min"]},
        {"metric": "product_correlation", "value": dashboard["overall"]["productCorrelation"]},
    ]
    write_csv(output_dir / "run_summary.csv", run_summary_rows)

    for session in sampled:
        path = output_dir / "sample_paths" / f"session_{session.session_id:04d}.json"
        path.write_text(
            json.dumps(
                {
                    "session_id": session.session_id,
                    "base_day": session.base_day,
                    "total_pnl": session.total_pnl,
                    "total_curve": session.total_curve,
                    "product_curves": session.product_curves,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    (output_dir / "dashboard.json").write_text(json.dumps(dashboard, indent=2), encoding="utf-8")
    dashboard_html = DASHBOARD_HTML.format(
        title=str(dashboard["title"]),
        round_num=str(round_num),
        data_json=json.dumps(dashboard),
    )
    (output_dir / "dashboard.html").write_text(dashboard_html, encoding="utf-8")

    if print_progress:
        print(f"Wrote dashboard bundle to {output_dir}")
        print(f"Open: {output_dir / 'dashboard.html'}")

    if open_dashboard:
        import subprocess

        subprocess.run(["open", str(output_dir / "dashboard.html")], check=False)

    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Run repeated round robustness sessions and build a local dashboard bundle.")
    parser.add_argument("strategy", help="Path to trader .py file")
    parser.add_argument("--data", required=True, help="Path to round CSV directory")
    parser.add_argument("--round", type=int, default=4)
    parser.add_argument("--sessions", type=int, default=40)
    parser.add_argument("--sample-sessions", type=int, default=8)
    parser.add_argument("--seed", type=int, default=20260414)
    parser.add_argument("--price-sigma", type=float, default=1.25)
    parser.add_argument("--volume-noise", type=float, default=0.18)
    parser.add_argument("--output", help="Output directory (defaults to results/<timestamp>_round<round>_robustness)")
    parser.add_argument(
        "--match-trades",
        choices=[mode.value for mode in TradeMatchingMode],
        default=TradeMatchingMode.worse.value,
        help="Trade matching mode. 'worse' is the official-like default for robustness checks.",
    )
    parser.add_argument("--open", action="store_true", help="Open dashboard.html when done")
    args = parser.parse_args()

    output_dir = Path(args.output).expanduser().resolve() if args.output else None
    run_round4_robustness_bundle(
        strategy_path=Path(args.strategy),
        data_root=Path(args.data),
        round_num=args.round,
        sessions_count=args.sessions,
        sample_sessions_count=args.sample_sessions,
        seed=args.seed,
        price_sigma=args.price_sigma,
        volume_noise=args.volume_noise,
        output_dir=output_dir,
        title=f"Round {args.round} Monte Carlo Dashboard",
        open_dashboard=args.open,
        print_progress=True,
        trade_matching_mode=TradeMatchingMode(args.match_trades),
    )


if __name__ == "__main__":
    main()
