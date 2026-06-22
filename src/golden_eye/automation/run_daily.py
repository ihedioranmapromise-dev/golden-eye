"""
Run the daily honesty-gated check from the command line.

Usage:
    python -m golden_eye.automation.run_daily
    python -m golden_eye.automation.run_daily --symbols BTCUSDT ETHUSDT
    python -m golden_eye.automation.run_daily --min-accuracy 0.6
    python -m golden_eye.automation.run_daily --config config/automation.yaml

Reads defaults from config/automation.yaml (symbols, sweep, threshold) so
you can edit what gets checked without touching code. Any CLI flag
overrides the config file for that run.

By default this sweeps several (window, horizon, k) configs per symbol
since there's no single "correct" pattern length, and checking a few
honestly is better than picking one arbitrarily. Use --single-config to
check just one.

Intended to be triggered by a scheduler (cron, GitHub Actions, Render
cron job) once a day. Exits 0 always (a "no signal" day is not a
failure) -- check the printed output or query the database for results.
"""

from __future__ import annotations

import argparse
import sys

import yaml

from golden_eye.automation.daily_job import (
    DEFAULT_CONFIG_SWEEP,
    DEFAULT_MIN_ACCURACY,
    run_daily_check_multi,
)
from golden_eye.storage.database import DEFAULT_DB_PATH

DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT"]
DEFAULT_AUTOMATION_CONFIG_PATH = "config/automation.yaml"


def load_automation_config(path: str) -> dict:
    try:
        with open(path) as f:
            cfg = yaml.safe_load(f) or {}
    except FileNotFoundError:
        cfg = {}

    return {
        "symbols": cfg.get("symbols", DEFAULT_SYMBOLS),
        "min_accuracy": cfg.get("min_accuracy", DEFAULT_MIN_ACCURACY),
        "interval": cfg.get("interval", "1d"),
        "candle_limit": cfg.get("candle_limit", 500),
        "config_sweep": [tuple(c) for c in cfg.get("config_sweep", DEFAULT_CONFIG_SWEEP)],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Golden Eye daily automated check")
    parser.add_argument("--config", type=str, default=DEFAULT_AUTOMATION_CONFIG_PATH,
                         help="Path to automation config YAML")
    parser.add_argument("--symbols", nargs="+", default=None,
                         help="Override symbols from config, e.g. BTCUSDT ETHUSDT SOLUSDT")
    parser.add_argument("--single-config", nargs=3, type=int, metavar=("WINDOW", "HORIZON", "K"),
                         help="Run just one (window, horizon, k) config instead of the sweep")
    parser.add_argument("--min-accuracy", type=float, default=None,
                         help="Override min accuracy required to fire a signal")
    parser.add_argument("--interval", type=str, default=None,
                         help="Override candle interval, e.g. 1d, 4h, 1h")
    parser.add_argument("--candle-limit", type=int, default=None)
    parser.add_argument("--db", type=str, default=DEFAULT_DB_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    file_cfg = load_automation_config(args.config)

    symbols = args.symbols or file_cfg["symbols"]
    min_accuracy = args.min_accuracy if args.min_accuracy is not None else file_cfg["min_accuracy"]
    interval = args.interval or file_cfg["interval"]
    candle_limit = args.candle_limit or file_cfg["candle_limit"]
    configs = [tuple(args.single_config)] if args.single_config else file_cfg["config_sweep"]

    print(f"Running daily check for: {', '.join(symbols)}")
    print(f"Configs swept: {configs}")
    print(f"Signal threshold: {min_accuracy * 100:.0f}% walk-forward accuracy\n")

    results = run_daily_check_multi(
        symbols, configs=configs, min_accuracy=min_accuracy,
        interval=interval, candle_limit=candle_limit, db_path=args.db,
    )

    any_signal_overall = False
    for r in results:
        print(f"{'=' * 64}")
        print(f"  {r.symbol}  ({r.timestamp})")
        print(f"{'=' * 64}")

        if not r.fetched_ok:
            print(f"  FETCH FAILED: {r.error}\n")
            continue

        print(f"  Candles loaded: {r.n_candles}\n")
        print(f"  {'window':>7} {'horizon':>8} {'k':>5}   {'accuracy':>9}   verdict")
        print(f"  {'-'*7} {'-'*8} {'-'*5}   {'-'*9}   {'-'*16}")

        for c in r.config_results:
            acc_str = f"{c.validation_accuracy * 100:.1f}%" if c.validation_accuracy is not None else "n/a"
            flag = "  <-- SIGNAL" if c.signal_fired else ""
            print(f"  {c.window_size:>7} {c.horizon:>8} {c.k_neighbors:>5}   {acc_str:>9}   {c.validation_verdict}{flag}")

        if r.any_signal:
            any_signal_overall = True
            print()
            for c in r.config_results:
                if c.signal_fired:
                    rs = c.reading_summary
                    print(f"  *** SIGNAL at w={c.window_size} h={c.horizon} k={c.k_neighbors} ***")
                    print(f"      Probability up:  {rs['probability_up'] * 100:.1f}%")
                    print(f"      Expected move:   {rs['expected_move_pct']:+.2f}%")
                    print(f"      Range:           [{rs['worst_case_pct']:+.2f}%, {rs['best_case_pct']:+.2f}%]")
                    print(f"      Sample size:     {rs['sample_size']}")
        else:
            best = r.best_accuracy
            best_str = f"{best * 100:.1f}%" if best is not None else "n/a"
            print(f"\n  No config cleared the bar today. Best accuracy seen: {best_str}")
        print()

    if not any_signal_overall:
        print("No symbol/config cleared the signal threshold today. This is expected on")
        print("most days -- silence here means the system is being honest, not broken.")

    sys.exit(0)  # a no-signal day is not a failure


if __name__ == "__main__":
    main()
