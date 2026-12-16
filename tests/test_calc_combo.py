import hashlib
import math
from pathlib import Path

import pytest

from brain.calc import combo as C
from brain.calc import ex_conformal, om_hybrid

kiwipiepy = pytest.importorskip("kiwipiepy")

CALC = Path(C.__file__).parent

# sha256 of each technique module as copied from its source branch (must stay unchanged).
TECHNIQUES = {
    "__init__.py": "6d24da4a1a7a6550b9a92ff197be85ffac6c168320d6ed24106c3b342e8c3fb8",
    "actr.py": "f08c36f7b2b5b8c9f3d99a23c4b67972ddbae4c038c3662050869c24158c085c",
    "baseline.py": "f02edc5bf85c9ba483c70cf8d59041984f535575992e43bcf344dc81a4e88a67",
    "bm25.py": "695a534e01f903eea07650473d5f812646cc6e8c9bb9dcf1b2fac060468930da",
    "ex_conformal.py": "c8ac1df19734992da55f43afdc5fd1dd504a3dafbc6c962a18d07386950946f1",
    "hs_entity.py": "f73bb98de0da9a6bb28c0f4f5e50761b5276c906a5da03287726837f2cd14659",
    "hs_fusion.py": "394791c24103386b6fd23e41a9fee04e546fb5bfeaa010a494729d1293249ff3",
    "hs_rerank.py": "851cc023c425c9df9dbf96c814a1c7d6a729225bcbe4f6cb8308c7dd820b37e3",
    "hs_temporal.py": "53bcdbe964f72ea54d09b0443eaf06304b11e537f8ea5af120c916fa30cdcfb7",
    "memory_score.py": "1ba06ff1ed0ba19aeee9b800c532885d166f28433bc78b88079158ecfa5b9a38",
    "minhash.py": "00a11b566c2b69a08c1fad4e537cb975f036a31c090f17e41937c8f22df92fc5",
    "nx_bocpd.py": "1501cbaa4b11ba6a34624d2c4d0c40fcaaf10c5a7fa2bbb471836389abf54aef",
    "nx_contrast.py": "113b6d6fef361d17d9c4a0828bf18f470dbbbbd601134f2447d323b98c793ee2",
    "om_dedup.py": "fc124a2658fea8b6c5a0136fb2f607ace5ea68c1354445654f1d1ba07d81b5e2",
    "om_hybrid.py": "df10553fcbab49b395eb839b1b08e6b1e37a3e5ad1fe1bad3084858f9f905710",
    "om_recency.py": "12b761e993aaa3043e5c04a827a2aefcd9d4c629009095a146c60aac099a5e56",
    "ppr.py": "bb3813d23380aa5c46cb4d74b57fc7456ea9e1912298e0ba9f7242fb9c628819",
}


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


def ep(i, run, text, important=False):
    return {"id": f"e{i:03d}", "run": run, "text": text, "important": important}


STORE = [
    ep(1, 1, "세탁소에 겨울 코트 두 벌 맡김."),
    ep(2, 2, "세탁소에 겨울 코트 두 벌 맡김."),
    ep(3, 3, "헬스장 사물함 112번 배정받음."),
    ep(4, 5, "헬스장 사물함 205번으로 옮김."),
    ep(5, 6, "외할머니 팔순 잔치를 수원 한정식집에서 했다."),
    ep(6, 9, "미래의 일: 아직 일어나지 않았다."),
]


@pytest.mark.parametrize("fname", sorted(TECHNIQUES))
def test_technique_modules_are_unchanged(fname):
    assert hashlib.sha256((CALC / fname).read_bytes()).hexdigest() == TECHNIQUES[fname]


def test_combination_count_and_uniqueness():
    combos = C.all_combinations()
    assert len(combos) == 2400 == len(set(combos))
    assert len(C.arm_sets()) == 16
    assert all((c[4] is None) == (c[2] == "none" and c[3] == "none") for c in combos)
    assert C.INITIAL in combos and C.BASELINE in combos


def test_sequential_groups_are_prefix_consistent():
    merges = {(0, 2), (2, 3), (1, 4)}
    parent = C.parents(5, lambda i, j: (i, j) in merges)
    assert parent == [None, None, 0, 2, 1]
    assert C.roots(parent) == [0, 1, 0, 0, 1]
    # a prefix of the store groups the same way
    assert C.roots(C.parents(3, lambda i, j: (i, j) in merges)) == [0, 1, 0]


def test_group_candidates_take_best_score_and_newest_member():
    cands = C.group_candidates([0.2, 0.0, 0.5, 0.1, 0.0], [0, 1, 0, 0, 4])
    assert cands == {0: (0.5, 3)}


def test_additive_two_arms_is_mem0():
    ids = ["a", "b", "c", "d"]
    bm, pr = [7.0, 0.0, 2.0, 0.0], [0.1, 0.3, 0.0, 0.0]
    fused = C.fuse("additive", "bm25", bm, [pr], ids, 4)
    ref = om_hybrid.mem0_scores(bm, pr, ids, 4)
    assert fused == [ref.get(i, 0.0) for i in ids]


def test_rrf_options_match_their_modules():
    ids = ["a", "b", "c"]
    lex, arm = [0.9, 0.5, 0.0], [0.0, 0.2, 0.7]
    assert C.fuse("rrf60", "bigram", lex, [arm], ids, 3) == pytest.approx(
        [1 / 61, 1 / 62 + 1 / 62, 1 / 61])
    assert C.fuse("rrf1", "bigram", lex, [arm], ids, 3) == pytest.approx([1.0, 1.0, 1.0])


def test_fixed_threshold_and_conformal_decision():
    tops = [0.9, 0.8, 0.3, 0.2]
    correct = [True, True, False, False]
    empty = [False, False, True, True]
    t = C.fit_fixed(tops, correct, empty)
    assert t == 0.8
    assert not C.answers("fixed", 0.5, {"threshold": t})
    calib = C.conformal_calibration([0.3, 0.2] * 6)
    assert C.answers("conformal", 0.31, {"calibration": calib})  # p = 1/13 <= 0.1
    assert not C.answers("conformal", 0.25, {"calibration": calib})
    assert ex_conformal.conformal_pvalue(0.31, calib) == pytest.approx(1 / 13)
    assert not C.answers("always", -math.inf, {})


def test_rescorers_keep_candidates_and_prefer_recent_when_tied():
    rel, runs, imp = [1.0, 1.0], [10, 90], [False, False]
    for name, f in C.RESCORE.items():
        out = f(rel, runs, imp, 100)
        assert len(out) == 2
        if name != "none":
            assert out[1] > out[0], name


def test_recall_hides_the_future_and_merges_duplicates(kiwi):
    store = C.ingest(STORE, "hash", kiwi)
    assert store["root"][1] == 0
    combo = ("hash", "bm25", "none", "none", None, "none", "always")
    ans, ranking = C.recall(combo, store, "세탁소에 코트 맡긴 거", 4, kiwi)
    assert ans == "e002" and ranking[0][1] == ["e001", "e002"]
    ans, ranking = C.recall(combo, store, "미래의 일", 5, kiwi)
    assert all("e006" not in m for _, m in ranking)


def test_recall_recency_prefers_the_latest_version(kiwi):
    store = C.ingest(STORE, "none", kiwi)
    combo = ("none", "bm25", "none", "none", None, "recency", "always")
    ans, _ = C.recall(combo, store, "헬스장 사물함 번호", 8, kiwi)
    assert ans == "e004"


def test_initial_chain_runs_every_arm(kiwi):
    store = C.ingest(STORE, "contrast", kiwi)
    q = "외할머니 팔순 잔치 어디서 했지?"
    one = {"calibration": C.conformal_calibration([0.0])}
    ans, ranking = C.recall(C.INITIAL, store, q, 8, kiwi, one)
    assert ranking[0][1] == ["e005"]
    assert ans is None  # one calibration score: p >= 1/2, never <= 0.1
    twelve = {"calibration": C.conformal_calibration([0.0] * 12)}
    assert C.recall(C.INITIAL, store, q, 8, kiwi, twelve)[0] == "e005"


def test_router_rules():
    p = {"use_time": True, "use_recent": True, "t1_min": 2, "t1_second_max": 1, "t2_shared": 3}
    base = {"time": False, "recent": False, "surface1": 0, "surface2": 0, "shared": 0}
    assert C.route(dict(base, time=True), p) == "T3"
    assert C.route(dict(base, recent=True), p) == "T2"
    assert C.route(dict(base, surface1=3, surface2=1), p) == "T1"
    assert C.route(dict(base, surface1=3, surface2=2, shared=3), p) == "T2"
    assert C.route(base, p) == "T3"
    assert C.surface_words("팔순 잔치, 어디서 했지?") == ["팔순", "잔치", "어디서", "했지"]


def test_bench_cache_matches_the_uncached_chain(kiwi):
    from bench import combo as B
    data = B.load()
    k = B.MemoKiwi(kiwi)
    bench = B.Bench(data, k)
    combos = [C.INITIAL, C.BASELINE,
              ("jaccard", "bigram", "entity", "temporal", "rrf60", "memscore", "fixed"),
              ("minhash", "bm25", "ppr", "none", "rrf1", "actr", "conformal"),
              ("none", "bm25", "entity", "none", "additive", "rerank", "always")]
    sample = list(range(0, len(data["queries"]), 23))
    for c in combos:
        correct, ranks = bench.outcome(c)
        store = bench.store(c[0])
        for qi in sample:
            q = data["queries"][qi]
            ans, ranking = C.recall(c, store, q["text"], q["now"], k, bench.fitted(c))
            gold = set(q["gold"])
            ok = (ans is None and not gold) or (ans is not None and any(
                m in gold for m in ranking[0][1]))
            assert ok == correct[qi], (c, q["id"])
            r = next((n for n, (_, m) in enumerate(ranking, 1) if gold & set(m)), 0)
            assert r == ranks[qi], (c, q["id"])
