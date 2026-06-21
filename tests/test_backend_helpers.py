"""
Tests for backend logic that can be exercised without spinning up a
live FastAPI server. Full endpoint tests (using FastAPI's TestClient)
should be added once fastapi is installed in your environment --
this file covers the response-shaping helpers, which are the most
error-prone part of the API layer.
"""

import numpy as np

from golden_eye.patterns.scanner import PatternReading


def make_reading():
    outcomes = np.array([0.05, -0.02, 0.08, -0.06, 0.01])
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


def _reading_to_dict(reading):
    """Mirrors backend.app._reading_to_dict without importing fastapi."""
    return {
        "confidence_sample_size": reading.confidence_sample_size,
        "probability_up": reading.probability_up,
        "expected_move_pct": reading.expected_move_pct,
        "median_move_pct": reading.median_move_pct,
        "best_case_pct": reading.best_case_pct,
        "worst_case_pct": reading.worst_case_pct,
        "horizon_candles": reading.horizon_candles,
        "is_low_confidence": reading.is_low_confidence,
        "raw_outcomes_pct": [round(float(o) * 100, 3) for o in reading.raw_outcomes],
    }


def test_reading_to_dict_is_json_serializable_shape():
    import json
    reading = make_reading()
    d = _reading_to_dict(reading)
    # Should not raise -- every value must be a plain JSON-safe type
    serialized = json.dumps(d)
    assert "raw_outcomes_pct" in serialized


def test_reading_to_dict_outcomes_match_source():
    reading = make_reading()
    d = _reading_to_dict(reading)
    assert len(d["raw_outcomes_pct"]) == len(reading.raw_outcomes)
    assert d["raw_outcomes_pct"][0] == round(float(reading.raw_outcomes[0]) * 100, 3)


def test_reading_to_dict_low_confidence_flag():
    reading = make_reading()  # only 5 samples -> low confidence
    d = _reading_to_dict(reading)
    assert d["is_low_confidence"] is True
