import math
from collections import Counter

import pytest

from brain.calc import combo as C
from brain.calc import decoy as D

kiwipiepy = pytest.importorskip("kiwipiepy")

TEXTS = [
    (1, "카페 알바 시급이 만 원으로 정해졌다."),
    (1, "퇴근 후 친구랑 한강에서 치맥을 했다."),
    (2, "프로젝트 킥오프 회의 일정은 민지가 관리한다."),
    (2, "카페 알바 시급이 만 원으로 정해졌다."),
    (3, "은지 집들이에 화분을 사 갔다."),
    (4, "주 4일제 시범 운영이 시작됐다."),
]


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


@pytest.fixture(scope="module")
def episodes():
    return [{"id": f"e{k}", "run": r, "text": t, "important": k == 2}
            for k, (r, t) in enumerate(TEXTS)]


@pytest.fixture(scope="module")
def store(episodes, kiwi):
    return C.ingest(episodes, "none", kiwi)


def test_decoy_store_has_same_size_and_token_counts(store):
    for now in (1, 2, 4):
        nv = C.visible_count(store["runs"], now)
        snap = D.decoy_snapshot(store, now)
        assert len(snap["ids"]) == nv
        assert [len(t) for t in snap["tokens"]] == [len(t) for t in store["tokens"][:nv]]
        # the decoys are the visible store's own tokens, permuted
        assert Counter(t for ts in snap["tokens"] for t in ts) == \
            Counter(t for ts in store["tokens"][:nv] for t in ts)
        # time stamps and importance carried; texts are the tokens joined
        assert snap["runs"] == store["runs"][:nv]
        assert snap["important"] == store["important"][:nv]
        assert snap["texts"] == [" ".join(t) for t in snap["tokens"]]
        assert all(i.startswith(D.DECOY_PREFIX) for i in snap["ids"])


def test_decoy_store_is_deterministic_and_depends_only_on_its_snapshot(store):
    a = D.decoy_snapshot(store, 4)
    D.decoy_snapshot(store, 2)
    b = D.decoy_snapshot(store, 4)
    assert a == b
    assert D.decoy_snapshot(store, 4, seed=8)["tokens"] != a["tokens"]


def test_decoy_tokens_keeps_lengths_and_multiset():
    lists = [["a", "b"], [], ["c", "d", "e"], ["a"]]
    out = D.decoy_tokens(lists)
    assert [len(x) for x in out] == [2, 0, 3, 1]
    assert Counter(sum(out, [])) == Counter(sum(lists, []))
    assert D.decoy_tokens(lists) == out
    assert D.decoy_tokens([]) == []


def test_decoy_store_goes_through_s1(store, kiwi):
    snap = D.decoy_snapshot(store, 4)
    g = D.with_groups(snap, "hash", kiwi)
    assert len(g["root"]) == len(snap["texts"])
    same = D.with_groups(dict(snap, texts=["x"] * len(snap["texts"])), "hash", kiwi)
    assert set(same["root"]) == {0}


def test_d1_competition():
    assert D.answer_d1(0.8, 0.5)
    assert not D.answer_d1(0.5, 0.5)
    assert not D.answer_d1(0.4, 0.5)
    assert D.answer_d1(0.1, -math.inf)
    assert not D.answer_d1(-math.inf, -math.inf)


def test_d2_quantile_and_alpha_choice():
    tops = [i / 100 for i in range(1, 101)]
    assert D.quantile(tops, 0.95) == 0.95
    assert D.quantile(tops, 0.90) == 0.90
    assert D.quantile([3, 1, 2], 1.0) == 3
    assert D.quantile([], 0.9) == -math.inf
    assert D.fit_d2(tops, 0.05) == 0.95
    t = D.fit_d2(tops, 0.10)
    assert D.answer_d2(0.91, t) and not D.answer_d2(0.90, t) and not D.answer_d2(-math.inf, -1)
    # dev: a real top at 0.92 is right to answer, one at 0.5 is a no-answer query
    real = [0.92, 0.5]
    hits, empty = [True, False], [False, True]
    assert D.choose_alpha(real, tops, hits, empty) == (0.10, 0.90)
    # tie: the first (0.05)
    assert D.choose_alpha([0.99, 0.5], tops, hits, empty) == (0.05, 0.95)


def test_recall_with_decoy_decision(store, kiwi):
    combo = ("none", "bm25", "none", "none", None, "none", "fixed")
    q = "카페 알바 시급은 얼마로 정해졌지?"
    ans, ranking = D.recall(combo, store, q, 4, kiwi, "d1")
    ds = D.decoy_store(store, 4, "none", kiwi)
    decoy_top = D.top_score(combo, ds, q, 4, kiwi)
    real_top = ranking[0][0]
    assert (ans is not None) == (real_top > decoy_top)
    assert D.recall(combo, store, q, 4, kiwi, "d2", threshold=math.inf)[0] is None
    a2, _ = D.recall(combo, store, q, 4, kiwi, "d2", threshold=-1.0)
    assert a2 in ("e0", "e3")
    # a query sharing no word with the store has no candidate and abstains under both rules
    assert D.recall(combo, store, "zzqx", 4, kiwi, "d1")[0] is None
    assert D.recall(combo, store, "zzqx", 4, kiwi, "d2", threshold=-1.0)[0] is None
