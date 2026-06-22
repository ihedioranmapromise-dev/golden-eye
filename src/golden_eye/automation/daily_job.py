"""
Daily job: the automated, honesty-gated version of a manual scan.

For each configured symbol:
  1. Fetch fresh candles from Binance (public data, no account needed)
  2. Cache them in the price_history table
  3. Run walk-forward validation across one or more parameter configs
     (window/horizon/k combinations)
  4. ONLY IF a config's validation clears `min_accuracy` -> run the live
     pattern scan for that config and log it as a flagged signal
  5. ALWAYS log every config checked (signal or not), so silence never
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

# A small, sensible default sweep. Each tuple is (window_size, horizon, k).
# Different horizons answer different questions ("what happens in the next
# day" vs "next two weeks") and different windows capture different pattern
# lengths -- there's no single "correct" combo, so we check a few and let
# the data say which (if any) holds up.
DEFAULT_CONFIG_SWEEP = [
    (10, 5, 30),
    (20, 10, 50),
    (30, 15, 50),
    (50, 20, 75),
]


@dataclass
class ConfigResult:
    window_size: int
    horizon: int
    k_neighbors: int
    validation_accuracy: float | None
    validation_verdict: str | None
    signal_fired: bool
    reading_summary: dict = field(default_factory=dict)


@dataclass
class DailyResult:
    symbol: str
    timestamp: str
    fetched_ok: bool
    error: str | None = None
    n_candles: int = 0
    config_results: list[ConfigResult] = field(default_factory=list)

    @property
    def any_signal(self) -> bool:
        return any(c.signal_fired for c in self.config_results)

    @property
    def best_accuracy(self) -> float | None:
        accuracies = [c.validation_accuracy for c in self.config_results if c.validation_accuracy is not None]
        return max(accuracies) if accuracies else None


def _run_single_config(
    df: pd.DataFrame, symbol: str, window_size: int, horizon: int, k_neighbors: int,
    min_accuracy: float, db_path: str,
) -> ConfigResult:
    """Run walk-forward validation + scan for one config, log it, return the result."""
    min_train_size = min(300, max(50, len(df) // 3))
    if len(df) < window_size + horizon + min_train_size:
        return ConfigResult(
            window_size=window_size, horizon=horizon, k_neighbors=k_neighbors,
            validation_accuracy=None, validation_verdict="INSUFFICIENT_DATA", signal_fired=False,
        )

    val_results = walk_forward_validate(
        df, window_size=window_size, horizon=horizon, k=k_neighbors, min_train_size=min_train_size
    )
    summary = summarize_validation(val_results, min_acceptable_accuracy=min_accuracy)
    edge_confirmed = summary["accuracy"] is not None and summary["accuracy"] >= min_accuracy

    reading = scan_current_pattern(df, window_size=window_size, horizon=horizon, k=k_neighbors)
    log_scan(
        asset=symbol, window_size=window_size, horizon=horizon, k_neighbors=k_neighbors,
        reading=reading, validation_accuracy=summary["accuracy"], validation_verdict=summary["verdict"],
        db_path=db_path,
        notes=f"daily_job: {'SIGNAL' if edge_confirmed else 'no signal'} "
              f"(w={window_size} h={horizon} k={k_neighbors})",
    )

    result = ConfigResult(
        window_size=window_size, horizon=horizon, k_neighbors=k_neighbors,
        validation_accuracy=summary["accuracy"], validation_verdict=summary["verdict"],
        signal_fired=edge_confirmed,
    )
    if edge_confirmed:
        result.reading_summary = {
            "probability_up": reading.probability_up,
            "expected_move_pct": reading.expected_move_pct,
            "worst_case_pct": reading.worst_case_pct,
            "best_case_pct": reading.best_case_pct,
            "sample_size": reading.confidence_sample_size,
        }
    return result


def run_daily_check(
    symbol: str,
    configs: list[tuple[int, int, int]] | None = None,
    min_accuracy: float = DEFAULT_MIN_ACCURACY,
    interval: str = "1d",
    candle_limit: int = 500,
    db_path: str = "data/golden_eye.db",
) -> DailyResult:
    """
    Run the full daily check for a single symbol across one or more
    (window, horizon, k) configs. Fetches data once, reuses it for every
    config in the sweep. Always returns a DailyResult -- check
    `any_signal` to see if any config cleared the bar.
    """
    configs = configs or DEFAULT_CONFIG_SWEEP
    init_db(db_path)
    timestamp = datetime.now(timezone.utc).isoformat()

    df, error = fetch_klines_safe(symbol, interval=interval, limit=candle_limit)
    if error or df is None or len(df) == 0:
        return DailyResult(symbol=symbol, timestamp=timestamp, fetched_ok=False, error=error or "No data returned")

    save_price_history(df, asset=symbol, db_path=db_path)

    config_results = [
        _run_single_config(df, symbol, w, h, k, min_accuracy, db_path)
        for (w, h, k) in configs
    ]

    return DailyResult(
        symbol=symbol, timestamp=timestamp, fetched_ok=True,
        n_candles=len(df), config_results=config_results,
    )


def run_daily_check_multi(symbols: list[str], **kwargs) -> list[DailyResult]:
    """Run run_daily_check for multiple symbols, collecting all results."""
    return [run_daily_check(symbol, **kwargs) for symbol in symbols]
