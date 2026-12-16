"""Combination benchmark, second run (docs/bench/combo2_criteria.md).

    python -m bench.combo2 [--table docs/bench/combo2_all.tsv] [--try A1]

The first run's benchmark (bench/combo.py) is reused unchanged; this module adds what the second
run changes:

- the new data (bench/data/combo2/: episodes, queries, meta in separate files); the hidden
  `labels` of episodes and queries are dropped at load time, so nothing but id, run, text and
  important (episodes) and text and now (queries) can reach the function;
- S6b fits per scope: pooled dev for single combinations ("pooled" mode), the tier's own dev
  queries for the per-tier view and for routed candidates ("true" mode: a query uses the fit of
  its true tier; "routed" mode: the fit of the tier the router sent it to);
- repairs judged with every combination's fits frozen at their pre-repair values, under the
  literal reading (each tier's best over all combinations) and the other reading (each tier's
  best among the combinations that use the technique);
- equivalence classes (identical dev predictions), deterministic tie-breaks (dev MRR, fewer
  components, name), and 95% bootstrap intervals of test full-range accuracy@1 (1000 resamples,
  seed 7).

Decisions use the dev split only; test numbers are reported, never used to choose.
"""

import argparse
import functools
import gc
import json
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from bench import combo as B
from brain.calc import combo as C
from brain.calc import combo2 as C2

DATA = Path(__file__).resolve().parent / "data" / "combo2"
TIERS = B.TIERS
SPLITS = B.SPLITS
EPISODE_FIELDS = ("id", "run", "text", "important")
QUERY_FIELDS = ("id", "tier", "split", "kind", "kinds", "text", "now", "gold")
BOOT_N = 1000
BOOT_SEED = 7


def load(path=DATA):
    """The second data set with the hidden labels dropped."""
    path = Path(path)
    eps = json.loads((path / "episodes.json").read_text(encoding="utf-8"))
    qs = json.loads((path / "queries.json").read_text(encoding="utf-8"))
    meta = json.loads((path / "meta.json").read_text(encoding="utf-8"))
    return {"episodes": [{k: e[k] for k in EPISODE_FIELDS} for e in eps],
            "queries": [{k: q[k] for k in QUERY_FIELDS} for q in qs],
            "meta": meta}


name = B.name
components = B.components


def routed_components(by):
    """1 for the router plus the distinct active (slot, option) pairs of the three combinations."""
    return 1 + len({(si, x[si]) for x in by.values() for si in range(7)
                    if si == 1 or x[si] not in ("none", None, "always")})


def routed_name(by):
    return "routed: " + " | ".join(name(by[t]) for t in TIERS)


class Bench2(B.Bench):
    """The first run's cached evaluation with per-scope S6b fits, predictions and frozen fits.

    `tabs` holds the implementation tables ("rules", "arms", "rescore"). With `frozen`, every
    S6b fit is taken from that bench (the fits before a repair) instead of being refitted.
    """

    def __init__(self, data, kiwi, tabs=None, base=None, frozen=None):
        tabs = tabs or C2.tables()
        super().__init__(data, kiwi, rules=tabs["rules"], arms=tabs["arms"],
                         rescore=tabs["rescore"], base=base)
        self.tabs = tabs
        self.frozen = frozen
        self.tier = [q["tier"] for q in self.queries]
        self.routes = None
        self._ans = {}
        self._fit2 = {}
        self._out2 = {}

    def cands(self, qi, s1, s2, s3, s4, s5):
        """Candidate groups, not cached (cheap to rebuild; caching them all exhausts memory on
        this data)."""
        scores = self.fused(qi, s2, s3, s4, s5)
        return C.group_candidates(scores, self.store(s1)["root"][:len(scores)])

    # ------------------------------------------------------------ per combination
    def pre(self, key):
        """As the first run's, and remembers each query's top answer id (None: no candidate)."""
        if key not in self._pre:
            s1, s2, s3, s4, s5, s6a = key
            tops, hits, ranks, ans = [], [], [], []
            st = self.store(s1)
            for qi, q in enumerate(self.queries):
                cands = self.cands(qi, s1, s2, s3, s4, s5)
                ranked = C.ranked_groups(cands, st, q["now"], s6a, self.rescore)
                gr = self.gold_roots(qi, s1)
                rank = next((k for k, (_, g) in enumerate(ranked, 1) if g in gr), 0)
                tops.append(ranked[0][0] if ranked else -math.inf)
                hits.append(rank == 1)
                ranks.append(rank)
                ans.append(st["ids"][cands[ranked[0][1]][1]] if ranked else None)
            self._pre[key] = (tops, hits, ranks)
            self._ans[key] = ans
        return self._pre[key]

    def fitted(self, combo, scope="all"):
        """S6b parameters fitted on the dev queries of `scope` ('all' = pooled, or a tier)."""
        if self.frozen is not None:
            return self.frozen.fitted(combo, scope)
        key = (combo, scope)
        if key not in self._fit2:
            tops, hits, _ = self.pre(combo[:6])
            dev = self.idx[(scope, "dev")]
            self._fit2[key] = C2.fit(combo[6], [tops[i] for i in dev], [hits[i] for i in dev],
                                     [self.gold_empty[i] for i in dev])
        return self._fit2[key]

    def scope_of(self, mode, qi):
        if mode == "pooled":
            return "all"
        if mode == "true":
            return self.tier[qi]
        if mode == "routed":
            return self.routes[qi]
        raise ValueError(mode)

    def outcome(self, combo, mode="pooled"):
        """Per query (correct, rank, prediction) for a full combination; prediction is the
        returned episode id or None (abstain)."""
        key = (combo, mode)
        if key not in self._out2:
            tops, hits, ranks = self.pre(combo[:6])
            ans = self._ans[combo[:6]]
            correct, preds = [], []
            for qi in range(len(self.queries)):
                f = self.fitted(combo, self.scope_of(mode, qi))
                if C.answers(combo[6], tops[qi], f):
                    correct.append(hits[qi])
                    preds.append(ans[qi])
                else:
                    correct.append(self.gold_empty[qi])
                    preds.append(None)
            self._out2[key] = (correct, ranks, preds)
        return self._out2[key]

    def drop_shared(self):
        """Free the per-query score caches once every outcome is cached (memory)."""
        self._fused.clear()
        self._cands.clear()

    def metrics(self, outcome, idx):
        return super().metrics(outcome[:2], idx)

    def m(self, combo, tier, split, mode="pooled"):
        return self.metrics(self.outcome(combo, mode), self.idx[(tier, split)])

    def routed_outcome(self, by):
        """A routed candidate: each query answered by the combination of its routed tier, with
        that tier's fit."""
        correct, ranks, preds = [], [], []
        for qi in range(len(self.queries)):
            c, r, p = self.outcome(by[self.routes[qi]], "routed")
            correct.append(c[qi])
            ranks.append(r[qi])
            preds.append(p[qi])
        return correct, ranks, preds

    def oracle_outcome(self, by):
        """Each query answered by the combination of its true tier, with that tier's fit."""
        correct, ranks, preds = [], [], []
        for qi in range(len(self.queries)):
            c, r, p = self.outcome(by[self.tier[qi]], "true")
            correct.append(c[qi])
            ranks.append(r[qi])
            preds.append(p[qi])
        return correct, ranks, preds


# ---------------------------------------------------------------- options and ordering

def options(extra=None):
    return B.options(extra)


def combinations(opts):
    return B.combinations(opts)


def classes(items, preds_of, key_of):
    """Equivalence classes of `items` by identical predictions; each class as (representative,
    members), the representative being the simplest member (min key_of: components, name).
    Classes are returned in no particular order."""
    groups = {}
    for x in items:
        groups.setdefault(tuple(preds_of(x)), []).append(x)
    return [(min(g, key=key_of), g) for g in groups.values()]


def tier_classes(bench, combos, tier, k=None):
    """The best dev classes of one tier in the per-tier ('true') view: classes by identical
    predictions on the tier's dev queries, ranked by dev hits, dev MRR, fewer components and name
    of the representative."""
    idx = bench.idx[(tier, "dev")]

    def preds(c):
        p = bench.outcome(c, "true")[2]
        return [p[i] for i in idx]

    cl = classes(combos, preds, lambda c: (components(c), name(c)))

    def key(cm):
        m = bench.m(cm[0], tier, "dev", "true")
        return (-m["hits"], -round(m["mrr"], 12), components(cm[0]), name(cm[0]))

    cl.sort(key=key)
    return cl[:k] if k else cl


# ---------------------------------------------------------------- router

def route_features(bench, qi):
    q = bench.queries[qi]
    return C2.route_features(q["text"], bench.ctx(qi, "bm25"))


def fit_router(bench):
    """Grid search of C2.route parameters on dev tier accuracy (ties: first in grid order)."""
    dev = bench.idx[("all", "dev")]
    feats = {qi: route_features(bench, qi) for qi in dev}
    best, best_acc = None, -1
    for params in C2.router_grid():
        acc = sum(C2.route(feats[qi], params) == bench.queries[qi]["tier"] for qi in dev)
        if acc > best_acc:
            best, best_acc = params, acc
    return best


# ---------------------------------------------------------------- bootstrap

def resamples(n, b=BOOT_N, seed=BOOT_SEED):
    """`b` resamples (with replacement) of positions 0..n-1, numpy default_rng(seed)."""
    return np.random.default_rng(seed).integers(0, n, size=(b, n))


def interval(correct, idx, rs):
    """95% percentile bootstrap interval of accuracy over the queries `idx`."""
    v = np.array([bool(correct[i]) for i in idx], dtype=float)
    means = v[rs].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


# ---------------------------------------------------------------- repairs (step 3)

# Attempts under trial (not yet decided). A decided attempt is either kept (moved to
# C2.REPAIRS) or reverted (deleted; its record stays in docs/bench/combo2.md).
ATTEMPTS = {}


def _watch_line(b0, b1, label, c, mode):
    cells, tcells, drop, rise = [], [], False, False
    for t in TIERS:
        a, b = b0.m(c, t, "dev", mode)["hits"], b1.m(c, t, "dev", mode)["hits"]
        drop |= b < a
        rise |= b > a
        cells.append(f"{t} {a:>2}->{b:>2}")
        tcells.append(f"{t} {b0.m(c, t, 'test', mode)['hits']:>2}->{b1.m(c, t, 'test', mode)['hits']:>2}")
    line = f"    {label:<8} {name(c):<52} dev {'  '.join(cells)}   (test {'  '.join(tcells)})"
    return line, drop, rise


def repair_compare(data, kiwi, attempt, prior, out, b0=None):
    """Judge `attempt` (its variant in place of the original in every combination that uses it)
    against the state with the `prior` repairs kept, with every S6b fit frozen at its value
    before the change. Returns True to keep (literal reading)."""
    tabs = C2.tables(prior)
    b0 = b0 or Bench2(data, kiwi, tabs)
    vt = {k: dict(v) for k, v in tabs.items()}
    vt[attempt["table"]][attempt["original"]] = attempt["impl"]
    b1 = Bench2(data, kiwi, vt, base=b0, frozen=b0)
    combos = combinations(options(C2.kept_options(prior)))
    si = C2.SLOTS.index(attempt["slot"])
    using = [c for c in combos if c[si] == attempt["original"]]
    initial = C2.with_variants(C.INITIAL, prior)
    out(f"  {attempt['name']}: {attempt['slot']} {attempt['original']} -> {attempt['variant']}; "
        f"{len(using)} of {len(combos)} combinations use it; fits frozen at their pre-repair values")
    verdicts = {}
    for reading, pool in (("literal", combos), ("using", using)):
        out(f"   reading '{reading}': initial chain (pooled fit) and each tier's best dev class over "
            + ("all combinations" if reading == "literal" else "the combinations using it")
            + " (per-tier fits); dev hits before->after")
        drop = rise = False
        line, d, r = _watch_line(b0, b1, "initial", initial, "pooled")
        out(line)
        drop, rise = drop or d, rise or r
        for t in TIERS:
            best = tier_classes(b0, pool, t, 1)[0][0]
            line, d, r = _watch_line(b0, b1, f"best {t}", best, "true")
            out(line)
            drop, rise = drop or d, rise or r
        keep = rise and not drop
        verdicts[reading] = keep
        out(f"    -> {'KEEP' if keep else 'REVERT'} (dev: {'a drop' if drop else 'no drop'}, "
            f"{'a rise' if rise else 'no rise'})")
    for mode in ("true", "pooled"):
        for t in TIERS:
            up = sum(1 for c in using if b1.m(c, t, "dev", mode)["hits"] > b0.m(c, t, "dev", mode)["hits"])
            down = sum(1 for c in using if b1.m(c, t, "dev", mode)["hits"] < b0.m(c, t, "dev", mode)["hits"])
            before_all = max(b0.m(c, t, "dev", mode)["hits"] for c in combos)
            after_all = max([b1.m(c, t, "dev", mode)["hits"] for c in using]
                            + [b0.m(c, t, "dev", mode)["hits"] for c in combos if c[si] != attempt["original"]])
            out(f"    {mode:<6} fits {t}: combinations using it, dev acc@1 up {up}, down {down}, "
                f"same {len(using) - up - down}; best dev hits over all combinations "
                f"{before_all} -> {after_all}")
    out(f"    decision (literal reading): {'KEEP' if verdicts['literal'] else 'REVERT'}; "
        f"other reading would {'KEEP' if verdicts['using'] else 'REVERT'}")
    return verdicts["literal"]


# ---------------------------------------------------------------- printing

def fmt(m):
    return f"{m['acc']:.3f} ({m['hits']:>3}/{m['n']:>3})  R@3 {m['r3']:.3f}  MRR {m['mrr']:.3f}"


def per_kind(bench, combo, mode, out):
    outc = bench.outcome(combo, mode)
    for t in TIERS:
        kinds = sorted({bench.queries[i]["kind"] for i in bench.idx[(t, "dev")]})
        for k in kinds:
            cells = []
            for s in SPLITS:
                idx = [i for i in bench.idx[(t, s)] if bench.queries[i]["kind"] == k]
                cells.append(fmt(bench.metrics(outc, idx)))
            out(f"  {t} {k:<11} dev {cells[0]}   test {cells[1]}")


def show_rows(bench, rows, rs, out):
    """rows: (label, outcome, components, members)."""
    out(f"{'#':>2}  {'representative (S1/S2/S3/S4/S5/S6a/S6b)':<52} {'n':>4} "
        + "  ".join(f"{t + ' dev':>7} {t + ' test':>7}" for t in ("T1", "T2", "T3", "all"))
        + f"  {'MRR dev':>7} {'MRR test':>8} {'comp':>4}  test 95% CI")
    test = bench.idx[("all", "test")]
    for k, (label, outc, comp, n) in enumerate(rows, 1):
        cells = []
        for t in ("T1", "T2", "T3", "all"):
            d = bench.metrics(outc, bench.idx[(t, "dev")])
            e = bench.metrics(outc, bench.idx[(t, "test")])
            cells.append(f"{d['acc']:>7.3f} {e['acc']:>7.3f}")
        d = bench.metrics(outc, bench.idx[("all", "dev")])
        e = bench.metrics(outc, test)
        lo, hi = interval(outc[0], test, rs)
        lab = label if len(label) <= 52 else label[:49] + "..."
        out(f"{k:>2}  {lab:<52} {n:>4} " + "  ".join(cells)
            + f"  {d['mrr']:>7.3f} {e['mrr']:>8.3f} {comp:>4}  [{lo:.3f}, {hi:.3f}]")


def median_time(bench, cand, qis, router=None):
    """Median seconds per query of the uncached chain (stores already ingested); informative
    only, never used to rank."""
    stores = {s: bench.store(s) for s in bench.rules}
    times = []
    for qi in qis:
        q = bench.queries[qi]
        t0 = time.perf_counter()
        if isinstance(cand, dict):
            fits = {t: bench.fitted(cand[t], t) for t in TIERS}
            C2.routed_recall(cand, stores, fits, router, q["text"], q["now"], bench.kiwi, bench.tabs)
        else:
            C.recall(cand, stores[cand[0]], q["text"], q["now"], bench.kiwi, bench.fitted(cand),
                     bench.arms, bench.rescore)
        times.append(time.perf_counter() - t0)
    return statistics.median(times)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", help="write every combination's per-tier dev/test numbers (TSV)")
    ap.add_argument("--try", dest="attempt", help="judge one attempt from ATTEMPTS and stop")
    ap.add_argument("--no-replay", action="store_true",
                    help="do not re-judge the kept repairs in step 3")
    args = ap.parse_args(argv)
    out = functools.partial(print, flush=True)

    data = load()
    kiwi = B.make_kiwi()
    t0 = time.perf_counter()
    if args.attempt:
        repair_compare(data, kiwi, ATTEMPTS[args.attempt], C2.REPAIRS, out)
        out(f"total {time.perf_counter() - t0:.1f} s")
        return 0
    # step 3's re-judging runs first (its output is printed in place), so that its caches are
    # freed before the main evaluation starts
    replay = []
    if C2.REPAIRS and not args.no_replay:
        for k, r in enumerate(C2.REPAIRS):
            repair_compare(data, kiwi, r, C2.REPAIRS[:k], replay.append)
            gc.collect()
    bench = Bench2(data, kiwi, C2.tables())
    opts = options(C2.kept_options())
    combos = combinations(opts)
    initial = C2.with_variants(C.INITIAL)
    rs = resamples(len(bench.idx[("all", "test")]))
    test = bench.idx[("all", "test")]
    out(f"data: {len(data['episodes'])} episodes, {len(data['queries'])} queries; "
        f"seed {data['meta']['seed']}; hidden labels dropped at load")
    out("options: " + "; ".join(f"{k}={','.join(v)}" for k, v in opts.items()))
    out(f"combinations: {len(combos)}")

    # step 1
    out("\n== step 1: initial chain " + name(C.INITIAL) + " (one pooled dev fit)")
    for c in dict.fromkeys([C.INITIAL, initial]):
        if c != C.INITIAL:
            out("\n   with kept variants: " + name(c))
        for t in TIERS:
            out(f"  {t} dev {fmt(bench.m(c, t, 'dev'))}   test {fmt(bench.m(c, t, 'test'))}")
        out("  per kind:")
        per_kind(bench, c, "pooled", out)

    out("\n== baseline " + name(C.BASELINE))
    for t in TIERS + ("all",):
        out(f"  {t:<3} dev {fmt(bench.m(C.BASELINE, t, 'dev'))}   test {fmt(bench.m(C.BASELINE, t, 'test'))}")
    blo, bhi = interval(bench.outcome(C.BASELINE)[0], test, rs)
    base_test = bench.m(C.BASELINE, "all", "test")["acc"]
    out(f"  test full-range 95% bootstrap interval [{blo:.3f}, {bhi:.3f}] "
        f"(half-width {(bhi - blo) / 2:.3f})")

    # step 2
    t1 = time.perf_counter()
    for c in combos:
        bench.outcome(c, "true")
        bench.outcome(c, "pooled")
    bench.drop_shared()
    out(f"\n== step 2: all {len(combos)} combinations per tier (dev, per-tier fits); evaluated in "
        f"{time.perf_counter() - t1:.1f} s after {t1 - t0:.1f} s of shared work")
    tops = {t: tier_classes(bench, combos, t) for t in TIERS}
    for t in TIERS:
        out(f"\n  {t}: {len(tops[t])} classes on {t} dev; top 10 (ties: MRR, fewer components, name)")
        for k, (rep, mem) in enumerate(tops[t][:10], 1):
            d, e = bench.m(rep, t, "dev", "true"), bench.m(rep, t, "test", "true")
            out(f"  {k:>2} {name(rep):<52} n={len(mem):<4} dev {fmt(d)}   test {e['acc']:.3f}")
        accs = sorted(bench.m(c, t, "dev", "true")["acc"] for c in combos)
        out(f"     distribution of dev acc@1 over combinations: min {accs[0]:.3f}  median "
            f"{statistics.median(accs):.3f}  max {accs[-1]:.3f}")
    out("\n  best dev acc@1 per tier for each slot option (max over the other slots; per-tier fits):")
    for si, slot in enumerate(C2.SLOTS):
        for o in opts[slot] + ([None] if slot == "s5" else []):
            sub = [c for c in combos if c[si] == o]
            if not sub:
                continue
            cells = "  ".join(f"{t} {max(bench.m(c, t, 'dev', 'true')['acc'] for c in sub):.3f}"
                              for t in TIERS)
            out(f"   {slot:<3} {str(o):<12} {cells}")
    if args.table:
        with open(args.table, "w", encoding="utf-8") as f:
            cols = [(md, t, s, m) for md in ("true", "pooled") for t in ("T1", "T2", "T3", "all")
                    for s in SPLITS for m in ("acc", "r3", "mrr")
                    if not (md == "true" and t == "all")]
            f.write("combination\tcomponents\t" + "\t".join(f"{md}_{t}_{s}_{m}" for md, t, s, m in cols)
                    + "\n")
            for c in combos:
                f.write(name(c) + f"\t{components(c)}\t" + "\t".join(
                    f"{bench.m(c, t, s, md)[m]:.4f}" for md, t, s, m in cols) + "\n")
        out(f"  full table written to {args.table}")

    # step 3
    out("\n== step 3: kept repairs, each re-judged against the state before it")
    if not C2.REPAIRS:
        out("  none kept")
    elif args.no_replay:
        out("  kept: " + ", ".join(r["name"] for r in C2.REPAIRS) + " (re-judging skipped)")
    else:
        for line in replay:
            out(line)
    out("  every attempt, kept or reverted, is logged in docs/bench/combo2.md")

    # step 4a
    out("\n== step 4a: full range, single functions (one pooled dev fit)")
    singles = classes(combos, lambda c: [bench.outcome(c)[2][i] for i in bench.idx[("all", "dev")]],
                      lambda c: (components(c), name(c)))

    def skey(cm):
        m = bench.m(cm[0], "all", "dev")
        return (-m["hits"], -round(m["mrr"], 12), components(cm[0]), name(cm[0]))

    singles.sort(key=skey)
    best_single = singles[0][0]
    for label, c in [("initial chain", C.INITIAL), ("initial chain with kept variants", initial),
                     ("best single class (dev)", best_single)]:
        if label.startswith("initial chain with") and c == C.INITIAL:
            continue
        lo, hi = interval(bench.outcome(c)[0], test, rs)
        out(f"  {label}: {name(c)}" + (f" ({len(singles[0][1])} members)" if c == best_single else ""))
        out(f"    dev  {fmt(bench.m(c, 'all', 'dev'))}")
        out(f"    test {fmt(bench.m(c, 'all', 'test'))}  95% [{lo:.3f}, {hi:.3f}]")
        out("    per tier dev/test: " + "  ".join(
            f"{t} {bench.m(c, t, 'dev')['acc']:.3f}/{bench.m(c, t, 'test')['acc']:.3f}" for t in TIERS))

    # step 4b
    out("\n== step 4b: routing (per-tier fits)")
    top5 = {t: [rep for rep, _ in tops[t][:5]] for t in TIERS}
    for t in TIERS:
        out(f"  {t} top 5 classes: " + ", ".join(f"{name(rep)} (n={len(m)})" for rep, m in tops[t][:5]))
    router = fit_router(bench)
    bench.routes = [C2.route(route_features(bench, qi), router) for qi in range(len(bench.queries))]
    out(f"  router parameters (fitted on dev): {router}")
    for s in SPLITS:
        idx = bench.idx[("all", s)]
        acc = sum(bench.routes[i] == bench.tier[i] for i in idx) / len(idx)
        conf = {(a, b): sum(1 for i in idx if bench.tier[i] == a and bench.routes[i] == b)
                for a in TIERS for b in TIERS}
        out(f"  router tier accuracy {s}: {acc:.3f}; true->routed "
            + " ".join(f"{a}->{b}:{conf[(a, b)]}" for a in TIERS for b in TIERS if conf[(a, b)]))
    routed = []
    for a in top5["T1"]:
        for b in top5["T2"]:
            for c in top5["T3"]:
                by = {"T1": a, "T2": b, "T3": c}
                routed.append((by, bench.routed_outcome(by), routed_components(by)))
    best_by = {t: top5[t][0] for t in TIERS}
    oracle = bench.oracle_outcome(best_by)
    for s in SPLITS:
        out(f"  oracle router (true tier) with each tier's best class (ceiling, not a candidate): "
            f"{s} {fmt(bench.metrics(oracle, bench.idx[('all', s)]))}")
    olo, ohi = interval(oracle[0], test, rs)
    out(f"    oracle test 95% [{olo:.3f}, {ohi:.3f}]")
    rbest = bench.routed_outcome(best_by)
    out(f"  routed with each tier's best class: " + " | ".join(name(best_by[t]) for t in TIERS))
    for s in SPLITS:
        out(f"    {s} {fmt(bench.metrics(rbest, bench.idx[('all', s)]))}")
    lo, hi = interval(rbest[0], test, rs)
    out(f"    test 95% [{lo:.3f}, {hi:.3f}]; per tier dev/test: " + "  ".join(
        f"{t} {bench.metrics(rbest, bench.idx[(t, 'dev')])['acc']:.3f}/"
        f"{bench.metrics(rbest, bench.idx[(t, 'test')])['acc']:.3f}" for t in TIERS))

    def rkey(r):
        m = bench.metrics(r[1], bench.idx[("all", "dev")])
        return (-m["hits"], -round(m["mrr"], 12), r[2], routed_name(r[0]))

    rb = min(routed, key=rkey)
    out(f"  best of the {len(routed)} routed candidates on dev: " + " | ".join(name(rb[0][t]) for t in TIERS))
    for s in SPLITS:
        out(f"    {s} {fmt(bench.metrics(rb[1], bench.idx[('all', s)]))}")
    lo, hi = interval(rb[1][0], test, rs)
    out(f"    test 95% [{lo:.3f}, {hi:.3f}]; per tier dev/test: " + "  ".join(
        f"{t} {bench.metrics(rb[1], bench.idx[(t, 'dev')])['acc']:.3f}/"
        f"{bench.metrics(rb[1], bench.idx[(t, 'test')])['acc']:.3f}" for t in TIERS))

    # step 4c
    out("\n== step 4c: top 10 classes of all candidates by dev full-range acc@1 "
        "(classes: identical dev predictions; ties: dev MRR, fewer components, name)")
    cands = [("single", c, bench.outcome(c), components(c), name(c)) for c in combos]
    cands += [("routed", by, outc, comp, routed_name(by)) for by, outc, comp in routed]
    dev = bench.idx[("all", "dev")]
    cl = classes(cands, lambda x: [x[2][2][i] for i in dev], lambda x: (x[3], x[4]))

    def ckey(cm):
        m = bench.metrics(cm[0][2], dev)
        return (-m["hits"], -round(m["mrr"], 12), cm[0][3], cm[0][4])

    cl.sort(key=ckey)
    out(f"  {len(cands)} candidates ({len(combos)} single, {len(routed)} routed) in {len(cl)} classes")
    top10 = cl[:10]
    show_rows(bench, [(x[4], x[2], x[3], len(m)) for x, m in top10], rs, out)
    out("  representatives' slot choices and members:")
    for k, (x, mem) in enumerate(top10, 1):
        kinds = f"{sum(1 for y in mem if y[0] == 'single')} single, {sum(1 for y in mem if y[0] == 'routed')} routed"
        if x[0] == "single":
            out(f"  {k:>2} single  {name(x[1])}  ({len(mem)} members: {kinds})")
        else:
            out(f"  {k:>2} routed  T1 {name(x[1]['T1'])} | T2 {name(x[1]['T2'])} | "
                f"T3 {name(x[1]['T3'])}  ({len(mem)} members: {kinds})")
    sample = dev[::10]
    out(f"  median time per query of the representatives (s, this machine, {len(sample)} dev "
        f"queries; not used to rank):")
    out("   " + "  ".join(f"{k}:{median_time(bench, x[1], sample, router):.4f}"
                          for k, (x, _) in enumerate(top10, 1))
        + f"  initial:{median_time(bench, initial, sample):.4f}")

    # pre-registered checks
    out("\n== pre-registered checks")
    b = [bench.m(C.BASELINE, t, "dev")["acc"] for t in TIERS]
    out(f"  1. baseline T1 dev acc@1 {b[0]:.3f} >= 0.8: {'pass' if b[0] >= 0.8 else 'FAIL'}")
    out(f"  2. baseline dev acc@1 T1 {b[0]:.3f} > T2 {b[1]:.3f} > T3 {b[2]:.3f}: "
        f"{'pass' if b[0] > b[1] > b[2] else 'FAIL'}")
    dm = sum(bench.metrics(x[2], dev)["acc"] for x, _ in top10) / len(top10)
    tm = sum(bench.metrics(x[2], test)["acc"] for x, _ in top10) / len(top10)
    out(f"  3. top-10 mean dev {dm:.3f}, mean test {tm:.3f}, gap (dev - test) {dm - tm:+.3f}; "
        f"|gap| <= 0.05: {'pass' if abs(dm - tm) <= 0.05 else 'FAIL'}")
    best_test = bench.metrics(top10[0][0][2], test)["acc"]
    half = (bhi - blo) / 2
    out(f"  4. best candidate test {best_test:.3f} - baseline test {base_test:.3f} = "
        f"{best_test - base_test:+.3f} > half-width {half:.3f}: "
        f"{'pass' if best_test - base_test > half else 'FAIL (no candidate clearly beats the baseline)'}")
    out(f"\ntotal {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
