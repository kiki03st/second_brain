"""The formulas of brain/calc/w3 on cases small enough to check by hand."""

import math

import numpy as np
import pytest

from brain.calc.w3 import blank, expect, nametag, opposite, separate, series, thread, window


def morphs(spec):
    """"가입/NNG 을/JKO" -> (form, tag, start, length), one character apart."""
    out, at = [], 0
    for w in spec.split():
        form, tag = w.rsplit("/", 1)
        out.append((form, tag, at, len(form)))
        at += len(form) + 1
    return out


# ---------------------------------------------------------------- expect

def test_surprise_counts_what_was_expected_and_is_missing():
    gone, habit, worst, z = expect.surprise([0.9, 0.5, 0.1], [True, False, False])
    assert gone == pytest.approx(math.log(2) - math.log(0.9))
    assert habit == pytest.approx(1 - gone / -(math.log(0.1) + math.log(0.5) + math.log(0.9)))
    assert worst == pytest.approx(math.log(2))
    assert z == pytest.approx((1 - 1.5) / math.sqrt(0.09 + 0.25 + 0.09))
    assert expect.surprise([], []) == (0.0, 1.0, 0.0, 0.0)


def test_a_word_is_worth_more_when_it_is_expected():
    w = expect.relevance_weight([2.0, 2.0, 2.0, 0.5], [0.5, 0.9, 0.1, 0.1])
    assert w[0] == pytest.approx(2.0) and w[1] == pytest.approx(2 + math.log(9)) and w[2] < w[0] and w[3] == 0


def test_the_slot_noun_and_the_question_word_are_described():
    x = expect.features(morphs("영화/NNG 의/JKG 감독/NNG 이름/NNG 은/JX ?/SF"))
    at = expect.NAMES.index
    assert x["이름"][at("closes the question")] == 1 and x["영화"][at("closes the question")] == 0
    assert x["이름"][at("last")] == 1 and x["감독"][at("second to last")] == 1 and x["영화"][at("first")] == 1
    y = expect.features(morphs("회의/NNG 시점/NNG 은/JX 언제/NP 이/VCP 야/EF ?/SF"))
    assert y["시점"][at("before the question word")] == 1 and y["시점"][at("closes the question")] == 0


def test_the_rate_learns_from_the_place_and_from_the_word_itself():
    x = np.array([[1.0], [1.0], [0.0], [0.0]] * 10)
    model = expect.fit(x, np.array([False, False, True, True] * 10))
    fresh = expect.rate(model, np.array([[1.0], [0.0]]), np.zeros(2), np.zeros(2))
    assert fresh[0] < 0.1 < 0.9 < fresh[1]
    known = expect.rate(model, np.array([[1.0]]), np.array([20.0]), np.array([20.0]))
    assert known[0] > 0.8


# ---------------------------------------------------------------- blank

def test_what_a_question_asks_for():
    ask = lambda s: blank.asked("", morphs(s))  # noqa: E731
    assert ask("참가자/NNG 는/JX 몇/MM 명/NNB 이/VCP 야/EF") == blank.NUMBER
    assert ask("몇/MM 월/NNB 에/JKB 끝나/VV") == blank.TIME and ask("몇/MM 시간/NNG") == blank.NUMBER
    assert ask("언제/NP 끝나/VV") == blank.TIME and ask("누구/NP 의/JKG 나이/NNG") is None
    assert ask("총/MM 금액/NNG 은/JX") == blank.NUMBER and ask("개최/NNG 시기/NNG 는/JX") == blank.TIME
    assert blank.asked("How many dogs does she have?", []) == blank.NUMBER
    assert blank.asked("When did he leave?", []) == blank.TIME and blank.asked("What did he buy?", []) is None
    assert blank.unit(morphs("몇/MM 명/NNB 이/JKS")) == "명" and blank.unit(morphs("언제/NP")) is None


def test_fillers_and_their_units():
    m = morphs("3/SN 월/NNB 에/JKB 두/MM 명/NNB 이/JKS")
    assert [(w, u) for _, w, u in blank.fillers("", m, blank.NUMBER)] == [(frozenset({"3"}), "월"), (frozenset({"두"}), "명")]
    assert [w for _, w, _ in blank.fillers("", m, blank.TIME)] == [frozenset({"3", "월"})]
    assert [w for _, w, _ in blank.fillers("She left last week with two dogs", [], blank.TIME)] == [frozenset({"last week"})]


# ---------------------------------------------------------------- opposite

def test_opposites_by_table_and_by_prefix():
    table = opposite.widened({"탈퇴": {"가입"}})
    assert opposite.opposed(["탈퇴", "회사"], {"가입", "회의"}, table) == ["탈퇴"]
    assert opposite.opposed(["구매"], {"판매"}, table) == ["구매"] and opposite.opposed(["판매"], {"판매"}, table) == []
    assert opposite.prefixed("가능", "불가능") and opposite.prefixed("비공개", "공개")
    assert not opposite.prefixed("미", "가미") and not opposite.prefixed("무대", "대")
    assert all(len(p) == 2 and p[0] != p[1] for p in opposite.PAIRS)


# ---------------------------------------------------------------- thread

def test_a_turn_carries_the_words_before_it():
    own = np.array([[True, False, False, False], [False, False, True, False]])
    back1, back2 = np.array([-1, 0, 1, 2]), np.array([-1, -1, 0, 1])
    c = thread.carried(own, (back1, back2), 0.5)
    assert np.allclose(c, [[1, 0.5, 0.25, 0], [0, 0, 1, 0.5]])
    assert np.allclose(thread.fresh(np.array([0.0, 2.0, 6.0]), 2.0), [0, 0.5, 0.75])


def test_kinds_of_question_words():
    assert thread.kinds("How many games did you play?") == {"count"} and thread.kinds("What time is it?") == {"when"}
    assert thread.kinds("Where is it and why?") == {"where", "why"} and thread.kinds("", ("언제", "뭐")) == {"when", "what"}


# ---------------------------------------------------------------- series, name tag, window, separate

def test_the_newest_member_of_a_series():
    topic, days, score = np.array([0.9, 1.0, 0.3, 0.95]), [1, 2, 9, 5], [0, 5, 0, 1]
    assert series.newest(topic, days, score, 1.0) == 1 and series.newest(topic, days, score, 0.9) == 3
    assert series.newest(topic, days, score, 0.2) == 2 and series.newest(np.zeros(3), [1, 2, 3], [0] * 3, 1.0) is None
    assert series.newest(np.ones(3), [4, 4, 1], [1, 2, 9], 1.0) == 1


def test_cues_of_the_end_of_a_series():
    assert series.asks_for_last("", ("마지막",)) and series.asks_for_last("When was the last time she ran?", ())
    assert not series.asks_for_last("What happened last night?", ())


def test_name_tags():
    tag = lambda text, s: nametag.tag(text, morphs(s), 4)  # noqa: E731
    assert tag("은사님 성함은 최병철 선생님이다.", "은사/NNG 님/XSN 성함/NNG 은/JX 최병철/NNP 선생/NNG 님/XSN 이/VCP 다/EF ./SF") == ("최병철",)
    assert tag("아들 이름이 시우다.", "아들/NNG 이름/NNG 이/JKS 시우다/NNP ./SF") == ("시우",)
    assert tag("요가원 이름은 온새라고 했다.", "요가원/NNG 이름/NNG 은/JX 온새/NNG 이/VCP 라고/EC 하/VV 었/EP 다/EF ./SF") == ("온새",)
    assert tag("누나는 한빛병원 간호사다.", "누나/NNG 는/JX 한빛/NNP 병원/NNG 간호사/NNG 이/VCP 다/EF ./SF") == ("한빛",)
    assert tag("요금이 구천 원이었다.", "요금/NNG 이/JKS 구천/NR 원/NNB 이/VCP 었/EP 다/EF ./SF") == ()
    assert tag("지호가 마지막 근무라고 인사했다.", "지호/NNP 가/JKS 근무/NNG 이/VCP 라고/EC 인사/NNG 하/XSV 었/EP 다/EF") == ()
    assert nametag.tag("My dog's name is Max", [("My", "SL", 0, 2), ("dog", "SL", 3, 3), ("Max", "SL", 17, 3)], 3) == ("Max",)
    assert nametag.tag("Is his name Max?", [("Max", "SL", 12, 3)], 2) == ()
    assert nametag.asks_for_name("", ("누구",)) and nametag.asks_for_name("What is her dog's name?", ())


def test_a_window_is_worth_what_it_leaves_out():
    assert window.power(100, 100) == pytest.approx(math.log(0.5 / 100.5 + 1)) and window.power(0, 0) == 0
    assert window.power(100, 1) > window.power(100, 10) > window.power(100, 60)
    text = "그저께랑 4월 초에 뭐 먹었지"
    assert {text[a:b] for a, b in window.spans(text)} == {"그저께", "4월 초"}


def test_words_that_tell_candidates_apart():
    part = np.array([[0.5, 0.5, 0.5, 0.0], [0.5, 0.0, 0.0, 0.5]])
    s = separate.among(part, [0, 1, 2], 3)
    shared, rare = math.log(0.5 / 3.5 + 1), math.log(2.5 / 1.5 + 1)
    assert np.allclose(s, [0.5, 0.5 * shared / (shared + rare), 0.5 * shared / (shared + rare), 0])
    assert not separate.among(part, [0], 3).any()


def test_the_first_to_bring_a_word_up():
    match = np.array([[True, True, False], [False, True, True], [False, False, False]])
    assert np.allclose(separate.first(match, np.array([1.0, 2.0, 1.0]), np.array([2, 1, 0])), [0, 0.25, 0.5])
