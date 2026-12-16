import math

import pytest

from brain.calc import hs_resolve as hr


def m(text, run=1, co=(), entity="x"):
    return {"text": text, "run": run, "co": list(co), "entity": entity}


def test_trigrams_lowercase_and_short_texts():
    assert hr.trigrams("ABcd") == {"abc", "bcd"}
    assert hr.trigrams("LA") == {"la"}
    assert hr.trigrams("") == set()


def test_trigram_jaccard():
    assert hr.trigram_jaccard("PostgreSQL", "postgresql") == 1.0
    assert hr.trigram_jaccard("TH", "TH2") == 0.0
    assert hr.trigram_jaccard("", "") == 0.0


def test_name_ratio_ignores_case():
    assert hr.name_ratio("Amygdala", "amygdala") == 1.0


def test_degrees_count_mentions_once_each():
    deg = hr.degrees([m("a", co=["p", "q", "p"]), m("b", co=["p"])])
    assert deg == {"p": 2, "q": 1}


def test_co_overlap_weights_by_inverse_sqrt_degree():
    deg = {"p": 4, "q": 1}
    # intersection {p}: 1/2; union {p, q}: 1/2 + 1
    assert hr.co_overlap(["p"], ["p", "q"], deg) == pytest.approx(0.5 / 1.5)
    assert hr.co_overlap([], [], deg) == 0.0
    assert hr.co_overlap(["p"], ["p"], deg) == 1.0


def test_time_score():
    assert hr.time_score(3, 3) == 1.0
    assert hr.time_score(3, 10) == 0.0
    assert hr.time_score(10, 3) == 0.0
    assert hr.time_score(1, 8 - 3.5) == pytest.approx(0.5)


def test_score_components():
    deg = {"p": 1}
    a, b = m("abc", run=1, co=["p"]), m("abc", run=1, co=["p"])
    assert hr.score(a, b, deg) == pytest.approx(1.0)
    c = m("abc", run=100, co=[])
    assert hr.score(a, c, deg) == pytest.approx(0.5)


def test_same_entity_threshold_and_prefilter():
    deg = {"p": 1}
    # identical name only: 0.5 < 0.6
    assert not hr.same_entity(m("Seoul", run=1), m("SEOUL", run=40), deg)
    # identical name and same run: 0.5 + 0.2 = 0.7
    assert hr.same_entity(m("Seoul", run=1), m("SEOUL", run=1), deg)
    # pre-filter blocks even a perfect context match
    assert not hr.same_entity(m("편도체", co=["p"]), m("amygdala", co=["p"]), deg)


def test_threshold_uses_rounding():
    # a score of exactly 0.6 merges (>= after rounding to 6 places)
    deg = {"p": 1, "q": 1, "r": 1}
    a = m("abc", run=1, co=["p", "q"])
    b = m("abc", run=99, co=["p", "r"])
    assert math.isclose(hr.score(a, b, deg), 0.6)
    assert hr.same_entity(a, b, deg)


def test_baseline_same():
    assert hr.baseline_same(m("Git Hub"), m("github"))
    assert not hr.baseline_same(m("Git"), m("GitHub"))


def test_pair_metrics():
    ms = [m("a", entity="1"), m("a", entity="1"), m("a", entity="2")]
    out = hr.pair_metrics(ms, hr.baseline_same)
    assert (out["tp"], out["fp"], out["fn"]) == (1, 2, 0)
    assert out["precision"] == pytest.approx(1 / 3)
    assert out["recall"] == 1.0


def test_script_and_cross_script_recall():
    assert hr.script("편도체") == "hangul"
    assert hr.script("Amg") == "latin"
    assert hr.script("25") == "other"
    ms = [m("편도체", entity="a"), m("amygdala", entity="a"), m("Amygdala", entity="a")]
    recall, total = hr.cross_script_recall(ms, hr.baseline_same)
    assert (recall, total) == (0.0, 2)
