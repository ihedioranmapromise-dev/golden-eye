import numpy as np
import pytest

from golden_eye.patterns.scanner import PatternReading
from golden_eye.simulation.position import simulate_position


def make_reading(outcomes):
    outcomes = np.array(outcomes)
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


def test_simulate_position_scales_with_dollar_amount():
    reading = make_reading([0.1, -0.05, 0.2, -0.1])
    sim_20 = simulate_position(reading, dollar_amount=20)
    sim_100 = simulate_position(reading, dollar_amount=100)

    # Expected value should scale linearly with position size
    assert sim_100["expected_value_usd"] == pytest.approx(sim_20["expected_value_usd"] * 5, rel=1e-6)


def test_simulate_position_rejects_non_positive_amount():
    reading = make_reading([0.1, -0.05])
    with pytest.raises(ValueError):
        simulate_position(reading, dollar_amount=0)
    with pytest.raises(ValueError):
        simulate_position(reading, dollar_amount=-10)


def test_simulate_position_win_rate_matches_outcomes():
    # 3 wins, 1 loss -> 75% win rate
    reading = make_reading([0.1, 0.2, 0.05, -0.1])
    sim = simulate_position(reading, dollar_amount=50)
    assert sim["historical_win_rate"] == 75.0


def test_simulate_position_leverage_amplifies_outcomes():
    reading = make_reading([0.1, -0.1, 0.2, -0.2])
    sim_1x = simulate_position(reading, dollar_amount=20, leverage=1.0)
    sim_2x = simulate_position(reading, dollar_amount=20, leverage=2.0)

    assert sim_2x["best_case_usd"] == pytest.approx(sim_1x["best_case_usd"] * 2, rel=1e-6)
