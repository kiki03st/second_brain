import pytest

from brain.calc import nx_contrast as nx

kiwipiepy = pytest.importorskip("kiwipiepy")


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


def table_sim(table):
    """A sim callable from a dict {(a, b): s}; unknown pairs are None (no soft match)."""

    def sim(a, b):
        return table.get((a, b), table.get((b, a)))

    return sim


NO_SIM = table_sim({})


def test_match_score_equal_soft_and_none():
    sim = table_sim({("오류", "에러"): 0.74, ("회의", "점심"): 0.3})
    assert nx.match_score("배포", "배포", sim) == 1.0
    assert nx.match_score("오류", "에러", sim) == pytest.approx(0.74)
    assert nx.match_score("회의", "점심", sim) == 0.0
    assert nx.match_score("배", "배포", sim) == 0.0  # lookup failed


def test_soft_score_averages_both_directions():
    ta = [("a", "NNG"), ("b", "NNG")]
    tb = [("a", "NNG"), ("b", "NNG"), ("c", "NNG"), ("d", "NNG")]
    m = nx.score_matrix(ta, tb, NO_SIM)
    assert nx.soft_score_from_matrix(m) == pytest.approx((1.0 + 0.5) / 2)
    assert nx.soft_score_from_matrix(nx.score_matrix([], tb, NO_SIM)) == 0.0


def test_align_is_one_to_one_and_prefers_same_tag_for_leftovers():
    ta = [("서버", "NNG"), ("30", "SN"), ("늘리", "VV")]
    tb = [("서버", "NNG"), ("늘리", "VV"), ("60", "SN")]
    m = nx.score_matrix(ta, tb, NO_SIM)
    assert nx.align(ta, tb, m) == [(0, 0), (1, 2), (2, 1)]


def test_contrast_reasons():
    num = ([("타임아웃", "NNG"), ("30", "SN")], [("타임아웃", "NNG"), ("60", "SN")])
    nnp = ([("서울", "NNP"), ("리전", "NNG")], [("도쿄", "NNP"), ("리전", "NNG")])
    sl = ([("mysql", "SL")], [("mongodb", "SL")])
    for (ta, tb), want in ((num, "number"), (nnp, "NNP"), (sl, "SL")):
        m = nx.score_matrix(ta, tb, NO_SIM)
        assert nx.contrast(ta, tb, nx.align(ta, tb, m)) == want
    neg_a, neg_b = [("보내", "VV"), ("안", "MAG")], [("보내", "VV")]
    assert nx.contrast(neg_a, neg_b, [(0, 0)]) == "negation"
    assert nx.contrast(neg_a, neg_a, [(0, 0), (1, 1)]) is None


def test_decide_tokens_merges_synonyms_and_vetoes_contrasts():
    sim = table_sim({("오류", "에러"): 0.9, ("서울", "도쿄"): 0.95})
    a = [("로그인", "NNG"), ("오류", "NNG")]
    b = [("로그인", "NNG"), ("에러", "NNG")]
    res = nx.decide_tokens(a, b, sim)
    assert res["action"] == nx.MERGED and res["veto"] is None
    a = [("서울", "NNP"), ("리전", "NNG"), ("클러스터", "NNG")]
    b = [("도쿄", "NNP"), ("리전", "NNG"), ("클러스터", "NNG")]
    res = nx.decide_tokens(a, b, sim)
    assert res["score"] >= nx.MERGE and res["veto"] == "NNP" and res["action"] == nx.KEPT
    assert nx.soft_only_action(res) == nx.MERGED


def test_tokens_keep_negation_words_and_drop_particles(kiwi):
    toks = nx.tokens("백업이 끝나지 않았다", kiwi)
    forms = [f for f, _ in toks]
    assert "백업" in forms and "않" in forms
    assert "이" not in forms and "다" not in forms


def test_kiwi_similarity_none_for_ambiguous_or_unknown_form(kiwi):
    sim = nx.kiwi_similarity(kiwi)
    assert sim("배", "배포") is None  # several morphemes share the form 배
    assert sim("30", "60") is None  # unknown to the model
    assert -1.0 <= sim("오류", "에러") <= 1.0


def test_decide_on_texts(kiwi):
    assert nx.decide("API 응답이 느리다", "api 응답이 느리다", kiwi)["action"] == nx.MERGED
    res = nx.decide("고객에게 답장을 보냈다", "고객에게 답장을 안 보냈다", kiwi)
    assert res["veto"] == "negation" and res["action"] == nx.KEPT
