import os
import tempfile

import numpy as np
import pandas as pd
import pytest

from golden_eye.patterns.scanner import PatternReading
from golden_eye.storage.database import (
    get_scan_history,
    list_assets,
    load_price_history,
    log_scan,
    save_price_history,
)


@pytest.fixture
def tmp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.remove(path)


def make_test_df(n=10):
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": np.linspace(100, 110, n),
        "high": np.linspace(101, 111, n),
        "low": np.linspace(99, 109, n),
        "close": np.linspace(100.5, 110.5, n),
        "volume": np.full(n, 1_000_000),
    })


def make_reading():
    outcomes = np.array([0.1, -0.05, 0.2, -0.1])
    return PatternReading(
        confidence_sample_size=len(outcomes),
        probability_up=float(np.mean(outcomes > 0)),
        expected_move_pct=float(np.mean(outcomes) * 100),
        median_move_pct=float(np.median(outcomes) * 100),
        best_case_pct=float(np.percentile(outcomes, 90) * 100),
        worst_case_pct=float(np.percentile(outcomes, 10) * 100),
        horizon_candles=10,
        raw_outcomes=outcomes,
    )


def test_save_and_load_price_history_roundtrip(tmp_db):
    df = make_test_df(10)
    n_saved = save_price_history(df, asset="TEST", db_path=tmp_db)
    assert n_saved == 10

    loaded = load_price_history("TEST", db_path=tmp_db)
    assert len(loaded) == 10
    assert list(loaded.columns) == ["date", "open", "high", "low", "close", "volume"]


def test_save_price_history_upserts_without_duplicating(tmp_db):
    df = make_test_df(10)
    save_price_history(df, asset="TEST", db_path=tmp_db)
    save_price_history(df, asset="TEST", db_path=tmp_db)  # re-import same data

    loaded = load_price_history("TEST", db_path=tmp_db)
    assert len(loaded) == 10  # not 20 -- upsert, not duplicate


def test_list_assets_returns_distinct_assets(tmp_db):
    save_price_history(make_test_df(5), asset="AAA", db_path=tmp_db)
    save_price_history(make_test_df(5), asset="BBB", db_path=tmp_db)
    assets = list_assets(db_path=tmp_db)
    assert set(assets) == {"AAA", "BBB"}


def test_log_scan_and_retrieve(tmp_db):
    reading = make_reading()
    row_id = log_scan(
        asset="TEST", window_size=20, horizon=10, k_neighbors=50,
        reading=reading, validation_accuracy=0.58, validation_verdict="POSSIBLE_EDGE",
        simulation={"position_size_usd": 20, "expected_value_usd": -0.5,
                     "best_case_usd": 5.0, "worst_case_usd": -4.0},
        db_path=tmp_db,
    )
    assert row_id == 1

    history = get_scan_history(asset="TEST", db_path=tmp_db)
    assert len(history) == 1
    row = history.iloc[0]
    assert row["asset"] == "TEST"
    assert row["validation_verdict"] == "POSSIBLE_EDGE"
    assert row["simulated_amount_usd"] == 20


def test_get_scan_history_filters_by_asset(tmp_db):
    reading = make_reading()
    log_scan(asset="AAA", window_size=20, horizon=10, k_neighbors=50, reading=reading, db_path=tmp_db)
    log_scan(asset="BBB", window_size=20, horizon=10, k_neighbors=50, reading=reading, db_path=tmp_db)

    aaa_history = get_scan_history(asset="AAA", db_path=tmp_db)
    assert len(aaa_history) == 1
    assert aaa_history.iloc[0]["asset"] == "AAA"

    all_history = get_scan_history(asset=None, db_path=tmp_db)
    assert len(all_history) == 2
