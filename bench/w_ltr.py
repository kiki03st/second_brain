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
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_data, w_decide, w_rules, w_run, w_select
from brain.calc.w1 import ltr

K = w_decide.FOLDS
ARMS = ("session:any", "turn:prev", "turn:next", "pairs:o", "pairs:u", "close", "bigram", "fact", "maxsim",
        "centroid", "bridge:syn:loose", "model1:sig")
DEPTH, TOP = 30, 20
FEATURES = ("score", "score / best", "1 / rank", "BM25 share", "coverage", "coverage with near words",
            "other speaker", "question turn", "length", "terms", *ARMS, *(a + " / best" for a in ARMS))


# ---------------------------------------------------------------- linear, on the lexical score

def lexical_pairs(bench, name, cfg=None):
    """[(pair differences, pair weights)] per question of a set, from its DEPTH best memories by BM25;
    empty arrays when no right memory is among them. A right memory from outside the pool must not be
    added: the pool is chosen by BM25, so every such pair would teach that a low BM25 is good."""
    arms, out = bench.of(name, cfg), []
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


class Ranker:
    def held_out(self, name, signs=()):
        """(rows, no_answer) of a selection set, every question ranked by a ranker fitted without its fold. `signs`: the
        groups of signs the refusal model reads."""
        by_fold = {k: self.rows((k,), [name], signs)[name] for k in range(K)}
        return _stitch(by_fold, self.folds[name]), self.base[name][1]


class Linear(Ranker):
    """Rows of every set under the weights fitted without some folds; `weights` keeps them."""

    def __init__(self, bench, names, cfg=None):
        self.bench, self.names, self.cfg, self.weights = bench, names, cfg or {}, {}
        self.base = {n: bench.rows(n, self.cfg) for n in names}
        self.folds = {n: w_decide.folds_of(self.base[n][2]) for n in names}
        self.pairs = {n: lexical_pairs(bench, n, cfg) for n in names}

    def model(self, without):
        if without not in self.weights:
            self.weights[without] = fit_linear(self.pairs, self.folds, without)
        return self.weights[without]

    def rows(self, without, names=None, signs=()):
        c = {**self.cfg, "linear": self.model(without), **({"refuse": list(signs)} if signs else {})}
        return {n: self.bench.rows(n, c)[0] for n in names or self.names}


def without(depth):
    """Every way to leave out 1 to `depth` folds."""
    return [w for r in range(1, depth + 1) for w in itertools.combinations(range(K), r)]


def cross_fitted(ranker):
    """{set: right or not} with ranker and thresholds fitted without the question's fold; the thresholds
    are fitted on questions whose ranker had not seen them either."""
    got = {w: ranker.rows(w) for w in without(2)}
    return {n: judged({w: r[n] for w, r in got.items()}, ranker.base[n][1], ranker.folds[n], {}, inner=False)[0]
            for n in ranker.names}


def judged(rows, no, folds, cfg, inner=True):
    """w_select.judged for a learned ranker: `rows[without]` are the rows under the ranker fitted without
    those folds. A decision for the folds `without` is fitted on the other folds, each ranked without
    itself."""
    fit, apply = w_run.decider(cfg)
    out, inn = np.zeros(len(no), dtype=bool), np.zeros((K, len(no)), dtype=bool)

    def right(without):
        rest = [k for k in range(K) if k not in without]
        train = _stitch({k: rows[tuple(sorted((*without, k)))] for k in rest}, folds)
        m = fit(train, no, np.nonzero(np.isin(folds, rest))[0])
        return w_decide.correct(rows[without], no, apply(rows[without], m))
    for k in range(K):
        out[folds == k] = right((k,))[folds == k]
        for j in range(k if inner else 0):
            ok = right((j, k))
            inn[k][folds == j] = ok[folds == j]
            inn[j][folds == k] = ok[folds == k]
    return out, inn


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
    """The TOP best groups of every question of a set: arrays x (FEATURES, then the arms `cfg["features"]` with
    each over its best), y (holds a gold memory), q (question number), and what the decision reads of
    each group (cov, other)."""
    cfg = cfg or {}
    arms, more = bench.of(name, cfg), tuple(cfg.get("features") or ())
    out, base, fixed = {"x": [], "y": [], "q": [], "cov": [], "other": [], "pos": []}, 0, []
    for j, (f, lex) in enumerate(zip(arms.frames, bench.lexical(arms, cfg))):
        r = f.finish(f.fuse(lex))
        A, near = arms.attainable()[j][:, 0], arms.get("cover:syn:loose")[j]
        share = np.stack([arms.get(a)[j] for a in (*ARMS, *more)], axis=2)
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


class Committee:
    """Several tree models that answer with their mean."""

    def __init__(self, models):
        self.models = models

    def predict_proba(self, x):
        return np.mean([m.predict_proba(x) for m in self.models], axis=0)


def fit_trees(cands, folds, without, committee=0):
    """One tree model, or a committee of so many: each fitted on questions drawn with replacement and shown
    half of the features at every split (bagging, Breiman 1996)."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    x, y, w, q = [], [], [], []
    for n, c in cands.items():
        has = np.zeros(c["n"], dtype=bool)
        has[c["q"][c["y"]]] = True
        use = has[c["q"]] & ~np.isin(folds[n][c["q"]], without)
        x.append(c["x"][use])
        y.append(c["y"][use])
        w.append(np.full(use.sum(), 1.0 / use.sum()))
        q.append(c["q"][use] + (q[-1].max() + 1 if q else 0))
    x, y, w, q = np.concatenate(x), np.concatenate(y), np.concatenate(w), np.concatenate(q)

    def one(w, **more):
        m = HistGradientBoostingClassifier(max_leaf_nodes=31, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                           early_stopping=False, **{"random_state": 0, **more})
        use = w > 0
        return m.fit(x[use], y[use], sample_weight=w[use] * use.sum() / w[use].sum())
    if not committee:
        return one(w)
    draws = [np.random.default_rng(r).poisson(1.0, q.max() + 1)[q] for r in range(committee)]
    return Committee([one(w * d, max_features=0.5, random_state=r) for r, d in enumerate(draws)])


def reorder(c, p, old):
    """Rows of the re-ordered list: the group with the highest probability first. `old`: the rows of the
    list as the harness ordered it, kept where that order stands."""
    rows, fixed = {k: old[k].copy() for k in ("top", "rank", "cov", "other", "window", "pos")}, set(c["fixed"])
    rows["two"] = np.zeros((len(rows["top"]), 2))
    q = c["q"]
    starts = np.nonzero(np.r_[True, q[1:] != q[:-1]])[0]
    for a, b in zip(starts, np.r_[starts[1:], len(q)]):
        i = int(q[a])
        if i in fixed:
            rows["top"][i], rows["two"][i] = p[a], (p[a], max(p[a + 1:b], default=0.0))
            continue
        o = a + np.argsort(-p[a:b], kind="stable")
        rows["two"][i] = p[o[0]], p[o[1]] if len(o) > 1 else 0.0
        rows["top"][i], rows["cov"][i] = p[o[0]], c["cov"][o[0]]
        rows["other"][i], rows["pos"][i] = c["other"][o[0]], c["pos"][o[0]]
        y = np.nonzero(c["y"][o])[0]
        rows["rank"][i] = y[0] + 1 if len(y) else 0
    rows["hit"] = rows["rank"] == 1
    return rows


class Trees(Ranker):
    """Rows of every set, re-ordered by the trees fitted without some folds."""

    def __init__(self, bench, names, cfg=None):
        self.bench, self.names, self.cfg, self.models = bench, names, cfg or {}, {}
        self.asked = {k: v for k, v in self.cfg.items() if k not in ("features", "series", "nametag", "committee")}
        self.base = {n: bench.rows(n, self.asked) for n in names}
        self.folds = {n: w_decide.folds_of(self.base[n][2]) for n in names}
        self.cands = {n: candidates(bench, n, cfg) for n in names}

    def model(self, without):
        if without not in self.models:
            self.models[without] = fit_trees(self.cands, self.folds, without, self.cfg.get("committee", 0))
        return self.models[without]

    def rows(self, without, names=None, signs=()):
        m, out = self.model(without), {}
        for n in names or self.names:
            c = self.cands[n] if n in self.cands else candidates(self.bench, n, self.cfg)
            old = self.base[n][0] if n in self.base else self.bench.rows(n, self.asked)[0]
            r = reorder(c, m.predict_proba(c["x"])[:, 1], old)
            arms = self.bench.of(n, self.cfg)
            r = w_rules.apply(r, arms, self.cfg)
            if signs:
                r["signs"] = w_run.signs_of(arms, r, signs)
            out[n] = r
        return out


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
        ranker = {"linear": Linear, "trees": Trees}[kind](bench, names)
        ok = cross_fitted(ranker)
        extra = [ranker.weights[(k,)] for k in range(K)] if kind == "linear" else None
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
