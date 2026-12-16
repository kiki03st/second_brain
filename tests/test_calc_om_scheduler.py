import pytest

from brain.calc import om_scheduler as om

TEXTS = {
    "a": "배포 스크립트", "b": "테스트 결과", "c": "로그 수집기", "d": "메일 알림",
    "e": "캐시 설정", "f": "배포 로그 배포",
}


def test_importance_formula_and_caps():
    assert om.importance(om.Entry(2, 0, 0)) == pytest.approx(1.8)
    assert om.importance(om.Entry(0, 4, 0)) == pytest.approx(4 * 0.05 * 0.05)
    assert om.importance(om.Entry(0, 1000, 0)) == pytest.approx(5 * 0.05)
    assert om.importance(om.Entry(0, 0, 3)) == pytest.approx(3 * 0.05 * 0.05)
    assert om.importance(om.Entry(0, 0, 1000)) == pytest.approx(2 * 0.05)


def test_keyword_score_counts_occurrences():
    assert om.keyword_score("배포 로그 배포", ["배포"]) == 2
    assert om.keyword_score("배포 로그 배포", ["배포", "로그", "알림"]) == 3


def test_goal_keywords_keeps_distinct_nouns():
    def tok(word):
        return {"배포를": [("배포", "NNG"), ("를", "JKO")], "v2": [("v", "SL"), ("2", "SN")],
                "서울": [("서울", "NNP")]}[word]
    assert om.goal_keywords(["배포를", "v2", "서울", "배포를"], tok) == ["배포", "서울"]


def test_retrieved_order_sets_sorting_and_count():
    m = om.step({}, ["a", "b"], ["배포"], TEXTS)
    assert m["a"] == om.Entry(2.0, 1.0, 1)
    assert m["b"] == om.Entry(1.0, 0.0, 1)
    m = om.step(m, ["b"], [], TEXTS)
    assert m["b"] == om.Entry(1.0, 0.0, 2)


def test_unretrieved_keep_top_three_reset_and_drop_rest():
    m = om.step({}, ["a", "b", "c", "d"], [], TEXTS)
    m = om.step(m, ["e"], [], TEXTS)
    assert set(m) == {"e", "a", "b", "c"}
    assert m["a"] == om.Entry(0.0, 0.0, 1)


def test_keywords_decide_which_unretrieved_items_stay():
    m = om.step({}, ["a", "b", "c", "d"], [], TEXTS)
    m = om.step(m, ["e"], [], TEXTS)          # all of a, b, c reset to (0, 0, 1)
    m2 = om.step(m, [], ["메일"], TEXTS)       # d was already dropped
    assert "d" not in m2
    m3 = om.step(m, ["f"], ["결과"], TEXTS)    # e, a, b, c unretrieved: b wins on keyword
    assert "b" in m3 and len(m3) == 4


def test_capacity_truncates_by_importance():
    m = om.step({}, ["a", "b", "c"], [], TEXTS, capacity=2)
    assert set(m) == {"a", "b"}


def test_step_does_not_change_input_and_is_deterministic():
    m = om.step({}, ["a", "b"], [], TEXTS)
    frozen = dict(m)
    assert om.step(m, ["c"], [], TEXTS) == om.step(m, ["c"], [], TEXTS)
    assert m == frozen


def test_run_and_states():
    m = om.run([(["a"], []), (["b"], [])], TEXTS)
    assert om.states(m, ["a", "b", "c"]) == {"a": "active", "b": "active", "c": "latent"}
