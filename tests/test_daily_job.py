import os
import tempfile
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from golden_eye.automation.daily_job import run_daily_check
from golden_eye.storage.database import get_scan_history, load_price_history


@pytest.fixture
def tmp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.remove(path)


def make_structured_df(n=600, seed=7):
    """Data with an injected trend -- should be findable by at least one config."""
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
    """Pure random walk -- should NOT clear an honest accuracy bar."""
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
    assert result.any_signal is False
    assert result.error == "simulated network error"
    assert result.config_results == []


def test_daily_check_logs_every_config_even_when_no_signal_fires(tmp_db):
    df = make_noise_df()
    configs = [(20, 10, 50), (30, 15, 50)]
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        result = run_daily_check("NOISEUSDT", db_path=tmp_db, configs=configs, min_accuracy=0.99)

    assert result.fetched_ok is True
    assert result.any_signal is False
    assert len(result.config_results) == 2

    history = get_scan_history(asset="NOISEUSDT", db_path=tmp_db)
    assert len(history) == 2  # one row per config, even with no signal
    assert all("no signal" in n for n in history["notes"])


def test_daily_check_fires_signal_when_a_config_clears_the_bar(tmp_db):
    df = make_structured_df()
    configs = [(20, 10, 50)]
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        result = run_daily_check("BTCUSDT", db_path=tmp_db, configs=configs, min_accuracy=0.0)

    assert result.fetched_ok is True
    assert result.any_signal is True
    assert result.config_results[0].signal_fired is True
    assert result.config_results[0].reading_summary["sample_size"] > 0

    history = get_scan_history(asset="BTCUSDT", db_path=tmp_db)
    assert len(history) == 1
    assert "SIGNAL" in history.iloc[0]["notes"]


def test_daily_check_best_accuracy_reflects_max_across_configs(tmp_db):
    df = make_structured_df()
    configs = [(10, 5, 30), (20, 10, 50), (30, 15, 50)]
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        result = run_daily_check("BTCUSDT", db_path=tmp_db, configs=configs, min_accuracy=0.99)

    accuracies = [c.validation_accuracy for c in result.config_results if c.validation_accuracy is not None]
    assert result.best_accuracy == max(accuracies)


def test_daily_check_saves_price_history_regardless_of_signal(tmp_db):
    df = make_noise_df()
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        run_daily_check("NOISEUSDT", db_path=tmp_db, configs=[(20, 10, 50)], min_accuracy=0.99)

    cached = load_price_history("NOISEUSDT", db_path=tmp_db)
    assert len(cached) == len(df)
