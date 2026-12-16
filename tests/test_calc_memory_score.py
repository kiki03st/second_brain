import pytest

from brain.calc import memory_score as ms


def test_recency_decays_per_run():
    assert ms.recency(100, 100) == 1.0
    assert ms.recency(100, 90) == pytest.approx(0.995 ** 10)


def test_importance_label():
    assert ms.importance(True, 0) == 1.0
    assert ms.importance(False, 1) == 1.0
    assert ms.importance(False, -1.5) == 1.0
    assert ms.importance(False, 0.5) == 0.0


def test_min_max():
    assert ms.min_max([2.0, 4.0, 3.0]) == [0.0, 1.0, 0.5]
    assert ms.min_max([1.0, 1.0]) == [0.0, 0.0]


def test_combined_parts_sum_to_total():
    out = ms.combined_scores([0.0, 2.0, 1.0], [1.0, 0.5, 0.0], [0.0, 1.0, 0.0])
    assert [round(p["total"], 9) for p in out] == [1.0, 2.5, 0.5]
    for p in out:
        assert p["total"] == pytest.approx(p["recency"] + p["importance"] + p["relevance"])


def test_weights_apply():
    out = ms.combined_scores([0.0, 1.0], [1.0, 0.0], [0.0, 0.0], weights=(0.0, 1.0, 1.0))
    assert [p["total"] for p in out] == [0.0, 1.0]
