"""Decoy decision, second run: why it collapsed, and fixed decoy variants
(docs/bench/decoy2_criteria.md).

    python -m bench.decoy2 [--step 1|2] [--every N]

Reuses the first decoy run (bench.decoy: the decoy bench, the paired interval, the panel table) and
the second combination run (bench.combo2: data, evaluation, bootstrap) unchanged.

Step 1 (diagnosis, `--step 1` stops after it):
  - B with the fixed decision, then V0 (the first run's decoys) on B and over the panel; stop
    unless B D2 test is 0.690 and (full panel) the panel D2 mean is 0.209;
  - H-lex: share of panel test queries whose decoy top-1 episode (the episode the chain would
    return from the top decoy group: its newest member) holds a query token, and the mean
    (decoy top - real top) / real top per S2 option;
  - H-time: that ratio per S4 and per S6a option, and on B and the ten worst chains with the
    decoys' time stamps and flags permuted among the decoys (VT).
Step 2 (variants): VT, VC (combo1 texts), VQ (query tokens drawn out) on B and over the panel
under D1 and D2; VQ falls back to B and every 10th panel chain if its full panel pass runs over
60 minutes. The variant is chosen by panel mean dev accuracy under D2 (tie: VT, VC, VQ), its
rule is D2 unless D1 has the better panel dev mean; then the pre-registered criteria, and the same
four numbers for D1 (label-free).

Deterministic apart from the timings.
"""

import argparse
import functools
import json
import math
import statistics
import sys
import time
from pathlib import Path

from bench import combo as B
from bench import combo2 as B2
from bench import decoy as BD
from brain.calc import bm25
from brain.calc import combo as C
from brain.calc import combo2 as C2
from brain.calc import decoy as D
from brain.calc import decoy2 as D2

B_CHAIN = BD.B_CHAIN
OTHER = Path(__file__).resolve().parent / "data" / "combo" / "combo.json"
V0_B_D2_TEST, V0_PANEL_D2_MEAN = 0.690, 0.209
COLLAPSE = BD.COLLAPSE
PANEL_LIMIT_S = BD.PANEL_LIMIT_S
VQ_THIN = 10
SPLITS = B2.SPLITS
RULES = ("d1", "d2")


# ---------------------------------------------------------------- the decoy side, per variant

class VariantBench(BD.DecoyBench):
    """The decoy side of a Bench2 for one variant: a decoy store per snapshot key (the query's
    `now`, or the query itself for VQ) and S1 option, and per query the chain's scores over it.

    `groups` is a dict of S1 group roots shared between variants whose decoy texts are the same
    (V0 and VT). `other` is (texts, tokens) of the other corpus (VC)."""

    def __init__(self, real, variant, groups=None, other=None):
        super().__init__(real)
        self.variant = variant
        self.other = other
        self._groups = {} if groups is None else groups
        self._qtok = {}
        self._top_pos = {}
        self._full_roots = {}

    def qtok(self, qi):
        if qi not in self._qtok:
            self._qtok[qi] = bm25.tokenize(self.queries[qi]["text"], self.kiwi)
        return self._qtok[qi]

    def skey(self, qi):
        return qi if self.variant == "VQ" else self.queries[qi]["now"]

    def snapshot(self, key):
        if key not in self._snap:
            st, v = self.real.store("none"), self.variant
            if v == "V0":
                s = D2.v0_snapshot(st, key)
            elif v == "VT":
                s = D2.vt_snapshot(st, key)
            elif v == "VC":
                s = D2.vc_snapshot(st, key, *self.other)
            elif v == "VQ":
                s = D2.vq_snapshot(st, self.queries[key]["now"], self.qtok(key))
            else:
                raise ValueError(v)
            self._snap[key] = s
        return self._snap[key]

    def roots(self, key, s1, rules=None):
        snap = self.snapshot(key)
        if self.variant == "VC":
            # decoy i's text does not depend on the snapshot, so a snapshot's groups are a prefix
            # of the groups over the largest store (parents only look at earlier positions)
            if s1 not in self._full_roots:
                full = D2.vc_snapshot(self.real.store("none"), math.inf, *self.other)
                self._full_roots[s1] = D.with_groups(full, s1, self.kiwi, self.sim, self.rules)["root"]
            return self._full_roots[s1][:len(snap["texts"])]
        gkey = (key, s1) if self.variant in ("V0", "VT") else (self.variant, key, s1)
        if gkey not in self._groups:
            self._groups[gkey] = D.with_groups(snap, s1, self.kiwi, self.sim,
                                               rules or self.rules)["root"]
        return self._groups[gkey]

    def prebuild(self):
        """VQ: the groups of every query's store, built snapshot by snapshot so that the contrast
        rule's pair memo (cleared per snapshot) is shared by the queries of one snapshot."""
        if self.variant != "VQ":
            return
        memo = {}
        rules = dict(self.rules, contrast=D2.memo_contrast(memo))
        last = None
        for qi in sorted(range(len(self.queries)), key=lambda i: (self.queries[i]["now"], i)):
            if self.queries[qi]["now"] != last:
                memo.clear()
                last = self.queries[qi]["now"]
            for s1 in self.rules:
                self.roots(qi, s1, rules)
        memo.clear()

    def store(self, key, s1):
        if (key, s1) not in self._store:
            self._store[(key, s1)] = dict(self.snapshot(key), root=self.roots(key, s1))
        return self._store[(key, s1)]

    def ctx(self, qi, s2):
        k = (qi, s2)
        if k not in self._ctx:
            q = self.queries[qi]
            c = C.query_context(self.store(self.skey(qi), "none"), q["text"], q["now"], self.kiwi)
            c["lex"] = C.lexical_scores(s2, q["text"], c["qtok"], c["texts"], c["toks"])
            self._ctx[k] = c
        return self._ctx[k]

    def tops(self, key):
        """Per query the decoy top score of key = (s1, ..., s6a); remembers per query the position
        of the episode the chain would return from the top decoy group (None: no candidate)."""
        if key not in self._tops:
            s1, s2, s3, s4, s5, s6a = key
            out, pos = [], []
            for qi, q in enumerate(self.queries):
                st = self.store(self.skey(qi), s1)
                scores = self.fused(qi, s2, s3, s4, s5)
                cands = C.group_candidates(scores, st["root"][:len(scores)])
                ranked = C.ranked_groups(cands, st, q["now"], s6a, self.rescore)
                out.append(ranked[0][0] if ranked else -math.inf)
                pos.append(cands[ranked[0][1]][1] if ranked else None)
            self._tops[key] = out
            self._top_pos[key] = pos
        return self._tops[key]

    def top_tokens(self, key, qi):
        """The analysed tokens of the decoy top-1 episode of query qi under key (None: none)."""
        p = self._top_pos[key][qi]
        return None if p is None else self.store(self.skey(qi), key[0])["tokens"][p]

    def forget(self, key):
        self._tops.pop(key, None)
        self._top_pos.pop(key, None)


def other_corpus(kiwi, path=OTHER):
    """(texts, tokens) of the first combination run's 240 episodes, analysed like the store."""
    eps = json.loads(Path(path).read_text(encoding="utf-8"))["episodes"]
    texts = [e["text"] for e in eps]
    return texts, [bm25.tokenize(t, kiwi) for t in texts]


# ---------------------------------------------------------------- the real side, cached compactly

class RealSide:
    """Per chain (s1..s6a) the real top scores, hits and fixed-threshold answered flags (pooled dev
    fit), computed once with the second run's bench and kept after its caches are dropped."""

    def __init__(self, bench):
        self.bench = bench
        self._c = {}

    def get(self, key):
        if key not in self._c:
            b = self.bench
            tops, hits, _ = b.pre(key)
            fixed = b.fitted(key + ("fixed",), "all")
            self._c[key] = {"tops": list(tops), "hits": list(hits),
                            "fixed": [C.answers("fixed", t, fixed) for t in tops],
                            "threshold": fixed["threshold"]}
            b._pre.pop(key, None)
            b._ans.pop(key, None)
            b._fit2.pop((key + ("fixed",), "all"), None)
        return self._c[key]


def decide_all(bench, real, dtops):
    """Answered flags per rule (fixed, d1, d2 with a chosen on dev, d2@a) and D2's parameters."""
    dev = bench.idx[("all", "dev")]
    tops, hits = real["tops"], real["hits"]
    a, thr = D.choose_alpha([tops[i] for i in dev], [dtops[i] for i in dev],
                            [hits[i] for i in dev], [bench.gold_empty[i] for i in dev])
    by_a = {x: D.fit_d2([dtops[i] for i in dev], x) for x in D.ALPHAS}
    return {
        "fixed": real["fixed"],
        "d1": [D.answer_d1(t, d) for t, d in zip(tops, dtops)],
        "d2": [D.answer_d2(t, thr) for t in tops],
        **{f"d2@{x:.2f}": [D.answer_d2(t, by_a[x]) for t in tops] for x in D.ALPHAS},
    }, {"a": a, "threshold": thr, "by_a": by_a}


def correct_of(bench, real, answered):
    return [h if a else e for a, h, e in zip(answered, real["hits"], bench.gold_empty)]


def acc(bench, correct, split, tier="all"):
    idx = bench.idx[(tier, split)]
    return sum(correct[i] for i in idx) / len(idx)


# ---------------------------------------------------------------- diagnosis

def ratio(decoy_top, real_top):
    """(decoy top - real top) / real top, or None when it is undefined (real top <= 0 or no
    candidate on either side)."""
    if not (real_top > 0 and math.isfinite(real_top) and math.isfinite(decoy_top)):
        return None
    return (decoy_top - real_top) / real_top


class Diagnosis:
    """H-lex and H-time readings over the test queries of the chains it is given."""

    def __init__(self):
        self.n = 0
        self.leak = 0
        self.no_decoy = 0
        self.ratios = {}
        self.undefined = 0

    def add(self, bench, vb, key, real):
        dtops = vb.tops(key)
        for qi in bench.idx[("all", "test")]:
            self.n += 1
            toks = vb.top_tokens(key, qi)
            if toks is None:
                self.no_decoy += 1
            elif set(toks) & set(vb.qtok(qi)):
                self.leak += 1
            r = ratio(dtops[qi], real["tops"][qi])
            if r is None:
                self.undefined += 1
                continue
            for slot, si in (("all", None), ("s2", 1), ("s4", 3), ("s5", 4), ("s6a", 5)):
                self.ratios.setdefault((slot, "all" if si is None else str(key[si])), []).append(r)


def chain_ratio(bench, vb, key, real):
    """Mean and median of the ratio over the test queries of one chain, and the defined count."""
    dtops = vb.tops(key)
    v = [r for qi in bench.idx[("all", "test")]
         if (r := ratio(dtops[qi], real["tops"][qi])) is not None]
    return (statistics.mean(v) if v else math.nan, statistics.median(v) if v else math.nan, len(v))


# ---------------------------------------------------------------- the panel

def panel_pass(bench, vb, realside, panel, table, diag=None, deadline=None):
    """Per chain of `panel` (S6b fixed) the accuracies and answered fractions per rule; None when
    the pass runs past `deadline` (a perf_counter value)."""
    test = bench.idx[("all", "test")]
    order = sorted(range(len(panel)), key=lambda k: (panel[k][1], panel[k][2], panel[k][3],
                                                     str(panel[k][4]), k))
    res = [None] * len(panel)
    last = None
    for k in order:
        if deadline is not None and time.perf_counter() > deadline:
            bench.drop_shared()
            vb.drop_fused()
            vb._tops.clear()
            vb._top_pos.clear()
            return None
        c = panel[k]
        if last is not None and c[1:5] != last:
            bench.drop_shared()
            vb.drop_fused()
        last = c[1:5]
        key = c[:6]
        real = realside.get(key)
        dk, pk = decide_all(bench, real, vb.tops(key))
        if diag is not None:
            diag.add(bench, vb, key, real)
        row = {r: correct_of(bench, real, dk[r]) for r in ("fixed", "d1", "d2")}
        res[k] = {
            "combo": c, "a": pk["a"],
            **{f"{r}_{s}": acc(bench, row[r], s) for r in row for s in SPLITS},
            "conformal_test": table[key + ("conformal",)],
            "tsv_fixed_test": table[c],
            **{f"{r}_answered": sum(1 for i in test if dk[r][i]) / len(test) for r in row},
        }
        vb.forget(key)
    bench.drop_shared()
    vb.drop_fused()
    return res


def panel_stats(res, col):
    v = [x[col] for x in res]
    return {"mean": statistics.mean(v), "median": statistics.median(v), "min": min(v),
            "max": max(v), "collapse": sum(1 for y in v if y < COLLAPSE)}


def panel_summary(res, label, out):
    """Panel lines for fixed, conformal, d1, d2 over `res`; returns the per-rule numbers."""
    out(f"  {label} over {len(res)} chains: test acc@1   mean    median  min     max     collapse  "
        f"dev mean  |dev-test|  answered")
    got = {}
    for r, col in (("fixed", "fixed_test"), ("conformal", "conformal_test"), ("d1", "d1_test"),
                   ("d2", "d2_test")):
        s = panel_stats(res, col)
        line = (f"   {r:<10}                     {s['mean']:.3f}   {s['median']:.3f}   {s['min']:.3f}   "
                f"{s['max']:.3f}   {s['collapse']:>4}")
        if r != "conformal":
            s["dev"] = statistics.mean(x[f"{r}_dev"] for x in res)
            s["gap"] = statistics.mean(abs(x[f"{r}_dev"] - x[f"{r}_test"]) for x in res)
            s["answered"] = statistics.mean(x[f"{r}_answered"] for x in res)
            line += f"      {s['dev']:.3f}     {s['gap']:.3f}       {s['answered']:.3f}"
        out(line)
        got[r] = s
    out("   D2 a chosen per chain on dev: " + ", ".join(
        f"a={x:.2f} {sum(1 for y in res if y['a'] == x)}" for x in D.ALPHAS))
    for r in RULES:
        wins = sum(1 for x in res if x[f"{r}_test"] > x["fixed_test"])
        loss = sum(1 for x in res if x[f"{r}_test"] < x["fixed_test"])
        out(f"   {r} vs fixed per chain (test): better {wins}, worse {loss}, equal {len(res) - wins - loss}")
    return got


def b_section(bench, vb, realside, rs, label, out):
    """B under fixed, D1 and D2 for one variant: dev/test, answered, no-answer accuracy, CI,
    paired CI vs fixed; returns {rule: (dev, test)} and the D2 parameters."""
    test = bench.idx[("all", "test")]
    real = realside.get(B_CHAIN[:6])
    dk, pk = decide_all(bench, real, vb.tops(B_CHAIN[:6]))
    out(f"  {label} on B: D2 thresholds " + ", ".join(f"a={x:.2f} {pk['by_a'][x]:.4f}" for x in D.ALPHAS)
        + f"; a chosen on dev {pk['a']:.2f}; fixed threshold {real['threshold']:.4f}")
    cor = {r: correct_of(bench, real, dk[r]) for r in dk}
    got = {}
    for r in ("fixed", "d1", "d2", "d2@0.05", "d2@0.10"):
        c = cor[r]
        cells = []
        for s in SPLITS:
            idx = bench.idx[("all", s)]
            na = [i for i in idx if bench.gold_empty[i]]
            cells.append(f"{s} {acc(bench, c, s):.3f} answered "
                         f"{sum(1 for i in idx if dk[r][i]) / len(idx):.3f} noanswer "
                         f"{sum(c[i] for i in na) / len(na):.3f} ({sum(c[i] for i in na)}/{len(na)})")
        lo, hi = B2.interval(c, test, rs)
        line = f"   {r:<8} " + "  ".join(cells) + f"  test 95% [{lo:.3f}, {hi:.3f}]  |dev - test| " \
            f"{abs(acc(bench, c, 'dev') - acc(bench, c, 'test')):.3f}"
        if r != "fixed":
            m, plo, phi = BD.paired(c, cor["fixed"], test, rs)
            line += f"  paired - fixed {m:+.3f} [{plo:+.3f}, {phi:+.3f}]"
        out(line)
        got[r] = (acc(bench, c, "dev"), acc(bench, c, "test"))
    return got, pk


def slot_table(results, out):
    """Per slot option the mean test (decoy - fixed) of every variant and rule, over each
    variant's own chains."""
    cols = [(v, r) for v in results for r in RULES]
    out("   slot option            " + "".join(f"{v + ' ' + r:>9}" for v, r in cols) + "    fixed (all chains)")
    full = results["V0"]
    for si, slot in enumerate(C2.SLOTS[:6]):
        for o in dict.fromkeys(x["combo"][si] for x in full):
            cells = []
            for v, r in cols:
                sub = [x for x in results[v] if x["combo"][si] == o]
                cells.append(f"{statistics.mean(x[f'{r}_test'] - x['fixed_test'] for x in sub):+9.3f}"
                             if sub else f"{'n/a':>9}")
            fx = statistics.mean(x["fixed_test"] for x in full if x["combo"][si] == o)
            n = sum(1 for x in full if x["combo"][si] == o)
            out(f"   {slot:<4} {o!s:<17} " + "".join(cells) + f"    {fx:.3f} (n={n})")


def criteria(label, b, p, out):
    """The four pre-registered checks for B numbers b = (dev, test) and panel numbers p (with the
    fixed and conformal numbers over the same chains); returns the verdicts."""
    bd, bt = b
    fm, fc, cm = p["fixed"]["mean"], p["fixed"]["collapse"], p["conformal"]["mean"]
    dm, dc = p["rule"]["mean"], p["rule"]["collapse"]
    v = [bt >= 0.660, dm >= fm - 0.02, dc <= fc and dm > cm + 0.15, abs(bd - bt) <= 0.05 + 1e-12]
    f = lambda ok: "pass" if ok else "FAIL"
    out(f"  {label}")
    out(f"  1. B test {bt:.3f} >= 0.660: {f(v[0])}")
    out(f"  2. panel mean {dm:.3f} >= fixed mean {fm:.3f} - 0.02 = {fm - 0.02:.3f}: {f(v[1])}")
    out(f"  3. panel collapse {dc} <= fixed collapse {fc} and mean {dm:.3f} > conformal mean "
        f"{cm:.3f} + 0.15 = {cm + 0.15:.3f}: {f(v[2])}")
    out(f"  4. B |dev - test| = |{bd:.3f} - {bt:.3f}| = {abs(bd - bt):.3f} <= 0.05: {f(v[3])}")
    return v


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", type=int, choices=(1, 2), default=2,
                    help="1: stop after the diagnosis; 2 (default): also run the variants")
    ap.add_argument("--every", type=int, default=1,
                    help="panel: take every Nth fixed combination in table order (default all)")
    args = ap.parse_args(argv)
    out = functools.partial(print, flush=True)
    t0 = time.perf_counter()

    data = B2.load()
    kiwi = B.make_kiwi()
    bench = B2.Bench2(data, kiwi, C2.tables())
    realside = RealSide(bench)
    rs = B2.resamples(len(bench.idx[("all", "test")]))
    out(f"data: {len(data['episodes'])} episodes, {len(data['queries'])} queries; decoy seed "
        f"{D2.SEED}; D2 a in {D.ALPHAS}")

    # ------------------------------------------------------------ B with the fixed decision
    m_dev, m_test = bench.m(B_CHAIN, "all", "dev"), bench.m(B_CHAIN, "all", "test")
    ok = (round(m_dev["acc"], 3) == BD.B_DEV and round(m_test["acc"], 3) == BD.B_TEST
          and m_test["hits"] == BD.B_TEST_HITS)
    out(f"\n== B with the fixed decision (pooled dev fit): {B2.name(B_CHAIN)}")
    out(f"  dev {B2.fmt(m_dev)}   test {B2.fmt(m_test)}: {'reproduced' if ok else 'NOT REPRODUCED'}")
    if not ok:
        out("stop: B does not reproduce")
        return 1

    # ------------------------------------------------------------ V0 on B and the panel
    groups = {}
    v0 = VariantBench(bench, "V0", groups)
    t1 = time.perf_counter()
    out("\n== V0 (run-1 decoys) on B")
    b_got = {}
    b_got["V0"], _ = b_section(bench, v0, realside, rs, "V0", out)
    b_ok = round(b_got["V0"]["d2"][1], 3) == V0_B_D2_TEST
    out(f"  V0 B D2 test {b_got['V0']['d2'][1]:.3f} vs run 1 {V0_B_D2_TEST:.3f}: "
        f"{'reproduced' if b_ok else 'NOT REPRODUCED'} ({time.perf_counter() - t1:.1f} s)")
    if not b_ok:
        out("stop: V0 does not reproduce run 1 on B")
        return 1

    table = BD.read_table()
    fixed_all = [c for c in table if c[6] == "fixed"]
    panel = fixed_all[::args.every]
    out(f"\n== V0 over the panel: {len(panel)} of {len(fixed_all)} chains with S6b fixed"
        + (f" (every {args.every}th in table order)" if args.every > 1 else " (all)"))
    diag = Diagnosis()
    t2 = time.perf_counter()
    res = {"V0": panel_pass(bench, v0, realside, panel, table, diag)}
    out(f"  panel pass {time.perf_counter() - t2:.1f} s")
    mism = sum(1 for x in res["V0"] if round(x["fixed_test"], 4) != round(x["tsv_fixed_test"], 4))
    out(f"  fixed test acc recomputed vs the tsv: {len(res['V0']) - mism} equal, {mism} differ")
    p_got = {"V0": panel_summary(res["V0"], "V0", out)}
    p_mean = p_got["V0"]["d2"]["mean"]
    if args.every == 1:
        p_ok = round(p_mean, 3) == V0_PANEL_D2_MEAN
        out(f"  V0 panel D2 mean {p_mean:.3f} vs run 1 {V0_PANEL_D2_MEAN:.3f}: "
            f"{'reproduced' if p_ok else 'NOT REPRODUCED'}")
        if not p_ok:
            out("stop: V0 does not reproduce run 1 on the panel")
            return 1

    # ------------------------------------------------------------ step 1: diagnosis
    out(f"\n== step 1: diagnosis on the V0 decoys ({len(panel)} chains x "
        f"{len(bench.idx[('all', 'test')])} test queries = {diag.n} chain-queries)")
    out(f"  H-lex: decoy top-1 episode holds >= 1 query token: {diag.leak}/{diag.n} = "
        f"{diag.leak / diag.n:.3f} (no decoy candidate {diag.no_decoy}; among those with a candidate "
        f"{diag.leak}/{diag.n - diag.no_decoy} = {diag.leak / max(1, diag.n - diag.no_decoy):.3f})")
    out(f"  ratio (decoy top - real top) / real top over chain-queries with real top > 0 and both "
        f"tops defined ({diag.n - diag.undefined} of {diag.n}; {diag.undefined} undefined)")
    out("   slot option                  n      mean     median   share decoy >= real   share equal")
    for (slot, o), v in sorted(diag.ratios.items(), key=lambda kv: (kv[0][0] != "all", kv[0])):
        out(f"   {slot:<4} {o:<17} {len(v):>9}  {statistics.mean(v):+8.3f}   "
            f"{statistics.median(v):+.3f}   {sum(1 for x in v if x >= 0) / len(v):.3f}"
            f"                 {sum(1 for x in v if x == 0) / len(v):.3f}")

    worst = sorted(res["V0"], key=lambda x: (x["d2_test"] - x["fixed_test"], B2.name(x["combo"])))[:10]
    out("\n  H-time: the ratio per chain (test queries) with the decoys' time stamps and flags as in"
        " run 1 (V0) and permuted among the decoys (VT, seed 7); D2 test accuracy alongside")
    vt = VariantBench(bench, "VT", groups)
    out(f"   {'chain':<52} V0 mean  V0 median  VT mean  VT median  n(V0/VT)  fixed   D2 V0   D2 VT")
    for c in [B_CHAIN] + [x["combo"] for x in worst]:
        key = c[:6]
        real = realside.get(key)
        r0, rt = chain_ratio(bench, v0, key, real), chain_ratio(bench, vt, key, real)
        d0 = correct_of(bench, real, decide_all(bench, real, v0.tops(key))[0]["d2"])
        dt = correct_of(bench, real, decide_all(bench, real, vt.tops(key))[0]["d2"])
        out(f"   {B2.name(c):<52} {r0[0]:+.3f}   {r0[1]:+.3f}     {rt[0]:+.3f}   {rt[1]:+.3f}    "
            f"{r0[2]}/{rt[2]}   {acc(bench, correct_of(bench, real, real['fixed']), 'test'):.3f}"
            f"   {acc(bench, d0, 'test'):.3f}   {acc(bench, dt, 'test'):.3f}")
        v0.forget(key)
        vt.forget(key)
        bench.drop_shared()
        v0.drop_fused()
        vt.drop_fused()
    out(f"  (step 1 done at {time.perf_counter() - t0:.1f} s)")
    if args.step == 1:
        out(f"\ntotal {time.perf_counter() - t0:.1f} s")
        return 0

    # ------------------------------------------------------------ step 2: variants
    v0._snap.clear()
    v0._store.clear()
    v0._ctx.clear()
    v0._arm.clear()
    benches = {"VT": vt,
               "VC": VariantBench(bench, "VC", other=other_corpus(kiwi)),
               "VQ": VariantBench(bench, "VQ")}
    pars = {}
    thin = {}
    for v in D2.CANDIDATES:
        vb = benches[v]
        out(f"\n== {v} on B")
        t3 = time.perf_counter()
        if v == "VQ":
            vb.prebuild()
            out(f"  VQ per-query decoy groups built in {time.perf_counter() - t3:.1f} s")
        b_got[v], pars[v] = b_section(bench, vb, realside, rs, v, out)
        out(f"  ({time.perf_counter() - t3:.1f} s)")
        out(f"\n== {v} over the panel: {len(panel)} chains")
        t4 = time.perf_counter()
        deadline = t4 + PANEL_LIMIT_S if v == "VQ" else None
        r = panel_pass(bench, vb, realside, panel, table, deadline=deadline)
        if r is None:
            sub = panel[::VQ_THIN]
            out(f"  full panel pass stopped at {time.perf_counter() - t4:.1f} s (over the "
                f"{PANEL_LIMIT_S} s limit): VQ runs on every {VQ_THIN}th panel chain in table order "
                f"({len(sub)} chains)")
            thin[v] = sub
            t4 = time.perf_counter()
            r = panel_pass(bench, vb, realside, sub, table)
        out(f"  panel pass {time.perf_counter() - t4:.1f} s"
            + (f" (within the {PANEL_LIMIT_S} s limit)" if v == "VQ" and v not in thin else ""))
        res[v] = r
        p_got[v] = panel_summary(r, v, out)
        if v != "VT":
            vb._snap.clear()
            vb._store.clear()
            vb._ctx.clear()
            vb._arm.clear()
            vb._groups.clear()

    # ------------------------------------------------------------ all variants side by side
    out("\n== summary per variant and rule (B: the B chain; panel: the variant's chains)")
    out("   variant rule   B dev   B test  |gap|   panel n  mean    median  collapse  dev mean  "
        "|gap|   answered")
    for v in D2.VARIANTS:
        n = len(res[v])
        for r in ("fixed",) + RULES:
            s = p_got[v][r]
            out(f"   {v:<7} {r:<6} {b_got[v][r][0]:.3f}   {b_got[v][r][1]:.3f}   "
                f"{abs(b_got[v][r][0] - b_got[v][r][1]):.3f}   {n:>7}  {s['mean']:.3f}   "
                f"{s['median']:.3f}   {s['collapse']:>4}      {s['dev']:.3f}     {s['gap']:.3f}   "
                f"{s['answered']:.3f}")
        c = p_got[v]["conformal"]
        out(f"   {v:<7} {'conf':<6} {'':<5}   {'':<5}   {'':<5}   {n:>7}  {c['mean']:.3f}   "
            f"{c['median']:.3f}   {c['collapse']:>4}")
    out("\n  per-slot breakdown: mean test (decoy - fixed) per option, each variant over its chains")
    slot_table(res, out)

    # ------------------------------------------------------------ choice and criteria
    devs = {v: p_got[v]["d2"]["dev"] for v in D2.CANDIDATES}
    chosen = max(D2.CANDIDATES, key=lambda v: (devs[v], -D2.CANDIDATES.index(v)))
    out("\n== choice by panel mean dev accuracy under D2 (tie: VT, VC, VQ; V0 not a candidate): "
        + ", ".join(f"{v} {devs[v]:.4f}" + (f" ({len(res[v])} chains)" if v in thin else "")
                    for v in D2.CANDIDATES) + f" -> {chosen}")
    d1dev, d2dev = p_got[chosen]["d1"]["dev"], p_got[chosen]["d2"]["dev"]
    rule = "d1" if d1dev > d2dev else "d2"
    out(f"  rule for the checks: D2 unless D1 is better on panel dev: D1 {d1dev:.4f} vs D2 "
        f"{d2dev:.4f} -> {rule.upper()}")

    def pnums(v, r):
        return {"fixed": p_got[v]["fixed"], "conformal": p_got[v]["conformal"], "rule": p_got[v][r]}

    out("\n== pre-registered criteria")
    criteria(f"{chosen} {rule.upper()} (chosen)" + (" (panel thinned)" if chosen in thin else ""),
             b_got[chosen][rule], pnums(chosen, rule), out)
    out("\n== label-free result: the same four numbers for D1")
    criteria(f"{chosen} D1", b_got[chosen]["d1"], pnums(chosen, "d1"), out)
    for v in D2.VARIANTS:
        for r in RULES:
            if v == chosen and r in (rule, "d1"):
                continue
            out("")
            criteria(f"{v} {r.upper()} (reported, not judged)", b_got[v][r], pnums(v, r), out)
    out(f"\ntotal {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
