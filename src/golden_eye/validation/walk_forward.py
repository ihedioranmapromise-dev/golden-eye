"""
Walk-forward validation: the single most important module in this
project.

It tests the pattern-matching approach honestly. At each historical
point in time, the engine can only see data strictly BEFORE that point
(no lookahead/future peeking -- the #1 way people fool themselves with
backtests). It predicts direction using only past patterns, then checks
whether it was actually right.

If accuracy here isn't meaningfully above 50%, the "pattern" found is
very likely noise, not a real edge -- no matter how convincing it looks
on a chart.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from golden_eye.patterns.library import build_pattern_library
from golden_eye.patterns.shapes import make_shape_vector
from golden_eye.patterns.similarity import find_similar_patterns


def walk_forward_validate(
    df: pd.DataFrame,
    window_size: int = 20,
    horizon: int = 10,
    k: int = 50,
    min_train_size: int = 300,
) -> pd.DataFrame:
    """
    Run a walk-forward (no-lookahead) validation of the pattern-matching
    approach over the full history in `df`.

    Returns a DataFrame with one row per out-of-sample test, logging the
    predicted vs. actual direction and move size.
    """
    closes = df["close"].values
    n = len(closes)
    results = []

    for i in range(min_train_size, n - horizon):
        train_closes = closes[:i]
        if len(train_closes) < window_size + horizon + 10:
            continue

        shapes, outcomes, _ = build_pattern_library(
            pd.DataFrame({"close": train_closes}), window_size, horizon
        )
        if len(shapes) < k:
            continue

        current_window = closes[i - window_size:i]
        current_shape = make_shape_vector(current_window)

        matched_outcomes, _dist, _idx = find_similar_patterns(
            current_shape, shapes, outcomes, k=k
        )

        predicted_prob_up = float(np.mean(matched_outcomes > 0))
        predicted_direction = 1 if predicted_prob_up > 0.5 else -1

        entry_price = closes[i - 1]
        future_price = closes[i - 1 + horizon]
        actual_pct = (future_price - entry_price) / entry_price
        actual_direction = 1 if actual_pct > 0 else -1

        results.append({
            "index": i,
            "predicted_prob_up": predicted_prob_up,
            "predicted_direction": predicted_direction,
            "actual_pct_move": actual_pct,
            "actual_direction": actual_direction,
            "correct": predicted_direction == actual_direction,
        })

    return pd.DataFrame(results)


def summarize_validation(val_results: pd.DataFrame, min_acceptable_accuracy: float = 0.53) -> dict:
    """
    Summarize a walk_forward_validate() result into a clear verdict on
    whether the approach shows a real edge.
    """
    if len(val_results) == 0:
        return {
            "n_tests": 0,
            "accuracy": None,
            "verdict": "INSUFFICIENT_DATA",
        }

    accuracy = float(val_results["correct"].mean())
    verdict = "LIKELY_NOISE" if accuracy < min_acceptable_accuracy else "POSSIBLE_EDGE"

    return {
        "n_tests": len(val_results),
        "accuracy": accuracy,
        "verdict": verdict,
    }
