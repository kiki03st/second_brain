"""The formulas of brain/calc/w1 on cases small enough to check by hand."""

import math

import numpy as np
import pytest

from brain.calc.w1 import (calendar, chars, context, decision, feedback, lexical, ltr, proximity,
                           refusal, static)

TF = np.array([[1.0, 0.0, 2.0], [0.0, 1.0, 1.0]])
DL = np.array([4.0, 2.0, 6.0])
AVG, N, TOTAL = 4.0, 3, 12.0
DF, CF = np.array([2.0, 2.0]), np.array([3.0, 2.0])
IDF = np.log((N - DF + 0.5) / (DF + 0.5) + 1)


def test_bm25_part_and_plus():
    s = lexical.bm25_part(TF, IDF, DL, AVG)
    assert s[0, 0] == pytest.approx(IDF[0] * 2.2 / (1 + 1.2))
    assert s[0, 1] == 0
    plus = lexical.bm25_plus(TF, IDF, DL, AVG)
    assert plus[0] == pytest.approx(IDF[0] * (2.2 / 2.2 + 1.0))


def test_dph_klim_dirichlet_by_hand():
    f = 0.25
    dph = (1 - f) ** 2 / 2 * (math.log2(1 * 4 / 4 * 3 / 3) + 0.5 * math.log2(2 * math.pi * 1 * 0.75))
    assert lexical.dph(TF, CF, DL, AVG, N)[0] == pytest.approx(dph)
    klim = 1 * math.log2((2 / 5) / (1 / 4)) * math.log2((1 / 2) / (2 / 12))
    assert lexical.dfree_klim(np.array([[1.0]]), np.array([2.0]), np.array([4.0]), 12.0)[0] == pytest.approx(
        math.log2((2 / 5) / (1 / 4)) * math.log2((1 / 4) / (2 / 12)))
    assert klim > 0
    d = lexical.dirichlet(np.array([[1.0]]), np.array([2.0]), np.array([4.0]), 12.0, mu=10.0)
    assert d[0] == pytest.approx(math.log2(1 + 1 / (10 * 2 / 12)) + math.log2(10 / 14))


def test_scores_are_zero_without_a_match():
    empty = np.zeros((2, 3))
    for s in (lexical.bm25_plus(empty, IDF, DL, AVG), lexical.dph(empty, CF, DL, AVG, N),
              lexical.dfree_klim(empty, CF, DL, TOTAL), lexical.dirichlet(empty, CF, DL, TOTAL),
              lexical.tf_ldp(empty, DF, DL, AVG, N), lexical.bmx(empty, DF, DL, AVG, N)):
        assert np.array_equal(s, np.zeros(3))


def test_bmx_rewards_covering_more_terms():
    s = lexical.bmx(TF, DF, np.array([4.0, 4.0, 4.0]), AVG, N)
    assert s[2] > s[0] and s[2] > s[1]


def test_proximity():
    a, b = np.array([1, 7]), np.array([2, 20])
    assert proximity.ordered_count(a, b) == 1
    assert proximity.unordered_count(a, b, 8) == 2
    assert proximity.min_distance([a, b]) == 1
    assert proximity.min_distance([a, []]) == math.inf
    assert proximity.tao_zhai(0) == pytest.approx(math.log(1.3))
    assert proximity.tao_zhai(math.inf) == pytest.approx(math.log(0.3))


def test_bigrams():
    assert chars.bigrams("아이비가 A급 봄") == ["아이", "이비", "비가", "급", "봄"]


def test_soft_lexical_only_fills_missing_terms():
    exact = np.array([[2.0, 0.0]])
    sim = np.array([[1.0, 0.8]])
    s = static.soft_lexical(exact, sim, np.array([3.0]), weight=0.5, floor=0.6)
    assert s[0] == 2.0 and s[1] == pytest.approx(0.5 * 3.0 * 0.5)


def test_neighbours_follow_turn_numbers_not_storage_order():
    ids = ["c:D1:1", "c:D1:10", "c:D1:2", "c:D2:1"]
    prev, nxt = context.neighbours(ids, [1, 1, 1, 5], ["A", "A", "B", "A"])
    assert list(prev) == [-1, 2, 0, -1] and list(nxt) == [2, -1, 1, -1]
    prev, nxt = context.neighbours(ids, [1, 1, 1, 5], [None] * 4)
    assert set(prev) == set(nxt) == {-1}


def test_listener_only():
    assert context.listener_only("John: Way to go, that race of yours sounds great!")
    assert not context.listener_only("John: I ran the race you told me about.")
    assert not context.listener_only("John: The race was long.")


@pytest.mark.parametrize("text,want", [
    ("What did she do on 9 November, 2022?", (294, 294)),
    ("What did she do in July?", (163, 193)),
    ("What happened the week before 9 November 2022?", (287, 293)),
    ("What had she done by 9 November, 2022?", (1, 294)),
    ("What did she do after November 9, 2022?", (294, 400)),
    ("2022년 11월 9일에 무엇을 했지?", (294, 294)),
    ("What did she do in 2010?", None), ("Who may march at 5 pm?", None),
    ("How many pets will he have as of December 2023?", None),
])
def test_calendar(text, want):
    got = calendar.find(text, "2022-01-20", 400)
    assert (got and got[:2]) == want


def test_calendar_nearness():
    assert calendar.nearness([10, 17, 24, 27, None, 6], (10, 10)) == pytest.approx(
        [1.0, 1.0, 0.0, 0.0, 0.0, 1 - 4 / 7])


def test_refusal_model_learns_a_plain_rule():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(400, 2))
    hit = x[:, 0] > 0
    model = decision.fit(x, hit, ~hit, np.ones(400, dtype=bool))
    assert (decision.answers(model, x, np.ones(400, dtype=bool)) == hit).mean() > 0.97
    assert decision.fit(x, np.ones(400, dtype=bool), np.zeros(400, dtype=bool), np.ones(400, dtype=bool)) is None


def test_gumbel_tail_grows_with_the_gap():
    base = np.array([1, 1.2, 0.8, 1.1, 0.9])
    assert decision.gumbel_tail(np.append(base, 5.0)) > decision.gumbel_tail(np.append(base, 1.3))


def test_ranker_orders_by_the_useful_sign():
    rng = np.random.default_rng(1)
    rows, weights = [], []
    for _ in range(200):
        x = rng.normal(size=(6, 3))
        gold = np.zeros(6, dtype=bool)
        gold[np.argmax(x[:, 1])] = True
        d, w = ltr.pairs(x, gold)
        rows.append(d)
        weights.append(w)
    w = ltr.fit(np.concatenate(rows), np.concatenate(weights), l2=0.1)
    assert w[1] > 5 * max(abs(w[0]), abs(w[2]))


def test_rm3_keeps_half_the_weight_on_the_question():
    q = feedback.rm3([{"a": 2, "b": 2}], [4], [1.0], ["a"], terms=2, original=0.5)
    assert q == pytest.approx({"a": 0.75, "b": 0.25})


def test_rem_odds_match_the_published_worked_numbers():
    """The survey's hand calculation for 590 memories: three rare matches and two misses give 5.15, two
    matches and three misses 0.11, two matches and one miss 1.22 (one memory counted)."""
    def odds(dfs, missing):
        n = 590
        match = np.zeros((len(dfs) + missing, n), dtype=bool)
        match[:len(dfs), 0] = True
        p = np.array(dfs + [1.0] * missing)
        lam = refusal.rem_log_odds(match, p, n)
        return math.exp(lam) - (n - 1) / n * 0.3 ** (len(dfs) + missing)     # drop the empty traces
    assert odds([6, 12, 30], 2) == pytest.approx(5.15, abs=0.005)
    assert odds([6, 12], 3) == pytest.approx(0.11, abs=0.005)
    assert odds([6, 12], 1) == pytest.approx(1.22, abs=0.01)


def test_tail_e_value_and_robust_z_see_an_outlier():
    rng = np.random.default_rng(0)
    base = rng.exponential(size=500)
    assert refusal.tail_log_e(np.append(base, 30.0)) < -10 < refusal.tail_log_e(np.append(base, 7.0))
    assert refusal.robust_z(np.array([1, 1.1, 0.9, 0, 0, 5.0]), 0.01) > 20
    assert refusal.robust_z(np.zeros(4), 0.01) == 0


def test_agreement():
    parts = np.array([[2.0, 0, 0], [0, 1.0, 0]])
    share, same = refusal.agreement(parts, k=1)
    assert share == 0.5 and same == 0.5
    assert refusal.agreement(parts[:1]) == (1.0, 1.0)


def test_speaker_contrast():
    s = np.array([3.0, 5.0, 1.0])
    assert refusal.speaker_contrast(s, np.array([1, 0, 0], bool), np.array([0, 1, 1], bool)) == -2.0
    assert refusal.speaker_contrast(s, np.zeros(3, bool), np.array([0, 1, 1], bool)) == -5.0


def test_facets_and_mismatch():
    q = refusal.facets("When did Mel visit Paris in 2021?", [])
    assert q == ({"2021"}, {"mel", "paris"}, False)
    m = refusal.facets("Mel: I didn't go to Rome in 2020.", [])
    assert m[0] == {"2020"} and "rome" in m[1] and m[2]
    assert refusal.mismatch(q, m) == (1.0, 1.0, 1.0)
    assert refusal.mismatch(q, q) == (0.0, 0.0, 0.0)
    ko = refusal.facets("\uc11c\uc6b8\uc5d0 \uac00\uc9c0 \uc54a\uc558\ub2e4", [("\uc11c\uc6b8", "NNP", 0, 2), ("\uac00", "VV", 4, 1), ("\uc54a", "VX", 7, 1)])
    assert ko == (set(), {"\uc11c\uc6b8"}, True)
