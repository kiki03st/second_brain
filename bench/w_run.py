"""Score a configuration of techniques on the selection sets, cross-fitted.

A configuration is a plain dict; the empty dict is the baseline (the R1 final harness):

    lexical    another lexical scorer in place of BM25 ("bm25plus", "dph", ...)
    w          {arm: weight}: arms mixed in as shares (bench/w_arms.py), a convex combination
    add        {arm: weight}: arms added on top, the lexical part keeps its full weight
    linear     {arm: weight}: the weighted sum of shares alone, "bm25" among them (learned rankers)
    odds       {arm: v}: arms mixed in with v times the weight of the lexical part, and left out for a
               question they are empty for, as the harness leaves an empty arm out of its mean. One
               arm with v = w / (1 - w) is the convex weight w; several never use up the lexical part
    cover      "<table>:<level>": near words count into the coverage the decision reads
    calendar   True: a date in the question becomes a window for the temporal arm
    window     "strip", "sense" or "cue": a parsed time window as a cue of its own (with_window)
    listener   factor on the fused score of a turn that only addresses the other speaker
    series     share: a question for the latest of a series gets its newest memory (bench/w_rules.py)
    nametag    True: a first memory that only gives a name leads on to one that uses it (bench/w_rules.py)
    refuse     groups of signs (SIGNS) for the logistic refusal model, in place of the thresholds

Every number is out of sample: a question is judged with thresholds (or a refusal model) fitted on the
other folds of its own set, and a fold holds whole conversations, articles or documents.

    python -m bench.w_run --scratch DIR --config '{"w": {"maxsim": 0.2}}'
"""

import argparse
import copy
import json
import math
import re
import sys

import numpy as np

from bench import w_arms, w_data, w_decide, w_dense, w_frames, w_new, w_rules, w_view
from brain.calc import hs_temporal, hs_temporal_kr_week
from brain.calc.harness import pipeline as P
from brain.calc.w1 import calendar, decision, refusal
from brain.calc.w3 import window

SELECTION = w_data.SELECTION

# groups of signs, each a list of names; `signs` fills one column per name
SIGNS = {
    "base": ("top", "share", "coverage", "other", "terms", "window"),
    "spread": ("margin", "nqc", "wig"),
    "tail": ("log_e", "gumbel", "robust"),
    "rem": ("rem",),
    "agree": ("overlap", "stable"),
    "speaker": ("contrast", "named", "unseen_speaker"),
    "clash": ("number", "name", "negation"),
    "near": ("near", "maxsim", "syn"),
    "rarity": ("missing", "unseen"),
    "sentence": ("sentence",),
    **w_new.SIGNS,
    **w_dense.SIGNS,                             # filled only when a configuration names the group
}
COLUMNS = tuple(c for g in SIGNS.values() for c in g)


# ---------------------------------------------------------------- questions that name a time

def without_spans(f, i, spans):
    """The lexical tokens of question `i` without those of the characters in `spans`; all of them when nothing
    else is left."""
    inside, outside = [], []
    text = f.queries[i]["text"]
    for m in f.morph[text]:
        (inside if any(x <= m[2] < y for x, y in spans) else outside).append(m)
    drop = {t for t, _ in w_view.surface_tokens(inside, text)} - {t for t, _ in w_view.surface_tokens(outside, text)}
    return [t for t in f.qtok[i] if t not in drop] or f.qtok[i]


WINDOW = "\0window"                              # the window's place among the terms of a question


def with_window(f, kind, sense):
    """A fork of the frame in which the window the harness parsed is a cue like any other. A window that holds
    every memory says nothing and is dropped. Otherwise its words leave the lexical query ("strip");
    inside it the memories are ranked by BM25's share plus their closeness in meaning ("sense"; `sense`:
    questions x memories); and it counts like a matched word whose idf is that of the memories it
    holds, in the score and in the coverage ("cue")."""
    g, runs = f.fork(), np.array(f.runs)
    for i, q in enumerate(f.queries):
        if not f.window[i]:
            continue
        nv = f.nv[i]
        a, b = hs_temporal_kr_week.parse_window(q["text"], q["now"])
        inside = (runs[:nv] >= a) & (runs[:nv] <= b)
        if inside.all():
            g.ask(i, f.qtok[i], f.named[i], lambda lex: [0.0] * len(lex))
            continue
        if not inside.any():
            continue
        toks = without_spans(f, i, window.spans(q["text"]))

        def temporal(lex, i=i, q=q, nv=nv, inside=inside, toks=toks):
            if kind == "strip":
                return P.temporal_scores(f.store, nv, q["text"], q["now"], lex)
            top = sum(P.query_terms(f.store, nv, toks).values()) * (P.BM25_K1 + 1) or 1.0
            score = np.array(lex) / top + sense[i, :nv]
            out = [0.0] * nv
            for rank, k in enumerate(sorted(np.nonzero(inside)[0], key=lambda k: (-score[k], -k))[:hs_temporal.ENTRY_POINTS], 1):
                out[k] = 1.0 / rank
            return out
        g.ask(i, toks, f.named[i], temporal)
        if kind == "cue":
            x, mass = window.power(nv, int(inside.sum())), sum(g.cov_terms[i].values())
            g.lex[i, :nv] += x * inside
            g.cov[i, :nv] = ((g.cov[i, :nv] * mass if mass > 0 else 0.0) + x * inside) / (mass + x)
            g.terms[i] = {**g.terms[i], WINDOW: x}
    return g


def with_calendar(f):
    """A fork of the frame in which every question naming a date asks through the window: the date's own
    words leave the lexical query, and the temporal arm ranks the memories by nearness to the
    window, then by BM25."""
    if not f.epoch:
        return f
    g, last = f.fork(), max(f.runs)
    for i, q in enumerate(f.queries):
        hit = calendar.find(q["text"], f.epoch, last)
        if hit is None or f.window[i]:
            continue
        a, b, spans = hit
        nv = f.nv[i]

        def temporal(lex, nv=nv, a=a, b=b):
            near = calendar.nearness(f.runs[:nv], (a, b))
            order = sorted((k for k in range(nv) if near[k] > 0), key=lambda k: (-near[k], -lex[k], f.ids[k]))
            out = [0.0] * nv
            for rank, k in enumerate(order[:hs_temporal.ENTRY_POINTS], 1):
                out[k] = 1.0 / rank
            return out
        g.ask(i, without_spans(f, i, spans), f.named[i], temporal)
    return g


# ---------------------------------------------------------------- signs for the refusal model

_END = re.compile(r"(?<=[.!?\uff1f\u3002\n])\s+")


def sentence_sets(f, d):
    """The token set of each sentence of memory `d`."""
    cache = f.__dict__.setdefault("_sentences", {})
    if d not in cache:
        text = f.texts[d]
        cuts = [0] + [m.end() for m in _END.finditer(text)] + [len(text) + 1]
        parts = [[] for _ in cuts[1:]]
        for m in f.morph[text]:
            parts[int(np.searchsorted(cuts, m[2], side="right")) - 1].append(m)
        cache[d] = [{t for t, _ in w_view.surface_tokens(p, text)} for p in parts]
    return cache[d]


def facets(f, text):
    cache = f.__dict__.setdefault("_facets", {})
    if text not in cache:
        cache[text] = refusal.facets(text, f.morph[text])
    return cache[text]


def question_signs(f, arms, j, i):
    """The signs that read only the question and its raw BM25 list."""
    nv, terms = f.nv[i], f.cov_terms[i]
    lex, A = f.lex[i, :nv], arms.attainable()[j][i, 0]
    v = w_view.view(f, i)
    parts = v.idf[:, None] * v.tf * 2.2 / (v.tf + f.post[nv].norm()) if v.terms else np.zeros((0, nv))
    overlap, stable = refusal.agreement(parts)
    named, author = f.named[i], f._author
    contrast = unseen = 0.0
    if named:
        own = np.isin(author[:nv], list(named))
        told = (author[:nv] != "") & ~own & ~(f.share[i, :nv] > 0.5)
        contrast = refusal.speaker_contrast(lex, own, told) / A
        unseen = float(not (lex[own] > 0).any())
    return {"terms": math.log1p(len(terms)), "nqc": decision.nqc(lex, 10, float(lex.max())),
            "wig": decision.wig(lex, 5, float(lex.mean()), len(terms)) / A * math.sqrt(max(len(terms), 1)),
            "log_e": max(refusal.tail_log_e(lex), -60.0), "gumbel": min(decision.gumbel_tail(lex), 30.0),
            "robust": min(refusal.robust_z(lex / A, 0.04), 30.0),
            "rem": refusal.rem_log_odds(v.tf > 0, v.df, nv) if v.terms else 0.0,
            "overlap": overlap, "stable": stable, "contrast": contrast, "named": bool(named),
            "unseen_speaker": unseen, "unseen": float((v.df == 0).mean()) if v.terms else 0.0,
            **w_new.question_signs(f, i)}


def memory_signs(f, arms, j, i, d):
    """The signs that compare the question with one memory."""
    terms, have = f.cov_terms[i], set(f.tokens[d])
    mass = sum(terms.values())
    gone = [x for t, x in terms.items() if t not in have]
    best = max((sum(x for t, x in terms.items() if t in s) for s in sentence_sets(f, d)), default=0.0)
    near, sim, syn = (arms.get(a)[j][i, d] for a in ("cover:spacy:loose", "maxsim", "cover:syn:loose"))
    number, name, negation = refusal.mismatch(facets(f, f.queries[i]["text"]), facets(f, f.texts[d]))
    return {"share": f.lex[i, d] / arms.attainable()[j][i, 0], "near": near, "maxsim": sim, "syn": syn,
            "missing": max(gone, default=0.0) / max(terms.values(), default=1.0) if terms else 0.0,
            "sentence": best / mass if mass > 0 else 1.0, "number": number, "name": name, "negation": negation,
            **w_new.memory_signs(f, arms, j, i, d)}


def signs(f, rows, arms, j, groups=()):
    """questions x COLUMNS, read off the first memory of every question and the raw BM25 list. The first
    two layers do not depend on the ranking and are kept on `arms`. `groups`: the groups of signs asked for; those of
    sentence vectors are 0 unless named."""
    out, models = np.zeros((len(f.queries), len(COLUMNS))), w_dense.asked_for(groups)
    known = arms.__dict__.setdefault("_signs", {})
    path = rows.get("path", np.zeros(len(f.queries)))
    for i in range(len(f.queries)):
        d = int(rows["pos"][i])
        if d < 0:
            continue
        if (j, i) not in known:
            known[j, i] = question_signs(f, arms, j, i)
        if (j, i, d) not in known:
            known[j, i, d] = memory_signs(f, arms, j, i, d)
        two = rows["two"][i]
        row = {**known[j, i], **known[j, i, d], "top": rows["top"][i], "coverage": rows["cov"][i],
               "other": rows["other"][i], "window": rows["window"][i],
               "by_series": float(path[i] == w_rules.SERIES), "by_nametag": float(path[i] == w_rules.NAMETAG),
               "margin": (two[0] - two[1]) / two[0] if len(two) > 1 and two[0] > 0 else 1.0}
        for m in models:
            if (j, i, d, m) not in known:
                known[j, i, d, m] = w_dense.signs(arms, j, i, d, (m,))
            row.update(known[j, i, d, m])
        out[i] = [row.get(c, 0.0) for c in COLUMNS]
    return out


def signs_of(arms, rows, groups=()):
    """`signs` for the rows of a whole set (all its stores in order), as a learned ranker returns them."""
    out, a = [], 0
    for j, f in enumerate(arms.frames):
        b = a + len(f.queries)
        out.append(signs(f, {k: v[a:b] for k, v in rows.items()}, arms, j, groups))
        a = b
    return np.concatenate(out)


# ---------------------------------------------------------------- one configuration

class Bench:
    """Arms and scored rows of the named sets, kept in memory across configurations."""

    def __init__(self, scratch, names=SELECTION):
        self.scratch, self.names = scratch, names
        self.arms, self.kept = {}, {}

    def of(self, name, cfg=None):
        """The arms of a set asked as a configuration asks its questions."""
        cal, win = bool((cfg or {}).get("calendar")), (cfg or {}).get("window")
        key = (name, cal, win)
        if key not in self.arms:
            if win:
                a = self.of(name, {"calendar": cal})
                if any(f.window.any() for f in a.frames):
                    sense = a.get("centroid") if win != "strip" else [None] * len(a.frames)
                    a = a.over([with_window(f, win, x) for f, x in zip(a.frames, sense)], f"{a.dir.name}+{win}")
            else:
                a = w_arms.Arms(name, self.scratch)
                if cal and any(f.epoch for f in a.frames):
                    a = a.over([with_calendar(f) for f in a.frames], name + "+calendar")
            self.arms[key] = a
        return self.arms[key]

    def lexical(self, arms, cfg):
        """The BM25-sized score matrices of a configuration, one per frame."""
        base = arms.get("lexical:" + cfg["lexical"]) if cfg.get("lexical") else [f.lex for f in arms.frames]
        w = {a: x for a, x in (cfg.get("w") or {}).items() if x}
        add = {a: x for a, x in (cfg.get("add") or {}).items() if x}
        linear, odds = cfg.get("linear") or {}, {a: x for a, x in (cfg.get("odds") or {}).items() if x}
        if not (w or add or linear or odds):
            return base
        out = []
        for j, (f, b) in enumerate(zip(arms.frames, base)):
            s = (linear.get("bm25", 0.0) if linear else 1.0 - sum(w.values())) * b
            for a, x in (*w.items(), *add.items(), *linear.items(), *odds.items()):
                if a != "bm25":
                    s = s + x * arms.attainable()[j] * arms.get(a)[j]
            if odds:
                s = s / (1.0 + sum(x * (np.where(f.vis, arms.get(a)[j], 0.0) > 0).any(axis=1, keepdims=True)
                                   for a, x in odds.items()))
            out.append(np.where(f.vis, np.maximum(s, 0.0), 0.0))
        return out

    def rows(self, name, cfg):
        """(rows, no_answer, groups) of a set under a configuration's ranking; rows["signs"] is filled when
        the configuration refuses by signs."""
        rank = json.dumps({k: v for k, v in cfg.items() if k != "refuse"}, sort_keys=True)
        key = (name, rank, bool(cfg.get("refuse")), w_dense.asked_for(cfg.get("refuse")))
        if key not in self.kept:
            arms = self.of(name, cfg)
            parts = []
            for j, (f, lex) in enumerate(zip(arms.frames, self.lexical(arms, cfg))):
                if cfg.get("cover"):
                    f = copy.copy(f)
                    f.cov = arms.get("cover:" + cfg["cover"])[j]
                fused = f.fuse(lex)
                if cfg.get("listener") is not None:
                    fused = np.where(arms.get("listener")[j] > 0, fused * cfg["listener"], fused)
                r = f.finish(fused)
                r["two"] = np.sort(r["scores"], axis=1)[:, ::-1][:, :2]
                parts.append(r)
            rows = w_rules.apply(w_frames.concat(parts), arms, cfg)
            if cfg.get("refuse"):
                rows["signs"] = signs_of(arms, rows, cfg["refuse"])
            no = np.concatenate([f.no_answer for f in arms.frames])
            self.kept[key] = rows, no, sum((f.groups for f in arms.frames), [])
        return self.kept[key]

    def score(self, name, cfg):
        """(right or not per question, cross-fitted; groups; rows; no_answer)."""
        rows, no, groups = self.rows(name, cfg)
        return w_decide.cross_fit(rows, no, w_decide.folds_of(groups), *decider(cfg)), groups, rows, no


def decider(cfg):
    """(fit, apply) of the answer decision a configuration asks for."""
    if cfg.get("refuse"):
        cols = [COLUMNS.index(c) for g in cfg["refuse"] for c in SIGNS[g]]

        def fit(rows, no, idx):
            return decision.fit(rows["signs"][np.ix_(idx, cols)], rows["hit"][idx], no[idx],
                                rows["top"][idx] > -np.inf)

        def apply(rows, model):
            return decision.answers(model, rows["signs"][:, cols], rows["top"] > -np.inf)
        return fit, apply
    return w_decide.calibrate, w_decide.decide


# ---------------------------------------------------------------- comparisons

def compare(ok, base, groups):
    """Per set: accuracy, difference to the baseline, sign test; "mean": the mean over the sets with a
    cluster bootstrap interval of the difference. All three arguments are {set: array}."""
    out = {}
    for n in ok:
        up, down, p = w_decide.sign_test(ok[n], base[n])
        out[n] = {"acc": float(ok[n].mean()), "delta": float(ok[n].mean() - base[n].mean()),
                  "up": up, "down": down, "p": p}
    diffs = [ok[n].astype(float) - base[n] for n in ok]
    lo, hi = w_decide.cluster_bootstrap(diffs, [groups[n] for n in ok])
    out["mean"] = {"acc": float(np.mean([out[n]["acc"] for n in ok])),
                   "delta": float(np.mean([out[n]["delta"] for n in ok])), "lo": lo, "hi": hi}
    return out


def line(label, r):
    m = r["mean"]
    return f"{label:40s} {m['acc']:.4f} {m['delta']:+.4f} [{m['lo']:+.4f},{m['hi']:+.4f}] | " + " ".join(
        f"{n} {x['acc']:.4f} {x['delta']:+.4f}" for n, x in r.items() if n != "mean")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--config", action="append", default=[])
    a = ap.parse_args(argv)
    b = Bench(a.scratch)
    first = {n: b.score(n, {}) for n in b.names}
    base, groups = {n: x[0] for n, x in first.items()}, {n: x[1] for n, x in first.items()}
    print(line("baseline", compare(base, base, groups)))
    for c in a.config:
        print(line(c, compare({n: b.score(n, json.loads(c))[0] for n in b.names}, base, groups)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
