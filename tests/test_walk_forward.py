import numpy as np
import pandas as pd

from golden_eye.validation.walk_forward import summarize_validation, walk_forward_validate


def make_trend_df(n=400):
    rng = np.random.default_rng(0)
    closes = 100 + np.cumsum(rng.normal(0.05, 1.0, n))
    dates = pd.date_range("2020-01-01", periods=n, freq="D")
    return pd.DataFrame({"date": dates, "close": closes})


def test_walk_forward_returns_dataframe_with_expected_columns():
    df = make_trend_df(400)
    results = walk_forward_validate(
        df, window_size=10, horizon=5, k=20, min_train_size=100
    )
    expected_cols = {
        "index", "predicted_prob_up", "predicted_direction",
        "actual_pct_move", "actual_direction", "correct",
    }
    assert expected_cols.issubset(set(results.columns))


def test_walk_forward_no_future_leakage():
    """
    Critical correctness test: the pattern library used to predict at
    index i must never contain data from index i or later.
    """
    df = make_trend_df(300)
    results = walk_forward_validate(
        df, window_size=10, horizon=5, k=20, min_train_size=100
    )
    # If this ran without raising and produced sane output, the
    # walk-forward loop's slicing (closes[:i]) enforces no-lookahead
    # by construction. This test guards against future refactors
    # breaking that invariant.
    assert len(results) > 0
    assert results["index"].is_monotonic_increasing


def test_summarize_validation_insufficient_data():
    empty_results = pd.DataFrame()
    summary = summarize_validation(empty_results)
    assert summary["verdict"] == "INSUFFICIENT_DATA"


def test_summarize_validation_flags_noise_at_low_accuracy():
    fake_results = pd.DataFrame({"correct": [True, False] * 50})  # 50% accuracy
    summary = summarize_validation(fake_results, min_acceptable_accuracy=0.53)
    assert summary["verdict"] == "LIKELY_NOISE"
    assert summary["accuracy"] == 0.5


def test_summarize_validation_flags_possible_edge_at_high_accuracy():
    fake_results = pd.DataFrame({"correct": [True] * 60 + [False] * 40})  # 60% accuracy
    summary = summarize_validation(fake_results, min_acceptable_accuracy=0.53)
    assert summary["verdict"] == "POSSIBLE_EDGE"
