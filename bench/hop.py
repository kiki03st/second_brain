"""Bridge hop benchmark (docs/bench/hop_criteria.md).

    python -m bench.hop

Reruns the baseline B (combo2's best single combination, its fixed threshold fitted on pooled
dev exactly as bench/combo2.py fits it) and stops unless it reproduces the recorded numbers. Then
applies the hop rule (brain/calc/hop.py) after B, chooses c between 0.5 and 0.35 on dev overall
accuracy (a tie keeps 0.5), and prints firing counts, per-kind accuracy, multihop acc@1 / R@3 /
MRR, overall accuracy with bootstrap intervals, the paired difference, the criteria verdicts and
the multihop diagnostic. Deterministic: no clock enters a number, resamples use fixed seeds.

The data, its loader (hidden labels dropped), the evaluation cache, the correctness definition
and the bootstrap are bench/combo2.py's. The only hidden label read here is each multihop query's
bridge id, for the diagnostic's bridge rank; it never reaches the rule.
"""

import functools
import json
import math
import sys

import numpy as np

from bench import combo as B
from bench import combo2 as B2
from brain.calc import bm25
from brain.calc import combo as C
from brain.calc import combo2 as C2
from brain.calc import hop as H

BASE = ("contrast", "bm25", "none", "temporal_kr_week", "additive", "none", "fixed")
RECORDED = {"dev": (213, 300), "test": (204, 300)}
PAIRED_N = 2000
PAIRED_SEED = 7
KINDS = ("exact", "morph", "noanswer", "distractor", "recent", "duplicate", "temporal",
         "paraphrase", "update", "multihop", "combined")


def bridge_labels(path=B2.DATA):
    """{query id: bridge episode id} of the multihop queries (diagnostic only)."""
    qs = json.loads((path / "queries.json").read_text(encoding="utf-8"))
    return {q["id"]: q["labels"]["bridge"] for q in qs if q["kind"] == "multihop"}


class HopBench:
    """B's per-query state from bench/combo2's cache, and the rule applied to it."""

    def __init__(self, data, kiwi):
        self.bench = bench = B2.Bench2(data, kiwi, C2.tables())
        self.kiwi = kiwi
        self.queries = bench.queries
        self.st = bench.store(BASE[0])
        self.base = bench.outcome(BASE, "pooled")
        self.fit = bench.fitted(BASE, "all")
        self.tops = bench.pre(BASE[:6])[0]
        self.state = [self._state(qi) for qi in range(len(self.queries))]
        self._hop = {}

    def _state(self, qi):
        s1, s2, s3, s4, s5, s6a, _ = BASE
        q = self.queries[qi]
        scores = self.bench.fused(qi, s2, s3, s4, s5)
        cands = C.group_candidates(scores, self.st["root"][:len(scores)])
        ranked = C.ranked_groups(cands, self.st, q["now"], s6a, self.bench.rescore)
        top = cands[ranked[0][1]][1] if ranked else None
        return {"scores": scores, "ranked": ranked, "top": top, "nv": len(scores),
                "gold_roots": self.bench.gold_roots(qi, s1)}

    def rule(self, qi, c, force=False):
        key = (qi, c, force)
        if key not in self._hop:
            s, q = self.state[qi], self.queries[qi]
            if s["top"] is None:
                self._hop[key] = None
            else:
                nv = s["nv"]
                ctx = self.bench.ctx(qi, "bm25")
                self._hop[key] = H.hop(ctx["qtok"], s["top"], self.st["texts"][:nv],
                                       self.st["tokens"][:nv], self.st["ids"][:nv], s["scores"],
                                       self.kiwi, c, force)
        return self._hop[key]

    def outcome(self, c):
        """(correct, rank, fired) per query for B + hop with parameter c."""
        correct, ranks, fired = [], [], []
        root = self.st["root"]
        for qi in range(len(self.queries)):
            s = self.state[qi]
            info = self.rule(qi, c)
            ranked = s["ranked"]
            f = bool(info and info["fired"])
            if f:
                ranked = H.reorder(ranked, root[:s["nv"]], info["answer"])
            rank = next((k for k, (_, g) in enumerate(ranked, 1) if g in s["gold_roots"]), 0)
            if C.answers(BASE[6], self.tops[qi], self.fit):
                ans = info["answer"] if info else s["top"]
                correct.append(root[ans] in s["gold_roots"])
            else:
                correct.append(self.bench.gold_empty[qi])
            ranks.append(rank)
            fired.append(f)
        return correct, ranks, fired


def fmt(m):
    return f"{m['acc']:.3f} ({m['hits']:>3}/{m['n']:>3})  R@3 {m['r3']:.3f}  MRR {m['mrr']:.3f}"


def paired_interval(a, b, idx, n=PAIRED_N, seed=PAIRED_SEED):
    """95% percentile bootstrap interval of mean(a) - mean(b) over `idx`, paired resamples."""
    d = np.array([float(a[i]) - float(b[i]) for i in idx])
    rs = B2.resamples(len(idx), n, seed)
    lo, hi = np.percentile(d[rs].mean(axis=1), [2.5, 97.5])
    return float(d.mean()), float(lo), float(hi)


def main(argv=None):
    out = functools.partial(print, flush=True)
    data = B2.load()
    kiwi = B.make_kiwi()
    hb = HopBench(data, kiwi)
    bench = hb.bench
    q = hb.queries
    kind_idx = {(k, s): [i for i in bench.idx[("all", s)] if q[i]["kind"] == k]
                for k in KINDS for s in B2.SPLITS}

    # ---- B reproduction
    out(f"== baseline B: {B2.name(BASE)} (fixed threshold fitted on pooled dev: "
        f"{hb.fit['threshold']!r})")
    base = hb.base[:2]
    ok = True
    for s in B2.SPLITS:
        m = bench.metrics(base, bench.idx[("all", s)])
        mh = bench.metrics(base, kind_idx[("multihop", s)])
        out(f"  {s:<4} {fmt(m)}   multihop {fmt(mh)}")
        ok &= (m["hits"], m["n"]) == RECORDED[s] and mh["hits"] == 0
    out(f"  recorded: dev 0.710 (213/300), test 0.680 (204/300), multihop 0/17 both -> "
        f"{'reproduced' if ok else 'NOT REPRODUCED'}")
    if not ok:
        out("stop: B does not reproduce the recorded numbers")
        return 1

    # ---- choose c on dev
    dev, test = bench.idx[("all", "dev")], bench.idx[("all", "test")]
    outs = {c: hb.outcome(c) for c in (H.C_DEFAULT, H.C_ALTERNATIVE)}
    dev_hits = {c: sum(outs[c][0][i] for i in dev) for c in outs}
    out("\n== choice of c (dev overall accuracy; a tie keeps 0.5)")
    for c in outs:
        out(f"  c={c}: dev {dev_hits[c] / len(dev):.3f} ({dev_hits[c]}/{len(dev)})")
    c = H.C_ALTERNATIVE if dev_hits[H.C_ALTERNATIVE] > dev_hits[H.C_DEFAULT] else H.C_DEFAULT
    out(f"  chosen c = {c}")
    hop = outs[c]

    # ---- firing counts
    out("\n== rule fires (queries with a B candidate where r < c and E is not empty), per kind")
    out(f"  {'kind':<11} {'dev':>9} {'test':>9}")
    for k in KINDS:
        cells = [f"{sum(hop[2][i] for i in kind_idx[(k, s)]):>3}/{len(kind_idx[(k, s)]):>3}"
                 for s in B2.SPLITS]
        out(f"  {k:<11} {cells[0]:>9} {cells[1]:>9}")
    for s in B2.SPLITS:
        out(f"  all {s}: {sum(hop[2][i] for i in bench.idx[('all', s)])}; non-multihop {s}: "
            f"{sum(hop[2][i] for i in bench.idx[('all', s)] if q[i]['kind'] != 'multihop')}")

    # ---- per kind accuracy
    out("\n== per kind accuracy, B -> B+hop (combo2's correctness)")
    losses = {}
    for k in KINDS:
        cells = []
        for s in B2.SPLITS:
            a = bench.metrics(base, kind_idx[(k, s)])
            b = bench.metrics(hop[:2], kind_idx[(k, s)])
            cells.append(f"{a['acc']:.3f} ({a['hits']:>2}) -> {b['acc']:.3f} ({b['hits']:>2})")
            if s == "test":
                losses[k] = a["hits"] - b["hits"]
        out(f"  {k:<11} dev {cells[0]}   test {cells[1]}")

    # ---- multihop
    out("\n== multihop acc@1 / R@3 / MRR")
    for s in B2.SPLITS:
        out(f"  {s:<4} B     {fmt(bench.metrics(base, kind_idx[('multihop', s)]))}")
        out(f"  {s:<4} B+hop {fmt(bench.metrics(hop[:2], kind_idx[('multihop', s)]))}")

    # ---- overall
    rs = B2.resamples(len(test))
    rsd = B2.resamples(len(dev))
    out("\n== overall accuracy (95% bootstrap, 1000 resamples, seed 7)")
    res = {}
    for label, o in (("B", base), ("B+hop", hop[:2])):
        for s, idx, r in (("dev", dev, rsd), ("test", test, rs)):
            m = bench.metrics(o, idx)
            lo, hi = B2.interval(o[0], idx, r)
            res[(label, s)] = m["acc"]
            out(f"  {label:<5} {s:<4} {fmt(m)}  95% [{lo:.3f}, {hi:.3f}]")
    out(f"\n== paired difference B+hop - B ({PAIRED_N} resamples, seed {PAIRED_SEED})")
    diff = {}
    for s, idx in (("dev", dev), ("test", test)):
        d, lo, hi = paired_interval(hop[0], base[0], idx)
        diff[s] = (d, lo, hi)
        out(f"  {s:<4} {d:+.3f}  95% [{lo:+.3f}, {hi:+.3f}]")

    # ---- criteria
    out("\n== criteria (test)")
    mh = bench.metrics(hop[:2], kind_idx[("multihop", "test")])["hits"]
    v1 = mh >= 8
    nf = sum(hop[2][i] for i in test if q[i]["kind"] != "multihop")
    worst = max(losses[k] for k in KINDS if k != "multihop")
    v2 = nf <= 10 and worst <= 1
    v3 = res[("B+hop", "test")] > 0.680 and diff["test"][1] > 0
    gap = res[("B+hop", "dev")] - res[("B+hop", "test")]
    v4 = abs(gap) <= 0.05
    pf = lambda v: "pass" if v else "FAIL"
    out(f"  1. multihop test {mh}/17 >= 8: {pf(v1)}")
    out(f"  2. fires on {nf} non-multihop test queries (<= 10); largest non-multihop kind loss "
        f"{worst} (<= 1): {pf(v2)}")
    out(f"  3. test {res[('B+hop', 'test')]:.3f} > 0.680 and paired CI lower bound "
        f"{diff['test'][1]:+.3f} > 0: {pf(v3)}")
    out(f"  4. |dev - test| = |{res[('B+hop', 'dev')]:.3f} - {res[('B+hop', 'test')]:.3f}| = "
        f"{abs(gap):.3f} <= 0.05: {pf(v4)}")
    verdict = "rejected (criterion 2, drop rule)" if not v2 else \
        ("accepted" if v1 and v3 and v4 else "not accepted (a criterion fails)")
    out(f"  verdict: {verdict}")

    # ---- diagnostic
    bridges = bridge_labels()
    out("\n== diagnostic: multihop queries (bridge from the hidden label; ranks 1-based over the "
        "visible store by plain BM25; '-' = absent)")
    out(f"  {'query':<6} {'split':<5} {'r':>5} {'fire':>4} {'bridge':>6} {'gold':>5} "
        f"{'B top=bridge':>12} {'B answers':>9} {'|E|':>3} {'#cand':>5} {'gold among cands (forced)':>26}")
    summary = {"bridge1": 0, "top_is_bridge": 0, "e_empty": 0, "gold_c1": 0, "gold_in": 0,
               "fired": 0, "n": 0, "answers": 0, "c1_answers": 0}
    for s in B2.SPLITS:
        for qi in kind_idx[("multihop", s)]:
            st = hb.state[qi]
            ctx = bench.ctx(qi, "bm25")
            order = bm25.rank(ctx["lex"])
            ids = ctx["ids"]
            pos = {ids[p]: k for k, p in enumerate(order, 1)}
            gold = set(q[qi]["gold"])
            br = pos.get(bridges[q[qi]["id"]])
            gr = min((pos[g] for g in gold if g in pos), default=None)
            info = hb.rule(qi, c, force=True)
            top_bridge = st["top"] is not None and ids[st["top"]] == bridges[q[qi]["id"]]
            gc = None
            if info:
                gc = next((k for k, (p, _) in enumerate(info["candidates"], 1) if ids[p] in gold),
                          None)
            real = hb.rule(qi, c)
            answers = C.answers(BASE[6], hb.tops[qi], hb.fit)
            summary["answers"] += answers
            summary["c1_answers"] += gc == 1 and answers
            summary["n"] += 1
            summary["bridge1"] += br == 1
            summary["top_is_bridge"] += top_bridge
            summary["e_empty"] += bool(info) and not info["bridge"]
            summary["gold_c1"] += gc == 1
            summary["gold_in"] += gc is not None
            summary["fired"] += bool(real and real["fired"])
            out(f"  {q[qi]['id']:<6} {s:<5} {(real['r'] if real else float('nan')):>5.2f} "
                f"{('yes' if real and real['fired'] else 'no'):>4} {br or '-':>6} {gr or '-':>5} "
                f"{('yes' if top_bridge else 'no'):>12} {('yes' if answers else 'no'):>9} {len(info['bridge']) if info else 0:>3} "
                f"{len(info['candidates']) if info else 0:>5} {gc or '-':>26}")
    out(f"  summary over {summary['n']}: bridge BM25 rank 1 in {summary['bridge1']}; B's top is "
        f"the bridge in {summary['top_is_bridge']}; rule fires (c={c}) in {summary['fired']}; "
        f"E empty in {summary['e_empty']}; forced, gold among candidates in {summary['gold_in']}, "
        f"first in {summary['gold_c1']}; B answers (top score >= threshold) in "
        f"{summary['answers']}; forced gold first and B answers in {summary['c1_answers']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
