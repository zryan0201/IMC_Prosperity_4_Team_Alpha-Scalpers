from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from prosperitybt.models import TradeMatchingMode
from scripts.run_round1_robustness import run_round1_robustness_bundle

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_BY_ROUND = {
    1: "configs/prosperity4.round1.json",
    3: "configs/prosperity4.round3.json",
}


def round_label(round_num: int) -> str:
    return f"Round {round_num}"


def default_config_relpath(round_num: int) -> str:
    return DEFAULT_CONFIG_BY_ROUND.get(round_num, f"configs/prosperity4.round{round_num}.json")


def round_data_dir_variants(round_num: int) -> list[str]:
    variants = [
        f"ROUND_{round_num}_Data",
        f"Round_{round_num}_Data",
        f"ROUND{round_num} Data Set",
        f"ROUND{round_num}_Data",
    ]
    if round_num == 1:
        variants.insert(0, "ROUND1 Data Set")
    return variants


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


def candidate_data_roots(round_num: int = 1) -> list[Path]:
    cwd = Path.cwd()
    repo_candidates = [ROOT / "data" / f"local_round{round_num}", ROOT / "data" / f"round{round_num}"]
    repo_candidates += [ROOT.parent / f"ROUND_{round_num}" / "Data", ROOT.parent / f"ROUND_{round_num}" / f"ROUND_{round_num}_Data"]
    desktop_candidates: list[Path] = []
    for variant in round_data_dir_variants(round_num):
        desktop_candidates.extend(
            [
                ROOT.parent / f"ROUND_{round_num}" / variant,
                cwd / f"ROUND_{round_num}" / variant,
            ]
        )
    return unique_paths(
        repo_candidates
        + desktop_candidates
        + [cwd / "data" / f"local_round{round_num}", cwd / "data" / f"round{round_num}"]
    )


def candidate_strategy_paths(round_num: int = 1) -> list[Path]:
    cwd = Path.cwd()
    repo_candidates = [
        ROOT / "strategies" / f"round{round_num}_two_products.py",
        ROOT / "strategies" / f"round{round_num}_trader.py",
        ROOT / "strategies" / f"round{round_num}.py",
    ]
    desktop_candidates = [
        ROOT.parent / f"Round {round_num}" / "trader.py",
        ROOT.parent / f"Round {round_num}" / "trader_v1.py",
        ROOT.parent / f"Round {round_num}" / f"trader_round{round_num}.py",
        ROOT.parent / f"Round {round_num}" / f"round{round_num}_trader.py",
        ROOT.parent / f"Round {round_num}" / f"r{round_num}_trader.py",
        ROOT.parent / f"Round {round_num}" / f"r{round_num}_trader_v1.py",
        cwd / f"Round {round_num}" / "trader.py",
        cwd / f"Round {round_num}" / "trader_v1.py",
        cwd / f"Round {round_num}" / f"trader_round{round_num}.py",
        cwd / f"Round {round_num}" / f"round{round_num}_trader.py",
        cwd / f"Round {round_num}" / f"r{round_num}_trader.py",
        cwd / f"Round {round_num}" / f"r{round_num}_trader_v1.py",
    ]

    if round_num == 1:
        repo_candidates.insert(0, ROOT / "strategies" / "round1_two_products.py")
        desktop_candidates.insert(0, ROOT.parent / "Round 1" / "trader_round1_two_products.py")
        desktop_candidates.append(cwd / "Round 1" / "trader_round1_two_products.py")

    return unique_paths(
        repo_candidates
        + desktop_candidates
        + [cwd / "strategies" / f"round{round_num}_two_products.py", cwd / "strategies" / f"round{round_num}_trader.py"]
    )


def default_data_root(round_num: int = 1) -> Path | None:
    for candidate in candidate_data_roots(round_num):
        if candidate.is_dir():
            return candidate.resolve()
    return None


def resolve_output_dir(raw_out: str | None, round_num: int = 1) -> Path | None:
    if raw_out is None:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return Path.cwd() / "results" / f"{timestamp}_prosperity4mcbt_round{round_num}"

    out_path = Path(raw_out).expanduser()
    if out_path.suffix.lower() == ".json":
        return out_path.parent
    return out_path


def default_strategy_path(round_num: int = 1) -> Path | None:
    for candidate in candidate_strategy_paths(round_num):
        if candidate.is_file():
            return candidate.resolve()
    return None


def resolve_strategy_path(raw_strategy: str | None, round_num: int = 1) -> Path:
    if raw_strategy:
        strategy_path = Path(raw_strategy).expanduser().resolve()
        if strategy_path.is_file():
            return strategy_path
        raise SystemExit(f"Strategy file not found: {strategy_path}")

    strategy_path = default_strategy_path(round_num)
    if strategy_path is not None:
        return strategy_path

    looked_at = "\n".join(f"  - {path}" for path in candidate_strategy_paths(round_num))
    raise SystemExit(
        f"Could not infer a {round_label(round_num)} trader file. Pass the strategy path explicitly.\n"
        f"Looked at:\n{looked_at}"
    )


def resolve_data_root(raw_data: str | None, round_num: int = 1) -> Path:
    if raw_data:
        data_root = Path(raw_data).expanduser().resolve()
        if data_root.is_dir():
            return data_root
        raise SystemExit(f"{round_label(round_num)} data directory not found: {data_root}")

    data_root = default_data_root(round_num)
    if data_root is not None:
        return data_root

    looked_at = "\n".join(f"  - {path}" for path in candidate_data_roots(round_num))
    raise SystemExit(
        f"Could not infer a {round_label(round_num)} data directory. Pass --data explicitly.\n"
        f"Looked at:\n{looked_at}"
    )


def resolve_config_path(raw_config: str | None, round_num: int = 1) -> Path:
    if raw_config is None:
        config_path = ROOT / default_config_relpath(round_num)
        if config_path.is_file():
            return config_path.resolve()
        raise SystemExit(f"Default {round_label(round_num)} config not found: {config_path}")

    config_input = Path(raw_config).expanduser()
    if config_input.is_absolute():
        config_path = config_input
    else:
        cwd_candidate = (Path.cwd() / config_input).resolve()
        repo_candidate = (ROOT / config_input).resolve()
        if cwd_candidate.is_file():
            config_path = cwd_candidate
        elif repo_candidate.is_file():
            config_path = repo_candidate
        else:
            config_path = cwd_candidate

    if config_path.is_file():
        return config_path
    raise SystemExit(f"{round_label(round_num)} config not found: {config_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prosperity Monte Carlo / robustness backtester for local round data."
    )
    parser.add_argument("strategy", nargs="?", help="Path to your trader .py file")
    parser.add_argument("--round", type=int, default=1, help="Round number to perturb/backtest (default: 1)")
    parser.add_argument("--data", help="Path to round CSV directory")
    parser.add_argument("--config", help="Path to round config JSON")
    parser.add_argument("--out", help="Path to dashboard.json or to an output directory")
    parser.add_argument("--vis", action="store_true", help="Open the generated dashboard.html when done")
    parser.add_argument("--quick", action="store_true", help="Use quick/default preset (100 sessions, 10 sample sessions)")
    parser.add_argument("--heavy", action="store_true", help="Use heavy preset (1000 sessions, 100 sample sessions)")
    parser.add_argument("--sessions", type=int, help="Override number of sessions")
    parser.add_argument("--sample-sessions", type=int, help="Override number of saved sample sessions")
    parser.add_argument("--seed", type=int, default=20260414)
    parser.add_argument("--price-sigma", type=float, default=1.25)
    parser.add_argument("--volume-noise", type=float, default=0.18)
    parser.add_argument("--match-trades", choices=["all", "worse", "none"], default="all")
    args = parser.parse_args()

    if args.quick and args.heavy:
        raise SystemExit("Use at most one of --quick or --heavy")

    sessions = 1000 if args.heavy else 100
    sample_sessions = 100 if args.heavy else 10
    if args.sessions is not None:
        sessions = args.sessions
    if args.sample_sessions is not None:
        sample_sessions = args.sample_sessions

    strategy_path = resolve_strategy_path(args.strategy, args.round)
    data_root = resolve_data_root(args.data, args.round)
    config_path = resolve_config_path(args.config, args.round)
    output_dir = resolve_output_dir(args.out, args.round)

    print(f"Strategy: {strategy_path}")
    print(f"Data: {data_root}")
    print(f"Config: {config_path}")

    output_dir = run_round1_robustness_bundle(
        strategy_path=strategy_path,
        data_root=data_root,
        config_path=config_path,
        round_num=args.round,
        sessions_count=sessions,
        sample_sessions_count=sample_sessions,
        seed=args.seed,
        price_sigma=args.price_sigma,
        volume_noise=args.volume_noise,
        output_dir=output_dir,
        title=f"{round_label(args.round)} Monte Carlo Dashboard",
        open_dashboard=args.vis,
        print_progress=True,
        trade_matching_mode=TradeMatchingMode(args.match_trades),
    )

    dashboard_path = output_dir / "dashboard.json"
    print(f"Saved Monte Carlo dashboard to {dashboard_path}")


if __name__ == "__main__":
    main()
