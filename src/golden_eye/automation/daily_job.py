"""
Daily job: the automated, honesty-gated version of a manual scan.

For each configured symbol:
  1. Fetch fresh candles from Binance (public data, no account needed)
  2. Cache them in the price_history table
  3. Run walk-forward validation
  4. ONLY IF validation clears `min_accuracy` -> run the live pattern scan
     and log it as a flagged signal
  5. ALWAYS log that the check ran (signal or not), so silence never
     looks like "nothing happened" -- it looks like "checked, no edge today"

This module deliberately does NOT send a signal just because a day has
passed. If the pattern-matching shows no real edge on a given day, the
correct and honest output is silence (well, a logged "no signal" row,
not a notification) -- never a fabricated confident call.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from golden_eye.automation.binance_client import fetch_klines_safe
from golden_eye.patterns.scanner import scan_current_pattern
from golden_eye.storage.database import init_db, log_scan, save_price_history
from golden_eye.validation.walk_forward import summarize_validation, walk_forward_validate

DEFAULT_MIN_ACCURACY = 0.55  # stricter than the engine-wide default (0.53) --
# daily automated signals warrant a higher bar than a one-off manual check


@dataclass
class DailyResult:
    symbol: str
    timestamp: str
    fetched_ok: bool
    error: str | None = None
    n_candles: int = 0
    validation_accuracy: float | None = None
    validation_verdict: str | None = None
    signal_fired: bool = False
    reading_summary: dict = field(default_factory=dict)


def run_daily_check(
    symbol: str,
    window_size: int = 20,
    horizon: int = 10,
    k_neighbors: int = 50,
    min_accuracy: float = DEFAULT_MIN_ACCURACY,
    interval: str = "1d",
    candle_limit: int = 500,
    db_path: str = "data/golden_eye.db",
) -> DailyResult:
    """
    Run one full daily check for a single symbol. Always returns a
    DailyResult describing what happened, whether or not a signal fired.
    """
    init_db(db_path)
    timestamp = datetime.now(timezone.utc).isoformat()

    df, error = fetch_klines_safe(symbol, interval=interval, limit=candle_limit)
    if error or df is None or len(df) == 0:
        return DailyResult(symbol=symbol, timestamp=timestamp, fetched_ok=False, error=error or "No data returned")

    save_price_history(df, asset=symbol, db_path=db_path)

    min_train_size = min(300, max(50, len(df) // 3))
    if len(df) < window_size + horizon + min_train_size:
        return DailyResult(
            symbol=symbol, timestamp=timestamp, fetched_ok=True, n_candles=len(df),
            error="Not enough history yet for a reliable validation run.",
        )

    val_results = walk_forward_validate(
        df, window_size=window_size, horizon=horizon, k=k_neighbors, min_train_size=min_train_size
    )
    summary = summarize_validation(val_results, min_acceptable_accuracy=min_accuracy)

    result = DailyResult(
        symbol=symbol, timestamp=timestamp, fetched_ok=True, n_candles=len(df),
        validation_accuracy=summary["accuracy"], validation_verdict=summary["verdict"],
    )

    edge_confirmed = summary["accuracy"] is not None and summary["accuracy"] >= min_accuracy
    if not edge_confirmed:
        # Log the check, but do NOT treat this as a signal.
        log_scan(
            asset=symbol, window_size=window_size, horizon=horizon, k_neighbors=k_neighbors,
            reading=scan_current_pattern(df, window_size=window_size, horizon=horizon, k=k_neighbors),
            validation_accuracy=summary["accuracy"], validation_verdict=summary["verdict"],
            db_path=db_path, notes="daily_job: no signal (below accuracy bar)",
        )
        return result

    # Edge confirmed by walk-forward validation -- this IS a signal day.
    reading = scan_current_pattern(df, window_size=window_size, horizon=horizon, k=k_neighbors)
    log_scan(
        asset=symbol, window_size=window_size, horizon=horizon, k_neighbors=k_neighbors,
        reading=reading, validation_accuracy=summary["accuracy"], validation_verdict=summary["verdict"],
        db_path=db_path, notes="daily_job: SIGNAL (cleared accuracy bar)",
    )

    result.signal_fired = True
    result.reading_summary = {
        "probability_up": reading.probability_up,
        "expected_move_pct": reading.expected_move_pct,
        "worst_case_pct": reading.worst_case_pct,
        "best_case_pct": reading.best_case_pct,
        "sample_size": reading.confidence_sample_size,
    }
    return result


def run_daily_check_multi(symbols: list[str], **kwargs) -> list[DailyResult]:
    """Run run_daily_check for multiple symbols, collecting all results."""
    return [run_daily_check(symbol, **kwargs) for symbol in symbols]
