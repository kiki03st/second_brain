"""The array replay and the fast calibration give exactly what the harness gives."""

import math

import numpy as np
import pytest
from kiwipiepy import Kiwi

from bench import rrsi_eval, w_decide as D, w_frames as F
from brain.calc.harness import pipeline as P


@pytest.fixture(scope="module")
def kiwi():
    return Kiwi(num_workers=1)


def store_of(name, conv=None, limit=None):
    """A committed store as the loader gives it, cut to its first `limit` questions."""
    for st in rrsi_eval.load_data(name):
        if conv and not st["queries"][0]["id"].startswith(conv + ":"):
            continue
        qs = [{**q, "group": q["id"]} for q in st["queries"]][:limit]
        return {"episodes": st["episodes"], "queries": qs, "epoch": None}
    raise LookupError(conv)


SMALL = {
    "episodes": [
        {"id": "a1", "run": 1, "text": "Ann: Did you adopt a dog?", "important": False},
        {"id": "a2", "run": 1, "text": "Bob: Yes, last week, he is called Rex.", "important": False},
        {"id": "a3", "run": 2, "text": "Ann: I painted the kitchen green.", "important": False},
        {"id": "a4", "run": 2, "text": "Bob: Ann told me about the green kitchen.", "important": False},
        {"id": "a5", "run": 9, "text": "Ann: My dentist moved the visit to Friday.", "important": False},
    ],
    "queries": [
        {"id": f"q{k}", "group": f"q{k}", "kind": "x", "split": "dev", "now": now, "text": t, "gold": g}
        for k, (t, now, g) in enumerate([
            ("When did Bob adopt a dog?", 5, ["a2"]), ("What did Ann paint green?", 5, ["a3"]),
            ("When is the dentist?", 5, []), ("When is the dentist?", 10, ["a5"]),
            ("zzz", 10, []), ("What is the current colour of the kitchen now?", 10, ["a3"])])],
    "epoch": None,
}


@pytest.mark.parametrize("which", ["small", "combo2", "locomo"])
@pytest.mark.parametrize("dedup", [True, False])
def test_replay_equals_search(which, dedup, kiwi):
    st = SMALL if which == "small" else store_of(which, "conv-26" if which == "locomo" else None, 40)
    f = F.build(st, dedup, kiwi)
    rows = f.finish(f.fuse(f.lex))
    for i, q in enumerate(st["queries"]):
        r = P.search(f.store, q["text"], q["now"])
        gold = set(q["gold"])
        rank = next((k for k, (_, m) in enumerate(r, 1) if gold & set(m)), 0)
        assert rows["rank"][i] == rank, q["id"]
        if not r:
            assert rows["top"][i] == -math.inf
            continue
        assert rows["top"][i] == pytest.approx(r[0][0], abs=1e-12)
        assert rows["cov"][i] == pytest.approx(r.coverage, abs=1e-12)
        assert bool(rows["window"][i]) == bool(r.window)
        assert bool(rows["other"][i]) == bool(r.other_author)


def synthetic(seed, n=400):
    rng = np.random.default_rng(seed)
    top = np.round(rng.random(n), 2)
    top[rng.random(n) < 0.05] = -math.inf
    no = rng.random(n) < 0.3
    return ({"top": top, "cov": np.round(rng.random(n), 1), "other": rng.random(n) < 0.3,
             "window": rng.random(n) < (0.02 if seed % 2 else 0.4), "hit": (rng.random(n) < top) & ~no}, no)


@pytest.mark.parametrize("seed", range(8))
def test_calibration_equals_the_harness(seed):
    rows, no = synthetic(seed)
    rankings = []
    for t, c, o, w in zip(rows["top"], rows["cov"], rows["other"], rows["window"]):
        r = P.Ranking([(float(t), None)] if t > -math.inf else [])
        r.coverage, r.other_author, r.window = float(c), bool(o), bool(w)
        rankings.append(r)
    old = P.calibrate(rankings, [bool(x) for x in rows["hit"]], [bool(x) for x in no])
    new = D.calibrate(rows, no, np.arange(len(no)))
    assert new == old
    assert [P.decide(r, old) for r in rankings] == [bool(x) for x in D.decide(rows, new)]


def test_cross_fit_never_uses_a_questions_own_fold():
    rows, no = synthetic(3)
    folds = D.folds_of([str(i // 4) for i in range(len(no))])
    seen = []

    def fit(r, n, idx):
        seen.append(set(idx.tolist()))
        return D.calibrate(r, n, idx)

    D.cross_fit(rows, no, folds, fit=fit)
    for k, used in enumerate(seen):
        assert not used & set(np.nonzero(folds == k)[0].tolist())
    for g in range(len(no) // 4):
        assert len(set(folds[4 * g:4 * g + 4].tolist())) == 1


def test_sign_test_and_bootstrap():
    a = np.array([True] * 30 + [False] * 10)
    b = np.array([True] * 20 + [False] * 10 + [True] * 2 + [False] * 8)
    up, down, p = D.sign_test(a, b)
    assert (up, down) == (10, 2) and p == pytest.approx(0.03857, abs=1e-4)
    lo, hi = D.cluster_bootstrap([a.astype(float) - b], [[str(i) for i in range(40)]], n=500)
    assert lo < 0.2 < hi
