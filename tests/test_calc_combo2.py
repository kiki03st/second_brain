import math

import pytest

from brain.calc import combo as C
from brain.calc import combo2 as C2

kiwipiepy = pytest.importorskip("kiwipiepy")


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


@pytest.fixture(scope="module")
def data():
    from bench import combo2 as B2
    return B2.load()


def test_load_drops_hidden_labels(data):
    assert len(data["episodes"]) == 480 and len(data["queries"]) == 600
    assert all(set(e) == {"id", "run", "text", "important"} for e in data["episodes"])
    assert all("labels" not in q for q in data["queries"])
    # what the function sees of a query is its text and now; gold, tier and kind are for scoring
    assert all(set(q) == {"id", "tier", "split", "kind", "kinds", "text", "now", "gold"}
               for q in data["queries"])


def test_per_tier_fit_and_conformal_can_answer():
    tops = [0.9, 0.8, 0.3, 0.2]
    f = C2.fit("fixed", tops, [True, True, False, False], [False, False, True, True])
    assert f == {"threshold": 0.8}
    # 15 no-answer calibration scores: the smallest p-value is 1/16 <= 0.1, so it can answer
    cal = C2.fit("conformal", [0.1] * 15 + [0.9], [False] * 16, [True] * 15 + [False])
    assert len(cal["calibration"]) == 15
    assert C.answers("conformal", 0.5, cal)
    assert C2.fit("always", tops, [True] * 4, [False] * 4) == {}


def test_router_rules():
    p = {"use_time": True, "use_update": True, "use_recent": True, "t1_min": 2,
         "t1_second_max": 1, "t2_shared": 3}
    base = {"time": False, "update": False, "recent": False, "surface1": 0, "surface2": 0,
            "shared": 0}
    assert C2.route(dict(base, time=True), p) == "T3"
    assert C2.route(dict(base, update=True, recent=True), p) == "T3"
    assert C2.route(dict(base, update=True, recent=True), dict(p, use_update=False)) == "T2"
    assert C2.route(dict(base, surface1=3, surface2=1), p) == "T1"
    assert C2.route(dict(base, surface1=3, surface2=2, shared=3), p) == "T2"
    assert C2.route(base, p) == "T3"
    assert len(C2.router_grid()) == 128
    assert C2.TIME_WORDS.search("이번 주 조카 봐 줄 때") and C2.TIME_WORDS.search("지난 주말에")


def test_variants_and_tables_without_repairs():
    assert C2.with_variants(C.INITIAL, ()) == C.INITIAL
    t = C2.tables(())
    assert t["arms"] == C.ARMS and t["rescore"] == C.RESCORE and t["rules"] == C.S1_RULES
    fake = ({"slot": "s6a", "original": "recency", "variant": "rx", "table": "rescore",
             "impl": C.RESCORE["none"]},)
    assert C2.with_variants(C.INITIAL, fake)[5] == "rx"
    assert C2.kept_options(fake) == {"s6a": ["rx"]}
    assert "rx" in C2.tables(fake)["rescore"]


def test_classes_bootstrap_and_tie_order():
    from bench import combo2 as B2
    items = ["b", "a", "c"]
    preds = {"a": [1, None], "b": [1, None], "c": [2, None]}
    cl = B2.classes(items, lambda x: preds[x], lambda x: x)
    reps = sorted((rep, sorted(m)) for rep, m in cl)
    assert reps == [("a", ["a", "b"]), ("c", ["c"])]
    rs = B2.resamples(4)
    assert rs.shape == (1000, 4) and (B2.resamples(4) == rs).all()
    lo, hi = B2.interval([True, True, False, False], [0, 1, 2, 3], rs)
    assert 0.0 <= lo <= 0.5 <= hi <= 1.0


def test_bench2_matches_the_uncached_chain_and_freezes_fits(kiwi, data):
    from bench import combo as B
    from bench import combo2 as B2
    k = B.MemoKiwi(kiwi)
    bench = B2.Bench2(data, k)
    combos = [C.BASELINE,
              ("none", "bm25", "none", "none", None, "recency", "fixed"),
              ("hash", "bigram", "entity", "none", "rrf1", "none", "conformal")]
    sample = list(range(0, len(data["queries"]), 37))
    for c in combos:
        for mode in ("pooled", "true"):
            correct, ranks, preds = bench.outcome(c, mode)
            store = bench.store(c[0])
            for qi in sample:
                q = data["queries"][qi]
                scope = "all" if mode == "pooled" else q["tier"]
                ans, ranking = C.recall(c, store, q["text"], q["now"], k, bench.fitted(c, scope))
                assert ans == preds[qi], (c, mode, q["id"])
                gold = set(q["gold"])
                ok = (ans is None and not gold) or (ans is not None and any(
                    m in gold for m in ranking[0][1]))
                assert ok == correct[qi], (c, mode, q["id"])
    frozen = B2.Bench2(data, k, base=bench, frozen=bench)
    c = combos[1]
    assert frozen.fitted(c, "T2") is bench.fitted(c, "T2")
    assert frozen.outcome(c, "true")[0] == bench.outcome(c, "true")[0]
    assert not math.isnan(bench.m(c, "all", "dev")["acc"])
