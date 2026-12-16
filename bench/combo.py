"""Combination benchmark: every chain of one technique per slot (docs/bench/combo_criteria.md).

    python -m bench.combo [--table docs/bench/combo_all.tsv]

Prints step 1 (initial chain per tier and kind), step 2 (every combination per tier on dev, as a
summary; the full table goes to --table), the kept repairs, step 4 (full range: initial chain,
router, routed candidates) and the top 10. Decisions use the dev split only.

Shared work is computed once per query and cached (tokens, S2 scores, arm scores per S2 choice,
fused scores); the per-combination step (groups, re-scoring, decision) is pure.
"""

import argparse
import functools
import json
import math
import statistics
import sys
import time
from pathlib import Path

from brain.calc import combo as C
from brain.calc import hs_entity, hs_entity_one_seed, nx_contrast

DATA = Path(__file__).resolve().parent / "data" / "combo" / "combo.json"
TIERS = ("T1", "T2", "T3")
SPLITS = ("dev", "test")


class MemoKiwi:
    """A Kiwi analyser that remembers each text's tokens (the analyser is deterministic)."""

    def __init__(self, kiwi):
        self._kiwi = kiwi
        self._cache = {}
        self._sim = {}

    def tokenize(self, text):
        if text not in self._cache:
            self._cache[text] = self._kiwi.tokenize(text)
        return self._cache[text]

    def morpheme_similarity(self, a, b):
        key = (a, b)
        if key not in self._sim:
            try:
                self._sim[key] = (self._kiwi.morpheme_similarity(a, b), None)
            except Exception as e:  # remembered and raised again, as Kiwi would
                self._sim[key] = (None, e)
        v, e = self._sim[key]
        if e is not None:
            raise e
        return v


def make_kiwi():
    from kiwipiepy import Kiwi
    return MemoKiwi(Kiwi())


def load(path=DATA):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def options(extra=None):
    """Slot options, with kept variants appended."""
    opts = {"s1": list(C.S1), "s2": list(C.S2), "s3": list(C.S3), "s4": list(C.S4),
            "s5": list(C.S5), "s6a": list(C.S6A), "s6b": list(C.S6B)}
    for slot, names in (extra or {}).items():
        opts[slot] = opts[slot] + [n for n in names if n not in opts[slot]]
    return opts


def combinations(opts):
    return C.all_combinations(opts["s1"], opts["s2"], opts["s3"], opts["s4"], opts["s5"],
                              opts["s6a"], opts["s6b"])


def components(combo):
    """Active components: S2 always; S1, S3, S4, S6a when not none; S5 with arms; S6b unless always."""
    s1, _, s3, s4, s5, s6a, s6b = combo
    return 1 + (s1 != "none") + (s3 != "none") + (s4 != "none") + (s5 is not None) \
        + (s6a != "none") + (s6b != "always")


def name(combo):
    s1, s2, s3, s4, s5, s6a, s6b = combo
    return "/".join([s1, s2, s3, s4, s5 or "-", s6a, s6b])


class Bench:
    """Lazily cached evaluation of combinations over the data set.

    `rules`, `arms` and `rescore` are the implementation tables (C.S1_RULES, C.ARMS, C.RESCORE),
    so a repair variant is evaluated by passing a table with one entry replaced or added.
    """

    def __init__(self, data, kiwi, rules=None, arms=None, rescore=None, base=None):
        self.data, self.kiwi = data, kiwi
        self.rules = rules or C.S1_RULES
        self.arms = arms or C.ARMS
        self.rescore = rescore or C.RESCORE
        self.queries = data["queries"]
        self.sim = base.sim if base else functools.lru_cache(maxsize=None)(
            nx_contrast.kiwi_similarity(kiwi))
        self._stores = {}
        self._ctx = base._ctx if base else {}
        self._arm = {}
        self._fused = {}
        self._cands = {}
        self._pre = {}
        self._fit = {}
        self._out = {}
        self._base = base
        n = len(self.queries)
        self.idx = {(t, s): [i for i in range(n) if self.queries[i]["tier"] == t
                             and self.queries[i]["split"] == s] for t in TIERS for s in SPLITS}
        for s in SPLITS:
            self.idx[("all", s)] = [i for i in range(n) if self.queries[i]["split"] == s]
        self.gold_empty = [not q["gold"] for q in self.queries]

    # ------------------------------------------------------------ shared, per query
    def store(self, s1):
        if s1 not in self._stores:
            if self._base and self.rules.get(s1) is self._base.rules.get(s1):
                self._stores[s1] = self._base.store(s1)
            else:
                self._stores[s1] = C.ingest(self.data["episodes"], s1, self.kiwi, self.sim, self.rules)
        return self._stores[s1]

    def ctx(self, qi, s2):
        key = (qi, s2)
        if key not in self._ctx:
            q = self.queries[qi]
            c = C.query_context(self.store("none"), q["text"], q["now"], self.kiwi)
            c["lex"] = C.lexical_scores(s2, q["text"], c["qtok"], c["texts"], c["toks"])
            self._ctx[key] = c
        return self._ctx[key]

    def arm(self, qi, s2, a):
        key = (qi, None if a == "ppr" else s2, a)
        if key not in self._arm:
            base = self._base
            if base and self.arms.get(a) is base.arms.get(a):
                self._arm[key] = base.arm(qi, s2, a)
            else:
                self._arm[key] = self.arms[a](self.ctx(qi, s2))
        return self._arm[key]

    def fused(self, qi, s2, s3, s4, s5):
        key = (qi, s2, s3, s4, s5)
        if key not in self._fused:
            c = self.ctx(qi, s2)
            used = [self.arm(qi, s2, a) for a in (s3, s4) if a != "none"]
            if not used:
                self._fused[key] = c["lex"]
            else:
                self._fused[key] = C.fuse(s5, s2, c["lex"], used, c["ids"], len(c["qtok"]))
        return self._fused[key]

    def cands(self, qi, s1, s2, s3, s4, s5):
        key = (qi, s1, s2, s3, s4, s5)
        if key not in self._cands:
            scores = self.fused(qi, s2, s3, s4, s5)
            root = self.store(s1)["root"][:len(scores)]
            self._cands[key] = C.group_candidates(scores, root)
        return self._cands[key]

    def gold_roots(self, qi, s1):
        st = self.store(s1)
        nv = C.visible_count(st["runs"], self.queries[qi]["now"])
        gold = set(self.queries[qi]["gold"])
        return {st["root"][p] for p in range(nv) if st["ids"][p] in gold}

    # ------------------------------------------------------------ per combination
    def pre(self, key):
        """Per query (top score, top group holds gold, rank of the first gold group or 0) for
        key = (s1, s2, s3, s4, s5, s6a)."""
        if key not in self._pre:
            s1, s2, s3, s4, s5, s6a = key
            tops, hits, ranks = [], [], []
            for qi, q in enumerate(self.queries):
                ranked = C.ranked_groups(self.cands(qi, s1, s2, s3, s4, s5), self.store(s1),
                                         q["now"], s6a, self.rescore)
                gr = self.gold_roots(qi, s1)
                rank = next((k for k, (_, g) in enumerate(ranked, 1) if g in gr), 0)
                tops.append(ranked[0][0] if ranked else -math.inf)
                hits.append(rank == 1)
                ranks.append(rank)
            self._pre[key] = (tops, hits, ranks)
        return self._pre[key]

    def fitted(self, combo):
        """S6b parameters fitted on the pooled dev split."""
        if combo not in self._fit:
            tops, hits, _ = self.pre(combo[:6])
            dev = self.idx[("all", "dev")]
            f = {}
            if combo[6] == "fixed":
                f["threshold"] = C.fit_fixed([tops[i] for i in dev], [hits[i] for i in dev],
                                             [self.gold_empty[i] for i in dev])
            elif combo[6] == "conformal":
                f["calibration"] = C.conformal_calibration(
                    [tops[i] for i in dev if self.gold_empty[i]])
            self._fit[combo] = f
        return self._fit[combo]

    def outcome(self, combo):
        """Per query (correct, rank) for a full combination."""
        if combo not in self._out:
            tops, hits, ranks = self.pre(combo[:6])
            f = self.fitted(combo)
            correct = []
            for qi in range(len(self.queries)):
                if C.answers(combo[6], tops[qi], f):
                    correct.append(hits[qi])
                else:
                    correct.append(self.gold_empty[qi])
            self._out[combo] = (correct, ranks)
        return self._out[combo]

    def metrics(self, outcome, idx):
        correct, ranks = outcome
        ans = [i for i in idx if not self.gold_empty[i]]
        return {
            "n": len(idx),
            "acc": sum(correct[i] for i in idx) / len(idx) if idx else 0.0,
            "hits": sum(correct[i] for i in idx),
            "r3": sum(1 for i in ans if 0 < ranks[i] <= 3) / len(ans) if ans else 0.0,
            "mrr": sum(1 / ranks[i] for i in ans if ranks[i]) / len(ans) if ans else 0.0,
        }

    def m(self, combo, tier, split):
        return self.metrics(self.outcome(combo), self.idx[(tier, split)])


# ---------------------------------------------------------------- ordering

def tier_key(bench, combo, tier):
    """Sort key for a tier's best combinations on dev: accuracy, MRR, fewer components, name."""
    m = bench.m(combo, tier, "dev")
    return (-m["hits"], -round(m["mrr"], 12), components(combo), name(combo))


def best_per_tier(bench, combos, k=1):
    return {t: sorted(combos, key=lambda c: tier_key(bench, c, t))[:k] for t in TIERS}


# ---------------------------------------------------------------- router

def route_features(bench, qi):
    q = bench.queries[qi]
    return C.route_features(q["text"], bench.ctx(qi, "bm25"))


def fit_router(bench):
    """Grid search of C.route parameters on dev tier accuracy (ties: first in grid order)."""
    dev = bench.idx[("all", "dev")]
    feats = {qi: route_features(bench, qi) for qi in dev}
    best, best_acc = None, -1
    for params in C.router_grid():
        acc = sum(C.route(feats[qi], params) == bench.queries[qi]["tier"] for qi in dev)
        if acc > best_acc:
            best, best_acc = params, acc
    return best


def routed_outcome(bench, combos_by_tier, routes):
    correct, ranks = [], []
    for qi in range(len(bench.queries)):
        c, r = bench.outcome(combos_by_tier[routes[qi]])
        correct.append(c[qi])
        ranks.append(r[qi])
    return correct, ranks


# ---------------------------------------------------------------- timing

def median_query_time(bench, combo, qis, routes=None, router=None):
    """Median seconds per query of the uncached chain (store already ingested)."""
    times = []
    for qi in qis:
        q = bench.queries[qi]
        t0 = time.perf_counter()
        c = combo
        if router is not None:
            ctx = C.query_context(bench.store("none"), q["text"], q["now"], bench.kiwi)
            c = combo[C.route(C.route_features(q["text"], ctx), router)]
        C.recall(c, bench.store(c[0]), q["text"], q["now"], bench.kiwi, bench.fitted(c),
                 bench.arms, bench.rescore)
        times.append(time.perf_counter() - t0)
    return statistics.median(times)


# ---------------------------------------------------------------- repairs (step 3)

TABLES = {"rules": C.S1_RULES, "arms": C.ARMS, "rescore": C.RESCORE}

# Attempts under trial (not yet decided). A decided attempt is either kept (moved to C.REPAIRS,
# its implementation into the combo tables) or reverted (deleted; its record stays in
# docs/bench/combo.md).








def _entity_one_seed_arm(ctx):
    lex, texts = ctx["lex"], ctx["texts"]
    ents = hs_entity.episode_entities(texts, ctx["kiwi"])
    order, exp = hs_entity_one_seed.entity_rank(lex, ents, hs_entity.entity_index(ents), ctx["ids"])
    out = [0.0] * len(texts)
    for j, v in exp.items():
        out[j] = v
    for i in order[:hs_entity_one_seed.N_SEEDS]:
        if lex[i] > 0:
            out[i] = 1.0
    return out


ATTEMPTS = {
    "A5": {"name": "A5 entity expansion from one seed", "slot": "s3", "original": "entity",
           "variant": "entity_1seed", "table": "arms", "impl": _entity_one_seed_arm},
}


def tables_for(prior):
    """The implementation tables as they were with only the `prior` repairs kept."""
    later = {r["variant"] for r in C.REPAIRS} - {r["variant"] for r in prior}
    return {k: {n: f for n, f in t.items() if n not in later} for k, t in TABLES.items()}


def repair_compare(data, kiwi, repair, impl, prior, out, base=None):
    """Evaluate `repair` (its variant `impl` in place of the original) against the state with the
    `prior` repairs kept. Returns (keep, report dict)."""
    tables = tables_for(prior)
    b0 = base or Bench(data, kiwi, **tables)
    vt = {k: dict(v) for k, v in tables.items()}
    vt[repair["table"]][repair["original"]] = impl
    b1 = Bench(data, kiwi, base=b0, **vt)
    opts = options(C.kept_options(prior))
    combos = combinations(opts)
    si = ("s1", "s2", "s3", "s4", "s5", "s6a", "s6b").index(repair["slot"])
    using = [c for c in combos if c[si] == repair["original"]]
    initial = C.with_variants(C.INITIAL, prior)
    # the best dev combination of each tier among those that use the repaired technique
    bests = best_per_tier(b0, using, 1)
    watched = [("initial", initial)] + [(f"best {t}", bests[t][0]) for t in TIERS]
    out(f"  {repair['name']}: {repair['slot']} {repair['original']} -> {repair['variant']}; "
        f"{len(using)} of {len(combos)} combinations use it")
    drop = rise = False
    for label, c in watched:
        cells = []
        for t in TIERS:
            a, b = b0.m(c, t, "dev")["hits"], b1.m(c, t, "dev")["hits"]
            drop |= b < a
            rise |= b > a
            cells.append(f"{t} {a:>2}->{b:>2}")
        tcells = "  ".join(f"{t} {b0.m(c, t, 'test')['hits']:>2}->{b1.m(c, t, 'test')['hits']:>2}"
                           for t in TIERS)
        out(f"    {label:<8} {name(c):<52} dev {'  '.join(cells)}   (test {tcells})")
    for t in TIERS:
        up = sum(1 for c in using if b1.m(c, t, "dev")["hits"] > b0.m(c, t, "dev")["hits"])
        down = sum(1 for c in using if b1.m(c, t, "dev")["hits"] < b0.m(c, t, "dev")["hits"])
        before_all = max(b0.m(c, t, "dev")["hits"] for c in combos)
        after_all = max([b1.m(c, t, "dev")["hits"] for c in using]
                        + [b0.m(c, t, "dev")["hits"] for c in combos if c[si] != repair["original"]])
        out(f"    {t}: combinations using it, dev acc@1 up {up}, down {down}, same {len(using) - up - down}; "
            f"best dev hits over all combinations {before_all} -> {after_all}")
    keep = rise and not drop
    out(f"    decision: {'KEEP' if keep else 'REVERT'} (dev: {'a drop' if drop else 'no drop'}, "
        f"{'a rise' if rise else 'no rise'})")
    return keep


# ---------------------------------------------------------------- printing

def fmt(m):
    return f"{m['acc']:.3f} ({m['hits']:>2}/{m['n']:>2})  R@3 {m['r3']:.3f}  MRR {m['mrr']:.3f}"


def show_combo_rows(bench, rows, out):
    out(f"{'#':>2}  {'combination (S1/S2/S3/S4/S5/S6a/S6b)':<52} "
        + "  ".join(f"{t + ' dev':>7} {t + ' test':>7}" for t in ("T1", "T2", "T3", "all"))
        + f"  {'MRR dev':>7} {'MRR test':>8} {'comp':>4}")
    for k, (label, outc, comp) in enumerate(rows, 1):
        cells = []
        for t in ("T1", "T2", "T3", "all"):
            d = bench.metrics(outc, bench.idx[(t, "dev")])
            e = bench.metrics(outc, bench.idx[(t, "test")])
            cells.append(f"{d['acc']:>7.3f} {e['acc']:>7.3f}")
        d = bench.metrics(outc, bench.idx[("all", "dev")])
        e = bench.metrics(outc, bench.idx[("all", "test")])
        out(f"{k:>2}  {label:<52} " + "  ".join(cells) + f"  {d['mrr']:>7.3f} {e['mrr']:>8.3f} {comp:>4}")


def per_kind(bench, combo, out):
    outc = bench.outcome(combo)
    for t in TIERS:
        kinds = sorted({bench.queries[i]["kinds"][0] for i in bench.idx[(t, "dev")]})
        for k in kinds:
            cells = []
            for s in SPLITS:
                idx = [i for i in bench.idx[(t, s)] if bench.queries[i]["kinds"][0] == k]
                cells.append(fmt(bench.metrics(outc, idx)))
            out(f"  {t} {k:<11} dev {cells[0]}   test {cells[1]}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", help="write every combination's per-tier dev/test numbers (TSV)")
    ap.add_argument("--try", dest="attempt", help="evaluate one attempt from ATTEMPTS and stop")
    ap.add_argument("--time-sample", type=int, default=30,
                    help="dev queries timed per measured combination")
    args = ap.parse_args(argv)
    out = functools.partial(print, flush=True)

    data = load()
    kiwi = make_kiwi()
    t0 = time.perf_counter()
    if args.attempt:
        a = ATTEMPTS[args.attempt]
        repair_compare(data, kiwi, a, a["impl"], C.REPAIRS, out)
        return 0
    bench = Bench(data, kiwi, rules=C.S1_RULES, arms=C.ARMS, rescore=C.RESCORE)
    opts = options(C.KEPT_OPTIONS)
    combos = combinations(opts)
    initial = C.INITIAL_KEPT
    out(f"data: {len(data['episodes'])} episodes, {len(data['queries'])} queries; "
        f"seed {data['meta']['seed']}")
    out(f"options: " + "; ".join(f"{k}={','.join(v)}" for k, v in opts.items()))
    out(f"combinations: {len(combos)}")

    # step 1
    out("\n== step 1: initial chain " + name(C.INITIAL))
    for t in TIERS:
        out(f"  {t} dev {fmt(bench.m(C.INITIAL, t, 'dev'))}   test {fmt(bench.m(C.INITIAL, t, 'test'))}")
    out("  per kind:")
    per_kind(bench, C.INITIAL, out)
    if initial != C.INITIAL:
        out("\n   with kept variants: " + name(initial))
        for t in TIERS:
            out(f"  {t} dev {fmt(bench.m(initial, t, 'dev'))}   test {fmt(bench.m(initial, t, 'test'))}")
        out("  per kind:")
        per_kind(bench, initial, out)

    out("\n== baseline " + name(C.BASELINE))
    for t in TIERS:
        out(f"  {t} dev {fmt(bench.m(C.BASELINE, t, 'dev'))}   test {fmt(bench.m(C.BASELINE, t, 'test'))}")

    # step 2
    t1 = time.perf_counter()
    for c in combos:
        bench.outcome(c)
    out(f"\n== step 2: all {len(combos)} combinations per tier (dev); evaluated in "
        f"{time.perf_counter() - t1:.1f} s after {t1 - t0:.1f} s of shared work")
    tops = best_per_tier(bench, combos, k=10)
    for t in TIERS:
        out(f"\n  {t}: top 10 on dev (ties: MRR, fewer components)")
        for k, c in enumerate(tops[t], 1):
            d, e = bench.m(c, t, "dev"), bench.m(c, t, "test")
            out(f"  {k:>2} {name(c):<52} dev {fmt(d)}   test {e['acc']:.3f}")
        accs = sorted(bench.m(c, t, "dev")["acc"] for c in combos)
        out(f"     distribution of dev acc@1: min {accs[0]:.3f}  median {statistics.median(accs):.3f}  "
            f"max {accs[-1]:.3f}")
    out("\n  best dev acc@1 per tier for each slot option (max over the other slots):")
    slots = ("s1", "s2", "s3", "s4", "s5", "s6a", "s6b")
    for si, slot in enumerate(slots):
        for o in opts[slot] + ([None] if slot == "s5" else []):
            sub = [c for c in combos if c[si] == o]
            if not sub:
                continue
            cells = "  ".join(f"{t} {max(bench.m(c, t, 'dev')['acc'] for c in sub):.3f}" for t in TIERS)
            out(f"   {slot:<3} {str(o):<11} {cells}")
    if args.table:
        with open(args.table, "w", encoding="utf-8") as f:
            f.write("combination\tcomponents\t" + "\t".join(
                f"{t}_{s}_{m}" for t in ("T1", "T2", "T3", "all") for s in SPLITS
                for m in ("acc", "r3", "mrr")) + "\n")
            for c in combos:
                f.write(name(c) + f"\t{components(c)}\t" + "\t".join(
                    f"{bench.m(c, t, s)[m]:.4f}" for t in ("T1", "T2", "T3", "all") for s in SPLITS
                    for m in ("acc", "r3", "mrr")) + "\n")
        out(f"  full table written to {args.table}")

    # step 3
    out("\n== step 3: kept repairs, each against the state before it (dev hits before->after)")
    if not C.REPAIRS:
        out("  none kept")
    for k, r in enumerate(C.REPAIRS):
        repair_compare(data, kiwi, r, TABLES[r["table"]][r["variant"]], C.REPAIRS[:k], out)
    out("  every attempt, kept or reverted, is logged in docs/bench/combo.md")

    # step 4a
    out("\n== step 4a: initial chain on the full range")
    for c in dict.fromkeys([C.INITIAL, initial]):
        out(f"  {name(c)}")
        out(f"    dev  {fmt(bench.m(c, 'all', 'dev'))}")
        out(f"    test {fmt(bench.m(c, 'all', 'test'))}")

    # step 4b
    out("\n== step 4b: routing")
    top5 = best_per_tier(bench, combos, k=5)
    for t in TIERS:
        out(f"  {t} top 5: " + ", ".join(name(c) for c in top5[t]))
    router = fit_router(bench)
    routes = [C.route(route_features(bench, qi), router) for qi in range(len(bench.queries))]
    out(f"  router parameters (fitted on dev): {router}")
    for s in SPLITS:
        idx = bench.idx[("all", s)]
        acc = sum(routes[i] == bench.queries[i]["tier"] for i in idx) / len(idx)
        conf = {(a, b): sum(1 for i in idx if bench.queries[i]["tier"] == a and routes[i] == b)
                for a in TIERS for b in TIERS}
        out(f"  router tier accuracy {s}: {acc:.3f}; true->routed "
            + " ".join(f"{a}->{b}:{conf[(a, b)]}" for a in TIERS for b in TIERS if conf[(a, b)]))
    oracle_routes = [q["tier"] for q in bench.queries]
    routed = []
    for a in top5["T1"]:
        for b in top5["T2"]:
            for c in top5["T3"]:
                by = {"T1": a, "T2": b, "T3": c}
                comp = 1 + len({(si, x[si]) for x in (a, b, c) for si in range(7)
                                if (si == 1) or (x[si] not in ("none", None, "always"))})
                routed.append((by, routed_outcome(bench, by, routes), comp))
    best_oracle = routed_outcome(bench, {t: top5[t][0] for t in TIERS}, oracle_routes)
    for s in SPLITS:
        out(f"  oracle router (true tier) with each tier's best: {s} "
            f"{fmt(bench.metrics(best_oracle, bench.idx[('all', s)]))}")
    rb = max(routed, key=lambda r: (bench.metrics(r[1], bench.idx[("all", "dev")])["hits"],
                                   bench.metrics(r[1], bench.idx[("all", "dev")])["mrr"]))
    out(f"  best routed candidate on dev: " + " | ".join(name(rb[0][t]) for t in TIERS))
    for s in SPLITS:
        out(f"    {s} {fmt(bench.metrics(rb[1], bench.idx[('all', s)]))}")

    # step 4c
    out("\n== step 4c: top 10 of all candidates by dev full-range acc@1 "
        "(ties: dev MRR, fewer components, then median time per query)")
    cands = []
    for c in combos:
        cands.append(("single", c, bench.outcome(c), components(c)))
    for by, outc, comp in routed:
        cands.append(("routed", by, outc, comp))
    dev = bench.idx[("all", "dev")]

    def key(x):
        m = bench.metrics(x[2], dev)
        return (-m["hits"], -round(m["mrr"], 12), x[3])

    cands.sort(key=key)
    # speed breaks the remaining ties among the candidates that reach the top 10
    cut = key(cands[9])
    head = [x for x in cands if key(x) <= cut]
    sample = bench.idx[("all", "dev")][::max(1, len(dev) // args.time_sample)][:args.time_sample]
    timed = {}
    groups = {}
    for x in head:
        groups.setdefault(key(x), []).append(x)
    for k_, g in groups.items():
        if len(g) > 1:
            for x in g:
                if x[0] == "single":
                    timed[id(x)] = median_query_time(bench, x[1], sample)
                else:
                    timed[id(x)] = median_query_time(bench, x[1], sample, routes, router)
    head.sort(key=lambda x: key(x) + (timed.get(id(x), 0.0),
                                      name(x[1]) if x[0] == "single" else "~" + "|".join(
                                          name(x[1][t]) for t in TIERS)))
    top10 = head[:10]
    rows = []
    for x in top10:
        label = name(x[1]) if x[0] == "single" else "routed: " + " | ".join(name(x[1][t]) for t in TIERS)
        rows.append((label if len(label) <= 52 else label[:49] + "...", x[2], x[3]))
    show_combo_rows(bench, rows, out)
    out("  full slot choices:")
    for k, x in enumerate(top10, 1):
        if x[0] == "single":
            out(f"  {k:>2} single  {name(x[1])}  fitted {bench.fitted(x[1]) if x[1][6] == 'fixed' else ''}")
        else:
            out(f"  {k:>2} routed  T1 {name(x[1]['T1'])} | T2 {name(x[1]['T2'])} | T3 {name(x[1]['T3'])}")
    if timed:
        out(f"  ties broken by median time per query on {len(sample)} dev queries: "
            f"{len(timed)} candidates timed")
    out("  median time per query (s, this machine):")
    for k, x in enumerate(top10, 1):
        if x[0] == "single":
            tm = timed.get(id(x)) or median_query_time(bench, x[1], sample)
        else:
            tm = timed.get(id(x)) or median_query_time(bench, x[1], sample, routes, router)
        out(f"  {k:>2} {tm:.4f}")
    out(f"  initial chain: {median_query_time(bench, initial, sample):.4f}")

    # pre-registered checks
    out("\n== pre-registered checks")
    b = [bench.m(C.BASELINE, t, "dev")["acc"] for t in TIERS]
    out(f"  1. baseline T1 dev acc@1 {b[0]:.3f} >= 0.8: {'pass' if b[0] >= 0.8 else 'FAIL'}")
    out(f"  2. baseline dev acc@1 T1 {b[0]:.3f} > T2 {b[1]:.3f} > T3 {b[2]:.3f}: "
        f"{'pass' if b[0] > b[1] > b[2] else 'FAIL'}")
    gaps = [bench.metrics(x[2], bench.idx[("all", "dev")])["acc"]
            - bench.metrics(x[2], bench.idx[("all", "test")])["acc"] for x in top10]
    mean_gap = sum(gaps) / len(gaps)
    out(f"  3. top-10 mean (dev - test) full-range acc@1 {mean_gap:+.3f}; |gap| <= 0.05: "
        f"{'pass' if abs(mean_gap) <= 0.05 else 'FAIL'}")
    out(f"\ntotal {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
