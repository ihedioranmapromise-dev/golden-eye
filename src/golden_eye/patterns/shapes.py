"""
Shape encoding: turns a raw price window into a normalized "fingerprint"
vector so that the same pattern shape is recognized regardless of the
asset's absolute price level (a pattern at $100 and at $50,000 should
look identical here).
"""

from __future__ import annotations

import numpy as np


def make_shape_vector(window_closes: np.ndarray) -> np.ndarray:
    """
    Normalize a window of closing prices into a percent-change-from-start
    shape vector.

    Example: [100, 102, 99, 105] -> [0.0, 0.02, -0.01, 0.05]
    """
    base = window_closes[0]
    if base == 0:
        base = 1e-9
    return (window_closes / base) - 1.0
