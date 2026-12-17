import json
from collections import Counter
from pathlib import Path

import pytest

from brain.calc import bm25
from brain.calc import combo as C
from brain.calc import decoy as D
from brain.calc import decoy2 as D2

kiwipiepy = pytest.importorskip("kiwipiepy")

DATA = Path(__file__).resolve().parent.parent / "bench" / "data"

TEXTS = [
    (1, "카페 알바 시급이 만 원으로 정해졌다."),
    (1, "퇴근 후 친구랑 한강에서 치맥을 했다."),
    (2, "프로젝트 킥오프 회의 일정은 민지가 관리한다."),
    (2, "카페 알바 시급이 만 원으로 정해졌다."),
    (3, "은지 집들이에 화분을 사 갔다."),
    (4, "주 4일제 시범 운영이 시작됐다."),
    (5, "민지와 카페에서 회의 일정을 다시 잡았다."),
]
OTHER = ["세탁소에 겨울 코트 두 벌 맡김.", "도서관 반납일은 금요일.", "헬스장 등록을 미뤘다."]


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


@pytest.fixture(scope="module")
def store(kiwi):
    eps = [{"id": f"e{k}", "run": r, "text": t, "important": k in (2, 5)}
           for k, (r, t) in enumerate(TEXTS)]
    return C.ingest(eps, "none", kiwi)


@pytest.fixture(scope="module")
def other(kiwi):
    return OTHER, [bm25.tokenize(t, kiwi) for t in OTHER]


def _all(store, now, other, qtok):
    return {"V0": D2.v0_snapshot(store, now), "VT": D2.vt_snapshot(store, now),
            "VC": D2.vc_snapshot(store, now, *other), "VQ": D2.vq_snapshot(store, now, qtok)}


def test_every_variant_has_the_visible_store_size(store, other):
    for now in (1, 2, 4, 5):
        nv = C.visible_count(store["runs"], now)
        for v, snap in _all(store, now, other, ["카페"]).items():
            assert len(snap["ids"]) == len(snap["texts"]) == len(snap["tokens"]) == nv, v
            assert len(snap["runs"]) == len(snap["important"]) == len(snap["episodes"]) == nv, v
            assert all(i.startswith(D.DECOY_PREFIX) for i in snap["ids"]), v
            # every decoy stamp is visible at `now`, so the whole decoy store is visible
            assert C.visible_count(snap["runs"], now) == nv, v


def test_variants_are_deterministic(store, other):
    a = _all(store, 5, other, ["카페", "회의"])
    D2.vt_snapshot(store, 2)
    b = _all(store, 5, other, ["카페", "회의"])
    assert a == b
    assert D2.vt_snapshot(store, 5, seed=8)["runs"] != a["VT"]["runs"] or \
        D2.vt_snapshot(store, 5, seed=8)["tokens"] != a["VT"]["tokens"]


def test_vt_permutes_stamps_and_flags_only(store):
    for now in (2, 4, 5):
        v0, vt = D2.v0_snapshot(store, now), D2.vt_snapshot(store, now)
        assert vt["tokens"] == v0["tokens"] and vt["texts"] == v0["texts"]
        assert vt["ids"] == v0["ids"]
        # the (run, important) pairs are the same multiset, moved among the decoys
        assert Counter(zip(vt["runs"], vt["important"])) == Counter(zip(v0["runs"], v0["important"]))
        perm = D2.stamp_permutation(len(v0["runs"]))
        assert vt["runs"] == [v0["runs"][k] for k in perm]
        assert vt["important"] == [v0["important"][k] for k in perm]
    v0, vt = D2.v0_snapshot(store, 5), D2.vt_snapshot(store, 5)
    assert (vt["runs"], vt["important"]) != (v0["runs"], v0["important"])


def test_vc_takes_other_texts_in_seeded_order_cycling(store, other):
    texts, toks = other
    snap = D2.vc_snapshot(store, 5, texts, toks)
    order = D2.other_order(len(texts))
    assert sorted(order) == list(range(len(texts)))
    assert snap["texts"] == [texts[order[i % len(texts)]] for i in range(len(snap["texts"]))]
    assert snap["tokens"] == [toks[order[i % len(texts)]] for i in range(len(snap["texts"]))]
    assert snap["runs"] == D2.permuted_stamps(store["runs"], store["important"])[0]
    # snapshots are prefixes of each other (the groups of the largest store can be sliced)
    small = D2.vc_snapshot(store, 2, texts, toks)
    assert small["texts"] == snap["texts"][:len(small["texts"])]


def test_vc_holds_no_combo2_text(store, kiwi):
    combo1 = json.loads((DATA / "combo" / "combo.json").read_text(encoding="utf-8"))["episodes"]
    combo2 = json.loads((DATA / "combo2" / "episodes.json").read_text(encoding="utf-8"))
    real = C.ingest([{k: e[k] for k in ("id", "run", "text", "important")} for e in combo2],
                    "none", kiwi)
    texts = [e["text"] for e in combo1]
    snap = D2.vc_snapshot(real, max(real["runs"]), texts, [[] for _ in texts])
    assert len(snap["texts"]) == len(real["texts"]) > len(texts)
    assert not set(snap["texts"]) & set(real["texts"])
    assert set(snap["texts"]) <= set(texts)


def test_vq_decoys_hold_no_query_token(store):
    for q in (["카페", "알바"], ["민지", "회의", "일정"], []):
        for now in (2, 5):
            snap = D2.vq_snapshot(store, now, q)
            v0 = D2.v0_snapshot(store, now)
            assert not {t for ts in snap["tokens"] for t in ts} & set(q)
            assert [len(t) for t in snap["tokens"]] == [len(t) for t in v0["tokens"]]
            # tokens that are not query tokens stay where V0 put them
            for a, b in zip(snap["tokens"], v0["tokens"]):
                assert all(x == y for x, y in zip(a, b) if y not in q)
            assert snap["runs"] == D2.vt_snapshot(store, now)["runs"]
    assert D2.vq_snapshot(store, 5, [])["tokens"] == D2.v0_snapshot(store, 5)["tokens"]


def test_query_free_tokens_drops_when_the_pool_is_all_query():
    assert D2.query_free_tokens([["a", "a"], ["a"]], ["a"]) == [[], []]
    out = D2.query_free_tokens([["a", "b"], ["c", "a"]], ["a"])
    assert [len(x) for x in out] == [2, 2] and "a" not in sum(out, [])


def test_memo_contrast_groups_as_the_plain_rule(store, kiwi):
    memo = {}
    rules = dict(C.S1_RULES, contrast=D2.memo_contrast(memo))
    for q in (["카페"], ["회의"], []):
        snap = D2.vq_snapshot(store, 5, q)
        plain = D.with_groups(snap, "contrast", kiwi)["root"]
        assert D.with_groups(snap, "contrast", kiwi, rules=rules)["root"] == plain
    assert memo
    texts = [t for _, t in TEXTS]
    snap = {"texts": texts}
    assert D.with_groups(snap, "contrast", kiwi, rules=rules)["root"] == \
        D.with_groups(snap, "contrast", kiwi)["root"]
