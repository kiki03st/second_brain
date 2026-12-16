import pytest

from brain.calc import hs_rerank as hr


def test_scale_by_top():
    assert hr.scale_by_top([2.0, 4.0, 0.0]) == [0.5, 1.0, 0.0]
    assert hr.scale_by_top([0.0, 0.0]) == [0.0, 0.0]
    assert hr.scale_by_top([]) == []


def test_recency_linear_with_floor():
    assert hr.recency(100, 100) == 1.0
    assert hr.recency(100, 50) == pytest.approx(0.5)
    assert hr.recency(100, 5) == pytest.approx(0.1)
    assert hr.recency(100, 0) == 0.1


def test_evidence():
    assert hr.evidence(True) == 1.0
    assert hr.evidence(False) == 0.5


def test_rerank_score_bounds():
    # Neutral point: recency 0.5, evidence 0.5 leaves relevance unchanged.
    assert hr.rerank_score(0.8, 0.5, 0.5) == pytest.approx(0.8)
    # Largest boost: +10% recency, +5% evidence.
    assert hr.rerank_score(1.0, 1.0, 1.0) == pytest.approx(1.1 * 1.05)
    # Largest cut from recency: floor 0.1 gives 1 - 0.08.
    assert hr.rerank_score(1.0, 0.1, 0.5) == pytest.approx(0.92)
    assert hr.rerank_score(0.0, 1.0, 1.0) == 0.0


def test_rerank_scores_reorders_only_close_relevance():
    # Close relevance: the recent, important one wins.
    out = hr.rerank_scores([1.0, 0.95], [0.1, 1.0], [0.5, 1.0])
    assert out[1] > out[0]
    # A wide relevance gap is not overturned.
    out = hr.rerank_scores([1.0, 0.7], [0.1, 1.0], [0.5, 1.0])
    assert out[0] > out[1]
    assert hr.rerank_scores([0.0, 0.0], [1.0, 0.1], [1.0, 0.5]) == [0.0, 0.0]
