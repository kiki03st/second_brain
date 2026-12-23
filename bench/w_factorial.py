"""Stage 2: every combination of the techniques that gained alone (docs/bench/w2_criteria.md).

    python -m bench.w_factorial --scratch DIR --measure v_kq --part 1/2     # one set, half of the rankings
    python -m bench.w_factorial --scratch DIR --learned "rank_trees"        # one learned ranking, all sets
    python -m bench.w_factorial --scratch DIR --report --out FILE

A combination is one lexical score, any subset of the parts and one way to refuse: 4 x 2^6 x 11 = 2816.
The weight of a part is the one stage 1 chose, written as odds against the lexical score, so that
several parts never use up the lexical score. The five learned rankings, which weigh all parts
themselves, add 5 x 11 = 55.

Choosing the best of 2871 on the data that then reports it would flatter it. `nested` therefore picks a
combination for every fold on the other four (each judged with rankers and decisions fitted on three
folds) and reports the picked one on the fold that had no say.
"""

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_data, w_decide, w_ltr, w_run, w_select

K = w_decide.FOLDS
LEXICAL = {
    "bm25": {},
    "length": {"lexical": "bm25:0.4:0.3"},
    "tf_floor": {"lexical": "bm25plus"},
    "near_learned": {"lexical": "gt:em:strict", "cover": "em:strict"},
}
PARTS = {
    "word_pairs": {"odds": {"pairs:o": 0.2 / 0.7, "pairs:u": 0.1 / 0.7}},
    "bigrams": {"odds": {"bigram": 0.3 / 0.7}},
    "centroid": {"odds": {"centroid": 0.05 / 0.95}},
    "neighbours": {"odds": {"turn:prev": 0.1 / 0.8, "turn:next": 0.1 / 0.8}},
    "model1": {"odds": {"model1:raw": 0.2 / 0.8}},
    "calendar": {"calendar": True},
}
REFUSE = {"thresholds": {}, "gate": {"refuse": ["base"]},
          **{f"gate_{g}": {"refuse": ["base", g]}
             for g in ("spread", "tail", "rem", "agree", "speaker", "clash", "near", "sentence")},
          "gate_all": {"refuse": ["base", "spread", "tail", "rem", "agree", "speaker", "clash", "near", "rarity",
                                  "sentence"]}}
LEARNED = {
    "rank_linear": ("linear", ()),
    "rank_linear + calendar": ("linear", ("calendar",)),
    "rank_trees": ("trees", ()),
    "rank_trees + calendar": ("trees", ("calendar",)),
    "rank_trees + bigrams + calendar": ("trees", ("bigrams", "calendar")),
}


def merge(*cfgs):
    out = {}
    for c in cfgs:
        for k, v in c.items():
            out[k] = {**out.get(k, {}), **v} if k == "odds" else v
    return out


def rankings():
    """[(lexical, tuple of parts)] in a fixed order, fewest parts first."""
    subsets = [s for r in range(len(PARTS) + 1) for s in itertools.combinations(PARTS, r)]
    return [(x, s) for s in subsets for x in LEXICAL]


def config(lexical, parts, refuse="thresholds"):
    return merge(LEXICAL[lexical], *(PARTS[p] for p in parts), REFUSE[refuse])


def combos():
    """(lexical, parts, refuse) for the factorial, then (learned ranking, its parts, refuse)."""
    return [(x, s, r) for x, s in rankings() for r in REFUSE] \
        + [(x.split(" + ")[0], s, r) for x, (_, s) in LEARNED.items() for r in REFUSE]


def label(c):
    return " + ".join(([] if c[0] == "bm25" else [c[0]]) + list(c[1]) + ([] if c[2] == "thresholds" else [c[2]])) \
        or "baseline"


def size(c):
    """How many techniques a combination uses. A learned ranking reads every part, so it counts them all."""
    return len(w_ltr.ARMS) + (c[2] != "thresholds") if c[0].startswith("rank_") \
        else (c[0] != "bm25") + len(c[1]) + (c[2] != "thresholds")


def spec(c):
    """A combination as a plain dict: the configuration, and the learned ranker on top of it, if any."""
    x, parts, refuse = c
    if x.startswith("rank_"):
        return {"ranker": x[5:], **merge(*(PARTS[p] for p in parts), REFUSE[refuse])}
    return config(x, parts, refuse)


def folder(scratch):
    d = Path(scratch) / "w_cache" / "factorial"
    d.mkdir(parents=True, exist_ok=True)
    return d


def measure(scratch, name, part, parts):
    """Right or not per combination and question (outer folds), and the inner means used for choosing."""
    bench, todo = w_run.Bench(scratch, (name,)), rankings()[part - 1::parts]
    outer, inner, hit = [], [], []
    for lexical, subset in todo:
        base = config(lexical, subset)
        rows, no, groups = bench.rows(name, {**base, "refuse": ["base"]})
        folds = w_decide.folds_of(groups)
        for r in REFUSE:
            ok, inn = w_select.judged(rows, no, folds, {**base, **REFUSE[r]})
            outer.append(np.packbits(ok))
            inner.append([inn[k][folds != k].mean() for k in range(K)])
        hit.append(float(rows["hit"][~no].mean()))
        bench.kept.clear()
    np.savez(folder(scratch) / f"{name}.{part}of{parts}.npz", outer=np.array(outer), inner=np.array(inner),
             hit=np.array(hit), n=len(no), folds=folds, groups=np.array(groups, dtype=str), no=no)


def measure_learned(scratch, name):
    kind, parts = LEARNED[name]
    names = w_data.SELECTION
    ranker = {"linear": w_ltr.Linear, "trees": w_ltr.Trees}[kind](
        w_run.Bench(scratch, names), names, merge(*(PARTS[p] for p in parts)))
    got, out = {}, {}
    for w in w_ltr.without(3):
        got[w] = ranker.rows(w, signs=("base",))
    for n in names:
        rows, no, folds = {w: r[n] for w, r in got.items()}, ranker.base[n][1], ranker.folds[n]
        res = [w_ltr.judged(rows, no, folds, c) for c in REFUSE.values()]
        out[n + ".outer"] = np.array([np.packbits(ok) for ok, _ in res])
        out[n + ".inner"] = np.array([[inn[k][folds != k].mean() for k in range(K)] for _, inn in res])
        out[n + ".hit"] = np.mean([rows[(k,)]["hit"][(folds == k) & ~no].mean() for k in range(K)])
    np.savez(folder(scratch) / f"learned.{list(LEARNED).index(name)}.npz", **out)


class Table:
    """All combinations on all sets: ok[set] (combinations x questions), inner (combinations x folds, mean
    over the sets), low (combinations x folds, the worst set's difference to the baseline)."""

    def __init__(self, scratch, names=w_data.SELECTION):
        self.combos, self.names = combos(), names
        self.ok, self.folds, self.groups, self.no, self.hit, inner = {}, {}, {}, {}, {}, {}
        n_rank, n_ref, n_learn = len(rankings()), len(REFUSE), len(LEARNED)
        learned = [np.load(folder(scratch) / f"learned.{i}.npz", allow_pickle=False) for i in range(n_learn)]
        for n in names:
            files = sorted(folder(scratch).glob(f"{n}.*of*.npz"))
            parts = int(files[0].stem.split("of")[-1])
            assert len(files) == parts, (n, files)
            ok, inn, hit = None, np.zeros((len(self.combos), K)), np.zeros(n_rank + n_learn)
            for f in files:
                part = int(f.stem.split(".")[1].split("of")[0])
                with np.load(f, allow_pickle=False) as z:
                    if ok is None:
                        ok = np.zeros((len(self.combos), int(z["n"])), dtype=bool)
                        self.folds[n], self.groups[n] = z["folds"], [str(g) for g in z["groups"]]
                        self.no[n] = z["no"]
                    at = np.arange(n_rank)[part - 1::parts]
                    rows = (at[:, None] * n_ref + np.arange(n_ref)).ravel()
                    ok[rows] = np.unpackbits(z["outer"], axis=1)[:, :int(z["n"])].astype(bool)
                    inn[rows], hit[at] = z["inner"], z["hit"]
            for i, z in enumerate(learned):
                a = (n_rank + i) * n_ref
                ok[a:a + n_ref] = np.unpackbits(z[n + ".outer"], axis=1)[:, :ok.shape[1]].astype(bool)
                inn[a:a + n_ref], hit[n_rank + i] = z[n + ".inner"], z[n + ".hit"]
            self.ok[n], inner[n], self.hit[n] = ok, inn, hit
        self.acc = np.stack([self.ok[n].mean(axis=1) for n in names], axis=1)           # combinations x sets
        self.m5 = self.acc.mean(axis=1)
        self.inner = np.mean([inner[n] for n in names], axis=0)
        self.low = np.min([inner[n] - inner[n][:1] for n in names], axis=0)
        self.base = {n: self.ok[n][0] for n in names}

    def nested(self, pick):
        """{set: right or not} with the combination `pick(inner column, worst-set column)` chosen per fold."""
        chosen = [pick(self.inner[:, k], self.low[:, k]) for k in range(K)]
        ok = {n: np.zeros(self.ok[n].shape[1], dtype=bool) for n in self.names}
        for k, c in enumerate(chosen):
            for n in self.names:
                at = self.folds[n] == k
                ok[n][at] = self.ok[n][c][at]
        return ok, chosen

    def best(self, score, low):
        """The best combination that keeps the floor."""
        s = np.where(low >= -0.005, score, -np.inf)
        return int(np.argmax(s if np.isfinite(s).any() else score))

    def simple(self, score, low):
        """The combination with the fewest techniques within 0.002 of the best one."""
        top = score[self.best(score, low)]
        near = [i for i in range(len(score)) if score[i] >= top - 0.002 and low[i] >= -0.005] or [self.best(score, low)]
        return min(near, key=lambda i: (size(self.combos[i]), -score[i]))

    def grid(self):
        """M5 as an array with one axis per factor: lexical, the parts (off, on), refuse."""
        g = np.zeros((len(LEXICAL), *(2,) * len(PARTS), len(REFUSE)))
        for (x, s, r), v in zip(self.combos[:g.size], self.m5):
            g[(list(LEXICAL).index(x), *(int(p in s) for p in PARTS), list(REFUSE).index(r))] = v
        return g


def expected(c, single):
    """The sum of the stage 1 differences of the techniques in a combination ({technique: difference})."""
    x, parts, refuse = c
    if x == "rank_linear" or x == "rank_trees":
        parts = [p for p in parts if p == "calendar"]           # the rankers already read the other parts
    return sum(single[t] for t in ([] if x == "bm25" else [x]) + list(parts)
               + ([] if refuse == "thresholds" else [refuse]))


def main_effects(g):
    """{factor level: mean M5 with it minus mean M5 without it}, over all settings of the other factors."""
    out = {}
    for i, x in enumerate(LEXICAL):
        if i:
            out[x] = float((g[i] - g[0]).mean())
    for a, p in enumerate(PARTS, 1):
        out[p] = float((g.take(1, axis=a) - g.take(0, axis=a)).mean())
    for i, r in enumerate(REFUSE):
        if i:
            out[r] = float((g[..., i] - g[..., 0]).mean())
    return out


def pair_effects(g):
    """{(part, part): how much more the two gain together than the sum of each alone}, over all settings."""
    out = {}
    for (a, p), (b, q) in itertools.combinations(list(enumerate(PARTS, 1)), 2):
        both, one, two, none = (g.take(x, axis=a).take(y, axis=b - 1) for x, y in ((1, 1), (1, 0), (0, 1), (0, 0)))
        out[p, q] = float((both - one - two + none).mean())
    return out


def report(scratch, single):
    t = Table(scratch)
    want = np.array([expected(c, single) for c in t.combos])
    gain = t.m5 - t.m5[0]
    order = np.argsort(-t.m5, kind="stable")
    low = (t.acc - t.acc[0]).min(axis=1)
    whole = {"best": t.best(t.m5, low), "simple": t.simple(t.m5, low)}
    out = {"combinations": len(t.combos), "baseline": dict(zip(t.names, map(float, t.acc[0]))),
           "above_baseline": int((t.m5 > t.m5[0]).sum()), "keep_floor_and_gain": int(((low >= -0.005) & (t.m5 > t.m5[0])).sum()),
           "met_expected": int((gain[1:] >= want[1:]).sum()),
           "mean_shortfall": float((gain - want)[1:].mean()),
           "main_effects": main_effects(t.grid()),
           "pair_effects": {" x ".join(k): v for k, v in pair_effects(t.grid()).items()},
           "top": [], "nested": {}}
    for i in [*order[:10], *whole.values()]:
        r = w_run.compare({n: t.ok[n][i] for n in t.names}, t.base, t.groups)
        out["top"].append({"label": label(t.combos[i]), "combo": t.combos[i], "techniques": size(t.combos[i]),
                           "expected": float(want[i]), "config": spec(t.combos[i]), "sets": r})
    for name, pick in (("best", t.best), ("simple", t.simple)):
        ok, chosen = t.nested(pick)
        r = {"sets": w_run.compare(ok, t.base, t.groups), "picks": [label(t.combos[c]) for c in chosen],
             "expected": float(np.mean([want[c] for c in chosen])),
             "whole": label(t.combos[whole[name]]), "config": spec(t.combos[whole[name]])}
        r["verdict"] = w_select.verdict(r)
        out["nested"][name] = r
    return out, t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--measure")
    ap.add_argument("--part", default="1/1")
    ap.add_argument("--learned", choices=list(LEARNED))
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--single", default="runs/w1/stage1.json", help="the stage 1 results")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.measure:
        t0 = time.time()
        part, parts = map(int, a.part.split("/"))
        measure(a.scratch, a.measure, part, parts)
        print(f"{a.measure} {a.part}: {time.time() - t0:.0f} s")
    if a.learned:
        t0 = time.time()
        measure_learned(a.scratch, a.learned)
        print(f"{a.learned}: {time.time() - t0:.0f} s")
    if a.report:
        single = {k: v["sets"]["mean"]["delta"] for k, v in json.loads(Path(a.single).read_text(encoding="utf-8")).items()
                  if k != "baseline"}
        out, _ = report(a.scratch, single)
        print(f"{out['combinations']} combinations, {out['above_baseline']} above the baseline, "
              f"{out['keep_floor_and_gain']} of them keep the floor, {out['met_expected']} reach the sum of their "
              f"parts, mean shortfall {out['mean_shortfall']:+.4f}")
        for i, r in enumerate(out["top"]):
            print(w_run.line(f"{i + 1 if i < 10 else ('best', 'simple')[i - 10]}. {r['label']}", r["sets"]),
                  f"| expected {r['expected']:+.4f}")
        for name, r in out["nested"].items():
            print(w_run.line(f"nested {name}: {r['verdict']}", r["sets"]), "\n   picks", r["picks"], "\n   whole", r["whole"])
        print("main effects", {k: round(v, 4) for k, v in out["main_effects"].items()})
        print("pair effects", {k: round(v, 4) for k, v in out["pair_effects"].items()})
        if a.out:
            Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
