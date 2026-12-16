import pytest

from brain.calc import bm25
from brain.calc import combo as C
from brain.calc import atype as A


@pytest.fixture(scope="module")
def kiwi():
    from kiwipiepy import Kiwi
    return Kiwi()


def toks(kiwi, text):
    return kiwi.tokenize(text)


# ---------------------------------------------------------------- question type

@pytest.mark.parametrize("query, want", [
    ("그 가방 얼마였지?", A.QUANTITY),
    ("사과를 몇 개 샀더라?", A.QUANTITY),
    ("민수랑 언제 만났지?", A.TIME),
    ("며칠에 이사했어?", A.TIME),
    ("누가 케이크를 줬지?", A.PERSON),
    ("누구랑 영화 봤더라?", A.PERSON),
    ("누구와 점심 먹었지?", A.PERSON),
    ("우산을 어디에 뒀지?", A.PLACE),
    ("어디서 신발 샀어?", A.PLACE),
    ("지난주에 뭐 먹었지?", None),
    ("왜 늦었더라?", None),
])
def test_question_type_from_interrogatives(kiwi, query, want):
    assert A.question_type(query, kiwi) == want


def test_question_type_is_the_first_interrogative(kiwi):
    assert A.question_type("언제 어디서 만났지?", kiwi) == A.TIME
    assert A.question_type("어디서 언제 만났지?", kiwi) == A.PLACE


# ---------------------------------------------------------------- detectors

def test_quantity_detector(kiwi):
    assert A.holds_quantity(toks(kiwi, "커피 값으로 4500원을 냈다"))
    assert A.holds_quantity(toks(kiwi, "삼만 원을 빌려줬다"))
    assert A.holds_quantity(toks(kiwi, "책을 오 권 샀다"))
    # native numerals are not in the list, and no number means no quantity
    assert not A.holds_quantity(toks(kiwi, "사과를 다섯 개 샀다"))
    assert not A.holds_quantity(toks(kiwi, "오늘은 날씨가 좋았다"))
    # 일 as "work" is a noun, not a numeral word
    assert not A.holds_quantity(toks(kiwi, "일 처리가 늦었다"))


def test_time_detector(kiwi):
    assert A.holds_time(toks(kiwi, "5월 3일에 이사했다"))
    assert A.holds_time(toks(kiwi, "오후 3시에 만났다"))
    assert A.holds_time(toks(kiwi, "2021년에 입사했다"))
    assert A.holds_time(toks(kiwi, "토요일에 등산을 갔다"))
    assert A.holds_time(toks(kiwi, "어제 영화를 봤다"))
    assert A.holds_time(toks(kiwi, "그저께 비가 왔다"))
    # a number with another unit is not a time
    assert not A.holds_time(toks(kiwi, "커피 3잔을 마셨다"))
    assert not A.holds_time(toks(kiwi, "카페에서 책을 읽었다"))


def test_person_detector_skips_names_in_the_query(kiwi):
    q = A.query_forms("민수는 누구랑 갔지?", kiwi)
    assert A.holds_person(toks(kiwi, "민수는 지현이랑 부산에 갔다"), q)
    assert not A.holds_person(toks(kiwi, "민수는 혼자 바다에 갔다"), q)
    assert not A.holds_person(toks(kiwi, "친구랑 영화를 봤다"), frozenset())


def test_place_detector_needs_a_proper_noun_with_a_locative(kiwi):
    q = A.query_forms("민수는 어디에 갔지?", kiwi)
    assert A.holds_place(toks(kiwi, "민수는 부산에 갔다"), q)
    assert A.holds_place(toks(kiwi, "민수는 서울에서 일한다"), q)
    # a proper noun without 에/에서, or the query's own name, is not a place
    assert not A.holds_place(toks(kiwi, "민수는 지현이를 만났다"), q)
    assert not A.holds_place(toks(kiwi, "민수에게 전화했다"), q)
    assert not A.holds_place(toks(kiwi, "집에 갔다"), q)


def test_holds_dispatches_on_type(kiwi):
    assert A.holds(A.TIME, "어제 만났다", kiwi)
    assert not A.holds(A.QUANTITY, "어제 만났다", kiwi)
    assert not A.holds(None, "어제 만났다", kiwi)


# ---------------------------------------------------------------- the rule

def _hop(cands):
    return {"candidates": cands}


TEXTS = ["민지 담임은 최수진 선생님이다",       # 0 bridge: no time
         "최수진 선생님은 교무실에 계신다",      # 1 shares the entity, no time
         "최수진 선생님은 3월에 퇴직하셨다",     # 2 shares the entity, holds a time
         "점심은 국수였다"]                      # 3


def test_rule_fires_to_the_best_candidate_holding_the_type(kiwi):
    q = "민지 담임은 언제 퇴직했지?"
    info = A.decide(q, 0, _hop([(1, 0.5), (2, 0.5)]), TEXTS, kiwi)
    assert info["qtype"] == A.TIME and info["top_holds"] is False
    assert info["fired"] and info["answer"] == 2 and [p for p, _ in info["typed"]] == [2]


def test_rule_stays_shut_when_top_holds_type_or_no_candidate_does(kiwi):
    q = "민지 담임은 언제 퇴직했지?"
    # the top already holds a time
    info = A.decide(q, 2, _hop([(1, 0.5)]), TEXTS, kiwi)
    assert info["top_holds"] and not info["fired"] and info["answer"] == 2
    # no candidate holds a time
    info = A.decide(q, 0, _hop([(1, 0.5), (3, 0.1)]), TEXTS, kiwi)
    assert not info["fired"] and info["answer"] == 0
    # no interrogative: never fires
    info = A.decide("민지 담임 선생님 소식", 0, _hop([(2, 0.5)]), TEXTS, kiwi)
    assert info["qtype"] is None and not info["fired"] and info["answer"] == 0


def test_atype_uses_hop_candidates_without_coverage_gate(kiwi):
    texts = TEXTS
    tk = [bm25.tokenize(t, kiwi) for t in texts]
    ids = [f"e{i:03d}" for i in range(len(texts))]
    q = "민지 담임 최수진 선생님은 언제 퇴직했지?"
    qt = bm25.tokenize(q, kiwi)
    scores = bm25.bm25_scores(bm25.bm25_index(tk), qt)
    # the query names 최수진, so it is not a bridge entity: no candidates
    info = A.atype(q, qt, 0, texts, tk, ids, scores, kiwi)
    assert not info["fired"]
    q = "민지 담임은 언제 퇴직했지?"
    qt = bm25.tokenize(q, kiwi)
    scores = bm25.bm25_scores(bm25.bm25_index(tk), qt)
    info = A.atype(q, qt, 0, texts, tk, ids, scores, kiwi)
    assert info["fired"] and info["answer"] == 2


COMBO = ("none", "bm25", "none", "none", None, "none", "fixed")


def _store(kiwi):
    eps = [{"id": f"e{i:03d}", "run": i, "text": t} for i, t in enumerate(TEXTS)]
    return C.ingest(eps, "none", kiwi)


def test_recall_answers_with_the_typed_hop_and_keeps_b_abstention(kiwi):
    store = _store(kiwi)
    query = "민지 담임은 언제 퇴직했지?"
    assert C.recall(COMBO, store, query, 10, kiwi, {"threshold": -1e9})[0] == "e000"
    answer, ranking, info = A.recall(COMBO, store, query, 10, kiwi, {"threshold": -1e9})
    assert info["fired"] and answer == "e002" and ranking[0][1] == ["e002"]
    answer, _, info = A.recall(COMBO, store, query, 10, kiwi, {"threshold": 1e9})
    assert answer is None and info["fired"]
    # at now=1 only the bridge and one untyped candidate exist: nothing to move to
    answer, _, info = A.recall(COMBO, store, query, 1, kiwi, {"threshold": -1e9})
    assert answer == "e000" and not info["fired"]
