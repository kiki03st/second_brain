"""Decoy-memory answer decision benchmark (docs/bench/decoy_criteria.md).

    python -m bench.decoy [--every N]

Reuses the second run unchanged: its data and loader, its evaluation (bench.combo2.Bench2: real
top scores, hits and ranks per query, pooled dev fits for fixed) and its bootstrap (1000
resamples, seed 7). Adds the decoy side: for every query a decoy store of the query's snapshot
(brain.calc.decoy) goes through the same chain, and its top score sets the decision (D1 per query,
D2 by the (1 - a) quantile of the dev decoy tops).

Steps: reproduce B with the fixed decision (stop if it differs), B under D1 and D2 on dev and the
choice, B in full under the chosen rule, then the panel (every combination of
docs/bench/combo2_all.tsv with S6b fixed, S6b replaced by the decoy decision) against fixed and
conformal, and the pre-registered criteria. Deterministic apart from the timings.
"""

import argparse
import functools
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from bench import combo as B
from bench import combo2 as B2
from brain.calc import combo as C
from brain.calc import combo2 as C2
from brain.calc import decoy as D

TABLE = Path(__file__).resolve().parent.parent / "docs" / "bench" / "combo2_all.tsv"
B_CHAIN = ("contrast", "bm25", "none", "temporal_kr_week", "additive", "none", "fixed")
B_DEV, B_TEST, B_TEST_HITS = 0.710, 0.680, 204
COLLAPSE = 0.30
PANEL_LIMIT_S = 3600
TIERS = B2.TIERS
SPLITS = B2.SPLITS


def parse_name(s):
    p = s.split("/")
    return tuple(p[:4]) + (None if p[4] == "-" else p[4],) + tuple(p[5:])


def read_table(path=TABLE):
    """{combination: pooled test acc@1} of the second run's table, in table order."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    col = head.index("pooled_all_test_acc")
    return {parse_name(r.split("\t")[0]): float(r.split("\t")[col]) for r in lines[1:]}


class DecoyBench:
    """The decoy side of a Bench2: per query snapshot a decoy store (per S1 option), and per
    query the chain's S2 scores, arms and fusion over it, cached like the real bench."""

    def __init__(self, real):
        self.real = real
        self.kiwi, self.sim, self.queries = real.kiwi, real.sim, real.queries
        self.rules, self.arms, self.rescore = real.rules, real.arms, real.rescore
        self._snap, self._store, self._ctx, self._arm, self._fused, self._tops = {}, {}, {}, {}, {}, {}

    def snapshot(self, now):
        if now not in self._snap:
            self._snap[now] = D.decoy_snapshot(self.real.store("none"), now)
        return self._snap[now]

    def store(self, now, s1):
        if (now, s1) not in self._store:
            self._store[(now, s1)] = D.with_groups(self.snapshot(now), s1, self.kiwi, self.sim,
                                                   self.rules)
        return self._store[(now, s1)]

    def ctx(self, qi, s2):
        key = (qi, s2)
        if key not in self._ctx:
            q = self.queries[qi]
            c = C.query_context(self.store(q["now"], "none"), q["text"], q["now"], self.kiwi)
            c["lex"] = C.lexical_scores(s2, q["text"], c["qtok"], c["texts"], c["toks"])
            self._ctx[key] = c
        return self._ctx[key]

    def arm(self, qi, s2, a):
        key = (qi, None if a == "ppr" else s2, a)
        if key not in self._arm:
            self._arm[key] = self.arms[a](self.ctx(qi, s2))
        return self._arm[key]

    def fused(self, qi, s2, s3, s4, s5):
        key = (qi, s2, s3, s4, s5)
        if key not in self._fused:
            c = self.ctx(qi, s2)
            used = [self.arm(qi, s2, a) for a in (s3, s4) if a != "none"]
            self._fused[key] = c["lex"] if not used else C.fuse(s5, s2, c["lex"], used, c["ids"],
                                                                 len(c["qtok"]))
        return self._fused[key]

    def tops(self, key):
        """Per query the decoy top score of key = (s1, s2, s3, s4, s5, s6a)."""
        if key not in self._tops:
            s1, s2, s3, s4, s5, s6a = key
            out = []
            for qi, q in enumerate(self.queries):
                st = self.store(q["now"], s1)
                scores = self.fused(qi, s2, s3, s4, s5)
                ranked = C.ranked_groups(C.group_candidates(scores, st["root"][:len(scores)]), st,
                                         q["now"], s6a, self.rescore)
                out.append(ranked[0][0] if ranked else -math.inf)
            self._tops[key] = out
        return self._tops[key]

    def drop_fused(self):
        self._fused.clear()


def decisions(bench, dbench, combo):
    """Per rule the per-query answered flags of `combo` (S6b ignored): fixed (pooled dev fit, as
    the second run), d1, d2 (a chosen on dev), and the D2 parameters."""
    key = combo[:6]
    tops, hits, _ = bench.pre(key)
    dtops = dbench.tops(key)
    dev = bench.idx[("all", "dev")]
    fixed = bench.fitted(key + ("fixed",), "all")
    a, thr = D.choose_alpha([tops[i] for i in dev], [dtops[i] for i in dev],
                            [hits[i] for i in dev], [bench.gold_empty[i] for i in dev])
    d2_by_a = {x: D.fit_d2([dtops[i] for i in dev], x) for x in D.ALPHAS}
    return {
        "fixed": [C.answers("fixed", t, fixed) for t in tops],
        "d1": [D.answer_d1(t, d) for t, d in zip(tops, dtops)],
        "d2": [D.answer_d2(t, thr) for t in tops],
        **{f"d2@{x:.2f}": [D.answer_d2(t, d2_by_a[x]) for t in tops] for x in D.ALPHAS},
    }, {"a": a, "threshold": thr, "fixed": fixed["threshold"]}


def outcome(bench, combo, answered):
    """(correct, ranks, predictions) as Bench2.outcome, for given answered flags."""
    tops, hits, ranks = bench.pre(combo[:6])
    ans = bench._ans[combo[:6]]
    correct = [h if a else e for a, h, e in zip(answered, hits, bench.gold_empty)]
    return correct, ranks, [p if a else None for a, p in zip(answered, ans)]


def acc(bench, correct, tier, split):
    idx = bench.idx[(tier, split)]
    return sum(correct[i] for i in idx) / len(idx)


def paired(correct_a, correct_b, idx, rs):
    """Mean difference a - b over `idx` and its 95% percentile interval on the shared resamples."""
    d = np.array([float(correct_a[i]) - float(correct_b[i]) for i in idx])
    means = d[rs].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(d.mean()), float(lo), float(hi)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=int, default=1,
                    help="panel: take every Nth fixed combination in table order (default all)")
    args = ap.parse_args(argv)
    out = functools.partial(print, flush=True)
    t0 = time.perf_counter()

    data = B2.load()
    kiwi = B.make_kiwi()
    bench = B2.Bench2(data, kiwi, C2.tables())
    dbench = DecoyBench(bench)
    rs = B2.resamples(len(bench.idx[("all", "test")]))
    test, dev = bench.idx[("all", "test")], bench.idx[("all", "dev")]
    out(f"data: {len(data['episodes'])} episodes, {len(data['queries'])} queries; decoy seed {D.SEED}; "
        f"D2 a in {D.ALPHAS}")

    # ------------------------------------------------------------ B reproduction
    name = B2.name(B_CHAIN)
    m_dev, m_test = bench.m(B_CHAIN, "all", "dev"), bench.m(B_CHAIN, "all", "test")
    ok = (round(m_dev["acc"], 3) == B_DEV and round(m_test["acc"], 3) == B_TEST
          and m_test["hits"] == B_TEST_HITS)
    out(f"\n== B reproduction with the fixed decision (pooled dev fit): {name}")
    out(f"  dev {B2.fmt(m_dev)}   test {B2.fmt(m_test)}   expected dev {B_DEV:.3f}, test "
        f"{B_TEST:.3f} ({B_TEST_HITS}/300): {'reproduced' if ok else 'NOT REPRODUCED'}")
    if not ok:
        out("stop: B does not reproduce")
        return 1

    # ------------------------------------------------------------ B: D1 vs D2 on dev
    t1 = time.perf_counter()
    dec, par = decisions(bench, dbench, B_CHAIN)
    out(f"\n== B: decoy decisions (decoy chain scored in {time.perf_counter() - t1:.1f} s)")
    out(f"  fixed threshold (labelled, pooled dev fit) {par['fixed']:.4f}; D2 thresholds: "
        + ", ".join(f"a={x:.2f} {D.fit_d2([dbench.tops(B_CHAIN[:6])[i] for i in dev], x):.4f}"
                    for x in D.ALPHAS) + f"; D2 chooses a={par['a']:.2f} on dev")
    for r in ("fixed", "d1", "d2@0.05", "d2@0.10"):
        c = outcome(bench, B_CHAIN, dec[r])[0]
        out(f"  {r:<8} dev {acc(bench, c, 'all', 'dev'):.3f}   test {acc(bench, c, 'all', 'test'):.3f}")
    d1_dev = acc(bench, outcome(bench, B_CHAIN, dec["d1"])[0], "all", "dev")
    d2_dev = acc(bench, outcome(bench, B_CHAIN, dec["d2"])[0], "all", "dev")
    choice = "d1" if d1_dev >= d2_dev else "d2"
    out(f"  choice on B dev accuracy (tie: D1): D1 {d1_dev:.3f} vs D2 (a={par['a']:.2f}) {d2_dev:.3f}"
        f" -> {choice.upper()}")

    # ------------------------------------------------------------ B in full
    outs = {r: outcome(bench, B_CHAIN, dec[r]) for r in ("fixed", "d1", "d2")}
    out(f"\n== B in full: fixed vs D1 vs D2 (chosen: {choice.upper()})")
    for r in ("fixed", "d1", "d2"):
        o = outs[r]
        out(f"  {r}:")
        for t in TIERS + ("all",):
            out(f"   {t:<3} dev {B2.fmt(bench.metrics(o, bench.idx[(t, 'dev')]))}   "
                f"test {B2.fmt(bench.metrics(o, bench.idx[(t, 'test')]))}")
        cells = []
        for s in SPLITS:
            idx = bench.idx[("all", s)]
            na = [i for i in idx if bench.gold_empty[i]]
            ansf = sum(1 for i in idx if dec[r][i]) / len(idx)
            cells.append(f"{s}: answered {ansf:.3f}, noanswer acc {sum(o[0][i] for i in na) / len(na):.3f}"
                         f" ({sum(o[0][i] for i in na)}/{len(na)})")
        out("   " + "; ".join(cells))
        lo, hi = B2.interval(o[0], test, rs)
        out(f"   test 95% bootstrap [{lo:.3f}, {hi:.3f}]; |dev - test| "
            f"{abs(acc(bench, o[0], 'all', 'dev') - acc(bench, o[0], 'all', 'test')):.3f}")
    for r in ("d1", "d2"):
        mean, lo, hi = paired(outs[r][0], outs["fixed"][0], test, rs)
        out(f"  paired test {r} - fixed: {mean:+.3f} 95% [{lo:+.3f}, {hi:+.3f}]")
    out(f"  per kind ({choice.upper()} | fixed), acc@1:")
    for t in TIERS:
        for k in sorted({bench.queries[i]["kind"] for i in bench.idx[(t, "dev")]}):
            cells = []
            for s in SPLITS:
                idx = [i for i in bench.idx[(t, s)] if bench.queries[i]["kind"] == k]
                a = bench.metrics(outs[choice], idx)
                f = bench.metrics(outs["fixed"], idx)
                cells.append(f"{s} {a['acc']:.3f} ({a['hits']:>2}/{a['n']:>2}) | {f['acc']:.3f}")
            out(f"   {t} {k:<11} " + "   ".join(cells))

    # ------------------------------------------------------------ panel
    table = read_table()
    fixed_all = [c for c in table if c[6] == "fixed"]
    panel = fixed_all[::args.every]
    out(f"\n== panel: {len(panel)} of {len(fixed_all)} combinations with S6b fixed in "
        f"docs/bench/combo2_all.tsv" + (f" (every {args.every}th in table order)" if args.every > 1 else
                                        " (all)"))
    t2 = time.perf_counter()
    order = sorted(range(len(panel)), key=lambda k: (panel[k][1], panel[k][2], panel[k][3],
                                                     str(panel[k][4]), k))
    res = [None] * len(panel)
    last = None
    for k in order:
        c = panel[k]
        if last is not None and c[1:5] != last:
            bench.drop_shared()
            dbench.drop_fused()
        last = c[1:5]
        dk, pk = decisions(bench, dbench, c)
        row = {r: outcome(bench, c, dk[r])[0] for r in ("fixed", "d1", "d2")}
        res[k] = {
            "combo": c, "a": pk["a"],
            **{f"{r}_{s}": acc(bench, row[r], "all", s) for r in row for s in SPLITS},
            "conformal_test": table[c[:6] + ("conformal",)],
            "tsv_fixed_test": table[c],
            **{f"{r}_answered": sum(1 for i in test if dk[r][i]) / len(test) for r in row},
        }
        bench._pre.pop(c[:6], None)
        bench._ans.pop(c[:6], None)
        dbench._tops.pop(c[:6], None)
    bench.drop_shared()
    dbench.drop_fused()
    panel_s = time.perf_counter() - t2
    out(f"  panel pass: {panel_s:.1f} s ({'within' if panel_s <= PANEL_LIMIT_S else 'OVER'} the "
        f"{PANEL_LIMIT_S} s limit)")
    mism = sum(1 for x in res if round(x["fixed_test"], 4) != round(x["tsv_fixed_test"], 4))
    out(f"  fixed test acc recomputed vs the tsv: {len(res) - mism} equal, {mism} differ")
    rules = [("fixed", "fixed_test"), ("conformal", "conformal_test"), ("d1", "d1_test"),
             ("d2", "d2_test")]
    out("  test acc@1 over the panel:   mean    median  min     max     collapse (< 0.30)")
    stats = {}
    for r, col in rules:
        v = [x[col] for x in res]
        stats[r] = (statistics.mean(v), statistics.median(v), sum(1 for y in v if y < COLLAPSE))
        out(f"   {r:<10} {stats[r][0]:.3f}   {stats[r][1]:.3f}   {min(v):.3f}   {max(v):.3f}   "
            f"{stats[r][2]}")
    for r in ("d1", "d2"):
        dv = [x[f"{r}_dev"] for x in res]
        out(f"   {r} dev mean {statistics.mean(dv):.3f}; mean |dev - test| "
            f"{statistics.mean(abs(x[f'{r}_dev'] - x[f'{r}_test']) for x in res):.3f}; "
            f"mean answered fraction test {statistics.mean(x[f'{r}_answered'] for x in res):.3f} "
            f"(fixed {statistics.mean(x['fixed_answered'] for x in res):.3f})")
    out(f"   D2 a chosen per chain on dev: " + ", ".join(
        f"a={x:.2f} {sum(1 for y in res if y['a'] == x)}" for x in D.ALPHAS))
    for r in ("d1", "d2"):
        wins = sum(1 for x in res if x[f"{r}_test"] > x["fixed_test"])
        loss = sum(1 for x in res if x[f"{r}_test"] < x["fixed_test"])
        out(f"   {r} vs fixed per chain (test): better {wins}, worse {loss}, equal {len(res) - wins - loss}")

    out(f"\n  per-slot breakdown, chosen rule {choice.upper()}: mean test (decoy - fixed) per option, "
        f"worst first")
    rows = []
    for si, slot in enumerate(C2.SLOTS[:6]):
        for o in dict.fromkeys(x["combo"][si] for x in res):
            sub = [x for x in res if x["combo"][si] == o]
            d = statistics.mean(x[f"{choice}_test"] - x["fixed_test"] for x in sub)
            rows.append((d, slot, str(o), len(sub),
                         statistics.mean(x[f"{choice}_test"] for x in sub),
                         statistics.mean(x["fixed_test"] for x in sub)))
    for d, slot, o, n, a, f in sorted(rows):
        out(f"   {slot:<3} {o:<16} n={n:<4} decoy {a:.3f}  fixed {f:.3f}  diff {d:+.3f}")
    worst = sorted(res, key=lambda x: (x[f"{choice}_test"] - x["fixed_test"], B2.name(x["combo"])))[:10]
    out(f"  ten chains where {choice.upper()} loses most to fixed (test):")
    for x in worst:
        out(f"   {B2.name(x['combo']):<52} fixed {x['fixed_test']:.3f}  {choice} "
            f"{x[f'{choice}_test']:.3f}  conformal {x['conformal_test']:.3f}  answered "
            f"{x[f'{choice}_answered']:.3f} vs {x['fixed_answered']:.3f}")

    # ------------------------------------------------------------ criteria
    out(f"\n== pre-registered criteria (chosen rule {choice.upper()})")
    bt = acc(bench, outs[choice][0], "all", "test")
    bd = acc(bench, outs[choice][0], "all", "dev")
    fm, cm, dm = stats["fixed"][0], stats["conformal"][0], stats[choice][0]
    out(f"  1. B decoy test {bt:.3f} >= 0.660: {'pass' if bt >= 0.660 else 'FAIL'}")
    out(f"  2. panel decoy mean {dm:.3f} >= fixed mean {fm:.3f} - 0.02 = {fm - 0.02:.3f}: "
        f"{'pass' if dm >= fm - 0.02 else 'FAIL'}")
    c3 = stats[choice][2] <= stats["fixed"][2] and dm > cm + 0.15
    out(f"  3. panel decoy collapse {stats[choice][2]} <= fixed collapse {stats['fixed'][2]} and decoy "
        f"mean {dm:.3f} > conformal mean {cm:.3f} + 0.15 = {cm + 0.15:.3f}: {'pass' if c3 else 'FAIL'}")
    out(f"  4. B decoy |dev - test| = |{bd:.3f} - {bt:.3f}| = {abs(bd - bt):.3f} <= 0.05: "
        f"{'pass' if abs(bd - bt) <= 0.05 + 1e-12 else 'FAIL'}")
    out(f"\ntotal {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
