"""The learned rankers and the decision for chats with an assistant on made-up questions (bench/w_chat_ltr.py, w_chat_decide.py)."""

import numpy as np
import pytest

from bench import w_chat as C, w_chat_combo as M, w_chat_decide as D, w_chat_final as F, w_chat_grid as G, w_chat_ltr as L, w_read
from tests.test_w_chat import question

TEXTS = ("What did I plant in the garden?", "Any tips for my garden?", "What did you recommend?", "What is my budget?")


def half(n=40):
    h = object.__new__(C.Half)
    h.scratch, h.half = "", {"longmemeval": ("a",), "beam": ("b",)}
    h.qs = [question(k, TEXTS[k % 4]) for k in range(n)]
    for k, q in enumerate(h.qs):
        gold = np.zeros(q.n, dtype=bool)
        gold[[2, 6, 8][k % 3]] = k % 5 > 0
        q.z["r_gold"], q.z["q_no"] = gold, np.array([k % 5 == 0])
        q.read = {}
    h.source = np.array(["longmemeval" if k < n // 4 else "beam" for k in range(n)])
    h.sets = np.where(h.source == "beam", "b", "a")
    h.no, h.kind, h.group = np.array([bool(q.ask("no")) for q in h.qs]), np.array(["k"] * n), np.array([f"g{k}" for k in range(n)])
    h.fold = C.w_decide.folds_of(h.group)
    C.teach(h, ("fact",))
    return h


@pytest.fixture(scope="module")
def pool():
    return L.Pool(half())


def test_every_sign_has_a_name(pool):
    q = pool.half.qs[1]
    at = w_read.candidates(q)
    x = L.signs(q, at, {"hs": np.arange(len(at), dtype=float)})
    assert {b: v.shape for b, v in x.items()} == {b: (len(at), len(L.BLOCKS[b])) for b in x}
    assert all(np.isfinite(v).all() for v in x.values())


def test_every_data_set_weighs_the_same(pool):
    w = pool.weights(np.ones(len(pool.q), dtype=bool))
    assert np.allclose([w[pool.half.source[pool.q] == s].sum() for s in pool.half.half], 1.0)


def test_equal_marks_go_to_the_later_turn(pool):
    assert np.array_equal(pool.firsts(np.zeros(len(pool.q))), pool.at[pool.begin[1:] - 1])


@pytest.mark.parametrize("make", [lambda: L.Trees(("old", "who"), max_iter=20), lambda: L.Linear(("old", "who"))])
def test_a_ranker_never_sees_the_fold_it_is_judged_on(pool, make):
    p = L.cross_fitted(make, pool)
    y, test = pool.y.copy(), pool.half.fold[pool.q] == 2
    pool.y = np.where(test, ~pool.y, pool.y)                  # other labels in fold 2 change nothing for fold 2
    try:
        assert np.array_equal(L.cross_fitted(make, pool)[test], p[test])
    finally:
        pool.y = y


def test_the_decision_never_sees_the_fold_it_is_judged_on():
    h = half()
    pos, top, second, _ = F.of_rules(h, {})
    test, was = h.fold == 1, D.cross_fitted(h, pos, top, second)
    for k in np.nonzero(test & ~h.no)[0]:                     # other labels in fold 1 ...
        h.qs[k].z["r_gold"] = ~h.qs[k].z["r_gold"]
    hit, now = h.hits(pos), D.cross_fitted(h, pos, top, second)
    for w in D.WAYS:
        assert np.array_equal(now[w][test & h.no], was[w][test & h.no])                   # ... leave its refusals as they were
        both = test & ~h.no
        assert not (was[w] & now[w])[both].any() and (hit[both] | ~now[w][both]).all()     # a right answer is right by the new labels


def test_always_answering_is_right_when_the_first_memory_is():
    h = half()
    pos, top, second, _ = F.of_rules(h, {"who": 0.0})
    assert np.array_equal(D.cross_fitted(h, pos, top, second)["always"], np.where(pos >= 0, h.hits(pos), h.no))


def test_the_decision_reads_the_marks_of_its_own_readers_only():
    h = half()
    for q in h.qs:
        q.read_at = w_read.candidates(q)
        q.read = {"hs": np.arange(len(q.read_at), dtype=float)}
    pos, top, second, _ = F.of_rules(h, {})
    rows = D.rows_of(h, pos, top)
    without, with_ = (D.signs(h, rows, pos, second, r)[1] for r in ((), ("hs",)))
    assert with_.shape[1] == without.shape[1] + 3 and np.array_equal(with_[:, :without.shape[1]], without)


def test_a_final_names_its_readers():
    assert F.readers_of({"rules": {"read": {"hsb": 0.7}}}) == ["hsb"]
    assert F.readers_of({"ranker": "trees", "blocks": ["old", "read_ms", "read_hsb"]}) == ["ms", "hsb"]
    assert F.readers_of({"rules": {"who": 0.0}}) == []


def test_a_right_memory_on_top_is_among_the_first_five(pool):
    h = pool.half
    for pos, top, second, five in (F.of_rules(h, {}), F.of_marks(pool, pool.x["old"][:, 0])):
        hit = h.hits(pos)
        assert five[hit].all() and five.sum() > hit.sum()
        assert ((0 <= second) & (second <= 1 + 1e-9)).all()


def test_the_grid_finds_the_reader_that_knows():
    h = half()
    for q in h.qs:
        q.read_at = w_read.candidates(q)
        gold = q.z["r_gold"][q.read_at]
        q.read = {"ms": np.where(gold, 4.0, -4.0), "hs": np.where(gold, -1.0, 1.0)}
    g = G.grid(h, {"who": 0.0}, ("hs", "ms"))
    assert g["the best reader"][0] == "ms" and np.max(g["alone"]["ms"]) > g["without a reader"] > np.max(g["alone"]["hs"][-1])
    assert np.shape(g["alone"]["hs"]) == (len(G.WEIGHTS), len(G.BEST)) and list(g["pairs"]) == ["ms+hs"]


def test_what_is_chosen_for_a_data_set_never_saw_it():
    h = half()
    ok = np.zeros((3, len(h.no)), dtype=bool)
    ok[1], ok[2] = h.source == "beam", h.source == "longmemeval"           # each is right on one data set only
    r = M.carried(h, ok, ok[0], ["none", "beam", "long"], np.ones(3, dtype=bool))
    assert r["picks"] == {"longmemeval": "beam", "beam": "long"} and r["c3"] == 0.0


def test_a_reader_may_be_given_what_the_rules_put_first():
    final = {"rules": {"who": 0.0, "read": {"hsb.direct": 0.5}, "best": 3}}
    pick = w_read.picked_by(final)
    for q in half(8).qs:
        s, at = C.score(q, {"who": 0.0}), pick(q)
        assert len(at) <= 3 and (np.diff(at) > 0).all() and (s[at] > 0).all()
        assert s[at].min(initial=np.inf) >= np.delete(s, at).max(initial=0.0) or not len(at)
