import random

import pytest

from brain.calc.ex_incr import Graph, IncrementalReach, bfs_reach, full_reach, out_edges

NODES = list("abcdef")
KEYS = [("a", "b", True), ("b", "c", False), ("c", "d", True), ("d", "e", False), ("e", "f", True)]


def test_out_edges_follow_direction():
    out = out_edges(NODES, KEYS)
    assert out["a"] == {"b"} and out["b"] == {"c"} and out["c"] == {"b", "d"}
    assert out["f"] == set()


def test_full_reach_counts_hops_and_includes_self():
    out = out_edges(NODES, KEYS)
    reach = full_reach(NODES, out, hops=3)
    assert reach["a"] == {"a", "b", "c", "d"}
    assert reach["f"] == {"f"}
    assert full_reach(NODES, out, hops=0)["a"] == {"a"}
    for v in NODES:
        assert reach[v] == bfs_reach(out, v, 3)


def test_graph_multiset_keeps_edge_while_another_row_gives_it():
    g = Graph(NODES, KEYS + [("a", "b", False)])
    assert g.apply("remove", ("a", "b", True)) == set()
    assert g.out["a"] == {"b"}
    assert g.apply("remove", ("a", "b", False)) == {"a", "b"}
    assert g.out["a"] == set() and g.out["b"] == {"c"}
    with pytest.raises(KeyError):
        g.apply("remove", ("a", "b", False))


def test_incremental_matches_full_after_each_change():
    eng = IncrementalReach(NODES, KEYS)
    g = Graph(NODES, KEYS)
    for op, key in [("add", ("f", "a", True)), ("remove", ("c", "d", True)), ("add", ("a", "e", False))]:
        eng.apply(op, key)
        g.apply(op, key)
        assert eng.result() == full_reach(NODES, g.out)


def test_incremental_reuses_unchanged_nodes():
    eng = IncrementalReach(NODES, KEYS)
    # f has no out-edges and nothing reaches the new target set differently beyond 3 hops of e.
    stats = eng.apply("add", ("f", "a", True))
    assert stats["recomputed"] < 3 * len(NODES)
    # A change that alters no out-edge set recomputes nothing.
    stats = eng.apply("add", ("a", "b", True))
    assert stats == {"dirty": 0, "recomputed": 0, "changed": 0}


def test_incremental_random_sequence_matches_bfs():
    rng = random.Random(7)
    nodes = [f"n{i}" for i in range(30)]
    keys = [(rng.choice(nodes), rng.choice(nodes), rng.random() < 0.3) for _ in range(40)]
    keys = [k for k in keys if k[0] != k[1]]
    eng = IncrementalReach(nodes, keys)
    g = Graph(nodes, keys)
    for _ in range(100):
        present = sorted(g.keys)
        if present and rng.random() < 0.5:
            op, key = "remove", rng.choice(present)
        else:
            a, b = rng.sample(nodes, 2)
            op, key = "add", (a, b, rng.random() < 0.3)
        eng.apply(op, key)
        g.apply(op, key)
        assert eng.result() == {v: bfs_reach(g.out, v, 3) for v in nodes}
