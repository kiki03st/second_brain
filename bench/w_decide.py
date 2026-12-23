"""Calibration, cross-fitting and paired statistics for the technique search.

`calibrate` and `decide` give exactly what `pipeline.calibrate` / `pipeline.decide` give
(tests/test_w_frames.py), on arrays. `cross_fit` scores every question with thresholds fitted on
the other folds; a fold holds whole groups (conversation, article, document), never parts of one.
"""

import hashlib
import math

import numpy as np

from brain.calc.harness import pipeline as P

FOLDS = 5


def fit_threshold(top, correct, empty):
    """pipeline.fit_threshold on arrays already sorted by `top` (ascending)."""
    k = int(np.searchsorted(top, -math.inf, side="right"))
    base = int(empty[:k].sum()) + int(correct[k:].sum())
    t = top[k:]
    if not len(t):
        return -math.inf, base
    gain = np.cumsum(empty[k:].astype(np.int64) - correct[k:].astype(np.int64))
    starts = np.nonzero(t[1:] != t[:-1])[0] + 1
    if not len(starts):
        return -math.inf, base
    acc = base + gain[starts - 1]
    j = int(np.argmax(acc))
    return (float(t[starts[j]]), int(acc[j])) if acc[j] > base else (-math.inf, base)


def calibrate(rows, no_answer, idx):
    """pipeline.calibrate on the questions `idx`."""
    idx = np.asarray(idx)
    order = idx[np.argsort(rows["top"][idx], kind="stable")]
    top, cov, other = rows["top"][order], rows["cov"][order], rows["other"][order]
    win, c, e = rows["window"][order], rows["hit"][order], no_answer[order]
    size = {w: int((win == w).sum()) for w in (False, True)}
    best = None
    for factor in P.ATTRIBUTION_GRID:
        eff = np.where(other, cov * factor, cov)
        for gate in P.COVERAGE_GRID:
            ok = eff >= gate
            acc = int(e[~ok].sum())
            pooled = None
            thr = {}
            for w in (False, True):
                part = ok & (win == w)
                if size[w] >= P.MIN_STRATUM:
                    thr[w], a = fit_threshold(top[part], c[part], e[part]) if part.any() else (-math.inf, 0)
                else:
                    if pooled is None:
                        pooled = fit_threshold(top[ok], c[ok], e[ok])[0]
                    thr[w] = pooled
                    a = int(np.where(top[part] >= pooled, c[part], e[part]).sum())
                acc += a
            if best is None or acc > best[0]:
                best = (acc, factor, gate, thr)
    _, factor, gate, thr = best
    return {"attribution": factor, "gate": gate, "threshold": thr[False], "threshold_window": thr[True]}


def decide(rows, params):
    """pipeline.decide for every question: True to answer."""
    eff = np.where(rows["other"], rows["cov"] * params["attribution"], rows["cov"])
    thr = np.where(rows["window"], params["threshold_window"], params["threshold"])
    return (rows["top"] > -math.inf) & (eff >= params["gate"]) & (rows["top"] >= thr)


def correct(rows, no_answer, answered):
    return np.where(answered, rows["hit"], no_answer)


def folds_of(groups, k=FOLDS):
    """A fold number per question; groups are dealt round-robin in sha256 order of their label."""
    order = sorted(set(groups), key=lambda g: hashlib.sha256(str(g).encode("utf-8")).hexdigest())
    of = {g: i % k for i, g in enumerate(order)}
    return np.array([of[g] for g in groups])


def cross_fit(rows, no_answer, folds, fit=calibrate, apply=decide):
    """Per question: right or not, with the decision fitted on the other folds."""
    ok = np.zeros(len(no_answer), dtype=bool)
    for k in np.unique(folds):
        test = folds == k
        params = fit(rows, no_answer, np.nonzero(~test)[0])
        ok[test] = correct(rows, no_answer, apply(rows, params))[test]
    return ok


# ---------------------------------------------------------------- paired comparisons

def sign_test(a, b):
    """(questions only a gets right, only b, two-sided exact binomial p)."""
    from scipy.stats import binomtest
    up, down = int((a & ~b).sum()), int((~a & b).sum())
    return up, down, float(binomtest(up, up + down).pvalue) if up + down else 1.0


def cluster_bootstrap(diffs, groups, n=2000, seed=0):
    """95% interval of the mean over sets of each set's mean paired difference. `diffs` and
    `groups` are lists with one array per set; whole groups are resampled within each set."""
    rng = np.random.default_rng(seed)
    means = np.zeros(n)
    for d, g in zip(diffs, groups):
        _, inv = np.unique(np.asarray(g, dtype=str), return_inverse=True)
        size = np.bincount(inv).astype(float)
        total = np.bincount(inv, weights=np.asarray(d, dtype=float))
        pick = rng.integers(0, len(size), size=(n, len(size)))
        means += total[pick].sum(axis=1) / size[pick].sum(axis=1)
    means /= len(diffs)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))
