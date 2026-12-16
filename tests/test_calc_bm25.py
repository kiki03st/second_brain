import math

import pytest

from brain.calc import baseline, bm25

kiwipiepy = pytest.importorskip("kiwipiepy")


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


def test_tokenize_keeps_stems_and_drops_endings(kiwi):
    a = bm25.tokenize("운영 서버에 새 버전을 배포해 줘", kiwi)
    b = bm25.tokenize("새 버전은 운영 서버에 배포했나요", kiwi)
    assert {"운영", "서버", "버전", "배포"} <= set(a)
    assert set(a) == set(b)


def test_tokenize_keeps_identifiers_whole_and_lowercased(kiwi):
    toks = bm25.tokenize("pytest 결과 tests/test_relay.py 에서 3개 실패", kiwi)
    assert "tests/test_relay.py" in toks
    assert "pytest" in toks
    assert bm25.identifiers("ERR_CONN_REFUSED 났다") == ["err_conn_refused"]
    assert bm25.identifiers("그냥 글자 123") == []


def test_idf_matches_formula():
    index = bm25.bm25_index([["a", "b"], ["a"], ["c"]])
    assert bm25.idf(index, "a") == pytest.approx(math.log((3 - 2 + 0.5) / (2 + 0.5) + 1))
    assert bm25.idf(index, "zzz") > bm25.idf(index, "a")


def test_bm25_scores_by_hand():
    docs = [["x", "y"], ["x", "x", "z", "w"]]
    index = bm25.bm25_index(docs)
    s = bm25.bm25_scores(index, ["y"])
    avgdl = 3.0
    w = math.log((2 - 1 + 0.5) / (1 + 0.5) + 1)
    expected = w * 1 * 2.2 / (1 + 1.2 * (1 - 0.75 + 0.75 * 2 / avgdl))
    assert s[0] == pytest.approx(expected)
    assert s[1] == 0.0


def test_bm25_repeated_query_term_counts_once():
    index = bm25.bm25_index([["x"], ["y"]])
    assert bm25.bm25_scores(index, ["x", "x"]) == bm25.bm25_scores(index, ["x"])


def test_rank_is_stable_on_ties():
    assert bm25.rank([0.0, 1.0, 1.0, 0.5]) == [1, 2, 3, 0]


def test_metrics():
    ranks = [1, 2, None, 4]
    assert bm25.recall_at(ranks, 1) == 0.25
    assert bm25.recall_at(ranks, 3) == 0.5
    assert bm25.mrr(ranks) == pytest.approx((1 + 0.5 + 0 + 0.25) / 4)
    assert bm25.first_hit_rank([3, 1, 2], {2}) == 3
    assert bm25.first_hit_rank([3, 1], {2}) is None


def test_baseline_bigram_jaccard():
    assert baseline.char_bigrams("가 나다") == {"가나", "나다"}
    assert baseline.jaccard(set(), set()) == 0.0
    s = baseline.bigram_jaccard_scores("배포 실패", ["배포가 실패", "점심 메뉴"])
    assert s[0] > s[1] == 0.0
