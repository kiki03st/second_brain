import itertools

import pytest

from brain.calc import hs_observation as ho


def fact(i, value, run, ended=False, subject="결제 서버", attribute="담당자"):
    return {"id": f"f{i}", "subject": subject, "attribute": attribute, "value": value,
            "run": run, "ended": ended, "text": f"{subject}의 {attribute}: {value}"}


def test_effects_in_run_order():
    facts = [fact(1, "김민수", 1), fact(2, "김민수", 3), fact(3, "이서연", 5),
             fact(4, "이서연", 7), fact(5, "이서연", 9, ended=True)]
    obs, effects = ho.consolidate(facts)
    assert effects == ["create", "repeats", "changes", "repeats", "ends"]
    v = ho.observation_view(obs[("결제 서버", "담당자")])
    assert v["value"] == "이서연"
    assert v["ended"] and v["ended_run"] == 9
    assert v["proof_count"] == 2
    assert (v["first_run"], v["last_run"]) == (1, 9)
    assert v["history"] == [{"value": "김민수", "from_run": 1, "to_run": 3},
                            {"value": "이서연", "from_run": 5, "to_run": 7}]


def test_result_does_not_depend_on_arrival_order():
    facts = [fact(1, "A", 1), fact(2, "B", 4), fact(3, "B", 6), fact(4, "A", 8),
             fact(5, "A", 10, ended=True), fact(6, "x", 2, subject="웹 앱")]
    reference = ho.views(ho.consolidate(facts)[0])
    for perm in itertools.permutations(facts):
        assert ho.views(ho.consolidate(list(perm))[0]) == reference
    assert reference[("결제 서버", "담당자")]["value"] == "A"
    assert reference[("결제 서버", "담당자")]["history"][-1] == {
        "value": "A", "from_run": 8, "to_run": 8}


def test_earlier_run_arriving_late_does_not_change_value():
    obs, effects = ho.consolidate([fact(1, "새 값", 10), fact(2, "옛 값", 2)])
    assert effects == ["create", "changes"]
    assert ho.current_value(obs, "결제 서버", "담당자") == "새 값"


def test_value_after_end_reopens():
    obs, _ = ho.consolidate([fact(1, "A", 1), fact(2, "A", 3, ended=True), fact(3, "B", 5)])
    v = ho.observation_view(obs[("결제 서버", "담당자")])
    assert v["value"] == "B" and not v["ended"] and v["ended_run"] is None


def test_end_alone_keeps_its_value_and_duplicate_ids_count_once():
    obs, effects = ho.consolidate([fact(1, "A", 4, ended=True)])
    assert effects == ["create"]
    assert ho.observation_view(obs[("결제 서버", "담당자")])["ended"]
    obs, effects = ho.consolidate([fact(1, "A", 1), fact(1, "A", 1)])
    assert effects == ["create", "repeats"]
    assert ho.observation_view(obs[("결제 서버", "담당자")])["proof_count"] == 1


def test_add_fact_does_not_mutate():
    before = {}
    after, _ = ho.add_fact(before, fact(1, "A", 1))
    assert before == {} and len(after) == 1
    assert ho.current_value(after, "없음", "담당자") is None
    with pytest.raises(ValueError):
        ho.observation_view([])


def test_baseline_picks_best_text_match_first_on_ties():
    facts = [fact(1, "가나다라마바", 1), fact(2, "김", 2), fact(3, "이", 3)]
    assert ho.baseline_current_value(facts, "결제 서버", "담당자") == "김"
    assert ho.baseline_current_value([], "결제 서버", "담당자") is None


def test_duplicate_pairs_and_precision_recall():
    texts = {"a": "3월 매출 보고서를 공유 폴더에 올렸다", "b": "4월 매출 보고서를 공유 폴더에 올렸다",
             "c": "번역 검수는 외주 업체가 맡는다"}
    pred = ho.duplicate_pairs(texts, 0.6)
    assert pred == [("a", "b")]
    assert ho.precision_recall(pred, [("b", "a")]) == (1.0, 1.0)
    assert ho.precision_recall([], [("a", "b")]) == (1.0, 0.0)
    assert ho.jaccard(set(), set()) == 0.0
    assert ho.char_bigrams("A b") == {"ab"}
