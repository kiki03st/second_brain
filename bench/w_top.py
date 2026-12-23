"""Sentence vectors on top of the finished harness (docs/bench/w5_criteria.md).

    python -m bench.w_top --scratch DIR --rankings 0 1 2     # some of the learned rankings; none named: all missing ones
    python -m bench.w_top --scratch DIR --report --out FILE

The base is FINAL, the final harness of stage 3. The models of bench/w_embed.py join it alone or together (GROUPS) and
in one to three places:

    list    mixed into the lexical score with a weight of 0.4, so that a memory without a common word can be found
    trees   read by the trees for every candidate
    gate    read by the refusal model

`own`: the trees also read the ideas of our own (groups of several models only). Every combination is cross-fitted
like those of bench/w_novel.py: a question is ranked and judged by trees and a refusal model fitted without its fold.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_data, w_decide, w_dense, w_factorial, w_ltr, w_run, w_select

K = w_decide.FOLDS
FINAL = {"ranker": "trees",
         "refuse": ["base", "spread", "tail", "rem", "agree", "speaker", "clash", "near", "rarity", "sentence", "surprise",
                    "opposite", "votes"],
         "features": ["habit:rsj", "blank", "echo", "stale", "given:0.5", "among:10", "first"],
         "window": "strip", "series": [0.6, 0.5], "nametag": "after"}
STATIC, NEURAL = ("bekko", "blink", "amgix", "shimmer"), ("a8m", "a25m")
GROUPS = {**{m: (m,) for m in w_dense.MODELS}, "static": STATIC, "neural": NEURAL, "every": (*STATIC, *NEURAL)}
OWN = {"static": ("rest:bekko", "apart:bekko", "talk:bekko"), "neural": ("rest:bekko", "apart:a25m", "talk:a25m"),
       "every": ("rest:bekko", "apart:a25m", "talk:a25m")}
WEIGHT = 0.4                                     # of all vectors together in the list


def rankings():
    """[(group, places among list, trees, own)]: one learned ranking each, FINAL's own first."""
    out = [(None, ())]
    for g in GROUPS:
        out += [(g, p) for p in (("list",), ("trees",), ("list", "trees"))]
        out += [(g, (*p, "own")) for p in (("trees",), ("list", "trees")) if g in OWN]
    return out


def gates(group):
    """The groups whose signs the refusal model may read beside this ranking; None: none."""
    return (None, *GROUPS) if group is None else (None, group)


def combos():
    """Every combination as (group, places); (None, ()) is FINAL."""
    return [(g or gate, (*p, "gate") if gate else p) for g, p in rankings() for gate in gates(g)]


def arms_of(m):
    return ("vec:shimmer",) if m == "shimmer" else (f"vec:{m}:whole", f"vec:{m}:near")


def spec(combo):
    """A combination as a configuration of bench/w_test.py."""
    group, places = combo
    out, models = {**FINAL}, GROUPS.get(group, ())
    if "list" in places:
        out["w"] = {arms_of(m)[-1]: WEIGHT / len(models) for m in models}
    if "trees" in places:
        out["features"] = [*FINAL["features"], *(a for m in models for a in arms_of(m)), *(OWN[group] if "own" in places else ())]
    if "gate" in places:
        out["refuse"] = [*FINAL["refuse"], *(f"vec_{m}" for m in models)]
    return out


def size(combo):
    """What a combination needs, for the choice of the simplest: its models and its places."""
    return len(GROUPS.get(combo[0], ())) + len(combo[1])


def folder(scratch):
    d = Path(scratch) / "w_cache" / "top"
    d.mkdir(parents=True, exist_ok=True)
    return d


def measure(scratch, at):
    """All combinations of ranking number `at`: right or not (outer folds) and the inner means used for choosing."""
    group, places = rankings()[at]
    names, bench = w_data.SELECTION, w_run.Bench(scratch, w_data.SELECTION)
    cfg = {k: v for k, v in spec((group, places)).items() if k not in ("ranker", "refuse")}
    refuse = [spec((gate, ("gate",)) if gate else (None, ()))["refuse"] for gate in gates(group)]
    signs = list(dict.fromkeys(g for r in refuse for g in r))
    ranker = w_ltr.Trees(bench, names, cfg)
    got = {w: ranker.rows(w, signs=signs) for w in w_ltr.without(3)}
    out = {}
    for n in names:
        rows, no, folds = {w: r[n] for w, r in got.items()}, ranker.base[n][1], ranker.folds[n]
        res = [w_ltr.judged(rows, no, folds, {"refuse": r}) for r in refuse]
        out[n + ".outer"] = np.array([np.packbits(ok) for ok, _ in res])
        out[n + ".inner"] = np.array([[inn[k][folds != k].mean() for k in range(K)] for _, inn in res])
        out[n + ".hit"] = np.array([np.mean([rows[(k,)]["hit"][(folds == k) & ~no].mean() for k in range(K)])])
    np.savez(folder(scratch) / f"{at}.npz", ranking=json.dumps([group, places]), **out)


class Table(w_factorial.Table):
    """All combinations on all sets; the differences are to the baseline (`base`) and to FINAL (`won`)."""

    def __init__(self, scratch, names=w_data.SELECTION):
        self.combos, self.names = combos(), names
        judge = w_select.Judge(scratch, names)
        self.base, self.groups = judge.base, judge.groups
        self.folds = {n: w_decide.folds_of(self.groups[n]) for n in names}
        self.no = {n: judge.rows.get(n, {})[1] for n in names}
        parts = [np.load(folder(scratch) / f"{i}.npz", allow_pickle=False) for i in range(len(rankings()))]
        for z, (g, p) in zip(parts, rankings()):
            assert json.loads(str(z["ranking"])) == [g, list(p)]
        self.ok = {n: np.concatenate([np.unpackbits(z[n + ".outer"], axis=1)[:, :len(self.no[n])] for z in parts]).astype(bool)
                   for n in names}
        inner = {n: np.concatenate([z[n + ".inner"] for z in parts]) for n in names}
        first = {n: np.array([judge.of(n, {})[1][k][self.folds[n] != k].mean() for k in range(K)]) for n in names}
        self.hit = {n: [float(z[n + ".hit"][0]) for z in parts] for n in names}
        self.acc = np.stack([self.ok[n].mean(axis=1) for n in names], axis=1)
        self.m5 = self.acc.mean(axis=1)
        self.inner = np.mean([inner[n] for n in names], axis=0)
        self.low = np.min([inner[n] - first[n] for n in names], axis=0)
        self.won = {n: self.ok[n][0] for n in names}

    def simple(self, score, low):
        """The combination that needs least within 0.002 of the best one."""
        best = self.best(score, low)
        near = [i for i in range(len(score)) if score[i] >= score[best] - 0.002 and low[i] >= -0.005] or [best]
        return min(near, key=lambda i: (size(self.combos[i]), -score[i]))


def told(combo):
    return "final harness" if combo[0] is None else f"{combo[0]}: {' + '.join(combo[1])}"


def report(scratch):
    t = Table(scratch)

    def of(ok, to):
        r = {"sets": w_run.compare(ok, to, t.groups)}
        return {**r, "verdict": w_select.verdict(r)}

    def at(i):
        return {n: t.ok[n][i] for n in t.names}
    low = (t.acc - np.array([t.base[n].mean() for n in t.names])).min(axis=1)
    out = {"combinations": len(t.combos), "above_final": int((t.m5 > t.m5[0]).sum()), "final": of(at(0), t.base),
           "each": {told(c): {"vs_final": of(at(i), t.won), "vs_baseline": of(at(i), t.base)["sets"]["mean"]}
                    for i, c in enumerate(t.combos) if i}, "nested": {}, "hit": {}}
    for i, (g, p) in enumerate(rankings()):
        out["hit"][told((g, p))] = {n: t.hit[n][i] for n in t.names}
    for name, pick in (("best", t.best), ("simple", t.simple)):
        ok, chosen = t.nested(pick)
        whole = pick(t.m5, low)
        out["nested"][name] = {"vs_final": of(ok, t.won), "vs_baseline": of(ok, t.base),
                               "picks": [told(t.combos[c]) for c in chosen], "whole": told(t.combos[whole]),
                               "whole_vs_final": of(at(whole), t.won), "config": spec(t.combos[whole])}
    return out, t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--rankings", type=int, nargs="*")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.rankings is not None:
        for i in a.rankings or [i for i in range(len(rankings())) if not (folder(a.scratch) / f"{i}.npz").exists()]:
            t0 = time.time()
            measure(a.scratch, i)
            print(f"{i} {rankings()[i]}: {time.time() - t0:.0f} s", flush=True)
    if a.report:
        out, _ = report(a.scratch)
        print(w_run.line("final harness against the baseline", out["final"]["sets"]))
        for c, r in sorted(out["each"].items(), key=lambda x: -x[1]["vs_final"]["sets"]["mean"]["delta"]):
            print(w_run.line(f"{r['vs_final']['verdict']:9s} {c}", r["vs_final"]["sets"]))
        print(out["combinations"], "combinations,", out["above_final"], "above the final harness")
        for name, r in out["nested"].items():
            print(w_run.line(f"nested {name} vs final: {r['vs_final']['verdict']}", r["vs_final"]["sets"]))
            print(w_run.line(f"nested {name} vs baseline: {r['vs_baseline']['verdict']}", r["vs_baseline"]["sets"]))
            print("   picks", r["picks"], "\n   whole", r["whole"])
        if a.out:
            Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
