"""
Similarity search: given a current pattern shape, find the K most
similar shapes in the historical library and return their outcomes.

Uses brute-force Euclidean distance via numpy, which is fast enough up
to roughly 50k-100k windows. If your library grows past that, swap in
an approximate-nearest-neighbor index (e.g. FAISS) behind this same
function signature -- nothing downstream needs to change.
"""

from __future__ import annotations

import numpy as np


def find_similar_patterns(
    current_shape: np.ndarray,
    shape_library: np.ndarray,
    outcome_library: np.ndarray,
    k: int = 50,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Find the K nearest historical shapes to current_shape.

    Returns:
        matched_outcomes: outcome_pct values for the K nearest matches.
        matched_distances: distance of each match (lower = more similar).
        nearest_idx: indices into shape_library/outcome_library of matches.
    """
    distances = np.linalg.norm(shape_library - current_shape, axis=1)
    nearest_idx = np.argsort(distances)[:k]
    matched_outcomes = outcome_library[nearest_idx]
    matched_distances = distances[nearest_idx]
    return matched_outcomes, matched_distances, nearest_idx
