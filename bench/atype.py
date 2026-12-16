"""Answer-type hop benchmark (docs/bench/atype_criteria.md).

    python -m bench.atype

Reruns the baseline B (combo2's best single combination, its fixed threshold fitted on pooled dev
exactly as bench/combo2.py fits it) and stops unless it reproduces the recorded numbers. Then
applies the answer-type rule (brain/calc/atype.py) after B and prints firing counts, question-type
counts, per-kind accuracy, multihop acc@1 / R@3 / MRR, overall accuracy with bootstrap intervals,
the paired difference, the criteria verdicts and the multihop diagnostic. No parameter is tuned and
nothing is chosen on dev. Deterministic: no clock enters a number, resamples use fixed seeds.

B's state, the hop candidates, the correctness definition and the bootstrap are bench/hop.py's and
bench/combo2.py's. No hidden label reaches the rule; the diagnostic reads the gold ids only.
"""

import functools
import sys

from bench import combo as B
from bench import combo2 as B2
from bench import hop as BH
from brain.calc import atype as A
from brain.calc import combo as C
from brain.calc import hop as H

BASE, KINDS, RECORDED = BH.BASE, BH.KINDS, BH.RECORDED
fmt, paired_interval = BH.fmt, BH.paired_interval


class AtypeBench(BH.HopBench):
    """bench/hop.py's per-query B state, with the answer-type rule applied to it."""

    def __init__(self, data, kiwi):
        super().__init__(data, kiwi)
        self._atype = {}

    def atype(self, qi):
        if qi not in self._atype:
            s = self.state[qi]
            if s["top"] is None:
                self._atype[qi] = None
            else:
                # hop.py's candidates with no coverage gate (force skips the r < c test only)
                info = self.rule(qi, H.C_DEFAULT, force=True)
                self._atype[qi] = A.decide(self.queries[qi]["text"], s["top"], info,
                                           self.st["texts"][:s["nv"]], self.kiwi)
        return self._atype[qi]

    def outcome(self):
        """(correct, rank, fired) per query for B + atype."""
        correct, ranks, fired = [], [], []
        root = self.st["root"]
        for qi in range(len(self.queries)):
            s = self.state[qi]
            info = self.atype(qi)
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


def main(argv=None):
    out = functools.partial(print, flush=True)
    data = B2.load()
    kiwi = B.make_kiwi()
    ab = AtypeBench(data, kiwi)
    bench = ab.bench
    q = ab.queries
    kind_idx = {(k, s): [i for i in bench.idx[("all", s)] if q[i]["kind"] == k]
                for k in KINDS for s in B2.SPLITS}

    # ---- B reproduction
    out(f"== baseline B: {B2.name(BASE)} (fixed threshold fitted on pooled dev: "
        f"{ab.fit['threshold']!r})")
    base = ab.base[:2]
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

    dev, test = bench.idx[("all", "dev")], bench.idx[("all", "test")]
    at = ab.outcome()
    qtypes = [A.question_type(x["text"], kiwi) for x in q]

    # ---- question types
    out("\n== question type per kind (quantity / time / person / place / none)")
    out(f"  {'kind':<11} {'dev q/t/p/l/-':>20} {'test q/t/p/l/-':>20}")
    for k in KINDS:
        cells = []
        for s in B2.SPLITS:
            c = [sum(qtypes[i] == t for i in kind_idx[(k, s)]) for t in A.TYPES + (None,)]
            cells.append("/".join(f"{x:>2}" for x in c))
        out(f"  {k:<11} {cells[0]:>20} {cells[1]:>20}")
    for s in B2.SPLITS:
        c = [sum(qtypes[i] == t for i in bench.idx[("all", s)]) for t in A.TYPES + (None,)]
        out(f"  all {s}: " + ", ".join(f"{t or 'none'} {x}" for t, x in zip(A.TYPES + (None,), c)))

    # ---- firing counts
    out("\n== rule fires (typed question, t lacks the type, a hop candidate holds it), per kind")
    out(f"  {'kind':<11} {'dev':>9} {'test':>9}")
    for k in KINDS:
        cells = [f"{sum(at[2][i] for i in kind_idx[(k, s)]):>3}/{len(kind_idx[(k, s)]):>3}"
                 for s in B2.SPLITS]
        out(f"  {k:<11} {cells[0]:>9} {cells[1]:>9}")
    for s in B2.SPLITS:
        out(f"  all {s}: {sum(at[2][i] for i in bench.idx[('all', s)])}; non-multihop {s}: "
            f"{sum(at[2][i] for i in bench.idx[('all', s)] if q[i]['kind'] != 'multihop')}")

    # ---- per kind accuracy
    out("\n== per kind accuracy, B -> B+atype (combo2's correctness)")
    losses = {}
    for k in KINDS:
        cells = []
        for s in B2.SPLITS:
            a = bench.metrics(base, kind_idx[(k, s)])
            b = bench.metrics(at[:2], kind_idx[(k, s)])
            cells.append(f"{a['acc']:.3f} ({a['hits']:>2}) -> {b['acc']:.3f} ({b['hits']:>2})")
            if s == "test":
                losses[k] = a["hits"] - b["hits"]
        out(f"  {k:<11} dev {cells[0]}   test {cells[1]}")

    # ---- multihop
    out("\n== multihop acc@1 / R@3 / MRR")
    for s in B2.SPLITS:
        out(f"  {s:<4} B       {fmt(bench.metrics(base, kind_idx[('multihop', s)]))}")
        out(f"  {s:<4} B+atype {fmt(bench.metrics(at[:2], kind_idx[('multihop', s)]))}")

    # ---- overall
    rs, rsd = B2.resamples(len(test)), B2.resamples(len(dev))
    out("\n== overall accuracy (95% bootstrap, 1000 resamples, seed 7)")
    res = {}
    for label, o in (("B", base), ("B+atype", at[:2])):
        for s, idx, r in (("dev", dev, rsd), ("test", test, rs)):
            m = bench.metrics(o, idx)
            lo, hi = B2.interval(o[0], idx, r)
            res[(label, s)] = m["acc"]
            out(f"  {label:<7} {s:<4} {fmt(m)}  95% [{lo:.3f}, {hi:.3f}]")
    out(f"\n== paired difference B+atype - B ({BH.PAIRED_N} resamples, seed {BH.PAIRED_SEED})")
    diff = {}
    for s, idx in (("dev", dev), ("test", test)):
        d, lo, hi = paired_interval(at[0], base[0], idx)
        diff[s] = (d, lo, hi)
        out(f"  {s:<4} {d:+.3f}  95% [{lo:+.3f}, {hi:+.3f}]")

    # ---- criteria
    out("\n== criteria (test)")
    mh = bench.metrics(at[:2], kind_idx[("multihop", "test")])["hits"]
    v1 = mh >= 4
    nf = sum(at[2][i] for i in test if q[i]["kind"] != "multihop")
    worst = max(losses[k] for k in KINDS if k != "multihop")
    v2 = nf <= 10 and worst <= 1
    v3 = res[("B+atype", "test")] > 0.680 and diff["test"][1] > 0
    gap = res[("B+atype", "dev")] - res[("B+atype", "test")]
    v4 = abs(gap) <= 0.05
    pf = lambda v: "pass" if v else "FAIL"
    out(f"  1. multihop test {mh}/17 >= 4: {pf(v1)}")
    out(f"  2. fires on {nf} non-multihop test queries (<= 10); largest non-multihop kind loss "
        f"{worst} (<= 1): {pf(v2)}")
    out(f"  3. test {res[('B+atype', 'test')]:.3f} > 0.680 and paired CI lower bound "
        f"{diff['test'][1]:+.3f} > 0: {pf(v3)}")
    out(f"  4. |dev - test| = |{res[('B+atype', 'dev')]:.3f} - {res[('B+atype', 'test')]:.3f}| = "
        f"{abs(gap):.3f} <= 0.05: {pf(v4)}")
    verdict = "rejected (criterion 2, drop rule)" if not v2 else \
        ("accepted" if v1 and v3 and v4 else "not accepted (a criterion fails)")
    out(f"  verdict: {verdict}")

    # ---- diagnostic
    out("\n== diagnostic: multihop queries (gold first among the hop candidates: forced, no "
        "type filter; '-' = absent)")
    out(f"  {'query':<6} {'split':<5} {'type':<8} {'t holds':>7} {'gold holds':>10} "
        f"{'#typed':>6} {'fires':>5} {'ans=gold':>8} {'B answers':>9} {'gold 1st forced':>15} "
        f"{'correct':>7}  text")
    pos_of = {e: p for p, e in enumerate(ab.st["ids"])}
    sm = dict(n=0, typed=0, t_holds=0, gold_holds=0, fired=0, fired_gold=0, answers=0,
              lost_abstain=0, correct=0, forced_gold1=0, forced_gold1_answers=0,
              forced_gold1_typed=0)
    for s in B2.SPLITS:
        for qi in kind_idx[("multihop", s)]:
            st, x = ab.state[qi], q[qi]
            info = ab.atype(qi)
            hop = ab.rule(qi, H.C_DEFAULT, force=True)
            qt = info["qtype"] if info else None
            qf = A.query_forms(x["text"], kiwi)
            gold_holds = qt is not None and any(
                A.holds(qt, ab.st["texts"][pos_of[g]], kiwi, qf) for g in x["gold"])
            answers = C.answers(BASE[6], ab.tops[qi], ab.fit)
            fired = bool(info and info["fired"])
            root = ab.st["root"]
            ans_gold = fired and root[info["answer"]] in st["gold_roots"]
            g1 = bool(hop and hop["candidates"]
                      and root[hop["candidates"][0][0]] in st["gold_roots"])
            sm["n"] += 1
            sm["typed"] += qt is not None
            sm["t_holds"] += bool(info and info["top_holds"])
            sm["gold_holds"] += gold_holds
            sm["fired"] += fired
            sm["fired_gold"] += ans_gold
            sm["answers"] += answers
            sm["lost_abstain"] += ans_gold and not answers
            sm["correct"] += at[0][qi]
            sm["forced_gold1"] += g1
            sm["forced_gold1_answers"] += g1 and answers
            sm["forced_gold1_typed"] += g1 and qt is not None
            th = "-" if qt is None else ("yes" if info["top_holds"] else "no")
            out(f"  {x['id']:<6} {s:<5} {qt or '-':<8} {th:>7} "
                f"{('yes' if gold_holds else 'no') if qt else '-':>10} "
                f"{len(info['typed']) if info else 0:>6} {('yes' if fired else 'no'):>5} "
                f"{('yes' if ans_gold else 'no'):>8} {('yes' if answers else 'no'):>9} "
                f"{('yes' if g1 else 'no'):>15} {('yes' if at[0][qi] else 'no'):>7}  {x['text']}")
    out(f"  summary over {sm['n']}: typed question {sm['typed']}; t holds the type "
        f"{sm['t_holds']}; gold holds the type {sm['gold_holds']}; rule fires {sm['fired']}; "
        f"fires with the gold as answer {sm['fired_gold']}; B answers {sm['answers']}; "
        f"correct {sm['correct']}")
    out(f"  lost only to B's abstention (rule fires, answer is the gold, B abstains): "
        f"{sm['lost_abstain']}")
    out(f"  forced hop (no gate) gold first {sm['forced_gold1']}: of these, typed question "
        f"{sm['forced_gold1_typed']}, B answers {sm['forced_gold1_answers']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
