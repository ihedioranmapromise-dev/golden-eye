"""
Data ingestion: load real price history, or generate synthetic data for
testing the pipeline before real data is wired up.

Swap `load_price_csv` for a live broker/exchange feed later -- everything
downstream (patterns, validation, simulation) only depends on the
DataFrame shape: columns = [date, open, high, low, close, volume].
"""

from __future__ import annotations

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = {"date", "open", "high", "low", "close", "volume"}


def load_price_csv(path: str) -> pd.DataFrame:
    """
    Load OHLCV price history from a CSV file.

    Expects columns (case-insensitive): date, open, high, low, close, volume.
    Raises ValueError if required columns are missing.
    """
    df = pd.read_csv(path)
    df.columns = [c.lower().strip() for c in df.columns]

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"CSV is missing required columns: {missing}. "
            f"Found columns: {list(df.columns)}"
        )

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df


def generate_synthetic_data(n_days: int = 1500, seed: int = 42) -> pd.DataFrame:
    """
    Generate synthetic OHLCV data for pipeline testing ONLY.

    This data has no real market structure -- it exists to prove the
    code runs end-to-end. Never draw trading conclusions from it.
    """
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2020-01-01", periods=n_days, freq="D")

    price = 100.0
    closes = []
    for _ in range(n_days):
        drift = 0.0002
        vol = rng.normal(0, 0.012)
        price *= (1 + drift + vol)
        closes.append(price)

    closes = np.array(closes)
    opens = closes * (1 + rng.normal(0, 0.002, n_days))
    highs = np.maximum(opens, closes) * (1 + np.abs(rng.normal(0, 0.004, n_days)))
    lows = np.minimum(opens, closes) * (1 - np.abs(rng.normal(0, 0.004, n_days)))
    volumes = rng.integers(1_000_000, 5_000_000, n_days)

    return pd.DataFrame({
        "date": dates, "open": opens, "high": highs,
        "low": lows, "close": closes, "volume": volumes
    })
