"""
Scanner: reads the MOST RECENT window of price action and reports the
empirical outcome distribution from its historical analogues. This is
the live "Golden Eye" pattern read.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from golden_eye.patterns.library import build_pattern_library
from golden_eye.patterns.shapes import make_shape_vector
from golden_eye.patterns.similarity import find_similar_patterns


@dataclass
class PatternReading:
    """
    Result of a pattern scan. All fields describe a HISTORICAL,
    empirical distribution -- never a guaranteed forecast.
    """
    confidence_sample_size: int
    probability_up: float
    expected_move_pct: float
    median_move_pct: float
    best_case_pct: float
    worst_case_pct: float
    horizon_candles: int
    raw_outcomes: np.ndarray

    @property
    def is_low_confidence(self) -> bool:
        """Flag readings backed by too few historical analogues to trust."""
        return self.confidence_sample_size < 30


def scan_current_pattern(
    df: pd.DataFrame, window_size: int = 20, horizon: int = 10, k: int = 50
) -> PatternReading:
    """
    Scan the latest `window_size` candles in `df`, find the `k` most
    similar historical windows, and summarize their outcomes.
    """
    shapes, outcomes, _ = build_pattern_library(df, window_size, horizon)
    closes = df["close"].values
    current_window = closes[-window_size:]
    current_shape = make_shape_vector(current_window)

    matched_outcomes, _distances, _idx = find_similar_patterns(
        current_shape, shapes, outcomes, k=k
    )

    return PatternReading(
        confidence_sample_size=len(matched_outcomes),
        probability_up=float(np.mean(matched_outcomes > 0)),
        expected_move_pct=float(np.mean(matched_outcomes) * 100),
        median_move_pct=float(np.median(matched_outcomes) * 100),
        best_case_pct=float(np.percentile(matched_outcomes, 90) * 100),
        worst_case_pct=float(np.percentile(matched_outcomes, 10) * 100),
        horizon_candles=horizon,
        raw_outcomes=matched_outcomes,
    )
