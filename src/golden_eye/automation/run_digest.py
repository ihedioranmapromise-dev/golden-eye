"""
Print a weekly digest of scan history.

Usage:
    python -m golden_eye.automation.run_digest
    python -m golden_eye.automation.run_digest --days 14
    python -m golden_eye.automation.run_digest --symbols BTCUSDT
"""

from __future__ import annotations

import argparse

from golden_eye.automation.digest import build_weekly_digest, format_digest_text
from golden_eye.storage.database import DEFAULT_DB_PATH


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Golden Eye weekly digest")
    parser.add_argument("--symbols", nargs="+", default=None)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--db", type=str, default=DEFAULT_DB_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    digests = build_weekly_digest(symbols=args.symbols, days=args.days, db_path=args.db)
    print(format_digest_text(digests, days=args.days))


if __name__ == "__main__":
    main()
