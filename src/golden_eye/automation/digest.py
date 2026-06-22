"""
Weekly digest: condenses the past N days of logged scans into one
readable summary, instead of having to scroll through every daily row.

This does not call any external API -- it only reads what's already in
scan_log (populated by run_daily_check / the daily job), so it's safe
to run anytime, as often as you like, with no rate-limit concerns.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import pandas as pd

from golden_eye.storage.database import DEFAULT_DB_PATH, get_scan_history


@dataclass
class SymbolDigest:
    symbol: str
    n_checks: int
    n_signals: int
    avg_accuracy: float | None
    best_accuracy: float | None
    worst_accuracy: float | None
    signal_days: list[str] = field(default_factory=list)


def build_weekly_digest(
    symbols: list[str] | None = None,
    days: int = 7,
    db_path: str = DEFAULT_DB_PATH,
) -> list[SymbolDigest]:
    """
    Summarize scan_log entries from the last `days` days, grouped by
    asset. If `symbols` is None, summarizes every asset found in the log.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    all_history = get_scan_history(asset=None, limit=10_000, db_path=db_path)
    if len(all_history) == 0:
        return []

    all_history["timestamp"] = pd.to_datetime(all_history["timestamp"])
    recent = all_history[all_history["timestamp"] >= cutoff]

    target_symbols = symbols or sorted(recent["asset"].unique())
    digests = []

    for symbol in target_symbols:
        rows = recent[recent["asset"] == symbol]
        if len(rows) == 0:
            digests.append(SymbolDigest(
                symbol=symbol, n_checks=0, n_signals=0,
                avg_accuracy=None, best_accuracy=None, worst_accuracy=None,
            ))
            continue

        # Note: must be a CASE-SENSITIVE check for the literal "SIGNAL" tag.
        # daily_job.py deliberately writes uppercase "SIGNAL" for real
        # signals and lowercase "no signal" otherwise -- a case-insensitive
        # search would match "no signal" too (it contains the substring
        # "signal"), silently overcounting every checked day as a signal.
        signal_rows = rows[rows["notes"].fillna("").str.contains("SIGNAL", case=True, regex=False)]
        accuracies = rows["validation_accuracy"].dropna()

        digests.append(SymbolDigest(
            symbol=symbol,
            n_checks=len(rows),
            n_signals=len(signal_rows),
            avg_accuracy=float(accuracies.mean()) if len(accuracies) else None,
            best_accuracy=float(accuracies.max()) if len(accuracies) else None,
            worst_accuracy=float(accuracies.min()) if len(accuracies) else None,
            signal_days=sorted(signal_rows["timestamp"].dt.strftime("%Y-%m-%d").unique().tolist()),
        ))

    return digests


def format_digest_text(digests: list[SymbolDigest], days: int = 7) -> str:
    """Render a list of SymbolDigest as a readable text block."""
    if not digests:
        return f"No scan history found in the last {days} days."

    lines = [f"Weekly digest -- last {days} days", "=" * 50]
    for d in digests:
        lines.append(f"\n{d.symbol}")
        lines.append(f"  Checks run:      {d.n_checks}")
        lines.append(f"  Signals fired:   {d.n_signals}")
        if d.avg_accuracy is not None:
            lines.append(f"  Accuracy range:  {d.worst_accuracy*100:.1f}% - {d.best_accuracy*100:.1f}% "
                          f"(avg {d.avg_accuracy*100:.1f}%)")
        else:
            lines.append("  Accuracy range:  n/a (no validated checks logged)")
        if d.signal_days:
            lines.append(f"  Signal days:     {', '.join(d.signal_days)}")
    return "\n".join(lines)
