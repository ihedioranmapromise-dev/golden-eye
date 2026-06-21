import os
import tempfile
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from golden_eye.automation.daily_job import run_daily_check
from golden_eye.storage.database import get_scan_history


@pytest.fixture
def tmp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.remove(path)


def make_structured_df(n=600, seed=7):
    """Data with an injected mean-reverting tendency -- should be findable."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    price = 30000.0
    closes = []
    for _ in range(n):
        price *= (1 + rng.normal(0.0003, 0.02))
        closes.append(price)
    closes = np.array(closes)
    return pd.DataFrame({
        "date": dates, "open": closes * 0.999, "high": closes * 1.01,
        "low": closes * 0.99, "close": closes,
        "volume": rng.integers(1000, 5000, n).astype(float),
    })


def make_noise_df(n=600, seed=42):
    """Pure random walk -- should NOT clear the accuracy bar reliably."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    price = 100.0
    closes = []
    for _ in range(n):
        price *= (1 + rng.normal(0, 0.015))
        closes.append(price)
    closes = np.array(closes)
    return pd.DataFrame({
        "date": dates, "open": closes * 0.999, "high": closes * 1.01,
        "low": closes * 0.99, "close": closes,
        "volume": rng.integers(1000, 5000, n).astype(float),
    })


def test_daily_check_handles_fetch_failure_gracefully(tmp_db):
    with patch("golden_eye.automation.daily_job.fetch_klines_safe",
               return_value=(None, "simulated network error")):
        result = run_daily_check("FAKEUSDT", db_path=tmp_db)

    assert result.fetched_ok is False
    assert result.signal_fired is False
    assert result.error == "simulated network error"


def test_daily_check_logs_even_when_no_signal_fires(tmp_db):
    df = make_noise_df()
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        result = run_daily_check("NOISEUSDT", db_path=tmp_db, min_accuracy=0.99)  # impossible bar

    assert result.fetched_ok is True
    assert result.signal_fired is False

    history = get_scan_history(asset="NOISEUSDT", db_path=tmp_db)
    assert len(history) == 1
    assert "no signal" in history.iloc[0]["notes"]


def test_daily_check_fires_signal_when_accuracy_clears_bar(tmp_db):
    df = make_structured_df()
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        result = run_daily_check("BTCUSDT", db_path=tmp_db, min_accuracy=0.0)  # trivially low bar

    assert result.fetched_ok is True
    assert result.signal_fired is True
    assert result.reading_summary["sample_size"] > 0

    history = get_scan_history(asset="BTCUSDT", db_path=tmp_db)
    assert len(history) == 1
    assert "SIGNAL" in history.iloc[0]["notes"]


def test_daily_check_saves_price_history_regardless_of_signal(tmp_db):
    """Even on a no-signal day, the fetched data should be cached."""
    from golden_eye.storage.database import load_price_history

    df = make_noise_df()
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        run_daily_check("NOISEUSDT", db_path=tmp_db, min_accuracy=0.99)

    cached = load_price_history("NOISEUSDT", db_path=tmp_db)
    assert len(cached) == len(df)
