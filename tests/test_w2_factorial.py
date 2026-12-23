"""The factorial: how parts are mixed, how a combination is chosen without the fold that judges it."""

import types

import numpy as np
import pytest

from bench import w_decide, w_factorial as F, w_ltr, w_run, w_select


class Arms:
    """One store, one question that finds something with the arm and one that does not."""

    def __init__(self):
        self.frames = [types.SimpleNamespace(lex=np.array([[4.0, 0, 2], [0, 5, 5]]), vis=np.ones((2, 3), dtype=bool))]
        self.arm = {"a": np.array([[0, 0.5, 1.0], [0, 0, 0]]), "b": np.array([[1.0, 0, 0], [0, 0, 1.0]])}

    def attainable(self):
        return [np.array([[10.0], [10.0]])]

    def get(self, name):
        return [self.arm[name]]


def lexical(cfg):
    return w_run.Bench.lexical(None, Arms(), cfg)[0]


def test_odds_of_one_part_are_its_convex_weight_and_an_empty_part_is_left_out():
    convex, odds = lexical({"w": {"a": 0.2}}), lexical({"odds": {"a": 0.25}})
    assert np.allclose(odds[0], convex[0])
    assert np.allclose(odds[1], [0, 5, 5]) and np.allclose(convex[1], [0, 4, 4])


def test_odds_of_two_parts_divide_by_the_parts_present():
    s = lexical({"odds": {"a": 0.25, "b": 0.5}})
    assert np.allclose(s[0], (np.array([4.0, 0, 2]) + 2.5 * np.array([0, 0.5, 1]) + 5 * np.array([1, 0, 0])) / 1.75)
    assert np.allclose(s[1], (np.array([0, 5.0, 5]) + 5 * np.array([0, 0, 1])) / 1.5)


def test_every_combination_once():
    c = F.combos()
    assert len(c) == 4 * 2 ** 6 * 11 + 5 * 11 == len(set(map(F.label, c)))
    assert F.label(c[0]) == "baseline" and F.spec(c[0]) == {} and F.size(c[0]) == 0
    x = ("length", ("word_pairs", "calendar"), "gate_agree")
    assert F.size(x) == 4 and F.spec(x) == {
        "lexical": "bm25:0.4:0.3", "calendar": True, "refuse": ["base", "agree"],
        "odds": {"pairs:o": 0.2 / 0.7, "pairs:u": 0.1 / 0.7}}
    assert F.expected(x, {"length": 1, "word_pairs": 2, "calendar": 4, "gate_agree": 8}) == 15


def table(inner, low, ok, folds):
    t = object.__new__(F.Table)
    t.names, t.inner, t.low, t.ok, t.folds = ("s",), inner, low, {"s": ok}, {"s": folds}
    t.combos = [("bm25", (), "thresholds"), ("bm25", ("bigrams",), "thresholds"), ("length", ("bigrams",), "gate")]
    return t


def test_the_choice_for_a_fold_reads_only_its_own_column():
    folds = np.arange(5)
    inner = np.full((3, 5), 0.5)
    inner[2, 0], inner[1, 1:] = 0.9, 0.8
    t = table(inner, np.zeros((3, 5)), np.array([[0] * 5, [1, 0, 1, 0, 1], [0, 1, 0, 1, 0]], dtype=bool), folds)
    ok, chosen = t.nested(t.best)
    assert chosen == [2, 1, 1, 1, 1] and ok["s"].tolist() == [False, False, True, False, True]


def test_floor_and_simplicity():
    t = table(np.zeros((3, 5)), np.zeros((3, 5)), np.zeros((3, 5), dtype=bool), np.arange(5))
    assert t.best(np.array([0.5, 0.6, 0.9]), np.array([0, 0, -0.01])) == 1
    assert t.simple(np.array([0.5, 0.6, 0.601]), np.zeros(3)) == 1
    assert t.simple(np.array([0.5, 0.6, 0.603]), np.zeros(3)) == 2


def test_effects_of_a_table_made_of_known_effects():
    g = np.zeros((len(F.LEXICAL), *(2,) * len(F.PARTS), len(F.REFUSE)))
    for i in np.ndindex(g.shape):
        g[i] = 0.01 * (i[0] == 1) + 0.02 * i[1] + 0.03 * i[2] - 0.005 * i[1] * i[2] + 0.04 * (i[-1] == 3)
    e = F.main_effects(g)
    assert e["length"] == pytest.approx(0.01) and e["word_pairs"] == pytest.approx(0.0175)
    assert e["gate_tail"] == pytest.approx(0.04) and e["calendar"] == pytest.approx(0)
    assert F.pair_effects(g)["word_pairs", "bigrams"] == pytest.approx(-0.005)
    assert F.pair_effects(g)["bigrams", "calendar"] == pytest.approx(0)


def test_learned_judge_equals_the_plain_judge_when_the_ranker_learns_nothing():
    rng = np.random.default_rng(1)
    n = 120
    folds, no, hit = np.arange(n) % 5, rng.random(n) < 0.4, rng.random(n) < 0.6
    rows = {"top": rng.random(n) + hit, "cov": rng.random(n), "other": rng.random(n) < 0.2,
            "window": np.zeros(n, dtype=bool), "hit": hit & ~no}
    out, inn = w_ltr.judged({w: rows for w in w_ltr.without(3)}, no, folds, {})
    a, b = w_select.judged(rows, no, folds, {})
    assert (out == a).all() and (inn == b).all()
    assert (a == w_decide.cross_fit(rows, no, folds)).all()
