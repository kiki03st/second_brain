import pytest

from brain.calc import hs_fusion


def test_arm_ranking_drops_zero_scores_and_breaks_ties_by_id():
    ids = ["e03", "e01", "e02", "e04"]
    assert hs_fusion.arm_ranking([0.5, 0.5, 0.0, 0.9], ids) == ["e04", "e01", "e03"]


def test_rrf_scores_sum_reciprocal_ranks_with_k_60():
    f = hs_fusion.rrf_scores([["a", "b"], ["b", "c"]])
    assert f["a"] == pytest.approx(1 / 61)
    assert f["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert f["c"] == pytest.approx(1 / 62)


def test_missing_from_an_arm_contributes_nothing():
    # "x" is first in one arm only; "y" is second in both and wins
    order = hs_fusion.rrf_rank([["x", "y"], ["z", "y"]], ["x", "y", "z", "w"])
    assert order[0] == "y"
    assert order[-1] == "w"  # in no arm: score 0, last


def test_ties_broken_by_id():
    # a: ranks (1, 2), b: ranks (2, 1) -> equal fused scores
    assert hs_fusion.rrf_rank([["b", "a"], ["a", "b"]], ["b", "a"]) == ["a", "b"]
    assert hs_fusion.rrf_rank([], ["c", "a", "b"]) == ["a", "b", "c"]


def test_token_budget_trim_keeps_prefix_within_budget():
    counts = {"a": 5, "b": 10, "c": 3, "d": 1}
    assert hs_fusion.token_budget_trim(["a", "b", "c", "d"], counts, 15) == ["a", "b"]
    assert hs_fusion.token_budget_trim(["a", "b", "c", "d"], counts, 14) == ["a"]  # no skipping
    assert hs_fusion.token_budget_trim(["a"], counts, 4) == []
    assert hs_fusion.token_budget_trim([], counts, 100) == []


def test_kiwi_token_count():
    kiwipiepy = pytest.importorskip("kiwipiepy")
    kiwi = kiwipiepy.Kiwi()
    assert hs_fusion.kiwi_token_count("배포에 실패했다", kiwi) == len(kiwi.tokenize("배포에 실패했다"))
    assert hs_fusion.kiwi_token_count("", kiwi) == 0
