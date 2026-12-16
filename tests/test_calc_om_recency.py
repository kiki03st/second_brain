import pytest

from brain.calc import om_recency as om


def test_recency_half_life_and_floor():
    assert om.recency(100, 100) == 1.0
    assert om.recency(100, 50) == pytest.approx(0.5)
    assert om.recency(100, 75) == pytest.approx(0.5 ** 0.5)
    assert om.recency(100, 0) == 0.25  # 0.5 ** 2 is exactly the floor
    assert om.recency(300, 0) == 0.25


def test_weight():
    assert om.weight(True) == 1.5
    assert om.weight(False) == 1.0


def test_scale_by_top():
    assert om.scale_by_top([2.0, 4.0, 0.0]) == [0.5, 1.0, 0.0]
    assert om.scale_by_top([0.0, 0.0]) == [0.0, 0.0]
    assert om.scale_by_top([]) == []


def test_recall_scores_multiply_the_parts():
    out = om.recall_scores([4.0, 2.0], [1.0, 1.5], [0.5, 1.0])
    assert out == pytest.approx([0.5, 0.75])


def test_factor_range_can_overturn_a_relevance_gap():
    # rel 1.0 at the floor (0.25) loses to rel 0.2 that is fresh and important (0.3).
    out = om.recall_scores([1.0, 0.2], [1.0, 1.5], [0.25, 1.0])
    assert out[1] > out[0]


def test_zero_relevance_stays_zero():
    assert om.recall_scores([0.0, 3.0], [1.5, 1.0], [1.0, 1.0])[0] == 0.0
