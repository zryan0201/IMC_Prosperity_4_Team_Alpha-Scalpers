from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

from .calibration import average_round4_simulator_uplift
from .datamodel_adapter import Order, load_trader_module
from .diagnostics import (
    aggregate_fill_metrics,
    portfolio_summary,
    summarize_counterparties,
    summarize_risk_events,
    write_json,
    write_position_timeseries,
    write_trade_log,
)
from .evaluation_profiles import EvaluationProfile, parse_profiles
from .fill_models import FillModel
from .market_replay import DayData, build_state, load_day_data, make_tick_windows, slice_day_data
from .matching_engine import FillRecord, execute_orders, fills_to_own_trades
from .official_result import compare_to_official, load_hidden_day_from_official_log, load_official_summary
from .pnl_accounting import PortfolioLedger
from .plots import write_report
from .risk_limits import RiskEvent, enforce_position_limits
from .round_config import get_round_config

DEFAULT_RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
OLD_BACKTESTER_ROOT = (
    Path(os.environ["MARKMIRROR_OLD_BACKTESTER_ROOT"]).expanduser().resolve()
    if os.environ.get("MARKMIRROR_OLD_BACKTESTER_ROOT")
    else None
)


def flatten_orders(raw_orders: dict[str, list[Order]]) -> list[Order]:
    flattened: list[Order] = []
    for orders in raw_orders.values():
        flattened.extend(orders)
    return flattened


def parse_days(days_arg: str | None, default_days: tuple[int, ...]) -> tuple[int, ...]:
    if not days_arg:
        return default_days
    return tuple(int(item.strip()) for item in days_arg.split(",") if item.strip())


def replay_day_data(
    *,
    trader: object,
    day_data: DayData,
    fill_model: FillModel,
    limits: dict[str, int],
    limit_breach_behavior: str,
    trader_data: str = "",
    starting_positions: dict[str, int] | None = None,
) -> dict[str, Any]:
    windows = make_tick_windows(day_data)
    ledger = PortfolioLedger()
    positions: dict[str, int] = defaultdict(int)
    if starting_positions:
        positions.update({product: int(position) for product, position in starting_positions.items()})
    own_trades: dict[str, list] = {}
    marks_by_timestamp: list[tuple[int, dict[str, float]]] = []
    fills: list[FillRecord] = []
    risk_events: list[RiskEvent] = []
    submitted_orders = 0

    for window in windows:
        timestamp = window.current_timestamp
        books = day_data.books[timestamp]
        state = build_state(
            timestamp=timestamp,
            books=books,
            products=day_data.products,
            visible_market_trades=window.visible_market_trades,
            own_trades=own_trades,
            positions=positions,
            trader_data=trader_data,
            observations=day_data.observations.get(timestamp),
        )
        with redirect_stdout(StringIO()):
            raw_orders, _conversions, trader_data = trader.run(state)
        flat_orders = flatten_orders(raw_orders)
        submitted_orders += len(flat_orders)
        own_trades = {}
        for product in day_data.products:
            product_orders = [order for order in flat_orders if order.symbol == product]
            if not product_orders:
                continue
            limit = limits.get(product)
            if limit is None:
                raise KeyError(f"Missing position limit for product {product}")
            clipped_orders, events = enforce_position_limits(
                product_orders,
                position=positions.get(product, 0),
                limit=limit,
                breach_behavior=limit_breach_behavior,
            )
            risk_events.extend(events)
            next_mid = None
            if window.next_timestamp is not None:
                next_snapshot = day_data.books[window.next_timestamp].get(product)
                if next_snapshot is not None:
                    next_mid = next_snapshot.mid_price
            product_fills = execute_orders(
                timestamp=timestamp,
                product=product,
                orders=clipped_orders,
                book=books[product],
                interval_trades=window.forward_interval_trades.get(product, []),
                next_mid=next_mid,
                fill_model=fill_model,
                ledger=ledger,
            )
            fills.extend(product_fills)
            for fill in product_fills:
                signed_qty = fill.quantity if fill.side == "BUY" else -fill.quantity
                positions[product] = positions.get(product, 0) + signed_qty
            own_trades.update(fills_to_own_trades(product_fills))
        marks = {product: snapshot.mid_price for product, snapshot in books.items()}
        marks_by_timestamp.append((timestamp, dict(marks)))
        ledger.snapshot(timestamp, marks)

    final_marks = marks_by_timestamp[-1][1] if marks_by_timestamp else {}
    return {
        "day": day_data.day,
        "fill_model": fill_model.value,
        "summary": portfolio_summary(ledger, final_marks),
        "fill_metrics": aggregate_fill_metrics(fills, submitted_orders, len(risk_events)),
        "fills": fills,
        "risk_events": risk_events,
        "equity_curve": ledger.equity_curve,
        "marks_by_timestamp": marks_by_timestamp,
        "ledger": ledger,
        "ending_positions": dict(positions),
        "trader_data": trader_data,
    }


def apply_profile(day_data: DayData, profile: EvaluationProfile) -> DayData:
    return slice_day_data(day_data, max_timestamp=profile.max_timestamp)


def run_day(
    *,
    trader_path: Path,
    day_data: DayData,
    fill_model: FillModel,
    limits: dict[str, int],
    limit_breach_behavior: str,
) -> dict[str, Any]:
    trader_module = load_trader_module(trader_path)
    return replay_day_data(
        trader=trader_module.trader,
        day_data=day_data,
        fill_model=fill_model,
        limits=limits,
        limit_breach_behavior=limit_breach_behavior,
    )


def warmup_then_run_hidden_day(
    *,
    trader_path: Path,
    public_day_data: list[DayData],
    hidden_day_data: DayData,
    fill_model: FillModel,
    limits: dict[str, int],
    limit_breach_behavior: str,
) -> dict[str, Any]:
    trader_module = load_trader_module(trader_path)
    trader_data = ""
    for day_data in public_day_data:
        warmup_result = replay_day_data(
            trader=trader_module.trader,
            day_data=day_data,
            fill_model=fill_model,
            limits=limits,
            limit_breach_behavior=limit_breach_behavior,
            trader_data=trader_data,
        )
        trader_data = warmup_result["trader_data"]
    return replay_day_data(
        trader=trader_module.trader,
        day_data=hidden_day_data,
        fill_model=fill_model,
        limits=limits,
        limit_breach_behavior=limit_breach_behavior,
        trader_data=trader_data,
    )


def compare_against_old_backtester(
    *,
    trader_path: Path,
    round_num: int,
    days: tuple[int, ...],
    data_dir: Path,
    old_backtester_tmp_root: Path,
    match_mode: str = "worse",
) -> dict[str, Any]:
    if OLD_BACKTESTER_ROOT is None or not OLD_BACKTESTER_ROOT.exists():
        return {
            "available": False,
            "reason": "old_backtester_repo_missing",
            "hint": "Set MARKMIRROR_OLD_BACKTESTER_ROOT to enable legacy backtester comparison.",
        }
    data_root = old_backtester_tmp_root / f"round{round_num}"
    data_root.mkdir(parents=True, exist_ok=True)
    for day in days:
        for prefix in ("prices", "trades"):
            src = data_dir / f"{prefix}_round_{round_num}_day_{day}.csv"
            dst = data_root / src.name
            if src.exists():
                shutil.copyfile(src, dst)
    env = dict(os.environ)
    env["PYTHONPATH"] = ":".join(
        part for part in [str(OLD_BACKTESTER_ROOT), str(Path.cwd()), env.get("PYTHONPATH", "")] if part
    )
    day_rows = []
    totals = 0.0
    for day in days:
        code = "\n".join(
            [
                "from pathlib import Path",
                "from prosperity3bt.file_reader import FileSystemReader",
                "from prosperity3bt.runner import run_backtest",
                "from prosperity3bt.models import TradeMatchingMode",
                "from prosperity3bt.data import LIMITS",
                "from imc_r4_backtester.datamodel_adapter import load_trader_module",
                f"tm = load_trader_module(Path({str(trader_path)!r}))",
                "limits = getattr(tm.module.Trader, 'POSITION_LIMITS', {})",
                "LIMITS.update({k: int(v) for k, v in limits.items()})",
                f"reader = FileSystemReader(Path({str(old_backtester_tmp_root)!r}))",
                f"res = run_backtest(tm.trader, reader, {round_num}, {day}, False, TradeMatchingMode.{match_mode}, False, False)",
                "last = {}",
                "for row in [r.columns for r in res.activity_logs]:",
                "    last[row[2]] = float(row[-1])",
                "print(sum(last.values()))",
            ]
        )
        completed = subprocess.run(
            [sys.executable, "-c", code],
            text=True,
            capture_output=True,
            cwd=str(Path.cwd()),
            env=env,
        )
        if completed.returncode != 0:
            return {"available": False, "reason": completed.stderr.strip() or completed.stdout.strip()}
        total = float(completed.stdout.strip().splitlines()[-1])
        totals += total
        day_rows.append({"day": day, "total_pnl": total})
    return {"available": True, "days": day_rows, "total_pnl": totals, "match_mode": match_mode}


def write_daily_outputs(result_dir: Path, day_result: dict[str, Any], *, label: str | None = None) -> dict[str, Any]:
    day = day_result["day"]
    fill_model = day_result["fill_model"]
    suffix = f"{fill_model}" if label is None else f"{fill_model}_{label}"
    fills: list[FillRecord] = day_result["fills"]
    write_trade_log(result_dir / f"day_{day}_{suffix}_fills.csv", fills)
    write_position_timeseries(
        result_dir / f"day_{day}_{suffix}_positions.csv",
        day=day,
        ledger=day_result["ledger"],
        marks_by_timestamp=day_result["marks_by_timestamp"],
    )
    json_payload = {
        "day": day,
        "fill_model": fill_model,
        "label": label,
        "summary": day_result["summary"],
        "fill_metrics": day_result["fill_metrics"],
        "risk_events": [event.__dict__ for event in day_result["risk_events"]],
        "risk_event_summary": summarize_risk_events(day_result["risk_events"]),
        "equity_curve": day_result["equity_curve"],
    }
    write_json(result_dir / f"day_{day}_{suffix}_summary.json", json_payload)
    return json_payload


def build_official_comparison(
    *,
    trader_path: Path,
    fill_model: FillModel,
    limits: dict[str, int],
    limit_breach_behavior: str,
    round_num: int,
    public_days: tuple[int, ...],
    data_dir: Path,
    official_json_path: Path,
    official_log_path: Path,
    result_dir: Path,
) -> dict[str, Any]:
    official = load_official_summary(official_json_path)
    hidden_day_data = load_hidden_day_from_official_log(official_log_path, round_num=round_num)

    standalone_result = run_day(
        trader_path=trader_path,
        day_data=hidden_day_data,
        fill_model=fill_model,
        limits=limits,
        limit_breach_behavior=limit_breach_behavior,
    )
    standalone_payload = write_daily_outputs(result_dir, standalone_result, label="official_standalone")
    standalone_comparison = compare_to_official(
        local_total_pnl=float(standalone_payload["summary"]["portfolio"].get("total_pnl", 0.0)),
        local_positions=standalone_payload["summary"]["products"],
        local_curve=standalone_payload["equity_curve"],
        official=official,
    )

    public_day_data = [load_day_data(data_dir, round_num, day) for day in public_days]
    warmed_result = warmup_then_run_hidden_day(
        trader_path=trader_path,
        public_day_data=public_day_data,
        hidden_day_data=hidden_day_data,
        fill_model=fill_model,
        limits=limits,
        limit_breach_behavior=limit_breach_behavior,
    )
    warmed_payload = write_daily_outputs(result_dir, warmed_result, label="official_warmup")
    warmed_comparison = compare_to_official(
        local_total_pnl=float(warmed_payload["summary"]["portfolio"].get("total_pnl", 0.0)),
        local_positions=warmed_payload["summary"]["products"],
        local_curve=warmed_payload["equity_curve"],
        official=official,
    )

    payload = {
        "round": round_num,
        "official_day": official.day,
        "official_profit": official.profit,
        "official_positions": official.positions,
        "fill_model": fill_model.value,
        "standalone_hidden_day": standalone_comparison,
        "public_day_warmup_then_hidden_day": warmed_comparison,
        "assumptions": [
            "Standalone hidden day uses a fresh trader instance and empty traderData at timestamp 0.",
            "Warmup mode replays public days only to persist traderData and trader internal state, while resetting inventory/PnL between days.",
            "If the strategy encodes round number via traderData day counting, the warmup mode is often closer to intended TTE behavior, but this is still an inference rather than a confirmed official rule.",
        ],
    }
    write_json(result_dir / "official_comparison.json", payload)
    return payload


def summarize_path_result(
    *,
    trader_path: Path,
    day_data: DayData,
    fill_model: FillModel,
    limits: dict[str, int],
    limit_breach_behavior: str,
    result_dir: Path,
    label: str,
) -> dict[str, Any]:
    result = run_day(
        trader_path=trader_path,
        day_data=day_data,
        fill_model=fill_model,
        limits=limits,
        limit_breach_behavior=limit_breach_behavior,
    )
    summary_payload = write_daily_outputs(result_dir, result, label=label)
    return {
        "label": label,
        "day": day_data.day,
        "max_timestamp": day_data.timestamps[-1] if day_data.timestamps else None,
        "fill_model": fill_model.value,
        "total_pnl": float(summary_payload["summary"]["portfolio"].get("total_pnl", 0.0)),
        "products": summary_payload["summary"]["products"],
        "equity_curve": summary_payload["equity_curve"],
    }


def build_official_like_estimate(
    *,
    simulator_actual: dict[str, Any] | None,
    official_actual: dict[str, Any] | None,
    calibration_simulator_actual: dict[str, Any] | None,
    calibration_official_actual: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if official_actual is not None:
        return {
            "mode": "observed_official_path",
            "estimate": round(float(official_actual["total_pnl"]), 6),
            "range_low": round(float(official_actual["total_pnl"]), 6),
            "range_high": round(float(official_actual["total_pnl"]), 6),
            "rationale": [
                "An official-length path was provided directly, so the best estimate is the replay on that observed path.",
            ],
        }
    if (
        simulator_actual is None
        or calibration_simulator_actual is None
        or calibration_official_actual is None
    ):
        return None
    calibration_short = float(calibration_simulator_actual["total_pnl"])
    calibration_long = float(calibration_official_actual["total_pnl"])
    if abs(calibration_short) < 1e-9:
        return None
    ratio = calibration_long / calibration_short
    estimate = float(simulator_actual["total_pnl"]) * ratio
    band = abs(estimate) * 0.25
    return {
        "mode": "simulator_extrapolation",
        "estimate": round(estimate, 6),
        "range_low": round(estimate - band, 6),
        "range_high": round(estimate + band, 6),
        "calibration_ratio": round(ratio, 6),
        "rationale": [
            "Estimated by extrapolating a simulator-like score through a historical short-to-final ratio.",
            "This is materially less reliable than replaying an observed official-length path and should be treated as a wide confidence band, not a point truth.",
        ],
    }


def build_profile_estimates(model_payloads: dict[str, Any]) -> dict[str, Any]:
    estimates: dict[str, Any] = {}
    round4_uplift = average_round4_simulator_uplift()
    for key, payload in model_payloads.items():
        profile = payload["profile"]
        days = payload["days"]
        latest_day = max(days, key=lambda row: row["day"]) if days else None
        calibrated = None
        if profile == "simulator" and latest_day is not None:
            raw_value = float(latest_day["total_pnl"])
            calibrated_value = raw_value * round4_uplift
            band = abs(calibrated_value) * 0.12
            calibrated = {
                "estimate": round(calibrated_value, 6),
                "range_low": round(calibrated_value - band, 6),
                "range_high": round(calibrated_value + band, 6),
                "uplift_factor": round(round4_uplift, 6),
                "calibration_basis": "Round 4 simulator samples 499640 and 499685",
            }
        estimates[key] = {
            "profile": profile,
            "aggregate_public_total": payload["total_pnl"],
            "latest_public_day": latest_day,
            "recommended_comparator": latest_day if profile == "simulator" else payload["total_pnl"],
            "calibrated_estimate": calibrated,
            "notes": (
                "For simulator-style comparison, the latest public day is usually a more meaningful single-path proxy than summing multiple public days."
                if profile == "simulator"
                else "For full public replay summaries, the aggregate across provided public days is retained as a research view, not a hidden-result prediction."
            ),
        }
    return estimates


def run_suite(args: argparse.Namespace) -> None:
    config = get_round_config(args.round)
    trader_path = Path(args.trader).expanduser().resolve()
    data_dir = Path(args.data_dir or config.data_dir).expanduser().resolve()
    result_dir = Path(args.results_dir or DEFAULT_RESULTS_DIR).expanduser().resolve() / trader_path.stem
    result_dir.mkdir(parents=True, exist_ok=True)
    days = parse_days(args.days, config.default_days)
    profiles = parse_profiles(args.profiles)

    models = [FillModel(item.strip()) for item in args.fill_models.split(",") if item.strip()]
    daily_table: list[dict[str, Any]] = []
    model_totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    model_payloads: dict[str, Any] = {}

    public_day_data = {day: load_day_data(data_dir, config.round_num, day) for day in days}
    combined_public_trades: dict[int, dict[str, list[Any]]] = {}
    for day_data in public_day_data.values():
        for timestamp, symbol_map in day_data.trades.items():
            bucket = combined_public_trades.setdefault(timestamp, {})
            for symbol, trades in symbol_map.items():
                bucket.setdefault(symbol, []).extend(trades)

    for profile in profiles:
        for model in models:
            per_day = []
            for day in days:
                profiled_day_data = apply_profile(public_day_data[day], profile)
                result = run_day(
                    trader_path=trader_path,
                    day_data=profiled_day_data,
                    fill_model=model,
                    limits=config.limits,
                    limit_breach_behavior=config.limit_breach_behavior,
                )
                summary_payload = write_daily_outputs(result_dir, result, label=profile.name)
                total_pnl = float(summary_payload["summary"]["portfolio"].get("total_pnl", 0.0))
                per_day.append({"day": day, "total_pnl": total_pnl, "product_pnl": summary_payload["summary"]["products"]})
                daily_table.append({"profile": profile.name, "fill_model": model.value, "day": day, "total_pnl": total_pnl})
                model_totals[profile.name][model.value] += total_pnl
            model_payloads[f"{profile.name}:{model.value}"] = {
                "profile": profile.name,
                "profile_description": profile.description,
                "days": per_day,
                "total_pnl": model_totals[profile.name][model.value],
            }

    old_comparison = compare_against_old_backtester(
        trader_path=trader_path,
        round_num=config.round_num,
        days=days,
        data_dir=data_dir,
        old_backtester_tmp_root=config.old_backtester_tmp_root,
        match_mode=args.old_match_mode,
    )

    official_comparison = None
    simulator_actual = None
    official_actual = None
    calibration_simulator_actual = None
    calibration_official_actual = None

    if args.simulator_log:
        simulator_day = load_hidden_day_from_official_log(Path(args.simulator_log).expanduser().resolve(), round_num=config.round_num)
        simulator_actual = summarize_path_result(
            trader_path=trader_path,
            day_data=simulator_day,
            fill_model=FillModel(args.official_fill_model),
            limits=config.limits,
            limit_breach_behavior=config.limit_breach_behavior,
            result_dir=result_dir,
            label="simulator_actual",
        )

    if args.official_json and args.official_log:
        official_fill_model = FillModel(args.official_fill_model)
        official_comparison = build_official_comparison(
            trader_path=trader_path,
            fill_model=official_fill_model,
            limits=config.limits,
            limit_breach_behavior=config.limit_breach_behavior,
            round_num=config.round_num,
            public_days=config.default_days,
            data_dir=data_dir,
            official_json_path=Path(args.official_json).expanduser().resolve(),
            official_log_path=Path(args.official_log).expanduser().resolve(),
            result_dir=result_dir,
        )
        official_day = load_hidden_day_from_official_log(Path(args.official_log).expanduser().resolve(), round_num=config.round_num)
        official_actual = summarize_path_result(
            trader_path=trader_path,
            day_data=official_day,
            fill_model=official_fill_model,
            limits=config.limits,
            limit_breach_behavior=config.limit_breach_behavior,
            result_dir=result_dir,
            label="official_actual",
        )

    if args.calibration_simulator_log:
        calibration_day = load_hidden_day_from_official_log(
            Path(args.calibration_simulator_log).expanduser().resolve(),
            round_num=args.calibration_round or config.round_num,
        )
        calibration_simulator_actual = summarize_path_result(
            trader_path=trader_path,
            day_data=calibration_day,
            fill_model=FillModel(args.official_fill_model),
            limits=config.limits,
            limit_breach_behavior=config.limit_breach_behavior,
            result_dir=result_dir,
            label="calibration_simulator",
        )

    if args.calibration_official_log:
        calibration_day = load_hidden_day_from_official_log(
            Path(args.calibration_official_log).expanduser().resolve(),
            round_num=args.calibration_round or config.round_num,
        )
        calibration_official_actual = summarize_path_result(
            trader_path=trader_path,
            day_data=calibration_day,
            fill_model=FillModel(args.official_fill_model),
            limits=config.limits,
            limit_breach_behavior=config.limit_breach_behavior,
            result_dir=result_dir,
            label="calibration_official",
        )

    official_like_estimate = build_official_like_estimate(
        simulator_actual=simulator_actual,
        official_actual=official_actual,
        calibration_simulator_actual=calibration_simulator_actual,
        calibration_official_actual=calibration_official_actual,
    )

    payload = {
        "trader": str(trader_path),
        "round": config.round_num,
        "data_dir": str(data_dir),
        "days": list(days),
        "profiles": [{"name": profile.name, "description": profile.description, "max_timestamp": profile.max_timestamp} for profile in profiles],
        "daily_table": daily_table,
        "model_totals": {profile: dict(sorted(totals.items())) for profile, totals in sorted(model_totals.items())},
        "old_backtester_comparison": old_comparison,
        "official_comparison": official_comparison,
        "path_replays": {
            "simulator_actual": simulator_actual,
            "official_actual": official_actual,
            "calibration_simulator_actual": calibration_simulator_actual,
            "calibration_official_actual": calibration_official_actual,
        },
        "official_like_estimate": official_like_estimate,
        "diagnosis": {
            "observed_issues": [
                "The legacy backtester can consume same-timestamp market trades after the trader has already seen them, creating lookahead risk for flow-driven logic.",
                "The legacy risk layer can cancel an entire product book instead of clipping incrementally, which distorts both pathwise inventory and fill opportunity.",
                "The legacy matching model substitutes market trades as direct passive liquidity at our quote price, which is optimistic under queue competition.",
                "Strategies that infer round-specific state from traderData or timestamp resets are especially fragile unless the replay harness models those transitions explicitly.",
            ],
            "default_recommendation": "Use the queue_risk model as the research baseline, keep optimistic as an upper bound, and treat official hidden-day comparisons as the primary calibration target.",
        },
        "market_counterparties": summarize_counterparties(combined_public_trades) if config.round_num == 4 else None,
        "model_results": model_payloads,
        "profile_estimates": build_profile_estimates(model_payloads),
    }
    write_json(result_dir / "comparison_report.json", payload)
    write_report(result_dir / "comparison_report.html", payload)
    with (result_dir / "daily_pnl_table.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["profile", "fill_model", "day", "total_pnl"])
        writer.writeheader()
        writer.writerows(daily_table)
    print(json.dumps({"results_dir": str(result_dir), "comparison_report": str(result_dir / "comparison_report.json")}, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Competition-grade IMC backtester")
    parser.add_argument("trader", help="Path to trader python file")
    parser.add_argument("--round", type=int, default=4, help="Competition round number")
    parser.add_argument("--data-dir", help="Override data directory")
    parser.add_argument("--days", help="Comma-separated public days to replay")
    parser.add_argument("--results-dir", help="Override results directory")
    parser.add_argument(
        "--fill-models",
        default="optimistic,conservative,midpoint,queue_risk",
        help="Comma-separated fill models",
    )
    parser.add_argument(
        "--profiles",
        default="simulator,official",
        help="Comma-separated evaluation profiles: simulator, official",
    )
    parser.add_argument("--old-match-mode", default="worse", choices=["all", "worse", "none"])
    parser.add_argument("--official-json", help="Official submission summary json for hidden-day comparison")
    parser.add_argument("--official-log", help="Official submission log json containing activitiesLog and tradeHistory")
    parser.add_argument("--simulator-log", help="Observed simulator log for the shorter pre-results style path")
    parser.add_argument("--calibration-simulator-log", help="Historical simulator log used to calibrate simulator-to-official extrapolation")
    parser.add_argument("--calibration-official-log", help="Historical final official log used to calibrate simulator-to-official extrapolation")
    parser.add_argument("--calibration-round", type=int, help="Round number for the calibration logs if different from --round")
    parser.add_argument(
        "--official-fill-model",
        default="queue_risk",
        choices=[model.value for model in FillModel],
        help="Fill model used for the official hidden-day calibration run",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    run_suite(args)


if __name__ == "__main__":
    main()
