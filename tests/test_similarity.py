import numpy as np

from golden_eye.patterns.similarity import find_similar_patterns


def test_finds_exact_match_first():
    shape_library = np.array([
        [0.0, 0.1, 0.2],
        [0.0, -0.1, -0.2],
        [0.0, 0.05, 0.1],
    ])
    outcome_library = np.array([0.5, -0.5, 0.1])

    current_shape = np.array([0.0, 0.1, 0.2])  # exact match to row 0
    outcomes, distances, idx = find_similar_patterns(
        current_shape, shape_library, outcome_library, k=1
    )

    assert idx[0] == 0
    assert outcomes[0] == 0.5
    assert distances[0] == 0.0


def test_k_limits_number_of_results():
    shape_library = np.random.randn(20, 5)
    outcome_library = np.random.randn(20)
    current_shape = np.random.randn(5)

    outcomes, distances, idx = find_similar_patterns(
        current_shape, shape_library, outcome_library, k=7
    )
    assert len(outcomes) == 7
    assert len(distances) == 7
    assert len(idx) == 7


def test_results_sorted_by_distance():
    shape_library = np.random.randn(50, 5)
    outcome_library = np.random.randn(50)
    current_shape = np.random.randn(5)

    _, distances, _ = find_similar_patterns(
        current_shape, shape_library, outcome_library, k=10
    )
    assert (np.diff(distances) >= 0).all()
