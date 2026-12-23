"""Stage 3 on top of the stage 2 winner (docs/bench/w3_criteria.md).

    python -m bench.w_novel --scratch DIR --settings FILE --part 1/4      # a quarter of the learned rankings
    python -m bench.w_novel --scratch DIR --settings FILE --report --out FILE

The base is rank_trees + gate_all. An arm of stage 3 becomes two more things the trees read of every
candidate, a sign joins the refusal model, `window` asks the questions another way before anything is ranked,
and `series` and `nametag` look at the finished ranking. FILE holds the setting of `series` and `window` that
was best on all folds alone ({"series": 0.8, "window": "cue"}); neither is tuned again.

Measured: which arms the trees read (none, each alone, all, all but one: 14 ways) x window x series x nametag
(each off or on) x any subset of the four sign groups = 14 x 2 x 2 x 2 x 16 = 1792 combinations, every one
cross-fitted: a question is ranked and judged by trees and a refusal model fitted without its fold.

Round 2 ("round": 2 in FILE) measures the second versions of series and nametag, tells the refusal model
which rule placed the first memory (source_gate, only with a rule) and lets a committee of trees rank:
arms none or all x window x committee x 7 ways to use the rules x 16 = 896 combinations.
"""

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_data, w_decide, w_factorial, w_ltr, w_rules, w_run, w_select

K = w_decide.FOLDS
ARMS = {"expect_rank": ("habit:rsj",), "blank_rank": ("blank",), "echo": ("echo", "stale"), "given_new": ("given:0.5",),
        "split": ("among:10",), "first": ("first",)}
RULES = ("window", "committee", "series", "nametag")
SOURCE = {"source_gate": "source"}
GATES = {"expect_gate": "surprise", "blank_gate": "blank", "opposite_gate": "opposite", "votes_gate": "votes"}
GATE_ALL = w_factorial.REFUSE["gate_all"]["refuse"]


def ideas_of(settings):
    """The ideas of a round, in the order in which a combination names them."""
    return (*ARMS, "window", "committee", "series", "nametag", "source_gate", *GATES) if settings.get("round") == 2 \
        else (*ARMS, "window", "series", "nametag", *GATES)


def rankings(settings):
    """[(arms, ways to rank)]: one learned ranking each. Round 1: no arm, each alone, all, all but one, with
    and without the window. Round 2: no arm or all, with and without the window and the committee."""
    names = tuple(ARMS)
    if settings.get("round") == 2:
        return [(a, w) for w in ((), ("window",), ("committee",), ("window", "committee")) for a in ((), names)]
    arms = [(), *((a,) for a in names), names, *(tuple(b for b in names if b != a) for a in names)]
    return [(a, w) for w in ((), ("window",)) for a in arms]


def variants(settings):
    """[(rules, sign groups)] measured on every ranking."""
    rules = [(), ("nametag",), ("series",), ("series", "nametag")]
    if settings.get("round") == 2:
        rules = [r + s for r in rules for s in ((), ("source_gate",)) if r or not s]
    return [(r, g) for r in rules for k in range(len(GATES) + 1) for g in itertools.combinations(GATES, k)]


def combos(settings):
    """Every combination as the tuple of its ideas."""
    return [(*arms, *how, *rules, *g) for arms, how in rankings(settings) for rules, g in variants(settings)]


def spec(ideas, settings):
    """A combination as a configuration of bench/w_test.py."""
    signs = {**SOURCE, **GATES}
    out = {"ranker": "trees", "refuse": [*GATE_ALL, *(signs[g] for g in ideas if g in signs)]}
    more = [x for a in ideas if a in ARMS for x in ARMS[a]]
    if more:
        out["features"] = more
    for r in RULES:
        if r in ideas:
            out[r] = settings.get(r, True)
    return out


def folder(scratch, settings):
    d = Path(scratch) / "w_cache" / ("novel2" if settings.get("round") == 2 else "novel")
    d.mkdir(parents=True, exist_ok=True)
    return d


def measure(scratch, settings, at):
    """All variants of ranking number `at`: right or not (outer folds) and the inner means used for choosing."""
    arms, how = rankings(settings)[at]
    names, bench = w_data.SELECTION, w_run.Bench(scratch, w_data.SELECTION)
    cfg = {k: v for k, v in spec((*arms, *how), settings).items() if k not in ("ranker", "refuse")}
    ranker = w_ltr.Trees(bench, names, cfg)
    got = {w: ranker.rows(w) for w in w_ltr.without(3)}
    out = {}
    for n in names:
        store, no, folds = bench.of(n, cfg), ranker.base[n][1], ranker.folds[n]
        ok, inner = [], []
        for rules, some in itertools.groupby(variants(settings), key=lambda v: v[0]):
            rows, rule = {}, {k: v for k, v in spec(rules, settings).items() if k in ("series", "nametag")}
            for w, r in got.items():
                rows[w] = dict(w_rules.apply(r[n], store, rule))
                rows[w]["signs"] = w_run.signs_of(store, rows[w])
            for _, g in some:
                o, inn = w_ltr.judged(rows, no, folds, {"refuse": spec((*rules, *g), settings)["refuse"]})
                ok.append(np.packbits(o))
                inner.append([inn[k][folds != k].mean() for k in range(K)])
        out[n + ".outer"], out[n + ".inner"] = np.array(ok), np.array(inner)
    np.savez(folder(scratch, settings) / f"{at}.npz", settings=json.dumps(settings, sort_keys=True), **out)


class Table(w_factorial.Table):
    """All combinations on all sets, as w_factorial.Table holds them; the differences are to the harness
    (`base`) and to the stage 2 winner (`won`, the combination without any idea)."""

    def __init__(self, scratch, settings, names=w_data.SELECTION):
        self.combos, self.names = combos(settings), names
        judge = w_select.Judge(scratch, names)
        self.base, self.groups = judge.base, judge.groups
        self.folds = {n: w_decide.folds_of(self.groups[n]) for n in names}
        self.no = {n: judge.rows.get(n, {})[1] for n in names}
        parts = [np.load(folder(scratch, settings) / f"{i}.npz", allow_pickle=False) for i in range(len(rankings(settings)))]
        for z in parts:
            assert json.loads(str(z["settings"])) == settings
        self.ok = {n: np.concatenate([np.unpackbits(z[n + ".outer"], axis=1)[:, :len(self.no[n])] for z in parts]).astype(bool)
                   for n in names}
        inner = {n: np.concatenate([z[n + ".inner"] for z in parts]) for n in names}
        first = {n: np.array([judge.of(n, {})[1][k][self.folds[n] != k].mean() for k in range(K)]) for n in names}
        self.acc = np.stack([self.ok[n].mean(axis=1) for n in names], axis=1)
        self.m5 = self.acc.mean(axis=1)
        self.inner = np.mean([inner[n] for n in names], axis=0)
        self.low = np.min([inner[n] - first[n] for n in names], axis=0)
        self.won = {n: self.ok[n][0] for n in names}

    def simple(self, score, low):
        """The combination with the fewest ideas within 0.002 of the best one."""
        best = self.best(score, low)
        near = [i for i in range(len(score)) if score[i] >= score[best] - 0.002 and low[i] >= -0.005] or [best]
        return min(near, key=lambda i: (len(self.combos[i]), -score[i]))


def report(scratch, settings):
    t = Table(scratch, settings)
    at = {c: i for i, c in enumerate(t.combos)}
    ideas = ideas_of(settings)
    m0 = np.array([t.base[n].mean() for n in t.names])

    def judged(ok, to):
        r = {"sets": w_run.compare(ok, to, t.groups)}
        return {**r, "verdict": w_select.verdict(r)}

    def of(i, to):
        return judged({n: t.ok[n][i] for n in t.names}, to)
    out = {"settings": settings, "combinations": len(t.combos), "above_stage2": int((t.m5 > t.m5[0]).sum()),
           "stage2": of(0, t.base), "one": {}, "all": of(at[ideas], t.won), "all_vs_baseline": of(at[ideas], t.base),
           "without": {}, "nested": {}, "top": []}
    for x in ideas:
        if (x,) in at:
            out["one"][x] = of(at[(x,)], t.won)
        rest = tuple(y for y in ideas if y != x)
        if rest in at:
            out["without"][x] = of(at[rest], {n: t.ok[n][at[ideas]] for n in t.names})
    low = (t.acc - m0).min(axis=1)
    for i in np.argsort(-t.m5, kind="stable")[:10]:
        out["top"].append({"ideas": t.combos[i], "vs_stage2": of(i, t.won), "vs_baseline": of(i, t.base)["sets"]["mean"]})
    for name, pick in (("best", t.best), ("simple", t.simple)):
        ok, chosen = t.nested(pick)
        whole = pick(t.m5, low)
        out["nested"][name] = {"vs_stage2": judged(ok, t.won), "vs_baseline": judged(ok, t.base),
                               "picks": [t.combos[c] for c in chosen], "whole": t.combos[whole],
                               "whole_vs_stage2": of(whole, t.won), "config": spec(t.combos[whole], settings)}
    return out, t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--settings", required=True)
    ap.add_argument("--part")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    settings = json.loads(Path(a.settings).read_text(encoding="utf-8"))
    if a.part:
        part, parts = map(int, a.part.split("/"))
        for i in range(part - 1, len(rankings(settings)), parts):
            t0 = time.time()
            measure(a.scratch, settings, i)
            print(f"{i} {rankings(settings)[i]}: {time.time() - t0:.0f} s", flush=True)
    if a.report:
        out, _ = report(a.scratch, settings)
        print(w_run.line("stage 2 winner against the baseline", out["stage2"]["sets"]))
        for x, r in out["one"].items():
            print(w_run.line(f"{r['verdict']:9s} + {x}", r["sets"]))
        print(w_run.line(f"{out['all']['verdict']:9s} + all", out["all"]["sets"]))
        for x, r in out["without"].items():
            print(w_run.line(f"  all without {x}, against all", r["sets"]))
        print(out["combinations"], "combinations,", out["above_stage2"], "above the stage 2 winner")
        for i, r in enumerate(out["top"], 1):
            print(w_run.line(f"{i}. {' + '.join(r['ideas'])}", r["vs_stage2"]["sets"]))
        for name, r in out["nested"].items():
            print(w_run.line(f"nested {name} vs stage 2: {r['vs_stage2']['verdict']}", r["vs_stage2"]["sets"]))
            print(w_run.line(f"nested {name} vs baseline: {r['vs_baseline']['verdict']}", r["vs_baseline"]["sets"]))
            print("   picks", r["picks"], "\n   whole", r["whole"])
        if a.out:
            Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
