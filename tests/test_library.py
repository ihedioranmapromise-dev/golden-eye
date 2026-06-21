import numpy as np
import pandas as pd

from golden_eye.patterns.library import build_pattern_library


def make_test_df(n=100):
    closes = np.linspace(100, 200, n)  # simple upward trend
    return pd.DataFrame({"close": closes})


def test_library_shapes_and_outcomes_same_length():
    df = make_test_df(100)
    shapes, outcomes, indices = build_pattern_library(df, window_size=10, horizon=5)
    assert len(shapes) == len(outcomes) == len(indices)


def test_library_respects_window_and_horizon_bounds():
    df = make_test_df(100)
    window_size, horizon = 10, 5
    shapes, outcomes, indices = build_pattern_library(df, window_size, horizon)
    # first usable index is window_size, last is n - horizon - 1
    assert indices[0] == window_size
    assert indices[-1] == len(df) - horizon - 1


def test_uptrend_produces_positive_outcomes():
    """On a pure uptrend, every future window should show a positive move."""
    df = make_test_df(100)
    _, outcomes, _ = build_pattern_library(df, window_size=10, horizon=5)
    assert (outcomes > 0).all()


def test_empty_result_when_data_too_short():
    df = make_test_df(10)
    shapes, outcomes, indices = build_pattern_library(df, window_size=10, horizon=5)
    assert len(shapes) == 0
