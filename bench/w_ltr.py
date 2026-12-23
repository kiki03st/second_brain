"""Rankers learned from the selection questions, fitted inside the folds.

  linear   one weight per arm for the lexical score (brain/calc/w1/ltr.py: pairwise logistic loss over the
           30 best memories by BM25), one weight vector for all sets, every set counting the same
  trees    gradient-boosted trees (scikit-learn's HistGradientBoostingClassifier, 31 leaves, rate 0.05,
           200 trees) that re-order the harness's 20 best groups from FEATURES; the probability of the
           new first group takes the place of the score the decision reads

    python -m bench.w_ltr --scratch DIR            # both, on the selection sets

A question is ranked by a ranker, and answered or refused by thresholds, fitted without its fold; the
thresholds are fitted on questions ranked by a ranker that had not seen them either.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_data, w_decide, w_run, w_select
from brain.calc.w1 import ltr

K = w_decide.FOLDS
ARMS = ("session:any", "turn:prev", "turn:next", "pairs:o", "pairs:u", "close", "bigram", "fact", "maxsim",
        "centroid", "bridge:syn:loose", "model1:sig")
DEPTH, TOP = 30, 20
FEATURES = ("score", "score / best", "1 / rank", "BM25 share", "coverage", "coverage with near words",
            "other speaker", "question turn", "length", "terms", *ARMS, *(a + " / best" for a in ARMS))


# ---------------------------------------------------------------- linear, on the lexical score

def lexical_pairs(bench, name):
    """[(pair differences, pair weights)] per question of a set, from its DEPTH best memories by BM25;
    empty arrays when no right memory is among them. A right memory from outside the pool must not be
    added: the pool is chosen by BM25, so every such pair would teach that a low BM25 is good."""
    arms, out = bench.of(name), []
    for j, f in enumerate(arms.frames):
        A = arms.attainable()[j]
        x = np.stack([f.lex / A, *(arms.get(a)[j] for a in ARMS)], axis=2)
        for i in range(len(f.queries)):
            top = np.argsort(-f.lex[i], kind="stable")[:DEPTH]
            top = top[f.lex[i, top] > 0]
            gold = np.zeros(f.lex.shape[1], dtype=bool)
            for r in f.gold_reps[i]:
                gold[[p for p in f.members.get(f.root[r], [r]) if f.vis[i, p]]] = True
            out.append(ltr.pairs(x[i, top], gold[top]))
    return out


def fit_linear(pairs, folds, without):
    """{arm: weight}, absolute weights summing to 1, from every set's questions outside `without`."""
    d, w = [], []
    for n in pairs:
        use = [p for p, k in zip(pairs[n], folds[n]) if k not in without and len(p[1])]
        d.extend(p[0] for p in use)
        w.extend(p[1] / len(use) for p in use)
    d, w = np.concatenate(d), np.concatenate(w) * 1000 / len(pairs)
    sd = np.where(d.std(axis=0) > 0, d.std(axis=0), 1.0)
    v = ltr.fit(d / sd, w) / sd
    return {a: float(x) for a, x in zip(("bm25", *ARMS), v / np.abs(v).sum())}


def linear(bench, names):
    """({set: right or not}, the weights without each fold)."""
    pairs = {n: lexical_pairs(bench, n) for n in names}
    rows0 = {n: bench.rows(n, {}) for n in names}
    folds = {n: w_decide.folds_of(rows0[n][2]) for n in names}
    ok = {n: np.zeros(len(folds[n]), dtype=bool) for n in names}
    got, weights = {}, []

    def rows(without):
        if without not in got:
            w = fit_linear(pairs, folds, without)
            got[without] = w, {n: bench.rows(n, {"linear": w})[0] for n in names}
        return got[without]
    for k in range(K):
        w, final = rows((k,))
        weights.append(w)
        inner = {j: rows(tuple(sorted((j, k))))[1] for j in range(K) if j != k}
        for n in names:
            train = _stitch({j: r[n] for j, r in inner.items()}, folds[n])
            m = w_decide.calibrate(train, rows0[n][1], np.nonzero(folds[n] != k)[0])
            at = folds[n] == k
            ok[n][at] = w_decide.correct(final[n], rows0[n][1], w_decide.decide(final[n], m))[at]
    return ok, weights


def _stitch(by_fold, folds):
    """Rows whose fold j is taken from by_fold[j]."""
    some = next(iter(by_fold.values()))
    out = {c: some[c].copy() for c in some}
    for j, r in by_fold.items():
        for c in out:
            out[c][folds == j] = r[c][folds == j]
    return out


# ---------------------------------------------------------------- trees, on the harness's final list

def candidates(bench, name, cfg=None):
    """The TOP best groups of every question of a set: arrays x (features), y (holds a gold memory), q
    (question number), and what the decision reads of each group (cov, other)."""
    cfg = cfg or {}
    arms = bench.of(name, cfg.get("calendar"))
    out, base, fixed = {"x": [], "y": [], "q": [], "cov": [], "other": [], "pos": []}, 0, []
    for j, (f, lex) in enumerate(zip(arms.frames, bench.lexical(arms, cfg))):
        r = f.finish(f.fuse(lex))
        A, near = arms.attainable()[j][:, 0], arms.get("cover:syn:loose")[j]
        share = np.stack([arms.get(a)[j] for a in ARMS], axis=2)
        for i in range(len(f.queries)):
            g = r["scores"][i]
            top = np.lexsort((-np.arange(len(g)), -g))[:TOP]
            top = top[g[top] > 0]
            if not len(top):
                continue
            if i in f.exempt:                       # asks for the current state: the harness's own order stands
                fixed.append(base + i)
                first = next(p for p in np.nonzero(g > 0)[0] if r["member"].get((i, int(p)), p) == r["pos"][i])
                top = np.array([first, *(t for t in top if t != first)])[:TOP]
            best = np.array([r["member"].get((i, int(t)), int(t)) for t in top])
            s = share[i, best]
            peak = np.where(s.max(axis=0) > 0, s.max(axis=0), 1.0)
            gold = set(int(p) for p in f.gold_reps[i])
            cov = np.array([f.group_coverage(i, int(t), r["via"]) for t in top])
            x = np.column_stack([g[top], g[top] / g[top[0]], 1.0 / np.arange(1, len(top) + 1), f.lex[i, best] / A[i],
                                 cov, near[i, best], f.other[i, best], f.share[i, best],
                                 [len(f.tokens[p]) for p in best], np.full(len(top), len(f.cov_terms[i])),
                                 s, s / peak])
            out["x"].append(x)
            out["y"].append([int(t) in gold for t in top])
            out["q"].append(np.full(len(top), base + i))
            out["cov"].append(cov)
            out["other"].append(f.other[i, best])
            out["pos"].append(best)
        base += len(f.queries)
    out = {k: np.concatenate(v) for k, v in out.items()}
    return {**out, "n": base, "fixed": fixed}


def fit_trees(cands, folds, without):
    from sklearn.ensemble import HistGradientBoostingClassifier
    x, y, w = [], [], []
    for n, c in cands.items():
        has = np.zeros(c["n"], dtype=bool)
        has[c["q"][c["y"]]] = True
        use = has[c["q"]] & ~np.isin(folds[n][c["q"]], without)
        x.append(c["x"][use])
        y.append(c["y"][use])
        w.append(np.full(use.sum(), 1.0 / use.sum()))
    x, y, w = np.concatenate(x), np.concatenate(y), np.concatenate(w)
    m = HistGradientBoostingClassifier(max_leaf_nodes=31, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                       early_stopping=False, random_state=0)
    return m.fit(x, y, sample_weight=w * len(w) / w.sum())


def reorder(c, p, old):
    """Rows of the re-ordered list: the group with the highest probability first. `old`: the rows of the
    list as the harness ordered it, kept where that order stands."""
    rows, fixed = {k: old[k].copy() for k in ("top", "rank", "cov", "other", "window", "pos")}, set(c["fixed"])
    q = c["q"]
    starts = np.nonzero(np.r_[True, q[1:] != q[:-1]])[0]
    for a, b in zip(starts, np.r_[starts[1:], len(q)]):
        i = int(q[a])
        if i in fixed:
            rows["top"][i] = p[a]
            continue
        o = a + np.argsort(-p[a:b], kind="stable")
        rows["top"][i], rows["cov"][i] = p[o[0]], c["cov"][o[0]]
        rows["other"][i], rows["pos"][i] = c["other"][o[0]], c["pos"][o[0]]
        y = np.nonzero(c["y"][o])[0]
        rows["rank"][i] = y[0] + 1 if len(y) else 0
    rows["hit"] = rows["rank"] == 1
    return rows


def trees(bench, names, cfg=None):
    """({set: right or not}, None)."""
    cands = {n: candidates(bench, n, cfg) for n in names}
    rows0 = {n: bench.rows(n, cfg or {}) for n in names}
    folds = {n: w_decide.folds_of(rows0[n][2]) for n in names}
    ok, got = {n: np.zeros(len(folds[n]), dtype=bool) for n in names}, {}

    def rows(without):
        if without not in got:
            m = fit_trees(cands, folds, without)
            got[without] = {n: reorder(c, m.predict_proba(c["x"])[:, 1], rows0[n][0]) for n, c in cands.items()}
        return got[without]
    for k in range(K):
        final, inner = rows((k,)), {j: rows(tuple(sorted((j, k)))) for j in range(K) if j != k}
        for n in names:
            train = _stitch({j: r[n] for j, r in inner.items()}, folds[n])
            m = w_decide.calibrate(train, rows0[n][1], np.nonzero(folds[n] != k)[0])
            at = folds[n] == k
            ok[n][at] = w_decide.correct(final[n], rows0[n][1], w_decide.decide(final[n], m))[at]
    return ok, None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--kind", choices=("linear", "trees"), action="append")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    names = w_data.SELECTION
    bench, judge, out = w_run.Bench(a.scratch), w_select.Judge(a.scratch), {}
    for kind in a.kind or ("linear", "trees"):
        t0 = time.time()
        ok, extra = {"linear": linear, "trees": trees}[kind](bench, names)
        r = {"sets": w_run.compare(ok, judge.base, judge.groups), "weights": extra}
        r["verdict"] = w_select.verdict(r)
        out["rank_" + kind] = r
        print(w_run.line(f"{r['verdict']:9s} rank_{kind}", r["sets"]), f"| {time.time() - t0:.0f} s", flush=True)
        for w in extra or ():
            print("   ", " ".join(f"{k} {v:+.3f}" for k, v in sorted(w.items(), key=lambda x: -abs(x[1]))))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
