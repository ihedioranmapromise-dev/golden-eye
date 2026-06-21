"""
SQLite storage layer for Golden Eye.

Two tables:
  - price_history: cached OHLCV candles per asset, so a CSV only needs
    to be imported once
  - scan_log: a permanent record of every pattern scan and (optionally)
    every simulated position, so you can review your own history later

This is intentionally plain SQLite (stdlib `sqlite3`, no ORM) -- the
data volumes here don't need anything heavier, and a single .db file is
easy to back up, inspect, or delete and start fresh.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

DEFAULT_DB_PATH = "data/golden_eye.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS price_history (
    asset       TEXT NOT NULL,
    date        TEXT NOT NULL,
    open        REAL NOT NULL,
    high        REAL NOT NULL,
    low         REAL NOT NULL,
    close       REAL NOT NULL,
    volume      REAL NOT NULL,
    PRIMARY KEY (asset, date)
);

CREATE TABLE IF NOT EXISTS scan_log (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp           TEXT NOT NULL,
    asset               TEXT NOT NULL,
    window_size         INTEGER NOT NULL,
    horizon             INTEGER NOT NULL,
    k_neighbors         INTEGER NOT NULL,
    sample_size         INTEGER NOT NULL,
    probability_up      REAL NOT NULL,
    expected_move_pct   REAL NOT NULL,
    median_move_pct     REAL NOT NULL,
    best_case_pct       REAL NOT NULL,
    worst_case_pct      REAL NOT NULL,
    validation_accuracy REAL,
    validation_verdict  TEXT,
    simulated_amount_usd      REAL,
    simulated_expected_value  REAL,
    simulated_best_case_usd   REAL,
    simulated_worst_case_usd  REAL,
    notes               TEXT
);

CREATE INDEX IF NOT EXISTS idx_price_history_asset ON price_history(asset);
CREATE INDEX IF NOT EXISTS idx_scan_log_asset ON scan_log(asset);
CREATE INDEX IF NOT EXISTS idx_scan_log_timestamp ON scan_log(timestamp);
"""


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Create the database file and tables if they don't already exist."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with _connect(db_path) as conn:
        conn.executescript(SCHEMA)


@contextmanager
def _connect(db_path: str = DEFAULT_DB_PATH):
    conn = sqlite3.connect(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# ----------------------------------------------------------------------
# price_history
# ----------------------------------------------------------------------

def save_price_history(df: pd.DataFrame, asset: str, db_path: str = DEFAULT_DB_PATH) -> int:
    """
    Save (or update) OHLCV rows for `asset`. Existing (asset, date) rows
    are overwritten -- safe to re-import the same CSV without duplicating.

    Returns the number of rows written.
    """
    init_db(db_path)
    rows = [
        (asset, str(row["date"].date()) if hasattr(row["date"], "date") else str(row["date"]),
         float(row["open"]), float(row["high"]), float(row["low"]),
         float(row["close"]), float(row["volume"]))
        for _, row in df.iterrows()
    ]
    with _connect(db_path) as conn:
        conn.executemany(
            """INSERT INTO price_history (asset, date, open, high, low, close, volume)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(asset, date) DO UPDATE SET
                 open=excluded.open, high=excluded.high, low=excluded.low,
                 close=excluded.close, volume=excluded.volume""",
            rows,
        )
    return len(rows)


def load_price_history(asset: str, db_path: str = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Load previously saved OHLCV history for `asset`, sorted by date."""
    init_db(db_path)
    with _connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT date, open, high, low, close, volume FROM price_history "
            "WHERE asset = ? ORDER BY date ASC",
            conn, params=(asset,),
        )
    df["date"] = pd.to_datetime(df["date"])
    return df


def list_assets(db_path: str = DEFAULT_DB_PATH) -> list[str]:
    """List all distinct assets currently saved in price_history."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cursor = conn.execute("SELECT DISTINCT asset FROM price_history ORDER BY asset")
        return [row[0] for row in cursor.fetchall()]


# ----------------------------------------------------------------------
# scan_log
# ----------------------------------------------------------------------

def log_scan(
    asset: str,
    window_size: int,
    horizon: int,
    k_neighbors: int,
    reading,  # PatternReading
    validation_accuracy: float | None = None,
    validation_verdict: str | None = None,
    simulation: dict | None = None,
    notes: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    """
    Record a pattern scan (and optionally its position simulation) to
    the permanent scan_log table. Returns the new row's id.
    """
    init_db(db_path)
    timestamp = datetime.now(timezone.utc).isoformat()

    sim_amount = sim_ev = sim_best = sim_worst = None
    if simulation:
        sim_amount = simulation.get("position_size_usd")
        sim_ev = simulation.get("expected_value_usd")
        sim_best = simulation.get("best_case_usd")
        sim_worst = simulation.get("worst_case_usd")

    with _connect(db_path) as conn:
        cursor = conn.execute(
            """INSERT INTO scan_log (
                timestamp, asset, window_size, horizon, k_neighbors,
                sample_size, probability_up, expected_move_pct,
                median_move_pct, best_case_pct, worst_case_pct,
                validation_accuracy, validation_verdict,
                simulated_amount_usd, simulated_expected_value,
                simulated_best_case_usd, simulated_worst_case_usd, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                timestamp, asset, window_size, horizon, k_neighbors,
                reading.confidence_sample_size, reading.probability_up,
                reading.expected_move_pct, reading.median_move_pct,
                reading.best_case_pct, reading.worst_case_pct,
                validation_accuracy, validation_verdict,
                sim_amount, sim_ev, sim_best, sim_worst, notes,
            ),
        )
        return cursor.lastrowid


def get_scan_history(asset: str | None = None, limit: int = 50,
                       db_path: str = DEFAULT_DB_PATH) -> pd.DataFrame:
    """
    Retrieve past scan_log entries, most recent first. Pass `asset` to
    filter to one asset, or None for all assets.
    """
    init_db(db_path)
    with _connect(db_path) as conn:
        if asset:
            query = "SELECT * FROM scan_log WHERE asset = ? ORDER BY timestamp DESC LIMIT ?"
            params = (asset, limit)
        else:
            query = "SELECT * FROM scan_log ORDER BY timestamp DESC LIMIT ?"
            params = (limit,)
        return pd.read_sql_query(query, conn, params=params)
