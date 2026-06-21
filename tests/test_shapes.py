import numpy as np

from golden_eye.patterns.shapes import make_shape_vector


def test_shape_starts_at_zero():
    window = np.array([100.0, 102.0, 99.0, 105.0])
    shape = make_shape_vector(window)
    assert shape[0] == 0.0


def test_shape_is_scale_invariant():
    """A pattern at $100 and the same pattern at $50,000 should
    produce the same shape vector."""
    window_low = np.array([100.0, 102.0, 99.0, 105.0])
    window_high = window_low * 500  # same shape, 500x the price

    shape_low = make_shape_vector(window_low)
    shape_high = make_shape_vector(window_high)

    np.testing.assert_allclose(shape_low, shape_high, rtol=1e-9)


def test_shape_handles_zero_base():
    window = np.array([0.0, 1.0, 2.0])
    shape = make_shape_vector(window)
    assert np.isfinite(shape).all()
