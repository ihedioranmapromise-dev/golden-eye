"""
Run the daily honesty-gated check from the command line.

Usage:
    python -m golden_eye.automation.run_daily --symbols BTCUSDT ETHUSDT
    python -m golden_eye.automation.run_daily --symbols BTCUSDT --min-accuracy 0.6

Intended to be triggered by a scheduler (cron, GitHub Actions, Render
cron job) once a day. Exits 0 always (a "no signal" day is not a
failure) -- check the printed output or query the database for results.
"""

from __future__ import annotations

import argparse
import sys

from golden_eye.automation.daily_job import DEFAULT_MIN_ACCURACY, run_daily_check_multi
from golden_eye.storage.database import DEFAULT_DB_PATH


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Golden Eye daily automated check")
    parser.add_argument("--symbols", nargs="+", default=["BTCUSDT"],
                         help="Binance symbols to check, e.g. BTCUSDT ETHUSDT")
    parser.add_argument("--window", type=int, default=20)
    parser.add_argument("--horizon", type=int, default=10)
    parser.add_argument("--k", type=int, default=50)
    parser.add_argument("--min-accuracy", type=float, default=DEFAULT_MIN_ACCURACY,
                         help="Minimum walk-forward accuracy required to fire a signal")
    parser.add_argument("--interval", type=str, default="1d",
                         help="Binance candle interval, e.g. 1d, 4h, 1h")
    parser.add_argument("--candle-limit", type=int, default=500)
    parser.add_argument("--db", type=str, default=DEFAULT_DB_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print(f"Running daily check for: {', '.join(args.symbols)}")
    print(f"Signal threshold: {args.min_accuracy * 100:.0f}% walk-forward accuracy\n")

    results = run_daily_check_multi(
        args.symbols,
        window_size=args.window, horizon=args.horizon, k_neighbors=args.k,
        min_accuracy=args.min_accuracy, interval=args.interval,
        candle_limit=args.candle_limit, db_path=args.db,
    )

    any_signal = False
    for r in results:
        print(f"{'=' * 60}")
        print(f"  {r.symbol}  ({r.timestamp})")
        print(f"{'=' * 60}")

        if not r.fetched_ok:
            print(f"  FETCH FAILED: {r.error}\n")
            continue

        print(f"  Candles loaded:        {r.n_candles}")
        if r.validation_accuracy is not None:
            print(f"  Validation accuracy:   {r.validation_accuracy * 100:.1f}%")
            print(f"  Verdict:               {r.validation_verdict}")
        elif r.error:
            print(f"  {r.error}")

        if r.signal_fired:
            any_signal = True
            rs = r.reading_summary
            print(f"\n  *** SIGNAL FIRED ***")
            print(f"  Probability up:        {rs['probability_up'] * 100:.1f}%")
            print(f"  Expected move:         {rs['expected_move_pct']:+.2f}%")
            print(f"  Range:                 [{rs['worst_case_pct']:+.2f}%, {rs['best_case_pct']:+.2f}%]")
            print(f"  Sample size:           {rs['sample_size']}")
        else:
            print(f"\n  No signal today -- pattern accuracy did not clear the bar.")
        print()

    if not any_signal:
        print("No symbols cleared the signal threshold today. This is expected on")
        print("most days -- silence here means the system is being honest, not broken.")

    sys.exit(0)  # a no-signal day is not a failure


if __name__ == "__main__":
    main()
