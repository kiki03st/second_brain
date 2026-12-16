import math

import pytest

from brain.calc import om_hybrid as h


def test_arm_ranking_drops_zero_scores_and_breaks_ties_by_id():
    assert h.arm_ranking([0.0, 2.0, 1.0, 2.0], ["d", "c", "b", "a"]) == ["a", "c", "b"]


def test_rrf0_uses_zero_based_rank_plus_one():
    fused = h.rrf0_scores([["x", "y"], ["y"]])
    assert fused == {"x": 1.0, "y": pytest.approx(0.5 + 1.0)}


def test_rrf0_top_two_disagreement_is_a_tie_decided_by_id():
    fused = h.rrf0_scores([["b", "a"], ["a", "b"]])
    assert fused["a"] == fused["b"] == 1.5
    assert h.order_by(fused, ["b", "a", "c"]) == ["a", "b", "c"]


def test_order_by_puts_missing_ids_last_by_id():
    assert h.order_by({"z": 0.1}, ["c", "z", "a"]) == ["z", "a", "c"]


@pytest.mark.parametrize("n,expected", [(1, (5, 0.7)), (3, (5, 0.7)), (4, (7, 0.6)), (6, (7, 0.6)),
                                        (7, (9, 0.5)), (9, (9, 0.5)), (10, (10, 0.5)),
                                        (15, (10, 0.5)), (16, (12, 0.5)), (40, (12, 0.5))])
def test_mem0_params_by_query_length(n, expected):
    assert h.mem0_params(n) == expected


def test_mem0_bm25_norm_is_half_at_the_centre():
    assert h.mem0_bm25_norm(5.0, 2) == pytest.approx(0.5)
    assert h.mem0_bm25_norm(8.0, 2) == pytest.approx(1 / (1 + math.exp(-0.7 * 3)))


def test_mem0_scores_average_and_skip_zero_arms():
    f = h.mem0_scores([7.0, 0.0, 0.0], [0.2, 0.4, 0.0], ["a", "b", "c"], 5)
    assert f["a"] == pytest.approx((0.5 + 0.5) / 2)
    assert f["b"] == pytest.approx((0.0 + 1.0) / 2)
    assert "c" not in f
