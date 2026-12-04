from __future__ import annotations

import csv
import json
import math
import random
import statistics
import tempfile
from dataclasses import dataclass
from importlib import reload
from pathlib import Path
from typing import Any, Optional

from prosperity3bt.__main__ import parse_algorithm
from prosperity3bt.file_reader import FileSystemReader
from prosperity3bt.models import BacktestResult, TradeMatchingMode
from prosperity3bt.runner import run_backtest


ROUND1_PRODUCTS = ["ASH_COATED_OSMIUM", "INTARIAN_PEPPER_ROOT"]
LEGACY_PRODUCT_SLOTS = ["EMERALDS", "TOMATOES"]


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def backtester_root() -> Path:
    return Path(__file__).resolve().parents[1]


def unique_paths(paths: list[Path]) -> list[Path]:
    ordered: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        resolved = path.expanduser()
        if resolved in seen:
            continue
        seen.add(resolved)
        ordered.append(resolved)
    return ordered


def candidate_round1_data_roots() -> list[Path]:
    cwd = Path.cwd()
    root = repo_root()
    return unique_paths(
        [
            root / "data" / "round1",
            root.parent / "Round 1" / "ROUND1 Data Set",
            cwd / "data" / "round1",
            cwd.parent / "Round 1" / "ROUND1 Data Set",
            backtester_root() / "data" / "round1",
        ]
    )


def default_round1_data_root() -> Path | None:
    for candidate in candidate_round1_data_roots():
        if has_round1_data(candidate):
            return candidate.resolve()
    return None


def find_round1_file(data_root: Path, filename: str) -> Path | None:
    nested = data_root / "round1" / filename
    if nested.is_file():
        return nested
    flat = data_root / filename
    if flat.is_file():
        return flat
    return None


def has_round1_data(data_root: Optional[Path]) -> bool:
    if data_root is None:
        return False
    root = data_root.expanduser()
    return find_round1_file(root, "prices_round_1_day_0.csv") is not None


def detect_round1_mode(data_root: Optional[Path]) -> bool:
    if data_root is not None and has_round1_data(data_root):
        return True
    return False


def quantile(values: list[float], q: float) -> float:
    if not values:
        return float("nan")

    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]

    index = (len(ordered) - 1) * q
    lo = math.floor(index)
    hi = math.ceil(index)
    if lo == hi:
        return ordered[lo]

    weight = index - lo
    return ordered[lo] * (1.0 - weight) + ordered[hi] * weight


def sample_std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    return statistics.stdev(values)


def downside_deviation(values: list[float]) -> float:
    downside = [min(value, 0.0) ** 2 for value in values]
    if not downside:
        return 0.0
    return math.sqrt(sum(downside) / len(downside))


def skewness(values: list[float]) -> float:
    if len(values) < 3:
        return 0.0
    mean_value = statistics.fmean(values)
    std = sample_std(values)
    if std == 0:
        return 0.0
    return sum(((value - mean_value) / std) ** 3 for value in values) / len(values)


def correlation(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or len(a) < 2:
        return 0.0
    mean_a = statistics.fmean(a)
    mean_b = statistics.fmean(b)
    std_a = sample_std(a)
    std_b = sample_std(b)
    if std_a == 0 or std_b == 0:
        return 0.0
    cov = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b)) / (len(a) - 1)
    return cov / (std_a * std_b)


def summarize_distribution(values: list[float]) -> dict[str, float]:
    if not values:
        return {}

    mean_value = statistics.fmean(values)
    std = sample_std(values)
    downside = downside_deviation(values)
    q05 = quantile(values, 0.05)
    q01 = quantile(values, 0.01)
    tail_5 = [value for value in values if value <= q05] or [min(values)]
    tail_1 = [value for value in values if value <= q01] or [min(values)]
    ci_half_width = 1.96 * std / math.sqrt(len(values)) if len(values) > 1 else 0.0

    return {
        "count": float(len(values)),
        "mean": mean_value,
        "std": std,
        "min": min(values),
        "p01": q01,
        "p05": q05,
        "p10": quantile(values, 0.10),
        "p25": quantile(values, 0.25),
        "p50": quantile(values, 0.50),
        "p75": quantile(values, 0.75),
        "p90": quantile(values, 0.90),
        "p95": quantile(values, 0.95),
        "p99": quantile(values, 0.99),
        "max": max(values),
        "positiveRate": sum(value > 0 for value in values) / len(values),
        "negativeRate": sum(value < 0 for value in values) / len(values),
        "zeroRate": sum(value == 0 for value in values) / len(values),
        "var95": q05,
        "cvar95": statistics.fmean(tail_5),
        "var99": q01,
        "cvar99": statistics.fmean(tail_1),
        "meanConfidenceLow95": mean_value - ci_half_width,
        "meanConfidenceHigh95": mean_value + ci_half_width,
        "sharpeLike": mean_value / std if std > 0 else 0.0,
        "sortinoLike": mean_value / downside if downside > 0 else 0.0,
        "skewness": skewness(values),
    }


def histogram(values: list[float], bins: int = 40) -> dict[str, list[float] | list[int]]:
    if not values:
        return {"binEdges": [], "counts": []}

    lo = min(values)
    hi = max(values)
    if lo == hi:
        lo -= 0.5
        hi += 0.5

    width = (hi - lo) / bins
    edges = [lo + index * width for index in range(bins + 1)]
    counts = [0 for _ in range(bins)]
    for value in values:
        bucket = min(int((value - lo) / width), bins - 1)
        counts[bucket] += 1

    return {"binEdges": edges, "counts": counts}


def mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else 0.0


def normal_pdf(x: float, mu: float, sigma: float) -> float:
    if sigma <= 0:
        return 0.0
    z = (x - mu) / sigma
    return math.exp(-0.5 * z * z) / (sigma * math.sqrt(2.0 * math.pi))


def fit_r_squared(actual: list[float], predicted: list[float]) -> float:
    if not actual or len(actual) != len(predicted):
        return 0.0
    actual_mean = mean(actual)
    sst = sum((value - actual_mean) ** 2 for value in actual)
    if sst <= 1e-12:
        return 0.0
    sse = sum((a - b) ** 2 for a, b in zip(actual, predicted))
    return max(0.0, 1.0 - sse / sst)


def normal_fit(values: list[float], bins: int = 40, points: int = 200) -> dict[str, Any]:
    hist = histogram(values, bins)
    bin_edges = hist["binEdges"]
    counts = hist["counts"]
    mu = mean(values)
    sigma = sample_std(values)

    if len(bin_edges) < 2:
        return {"mean": mu, "std": sigma, "r2": 0.0, "line": []}

    bin_width = float(bin_edges[1] - bin_edges[0])
    centers = [(bin_edges[index] + bin_edges[index + 1]) / 2.0 for index in range(len(counts))]
    expected_counts = [normal_pdf(center, mu, sigma) * len(values) * bin_width for center in centers]
    lo = float(bin_edges[0])
    hi = float(bin_edges[-1])
    line = []
    for index in range(max(points, 2)):
        x = lo + (hi - lo) * index / (max(points, 2) - 1)
        y = normal_pdf(x, mu, sigma) * len(values) * bin_width
        line.append([x, y])

    return {
        "mean": mu,
        "std": sigma,
        "r2": fit_r_squared([float(count) for count in counts], expected_counts),
        "line": line,
    }


def linear_regression(x_values: list[float], y_values: list[float]) -> dict[str, Any]:
    if len(x_values) != len(y_values) or len(x_values) < 2:
        return {
            "slope": 0.0,
            "intercept": 0.0,
            "r2": 0.0,
            "correlation": 0.0,
            "line": [],
            "diagnosis": "insufficient data",
        }

    x_mean = mean(x_values)
    y_mean = mean(y_values)
    sxx = sum((x - x_mean) ** 2 for x in x_values)
    sxy = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values))
    slope = sxy / sxx if sxx > 1e-12 else 0.0
    intercept = y_mean - slope * x_mean
    corr = correlation(x_values, y_values)
    r2 = corr * corr
    x_min = min(x_values)
    x_max = max(x_values)
    line = [[x_min, intercept + slope * x_min], [x_max, intercept + slope * x_max]]
    strength = abs(corr)
    if strength < 0.1:
        diagnosis = "no meaningful correlation"
    elif strength < 0.3:
        diagnosis = "weak correlation"
    elif strength < 0.6:
        diagnosis = "moderate correlation"
    else:
        diagnosis = "strong correlation"

    return {
        "slope": slope,
        "intercept": intercept,
        "r2": r2,
        "correlation": corr,
        "line": line,
        "diagnosis": diagnosis,
    }


def detect_days(data_root: Path) -> list[int]:
    days = []
    for suffix in (-2, -1, 0, 1, 2, 3, 4, 5):
        if find_round1_file(data_root, f"prices_round_1_day_{suffix}.csv") is not None:
            days.append(suffix)
    if days:
        return days

    for path in sorted(data_root.glob("prices_round_1_day_*.csv")):
        days.append(int(path.stem.split("_day_", 1)[1]))
    for path in sorted((data_root / "round1").glob("prices_round_1_day_*.csv")):
        days.append(int(path.stem.split("_day_", 1)[1]))
    return sorted(set(days))


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


def load_day_data(data_root: Path, day_num: int) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    prices_path = find_round1_file(data_root, f"prices_round_1_day_{day_num}.csv")
    if prices_path is None:
        raise FileNotFoundError(f"prices_round_1_day_{day_num}.csv")

    trades_path = find_round1_file(data_root, f"trades_round_1_day_{day_num}.csv")
    prices = read_csv_rows(prices_path)
    trades = read_csv_rows(trades_path) if trades_path is not None else []
    return prices, trades


def write_rows(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def build_offsets(prices_rows: list[dict[str, str]], rng: random.Random, sigma: float) -> dict[str, dict[int, int]]:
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
            adjusted[field] = str(int(float(adjusted[field])) + offset)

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
    adjusted["price"] = str(float(row["price"]) + offset)
    base_qty = max(1, int(float(row["quantity"])))
    mult = max(0.4, rng.gauss(1.0, volume_noise))
    adjusted["quantity"] = str(max(1, int(round(base_qty * mult))))
    return adjusted


def create_session_data(
    data_root: Path,
    day_num: int,
    rng: random.Random,
    price_sigma: float,
    volume_noise: float,
    output_root: Path,
    output_day_num: int,
) -> list[str]:
    prices_rows, trades_rows = load_day_data(data_root, day_num)
    actual_products = sorted({row["product"] for row in prices_rows})
    offsets = build_offsets(prices_rows, rng, price_sigma)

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

    price_fields = list(prices_rows[0].keys())
    write_rows(output_root / f"prices_round_1_day_{output_day_num}.csv", adjusted_prices, price_fields)

    if adjusted_trades:
        trade_fields = list(trades_rows[0].keys())
        write_rows(output_root / f"trades_round_1_day_{output_day_num}.csv", adjusted_trades, trade_fields)

    return actual_products


def slot_mapping(actual_products: list[str]) -> dict[str, str]:
    if set(actual_products) != set(ROUND1_PRODUCTS):
        raise RuntimeError(f"Expected Round 1 products {ROUND1_PRODUCTS}, found {actual_products}")
    ordered_products = [product for product in ROUND1_PRODUCTS if product in actual_products]
    return dict(zip(LEGACY_PRODUCT_SLOTS, ordered_products, strict=True))


def product_activity_rows(result: BacktestResult) -> dict[str, list[list[Any]]]:
    by_product: dict[str, list[list[Any]]] = {}
    for row in result.activity_logs:
        product = str(row.columns[2])
        by_product.setdefault(product, []).append(row.columns)
    for rows in by_product.values():
        rows.sort(key=lambda columns: int(columns[1]))
    return by_product


def submission_trades_by_product_and_timestamp(result: BacktestResult) -> dict[str, dict[int, list[Any]]]:
    grouped: dict[str, dict[int, list[Any]]] = {}
    for trade_row in result.trades:
        trade = trade_row.trade
        if trade.buyer != "SUBMISSION" and trade.seller != "SUBMISSION":
            continue
        grouped.setdefault(trade.symbol, {}).setdefault(trade.timestamp, []).append(trade)
    return grouped


def fit_curve(values: list[float]) -> dict[str, float]:
    if len(values) < 2:
        return {"slope": 0.0, "r2": 0.0}
    x_values = [float(index) for index in range(len(values))]
    fit = linear_regression(x_values, values)
    return {"slope": float(fit["slope"]), "r2": float(fit["r2"])}


@dataclass
class SessionArtifacts:
    session_row: dict[str, Any]
    run_row: dict[str, Any]
    sample_path: dict[str, Any]


def build_session_artifacts(
    session_id: int,
    base_day: int,
    result: BacktestResult,
    slot_to_actual: dict[str, str],
) -> SessionArtifacts:
    activity_rows = product_activity_rows(result)
    submission_trades = submission_trades_by_product_and_timestamp(result)

    products: dict[str, dict[str, Any]] = {}
    total_timestamps: list[int] = []
    total_mtm: list[float] = []
    total_slope_source: list[float] = []

    final_pnls: dict[str, float] = {}
    final_positions: dict[str, int] = {}
    final_cash: dict[str, float] = {}
    fits: dict[str, dict[str, float]] = {}

    slot_order = list(slot_to_actual.keys())
    for slot in slot_order:
        actual_product = slot_to_actual[slot]
        rows = activity_rows[actual_product]
        timestamps = [int(columns[1]) for columns in rows]
        position = 0
        cash = 0.0
        fair: list[float] = []
        mid: list[float] = []
        bid1: list[float] = []
        ask1: list[float] = []
        positions: list[int] = []
        cash_curve: list[float] = []
        mtm_pnl: list[float] = []

        trades_by_timestamp = submission_trades.get(actual_product, {})
        for columns in rows:
            timestamp = int(columns[1])
            for trade in trades_by_timestamp.get(timestamp, []):
                if trade.buyer == "SUBMISSION":
                    position += trade.quantity
                    cash -= trade.price * trade.quantity
                elif trade.seller == "SUBMISSION":
                    position -= trade.quantity
                    cash += trade.price * trade.quantity

            row_bid = float(columns[3]) if columns[3] != "" else float(columns[15])
            row_ask = float(columns[9]) if columns[9] != "" else float(columns[15])
            row_mid = float(columns[15])
            fair.append(row_mid)
            mid.append(row_mid)
            bid1.append(row_bid)
            ask1.append(row_ask)
            positions.append(position)
            cash_curve.append(cash)
            mtm_pnl.append(float(columns[16]))

        products[slot] = {
            "timestamps": timestamps,
            "fair": fair,
            "mid": mid,
            "bid1": bid1,
            "ask1": ask1,
            "position": positions,
            "cash": cash_curve,
            "mtmPnl": mtm_pnl,
        }
        if not total_timestamps:
            total_timestamps = timestamps
            total_mtm = [0.0 for _ in timestamps]
        total_mtm = [left + right for left, right in zip(total_mtm, mtm_pnl)]
        total_slope_source.append(mtm_pnl[-1] if mtm_pnl else 0.0)

        final_pnls[slot] = mtm_pnl[-1] if mtm_pnl else 0.0
        final_positions[slot] = positions[-1] if positions else 0
        final_cash[slot] = cash_curve[-1] if cash_curve else 0.0
        fits[slot] = fit_curve(mtm_pnl)

    total_fit = fit_curve(total_mtm)
    session_row = {
        "sessionId": session_id,
        "day": base_day,
        "totalPnl": sum(final_pnls.values()),
        "emeraldPnl": final_pnls["EMERALDS"],
        "tomatoPnl": final_pnls["TOMATOES"],
        "emeraldPosition": final_positions["EMERALDS"],
        "tomatoPosition": final_positions["TOMATOES"],
        "emeraldCash": final_cash["EMERALDS"],
        "tomatoCash": final_cash["TOMATOES"],
        "totalSlopePerStep": total_fit["slope"],
        "totalR2": total_fit["r2"],
        "emeraldSlopePerStep": fits["EMERALDS"]["slope"],
        "emeraldR2": fits["EMERALDS"]["r2"],
        "tomatoSlopePerStep": fits["TOMATOES"]["slope"],
        "tomatoR2": fits["TOMATOES"]["r2"],
        "runMeanTotalSlopePerStep": total_fit["slope"],
        "runMeanTotalR2": total_fit["r2"],
    }
    run_row = dict(session_row)
    sample_path = {
        "sessionId": session_id,
        "products": products,
        "total": {
            "timestamps": total_timestamps,
            "mtmPnl": total_mtm,
        },
    }
    return SessionArtifacts(session_row=session_row, run_row=run_row, sample_path=sample_path)


def mean_std_band_series(paths: list[dict[str, Any]], extractor) -> dict[str, list[float] | list[int]]:
    if not paths:
        return {
            "timestamps": [],
            "mean": [],
            "std1Low": [],
            "std1High": [],
            "std3Low": [],
            "std3High": [],
        }

    first_series = extractor(paths[0])
    timestamps = list(first_series["timestamps"])
    value_matrix = [extractor(path)["values"] for path in paths]
    mean_values: list[float] = []
    std1_low: list[float] = []
    std1_high: list[float] = []
    std3_low: list[float] = []
    std3_high: list[float] = []

    for index in range(len(timestamps)):
        point_values = [series[index] for series in value_matrix]
        mu = mean(point_values)
        sigma = statistics.pstdev(point_values) if len(point_values) > 1 else 0.0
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


def build_band_series(sample_paths: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        "TOTAL": {
            "mtmPnl": mean_std_band_series(
                sample_paths,
                lambda path: {
                    "timestamps": path["total"]["timestamps"],
                    "values": path["total"]["mtmPnl"],
                },
            ),
        },
        "EMERALDS": {
            "fair": mean_std_band_series(
                sample_paths,
                lambda path: {
                    "timestamps": path["products"]["EMERALDS"]["timestamps"],
                    "values": path["products"]["EMERALDS"]["fair"],
                },
            ),
            "mtmPnl": mean_std_band_series(
                sample_paths,
                lambda path: {
                    "timestamps": path["products"]["EMERALDS"]["timestamps"],
                    "values": path["products"]["EMERALDS"]["mtmPnl"],
                },
            ),
            "position": mean_std_band_series(
                sample_paths,
                lambda path: {
                    "timestamps": path["products"]["EMERALDS"]["timestamps"],
                    "values": [float(value) for value in path["products"]["EMERALDS"]["position"]],
                },
            ),
        },
        "TOMATOES": {
            "fair": mean_std_band_series(
                sample_paths,
                lambda path: {
                    "timestamps": path["products"]["TOMATOES"]["timestamps"],
                    "values": path["products"]["TOMATOES"]["fair"],
                },
            ),
            "mtmPnl": mean_std_band_series(
                sample_paths,
                lambda path: {
                    "timestamps": path["products"]["TOMATOES"]["timestamps"],
                    "values": path["products"]["TOMATOES"]["mtmPnl"],
                },
            ),
            "position": mean_std_band_series(
                sample_paths,
                lambda path: {
                    "timestamps": path["products"]["TOMATOES"]["timestamps"],
                    "values": [float(value) for value in path["products"]["TOMATOES"]["position"]],
                },
            ),
        },
    }


def round1_generator_models(trader_module: Any, slot_to_actual: dict[str, str]) -> dict[str, dict[str, Any]]:
    trader_cls = trader_module.Trader
    ash_anchor = getattr(trader_cls, "ASH_ANCHOR", None)
    pepper_offset = getattr(trader_cls, "PEPPER_OPEN_MID_OFFSET", None)
    pepper_slope = getattr(trader_cls, "PEPPER_SLOPE_PER_MS", None)

    if isinstance(ash_anchor, (int, float)):
        ash_formula = f"F_t = {ash_anchor:,.0f}"
        ash_primary_note = f"Trader fair value anchor: {ash_anchor:,.0f}"
    else:
        ash_formula = "m'_t = m_t + delta_t"
        ash_primary_note = "Trader fair value anchor is not exposed on the strategy class."

    if isinstance(pepper_offset, (int, float)) and isinstance(pepper_slope, (int, float)):
        pepper_formula = f"F_t = open_mid + {pepper_offset:g} + {pepper_slope:g} * t"
        pepper_primary_note = f"Trader trend model: open_mid + {pepper_offset:g} + {pepper_slope:g} * t"
    else:
        pepper_formula = "m'_t = m_t + delta_t"
        pepper_primary_note = "Trader trend parameters are not exposed on the strategy class."

    return {
        "EMERALDS": {
            "name": "Round 1 trader fair value",
            "formula": ash_formula,
            "notes": [
                ash_primary_note,
                f"Actual product: {slot_to_actual['EMERALDS']}",
                "Replay engine still uses perturbed historical prices under the hood.",
            ],
        },
        "TOMATOES": {
            "name": "Round 1 trader fair value",
            "formula": pepper_formula,
            "notes": [
                pepper_primary_note,
                f"Actual product: {slot_to_actual['TOMATOES']}",
                "Replay engine still uses perturbed historical prices under the hood.",
            ],
        },
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_sample_sidecars(output_dir: Path, sample_paths: list[dict[str, Any]]) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    sample_dir = output_dir / "sample_paths"
    session_dir = output_dir / "sessions"
    sample_dir.mkdir(parents=True, exist_ok=True)
    session_dir.mkdir(parents=True, exist_ok=True)

    for sample_path in sample_paths:
        session_id = int(sample_path["sessionId"])
        sample_file = sample_dir / f"session_{session_id:04d}.json"
        session_file = session_dir / f"session_{session_id:04d}.json"
        payload = json.dumps(sample_path, indent=2)
        sample_file.write_text(payload, encoding="utf-8")
        session_file.write_text(payload, encoding="utf-8")
        refs.append({"sessionId": session_id, "url": sample_file.name})
    return refs


def run_round1_monte_carlo_mode(
    algorithm: Path,
    dashboard_path: Path,
    data_root: Optional[Path],
    sessions: int,
    seed: int,
    sample_sessions: int,
    price_sigma: float = 1.25,
    volume_noise: float = 0.18,
) -> dict[str, Any]:
    resolved_data_root = data_root.resolve() if data_root is not None else default_round1_data_root()
    if resolved_data_root is None or not has_round1_data(resolved_data_root):
        raise RuntimeError(
            "Round 1 Monte Carlo mode requires a Round 1 data directory. "
            "Pass --data pointing at a folder containing prices_round_1_day_*.csv."
        )

    dashboard_path = dashboard_path.resolve()
    output_dir = dashboard_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    trader_module = parse_algorithm(algorithm.resolve())
    if not hasattr(trader_module, "Trader"):
        raise RuntimeError(f"{algorithm} does not expose a Trader class")

    rng = random.Random(seed)
    days = detect_days(resolved_data_root)
    if not days:
        raise RuntimeError(f"No Round 1 day files found under {resolved_data_root}")

    session_rows: list[dict[str, Any]] = []
    run_rows: list[dict[str, Any]] = []
    sample_paths: list[dict[str, Any]] = []
    slot_to_actual = slot_mapping(ROUND1_PRODUCTS)

    for session_id in range(1, sessions + 1):
        session_day = days[(session_id - 1) % len(days)]
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            actual_products = create_session_data(
                data_root=resolved_data_root,
                day_num=session_day,
                rng=rng,
                price_sigma=price_sigma,
                volume_noise=volume_noise,
                output_root=temp_root,
                output_day_num=session_day,
            )
            slot_to_actual = slot_mapping(actual_products)
            reloaded_module = reload(trader_module)
            session_result = run_backtest(
                reloaded_module.Trader(),
                FileSystemReader(temp_root),
                1,
                session_day,
                print_output=False,
                trade_matching_mode=TradeMatchingMode.all,
                no_names=True,
                show_progress_bar=False,
            )

        artifacts = build_session_artifacts(session_id, session_day, session_result, slot_to_actual)
        artifacts.session_row["dayStart"] = session_day
        artifacts.session_row["dayEnd"] = session_day
        artifacts.session_row["dayCount"] = 1
        artifacts.run_row["dayStart"] = session_day
        artifacts.run_row["dayEnd"] = session_day
        artifacts.run_row["dayCount"] = 1
        session_rows.append(artifacts.session_row)
        run_rows.append(artifacts.run_row)
        sample_paths.append(artifacts.sample_path)

    sampled_paths = sample_paths[: min(sample_sessions, len(sample_paths))]
    sample_path_refs = write_sample_sidecars(output_dir, sampled_paths)
    band_series = build_band_series(sampled_paths) if sampled_paths else {}

    total = [row["totalPnl"] for row in session_rows]
    emerald = [row["emeraldPnl"] for row in session_rows]
    tomato = [row["tomatoPnl"] for row in session_rows]
    total_profitability = [row["totalSlopePerStep"] for row in run_rows]
    total_stability = [row["totalR2"] for row in run_rows]
    emerald_profitability = [row["emeraldSlopePerStep"] for row in run_rows]
    emerald_stability = [row["emeraldR2"] for row in run_rows]
    tomato_profitability = [row["tomatoSlopePerStep"] for row in run_rows]
    tomato_stability = [row["tomatoR2"] for row in run_rows]

    top_sessions = sorted(session_rows, key=lambda row: row["totalPnl"], reverse=True)[:10]
    bottom_sessions = sorted(session_rows, key=lambda row: row["totalPnl"])[:10]
    scatter_fit = linear_regression(emerald, tomato)

    dashboard = {
        "kind": "monte_carlo_dashboard",
        "meta": {
            "algorithmPath": str(algorithm.resolve()),
            "sessionCount": sessions,
            "bandSessionCount": len(sampled_paths),
            "fvMode": "round1_perturb",
            "tradeMode": "historical_replay_perturb",
            "tomatoSupport": "n/a",
            "seed": seed,
            "sampleSessions": sample_sessions,
            "round": 1,
            "dataRoot": str(resolved_data_root),
            "sessionDays": days,
            "scoringMode": "single_day",
            "productAliases": slot_to_actual,
        },
        "overall": {
            "totalPnl": summarize_distribution(total),
            "emeraldPnl": summarize_distribution(emerald),
            "tomatoPnl": summarize_distribution(tomato),
            "emeraldTomatoCorrelation": correlation(emerald, tomato),
        },
        "trendFits": {
            "TOTAL": {
                "profitability": summarize_distribution(total_profitability),
                "stability": summarize_distribution(total_stability),
            },
            "EMERALDS": {
                "profitability": summarize_distribution(emerald_profitability),
                "stability": summarize_distribution(emerald_stability),
            },
            "TOMATOES": {
                "profitability": summarize_distribution(tomato_profitability),
                "stability": summarize_distribution(tomato_stability),
            },
        },
        "aggregateTrendFits": {
            "TOTAL": {
                "profitability": summarize_distribution(total_profitability),
                "stability": summarize_distribution(total_stability),
            },
            "EMERALDS": {
                "profitability": summarize_distribution(emerald_profitability),
                "stability": summarize_distribution(emerald_stability),
            },
            "TOMATOES": {
                "profitability": summarize_distribution(tomato_profitability),
                "stability": summarize_distribution(tomato_stability),
            },
        },
        "normalFits": {
            "totalPnl": normal_fit(total),
            "emeraldPnl": normal_fit(emerald),
            "tomatoPnl": normal_fit(tomato),
        },
        "scatterFit": scatter_fit,
        "generatorModel": round1_generator_models(trader_module, slot_to_actual),
        "products": {
            "EMERALDS": {
                "pnl": summarize_distribution(emerald),
                "finalPosition": summarize_distribution([float(row["emeraldPosition"]) for row in session_rows]),
                "cash": summarize_distribution([row["emeraldCash"] for row in session_rows]),
            },
            "TOMATOES": {
                "pnl": summarize_distribution(tomato),
                "finalPosition": summarize_distribution([float(row["tomatoPosition"]) for row in session_rows]),
                "cash": summarize_distribution([row["tomatoCash"] for row in session_rows]),
            },
        },
        "histograms": {
            "totalPnl": histogram(total),
            "emeraldPnl": histogram(emerald),
            "tomatoPnl": histogram(tomato),
            "totalProfitability": histogram(total_profitability),
            "totalStability": histogram(total_stability),
            "emeraldProfitability": histogram(emerald_profitability),
            "emeraldStability": histogram(emerald_stability),
            "tomatoProfitability": histogram(tomato_profitability),
            "tomatoStability": histogram(tomato_stability),
        },
        "sessions": session_rows,
        "runs": run_rows,
        "topSessions": top_sessions,
        "bottomSessions": bottom_sessions,
        "samplePaths": [],
        "samplePathRefs": sample_path_refs,
        "bandChartRefs": {},
        "bandSeries": band_series,
    }

    dashboard_path.write_text(json.dumps(dashboard, indent=2), encoding="utf-8")
    write_csv(output_dir / "session_summary.csv", session_rows)
    write_csv(
        output_dir / "run_summary.csv",
        [
            {"metric": "mean_total_pnl", "value": dashboard["overall"]["totalPnl"]["mean"]},
            {"metric": "std_total_pnl", "value": dashboard["overall"]["totalPnl"]["std"]},
            {"metric": "p05_total_pnl", "value": dashboard["overall"]["totalPnl"]["p05"]},
            {"metric": "p50_total_pnl", "value": dashboard["overall"]["totalPnl"]["p50"]},
            {"metric": "p95_total_pnl", "value": dashboard["overall"]["totalPnl"]["p95"]},
            {"metric": "corr_products", "value": dashboard["overall"]["emeraldTomatoCorrelation"]},
            {"metric": "session_day_count", "value": len(days)},
        ],
    )
    return dashboard
