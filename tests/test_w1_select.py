"""The word tables, the translation model, the learned rankers' bookkeeping and the nested choice, on
inputs small enough to check by hand."""

import types

import numpy as np
import pytest

from bench import w_decide, w_frames, w_ltr, w_model1, w_run, w_select, w_tables, w_techniques
from brain.calc.w1 import hub, translate


# ---------------------------------------------------------------- Model 1

def test_model1_links_the_words_that_go_together():
    pairs = [(["dog"], ["puppy", "run"]), (["dog"], ["puppy"]), (["car"], ["auto", "run"]), (["car"], ["auto"])]
    q, d, share, sig = translate.train(pairs * 5, [k for k in range(20)])
    t = {(a, b): (x, s) for a, b, x, s in zip(q, d, share, sig)}
    assert t["dog", "puppy"][0] > 0.9 and t["car", "auto"][0] > 0.9
    assert t["dog", "puppy"][1] and not t["dog", "run"][1]
    sums = {}
    for (a, b), (x, _) in t.items():
        sums[b] = sums.get(b, 0) + x
    assert all(abs(v - 1) < 1e-9 for v in sums.values())


def test_a_pair_seen_in_one_text_is_never_significant():
    # 1 of 1 and 1 of 1 in 1000 texts: probability 1 / 1000, above 0.1 / 1000
    assert not translate.unlikely([1], [1], [1], 1000)[0]
    # 3 of 3 and 3 of 3 in 1000 texts: 1 / C(1000, 3)
    assert translate.unlikely([3], [3], [3], 1000)[0]


def test_explain_and_score_by_hand():
    post = {"puppy": (np.array([0]), np.array([2.0])), "dog": (np.array([1]), np.array([1.0]))}
    length = np.array([4.0, 2.0])
    s = translate.explain({"puppy": 0.5}, "dog", 0.4, post, length)
    assert np.allclose(s, [(0.6 * 0.5 * 2) / 4, 0.4 / 2])
    score, top = translate.score(np.array([s]), [0.1], lam=0.5)
    assert np.allclose(score, np.log1p(s * 10)) and top == pytest.approx(np.log1p(10))


def test_sentence_holds_the_answer():
    text = "첫 문장이다. 둘째 문장에 답이 있다. 셋째."
    assert w_model1.sentence(text, text.index("답이")) == "둘째 문장에 답이 있다."
    assert w_model1.sentence(text, 0) == "첫 문장이다."
    assert w_model1.sentence(text, len(text) - 1) == "셋째."


# ---------------------------------------------------------------- word tables

class Space:
    def __init__(self, **v):
        self.v = {k: np.array(x, dtype=float) for k, x in v.items()}

    def vector(self, w):
        return self.v.get(w)


def test_vector_table_uses_cosine_dictionary_and_veto():
    ko = Space(월급=[1, 0], 봉급=[0.8, 0.6], 크다=[1, 0], 작다=[1, 0])
    t = w_tables.Vectors((ko, Space()), same={"월급": {"급여"}}, opposite={"크다": {"작다"}})
    asked, vocab = [("월급", "월급"), ("크", "크다")], [("급여", "급여"), ("봉급", "봉급"), ("작", "작다"), ("월급", "월급")]
    m = t.matrix(asked, vocab, (0.75, 0.75))
    assert m[0, 1] == pytest.approx(0.8) and m[0, 0] == w_tables.DICT and m[0, 3] == pytest.approx(1.0)
    assert (1, 2) not in m


def test_near_counts_other_words_only():
    f = types.SimpleNamespace(
        texts=["봉급 봉급 월급", "급여"], author=[None, None], queries=[{"text": "월급"}],
        morph={"봉급 봉급 월급": [("봉급", "NNG", 0, 2), ("봉급", "NNG", 3, 2), ("월급", "NNG", 6, 2)],
               "급여": [("급여", "NNG", 0, 2)], "월급": [("월급", "NNG", 0, 2)]})
    t = w_tables.Vectors((Space(월급=[1, 0], 봉급=[0.8, 0.6]), Space()), same={"월급": {"급여"}})
    near = w_tables.Near(f, t, (0.75, 0.75))
    assert np.allclose(near.tf(0, ["월급"], 2), [[1.6, 0.7]])
    assert np.allclose(near.tf(0, ["월급", "없는말"], 1), [[1.6], [0.0]])


def test_hub_radius_leaves_the_memory_itself_out():
    share = np.array([[1.0, 0.2, 0.0], [0.4, 1.0, 0.1], [0.6, 0.0, 1.0]])
    assert np.allclose(hub.radius(share, 1), [0.6, 0.2, 0.1])
    assert np.allclose(hub.radius(share, 10), [0.5, 0.1, 0.05])
    assert hub.radius(np.ones((1, 1))).tolist() == [0.0]


# ---------------------------------------------------------------- techniques and the nested choice

def test_every_technique_is_a_known_configuration():
    keys = {"lexical", "w", "add", "cover", "listener", "calendar", "refuse"}
    for name, (slot, settings) in w_techniques.STAGE1.items():
        assert 1 <= len(settings) <= 4 and slot, name
        assert all(set(c) <= keys for c in settings), name
        for c in settings:
            assert sum((c.get("w") or {}).values()) < 1
            assert all(g in w_run.SIGNS for g in c.get("refuse", ()))


def test_merge_joins_arms_and_refuses_two_scorers():
    a = w_techniques.merge({"w": {"x": 0.1}}, {"w": {"y": 0.2}, "listener": 0.5})
    assert a == {"w": {"x": 0.1, "y": 0.2}, "listener": 0.5}
    with pytest.raises(ValueError):
        w_techniques.merge({"lexical": "dph"}, {"lexical": "bmx"})


def test_judged_never_sees_the_fold_it_scores():
    folds = np.repeat(np.arange(5), 4)
    seen = []

    def fit(rows, no, idx):
        seen.append(frozenset(folds[idx].tolist()))
        return seen[-1]

    def apply(rows, m):
        # answers everything, but a decision fitted on a question's own fold would show up as refusal
        return ~np.isin(folds, list(m))
    rows, no = {"hit": np.ones(20, dtype=bool), "top": np.ones(20)}, np.zeros(20, dtype=bool)
    saved = w_run.decider
    w_run.decider = lambda cfg: (fit, apply)
    try:
        outer, inner = w_select.judged(rows, no, folds, {})
    finally:
        w_run.decider = saved
    assert outer.all()
    assert all(inner[k][folds != k].all() for k in range(5))
    assert {len(s) for s in seen} == {3, 4} and len(seen) == 15


def test_verdict_rules():
    def r(delta, lo, sets):
        return {"sets": {"mean": {"delta": delta, "lo": lo}, **{str(k): {"delta": d} for k, d in enumerate(sets)}}}
    assert w_select.verdict(r(0.01, 0.002, [0.0, 0.02])) == "pass"
    assert w_select.verdict(r(0.01, -0.002, [0.0, 0.02])) == "candidate"
    assert w_select.verdict(r(0.0005, -0.002, [0.0, 0.001])) == "fail"
    assert w_select.verdict(r(0.01, 0.002, [-0.006, 0.026])) == "fail"


# ---------------------------------------------------------------- learned rankers

def test_reorder_puts_the_likeliest_group_first_and_keeps_fixed_questions():
    c = {"q": np.array([0, 0, 1, 1]), "y": np.array([False, True, True, False]), "cov": np.array([.1, .2, .3, .4]),
         "other": np.array([True, False, True, False]), "pos": np.array([5, 6, 7, 8]), "fixed": [1], "n": 3}
    old = {"top": np.array([9.0, 8.0, -np.inf]), "rank": np.array([2, 1, 0]), "cov": np.array([.1, .3, 1.0]),
           "other": np.array([True, True, False]), "window": np.zeros(3, bool), "pos": np.array([5, 7, -1])}
    r = w_ltr.reorder(c, np.array([0.2, 0.7, 0.1, 0.9]), old)
    assert r["pos"].tolist() == [6, 7, -1] and r["rank"].tolist() == [1, 1, 0]
    assert r["top"].tolist() == [0.7, 0.1, -np.inf] and r["hit"].tolist() == [True, True, False]


def test_stitch_takes_each_fold_from_its_own_rows():
    folds = np.array([0, 1, 1, 2])
    out = w_ltr._stitch({0: {"a": np.zeros(4)}, 1: {"a": np.ones(4)}, 2: {"a": np.full(4, 2.0)}}, folds)
    assert out["a"].tolist() == [0, 1, 1, 2]


def test_concat_drops_the_per_store_maps():
    r = {"top": np.zeros(2), "scores": np.zeros((2, 3)), "member": {}, "via": {}}
    assert list(w_frames.concat([r, r])) == ["top"]
    assert w_decide.folds_of(["a", "b", "a"])[0] == w_decide.folds_of(["a", "b", "a"])[2]


def test_a_committee_answers_with_the_mean_of_its_members():
    rng = np.random.default_rng(0)
    q = np.repeat(np.arange(200), 5)
    x = rng.random((1000, 4))
    y = x[:, 0] == np.repeat(x[:, 0].reshape(200, 5).max(axis=1), 5)
    cands, folds = {"s": {"x": x, "y": y, "q": q, "n": 200}}, {"s": np.arange(200) % 5}
    three = w_ltr.fit_trees(cands, folds, (0,), committee=3)
    p = three.predict_proba(x)
    assert len(three.models) == 3 and np.allclose(p, np.mean([m.predict_proba(x) for m in three.models], axis=0))
    assert not np.allclose(three.models[0].predict_proba(x), three.models[1].predict_proba(x))
    assert np.array_equal(p, w_ltr.fit_trees(cands, folds, (0,), committee=3).predict_proba(x))
    held = np.isin(q, np.arange(0, 200, 5))
    top = (p[:, 1].reshape(200, 5).argmax(axis=1) == x[:, 0].reshape(200, 5).argmax(axis=1))[::5]
    assert held.sum() == 200 and top.mean() > 0.5                        # by chance 0.2
