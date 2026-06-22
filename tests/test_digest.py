import os
import tempfile
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from golden_eye.automation.daily_job import run_daily_check
from golden_eye.automation.digest import build_weekly_digest, format_digest_text


@pytest.fixture
def tmp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.remove(path)


def make_df(n=600, seed=7):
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


def test_digest_empty_database_returns_empty_list(tmp_db):
    digests = build_weekly_digest(days=7, db_path=tmp_db)
    assert digests == []


def test_digest_format_handles_empty_list():
    text = format_digest_text([], days=7)
    assert "No scan history" in text


def test_digest_aggregates_logged_checks(tmp_db):
    df = make_df()
    configs = [(10, 5, 30), (20, 10, 50), (30, 15, 50)]
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        run_daily_check("BTCUSDT", configs=configs, db_path=tmp_db, min_accuracy=0.55)

    digests = build_weekly_digest(symbols=["BTCUSDT"], days=7, db_path=tmp_db)
    assert len(digests) == 1
    d = digests[0]
    assert d.symbol == "BTCUSDT"
    assert d.n_checks == 3
    assert d.avg_accuracy is not None
    assert d.worst_accuracy <= d.avg_accuracy <= d.best_accuracy


def test_digest_does_not_miscount_no_signal_rows_as_signals(tmp_db):
    """
    Regression test: "no signal" contains the substring "signal", so a
    naive case-insensitive search would wrongly count every checked row
    as a signal. With an impossible accuracy bar (0.99), NONE of these
    configs should ever count as a signal.
    """
    df = make_df()
    configs = [(10, 5, 30), (20, 10, 50), (30, 15, 50)]
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        run_daily_check("BTCUSDT", configs=configs, db_path=tmp_db, min_accuracy=0.99)

    digests = build_weekly_digest(symbols=["BTCUSDT"], days=7, db_path=tmp_db)
    d = digests[0]
    assert d.n_checks == 3
    assert d.n_signals == 0  # impossible bar -- must be zero, not 3
    assert d.signal_days == []


def test_digest_format_text_includes_symbol_and_stats(tmp_db):
    df = make_df()
    with patch("golden_eye.automation.daily_job.fetch_klines_safe", return_value=(df, None)):
        run_daily_check("BTCUSDT", configs=[(20, 10, 50)], db_path=tmp_db, min_accuracy=0.0)

    digests = build_weekly_digest(symbols=["BTCUSDT"], days=7, db_path=tmp_db)
    text = format_digest_text(digests, days=7)
    assert "BTCUSDT" in text
    assert "Checks run" in text
    assert "Signals fired" in text
