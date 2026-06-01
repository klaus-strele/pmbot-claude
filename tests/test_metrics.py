"""Unit tests for the scoring math: known inputs -> known outputs."""

import math

from pmbot import metrics as m


def test_sortino_zero_when_no_downside():
    assert m.sortino_ratio([1.0, 2.0, 3.0]) == 0.0


def test_sortino_positive_for_net_positive_with_downside():
    assert m.sortino_ratio([1.0, 1.0, 1.0, -1.0]) > 0.0


def test_sortino_negative_for_net_negative():
    assert m.sortino_ratio([-2.0, -2.0, 1.0]) < 0.0


def test_sortino_empty():
    assert m.sortino_ratio([]) == 0.0


def test_max_drawdown_basic():
    # cum: 1, -2, 0 -> peak 1, trough -2 -> drawdown 3
    assert m.max_drawdown([1.0, -3.0, 2.0]) == 3.0


def test_max_drawdown_monotonic_up_is_zero():
    assert m.max_drawdown([1.0, 1.0, 1.0]) == 0.0


def test_consistency_one_streak_low():
    series = [0.0] * 4 + [100.0] + [0.0] * 5
    assert m.consistency(series, n_buckets=5) == 0.2


def test_consistency_steady_high():
    assert m.consistency([1.0] * 10, n_buckets=5) == 1.0


def test_brier_perfect_and_worst():
    assert m.brier_score([(1.0, 1), (0.0, 0)]) == 0.0
    assert m.brier_score([(0.0, 1), (1.0, 0)]) == 1.0


def test_recency_weights_decay():
    w = m.recency_weights([0.0, 180.0, 360.0], half_life_days=180.0)
    assert w[0] == 1.0
    assert math.isclose(w[1], 0.5, rel_tol=1e-9)
    assert math.isclose(w[2], 0.25, rel_tol=1e-9)


def test_shrink_pulls_small_samples_toward_mean():
    # small n -> closer to pool mean (0); large n -> closer to own value (10)
    small = m.shrink(10.0, 0.0, n=5, k=30.0)
    large = m.shrink(10.0, 0.0, n=300, k=30.0)
    assert small < large
    assert small < 5.0 < large


def test_zscore_standardizes():
    z = m.zscore([1.0, 2.0, 3.0])
    assert math.isclose(sum(z), 0.0, abs_tol=1e-9)
    assert z[0] < 0 < z[2]


def test_zscore_all_equal_is_zeros():
    assert m.zscore([5.0, 5.0, 5.0]) == [0.0, 0.0, 0.0]
