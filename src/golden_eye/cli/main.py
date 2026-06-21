"""
Golden Eye CLI: the interactive entry point.

Flow:
  1. Load price data (real CSV, or synthetic for pipeline testing)
  2. Run walk-forward validation (the honesty check)
  3. Scan the current pattern and report its outcome distribution
  4. Let the user interactively simulate a dollar position against it

Usage:
    python -m golden_eye.cli.main
    python -m golden_eye.cli.main --csv data/raw/mydata.csv
    python -m golden_eye.cli.main --csv data/raw/mydata.csv --window 30 --horizon 15 --k 75
"""

from __future__ import annotations

import argparse
import sys

import yaml

from golden_eye.ingestion.loaders import generate_synthetic_data, load_price_csv
from golden_eye.patterns.scanner import scan_current_pattern
from golden_eye.simulation.position import simulate_position
from golden_eye.validation.walk_forward import summarize_validation, walk_forward_validate
from golden_eye.storage.database import (
    DEFAULT_DB_PATH,
    get_scan_history,
    log_scan,
    save_price_history,
)
from golden_eye.cli.display import (
    print_pattern_reading,
    print_position_simulation,
    print_scan_history,
    print_validation_summary,
)


def load_config(path: str = "config/default.yaml") -> dict:
    try:
        with open(path) as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        # Fall back to sane defaults if config file isn't found
        return {
            "pattern": {"window_size": 20, "horizon": 10, "k_neighbors": 50},
            "validation": {"min_train_size": 300, "min_acceptable_accuracy": 0.53},
            "simulation": {"default_leverage": 1.0},
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Golden Eye pattern engine")
    parser.add_argument("--csv", type=str, default=None,
                         help="Path to OHLCV CSV. If omitted, uses synthetic demo data.")
    parser.add_argument("--config", type=str, default="config/default.yaml")
    parser.add_argument("--window", type=int, default=None, help="Override window_size")
    parser.add_argument("--horizon", type=int, default=None, help="Override horizon")
    parser.add_argument("--k", type=int, default=None, help="Override k_neighbors")
    parser.add_argument("--skip-validation", action="store_true",
                         help="Skip walk-forward validation (faster, less honest)")
    parser.add_argument("--db", type=str, default=DEFAULT_DB_PATH,
                         help="Path to the SQLite database file")
    parser.add_argument("--no-save", action="store_true",
                         help="Don't save loaded price data or log this scan to the database")
    parser.add_argument("--history", action="store_true",
                         help="Show past scan history for this asset and exit (no new scan)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)

    window = args.window or cfg["pattern"]["window_size"]
    horizon = args.horizon or cfg["pattern"]["horizon"]
    k = args.k or cfg["pattern"]["k_neighbors"]
    min_train_size = cfg["validation"]["min_train_size"]
    min_acceptable_accuracy = cfg["validation"]["min_acceptable_accuracy"]
    asset_name = args.csv if args.csv else "SYNTHETIC-DEMO"

    if args.history:
        history = get_scan_history(asset=None if args.csv is None else asset_name, db_path=args.db)
        print_scan_history(history)
        return

    if args.csv:
        print(f"Loading real data from {args.csv}...")
        df = load_price_csv(args.csv)
    else:
        print("No CSV provided -- using SYNTHETIC demo data.")
        print("(Proves the pipeline runs. Does NOT prove any real market edge.)\n")
        df = generate_synthetic_data()

    print(f"Loaded {len(df)} candles, {df['date'].min().date()} to {df['date'].max().date()}")
    print(f"Params: window={window}, horizon={horizon}, k={k}\n")

    if not args.no_save:
        n_saved = save_price_history(df, asset=asset_name, db_path=args.db)
        print(f"Saved {n_saved} candles to database ({args.db})\n")

    validation_accuracy = None
    validation_verdict = None
    if not args.skip_validation:
        print("Running walk-forward validation (no lookahead allowed)...\n")
        val_results = walk_forward_validate(
            df, window_size=window, horizon=horizon, k=k, min_train_size=min_train_size
        )
        summary = summarize_validation(val_results, min_acceptable_accuracy)
        print_validation_summary(summary)
        validation_accuracy = summary["accuracy"]
        validation_verdict = summary["verdict"]

    reading = scan_current_pattern(df, window_size=window, horizon=horizon, k=k)
    print_pattern_reading(reading, asset_name=asset_name)

    print("Simulate a position against this pattern's historical outcomes.\n")
    last_sim = None
    while True:
        try:
            user_input = input("Enter a dollar amount to simulate (or 'q' to quit): ").strip()
        except EOFError:
            break

        if user_input.lower() in ("q", "quit", "exit"):
            break

        try:
            amount = float(user_input.replace("$", ""))
        except ValueError:
            print("Please enter a number, like 20 or 20.50\n")
            continue

        last_sim = simulate_position(reading, dollar_amount=amount,
                                       leverage=cfg["simulation"]["default_leverage"])
        print_position_simulation(last_sim)

    if not args.no_save:
        row_id = log_scan(
            asset=asset_name, window_size=window, horizon=horizon, k_neighbors=k,
            reading=reading, validation_accuracy=validation_accuracy,
            validation_verdict=validation_verdict, simulation=last_sim,
            db_path=args.db,
        )
        print(f"Scan logged to database (id={row_id}). View history with --history\n")


if __name__ == "__main__":
    sys.exit(main())
