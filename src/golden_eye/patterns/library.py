"""
Pattern library: slides a window across price history, encodes each
window's shape, and records what happened in the N candles AFTER each
window. This library is what gets searched later to find historical
analogues of the current pattern.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from golden_eye.patterns.shapes import make_shape_vector


def build_pattern_library(
    df: pd.DataFrame, window_size: int = 20, horizon: int = 10
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Build a library of (shape, outcome) pairs from price history.

    Args:
        df: DataFrame with a 'close' column.
        window_size: number of candles that define a pattern's shape.
        horizon: number of candles ahead to measure the outcome.

    Returns:
        shapes: array of shape vectors, one per window.
        outcome_pct: array of pct price change over the horizon following
            each window.
        start_indices: the index in `df` where each window ENDS (for
            traceability back to the original data).
    """
    closes = df["close"].values
    n = len(closes)

    shapes = []
    outcome_pct = []
    start_indices = []

    for i in range(window_size, n - horizon):
        window = closes[i - window_size:i]
        shape = make_shape_vector(window)

        entry_price = closes[i - 1]
        future_price = closes[i - 1 + horizon]
        pct_move = (future_price - entry_price) / entry_price

        shapes.append(shape)
        outcome_pct.append(pct_move)
        start_indices.append(i)

    return np.array(shapes), np.array(outcome_pct), np.array(start_indices)
