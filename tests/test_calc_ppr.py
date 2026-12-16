import pytest

from brain.calc import ppr


def test_build_graph_is_bipartite_and_undirected():
    adj = ppr.build_graph([["a", "b", "a"], ["b", "c"]])
    assert adj[("d", 0)] == [("t", "a"), ("t", "b")]
    assert adj[("t", "b")] == [("d", 0), ("d", 1)]
    assert set(adj) == {("d", 0), ("d", 1), ("t", "a"), ("t", "b"), ("t", "c")}


def test_scores_sum_to_one_and_converge():
    adj = ppr.build_graph([["a", "b"], ["b", "c"], ["c", "d"]])
    scores, it = ppr.personalized_pagerank(adj, [("t", "a")])
    assert sum(scores.values()) == pytest.approx(1.0)
    assert 1 < it < 1000
    # one more step from the result changes almost nothing
    again, _ = ppr.personalized_pagerank(adj, [("t", "a")], tol=1e-12)
    for k in again:
        assert scores.get(k, 0) == pytest.approx(again[k], abs=1e-7)


def test_two_hop_reaches_document_without_shared_term():
    # query "a" -> doc 0 (a, b) -> b -> doc 1 (b, c); doc 2 is unconnected
    adj = ppr.build_graph([["a", "b"], ["b", "c"], ["x", "y"]])
    s = ppr.episode_scores(adj, 3, ["a"])
    assert s[0] > s[1] > s[2] == 0.0


def test_unknown_seeds_give_zero_scores():
    adj = ppr.build_graph([["a"]])
    assert ppr.episode_scores(adj, 1, ["zzz"]) == [0.0]
    assert ppr.personalized_pagerank(adj, []) == ({}, 0)


def test_isolated_seed_keeps_all_mass():
    adj = {("t", "a"): []}
    scores, _ = ppr.personalized_pagerank(adj, [("t", "a")])
    assert scores[("t", "a")] == pytest.approx(1.0)
