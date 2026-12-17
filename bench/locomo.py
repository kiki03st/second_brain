"""The combo2 combination grid replayed on LoCoMo (docs/bench/locomo_criteria.md).

    python -m bench.locomo [--table docs/bench/locomo_all.tsv] [--jobs 4] [--subset]

Data: bench/data/locomo/ (converted by its convert.py). Each LoCoMo conversation is its own memory
store; a query searches only its own conversation's turns. The chain is combo2's, unchanged:

- per conversation, combo2's cached evaluation (bench.combo2.Bench2, the combo2 implementation
  tables C2.tables()) gives every query's top score, whether the top group holds a gold turn, the
  rank of the first gold group and the top answer, for every (S1..S6a) setting;
- S6b is fitted once on the pooled dev split of all conversations with C2.fit and applied with
  C.answers, exactly as combo2 does for single combinations ("pooled" mode);
- metrics by bench.combo.Bench.metrics; bootstrap intervals by bench.combo2.resamples/interval.

No routed candidates (LoCoMo has no tiers). Conversations are evaluated in parallel processes
(--jobs); the result does not depend on the number of processes. --subset runs the 90-minute
fallback set of the criteria (every 10th chain plus B, plain and combo2's top 10).

Decisions use the dev split only; test numbers are reported, never used to choose.
"""

import argparse
import csv
import functools
import json
import math
import multiprocessing as mp
import statistics
import sys
import time
from pathlib import Path

from bench import combo as B
from bench import combo2 as B2
from brain.calc import combo as C
from brain.calc import combo2 as C2
from brain.calc import hs_temporal, hs_temporal_kr, hs_temporal_kr_week

DATA = Path(__file__).resolve().parent / "data" / "locomo"
COMBO2_TSV = Path(__file__).resolve().parent.parent / "docs" / "bench" / "combo2_all.tsv"
KINDS = ("single", "multihop", "temporal", "open", "noanswer")
SPLITS = B.SPLITS
SLOTS = C2.SLOTS

BASE = ("contrast", "bm25", "none", "temporal_kr_week", "additive", "none", "fixed")
PLAIN = C.BASELINE
COMBO2_TOP10 = (
    ("contrast", "bm25", "none", "temporal_kr_week", "additive", "none", "fixed"),
    ("jaccard", "bm25", "none", "temporal_kr_week", "additive", "none", "fixed"),
    ("none", "bm25", "none", "temporal_kr_week", "additive", "none", "fixed"),
    ("contrast", "bm25", "none", "temporal_kr", "additive", "none", "fixed"),
    ("jaccard", "bm25", "none", "temporal_kr", "additive", "none", "fixed"),
    ("none", "bm25", "none", "temporal_kr", "additive", "none", "fixed"),
    ("jaccard", "bm25", "ppr", "temporal_kr_week", "additive", "none", "fixed"),
    ("contrast", "bm25", "entity", "temporal_kr_week", "additive", "none", "fixed"),
    ("jaccard", "bm25", "entity", "temporal_kr_week", "additive", "none", "fixed"),
    ("contrast", "bm25", "ppr", "temporal_kr_week", "additive", "none", "fixed"),
)


def load(path=DATA):
    path = Path(path)
    read = lambda n: json.loads((path / n).read_text(encoding="utf-8"))  # noqa: E731
    return {"episodes": read("episodes.json"), "queries": read("queries.json"),
            "meta": read("meta.json")}


def conversation_data(data, conv):
    """One conversation in the shape Bench2 reads: episodes (id, run, text, important) and queries
    (id, tier, split, kind, kinds, text, now, gold); no tiers (tier None)."""
    eps = [{k: e[k] for k in B2.EPISODE_FIELDS} for e in data["episodes"] if e["conv"] == conv]
    qs = [{"id": q["id"], "tier": None, "split": q["split"], "kind": q["kind"], "kinds": [q["kind"]],
           "text": q["text"], "now": q["now"], "gold": q["gold"]}
          for q in data["queries"] if q["conv"] == conv]
    return {"episodes": eps, "queries": qs}


def settings(combos):
    """The distinct (S1..S6a) settings of `combos`, in first-seen order."""
    return list(dict.fromkeys(c[:6] for c in combos))


class TokenMemoKiwi(B.MemoKiwi):
    """B.MemoKiwi without its similarity memo: Bench already memoises similarity (its `sim`
    lru_cache), and holding both copies of the ~3 million pairs of a LoCoMo conversation does not
    fit in memory with several processes. Same results (the analyser is deterministic)."""

    def morpheme_similarity(self, a, b):
        return self._kiwi.morpheme_similarity(a, b)


def _evaluate(args):
    """Worker: every setting's per-query (tops, hits, ranks, answers) on one conversation, the
    seconds it took, and per S1 option the number of turns merged into an earlier turn's group. The S1 stores are ingested first; the similarity memo, only read while
    ingesting, is then emptied (memory)."""
    cdata, keys = args
    t0 = time.perf_counter()
    from kiwipiepy import Kiwi
    bench = B2.Bench2(cdata, TokenMemoKiwi(Kiwi()), C2.tables())
    merged = {}
    for s1 in dict.fromkeys(k[0] for k in keys):
        root = bench.store(s1)["root"]
        merged[s1] = sum(1 for j, r in enumerate(root) if r != j)
        bench.sim.cache_clear()
    out = {}
    for k in keys:
        tops, hits, ranks = bench.pre(k)
        out[k] = (tops, hits, ranks, bench._ans[k])
    return out, time.perf_counter() - t0, merged


class Pooled:
    """Per-setting results of all conversations, concatenated in query order, with S6b fitted on
    the pooled dev split (C2.fit) and applied with C.answers, as combo2's 'pooled' mode."""

    metrics = B.Bench.metrics

    def __init__(self, queries, pre):
        self.queries = queries
        self.pre = pre
        self.gold_empty = [not q["gold"] for q in queries]
        n = len(queries)
        self.idx = {("all", s): [i for i in range(n) if queries[i]["split"] == s] for s in SPLITS}
        for k in KINDS:
            for s in SPLITS:
                self.idx[(k, s)] = [i for i in range(n) if queries[i]["kind"] == k
                                    and queries[i]["split"] == s]
        self._fit, self._out = {}, {}

    def fitted(self, combo):
        if combo not in self._fit:
            tops, hits, _, _ = self.pre[combo[:6]]
            dev = self.idx[("all", "dev")]
            self._fit[combo] = C2.fit(combo[6], [tops[i] for i in dev], [hits[i] for i in dev],
                                      [self.gold_empty[i] for i in dev])
        return self._fit[combo]

    def outcome(self, combo):
        """(correct, rank, prediction) per query; prediction None = abstain."""
        if combo not in self._out:
            tops, hits, ranks, ans = self.pre[combo[:6]]
            f = self.fitted(combo)
            correct, preds = [], []
            for qi in range(len(self.queries)):
                if C.answers(combo[6], tops[qi], f):
                    correct.append(hits[qi])
                    preds.append(ans[qi])
                else:
                    correct.append(self.gold_empty[qi])
                    preds.append(None)
            self._out[combo] = (correct, ranks, preds)
        return self._out[combo]

    def m(self, combo, scope, split):
        return self.metrics(self.outcome(combo)[:2], self.idx[(scope, split)])


# ---------------------------------------------------------------- summaries

def slot_means(rows, opts, value):
    """{slot: {option: mean of value(row) over rows with that option}}; rows are (combo, ...)."""
    out = {}
    for si, slot in enumerate(SLOTS):
        out[slot] = {}
        for o in opts[slot] + ([None] if slot == "s5" else []):
            v = [value(r) for r in rows if r[0][si] == o]
            if v:
                out[slot][o] = sum(v) / len(v)
    return out


def swing(means, slot):
    """max - min over the slot's own options (S5's None, the no-arm setting, is not an option)."""
    v = [x for o, x in means[slot].items() if o is not None]
    return max(v) - min(v)


def combo2_rows(path=COMBO2_TSV):
    """(combo, dev acc, test acc) of every combo2 combination, pooled fits, from its table."""
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            parts = r["combination"].split("/")
            parts[4] = None if parts[4] == "-" else parts[4]
            rows.append((tuple(parts), float(r["pooled_all_dev_acc"]), float(r["pooled_all_test_acc"])))
    return rows


def expectations(rows, opts):
    """E1-E4 on rows of (combo, dev acc, test acc). Returns a dict of numbers and verdicts."""
    by = {r[0]: r for r in rows}
    b = by[BASE]
    n = len(rows)
    better = sum(1 for r in rows if r[2] > b[2])
    means = slot_means(rows, opts, lambda r: r[2])
    sw = {s: swing(means, s) for s in SLOTS}
    top_slot = max(sw, key=sw.get)
    d = means["s6b"]
    return {
        "n": n, "b_dev": b[1], "b_test": b[2], "better": better,
        "b_rank": better + 1, "b_pct": (better + 1) / n,
        "E1": better < 0.10 * n,
        "swing": sw, "top_slot": top_slot, "E2": top_slot == "s6b",
        "s6b": d, "E3": d["fixed"] > d["always"] and d["fixed"] > d["conformal"],
        "E4": abs(b[1] - b[2]) <= 0.05, "gap": b[1] - b[2], "means": means,
    }


def trigger_counts(queries, episodes):
    """How often each Korean-only part fires on LoCoMo text."""
    out = {}
    parsers = {"hs_temporal.parse_window (temporal)": lambda t, n: hs_temporal.parse_window(t, n),
               "hs_temporal_kr.parse_window (temporal_kr)": hs_temporal_kr.parse_window,
               "hs_temporal_kr_week.parse_window (temporal_kr_week)": hs_temporal_kr_week.parse_window}
    for name_, p in parsers.items():
        out[name_] = (sum(1 for q in queries if p(q["text"], q["now"]) is not None), len(queries))
    regexes = {"C2.TIME_WORDS": C2.TIME_WORDS, "C2.RECENT_WORDS": C2.RECENT_WORDS,
               "C2.UPDATE_WORDS": C2.UPDATE_WORDS, "C._TIME_WORDS": C._TIME_WORDS,
               "C._RECENT_WORDS": C._RECENT_WORDS}
    for name_, rx in regexes.items():
        out[name_ + " (queries)"] = (sum(1 for q in queries if rx.search(q["text"])), len(queries))
        out[name_ + " (episodes)"] = (sum(1 for e in episodes if rx.search(e["text"])), len(episodes))
    return out


def fmt(m):
    return f"{m['acc']:.3f} ({m['hits']:>4}/{m['n']:>4})  R@3 {m['r3']:.3f}  MRR {m['mrr']:.3f}"


def check_combo2_b(out):
    """combo2's B on combo2's own data, through combo2's own bench (expected dev 0.710, test 0.680)."""
    t = time.perf_counter()
    bench = B2.Bench2(B2.load(), B.make_kiwi(), C2.tables())
    d, e = bench.m(BASE, "all", "dev"), bench.m(BASE, "all", "test")
    ok = (d["hits"], d["n"], e["hits"], e["n"]) == (213, 300, 204, 300)
    out(f"combo2 check: B on combo2 data dev {fmt(d)}   test {fmt(e)}: "
        f"{'reproduced (0.710 / 0.680)' if ok else 'NOT REPRODUCED'} ({time.perf_counter() - t:.1f} s)")
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", help="write every chain's dev/test numbers, overall and per kind (TSV)")
    ap.add_argument("--jobs", type=int, default=3,
                    help="parallel processes, one conversation each (each needs up to ~4 GB)")
    ap.add_argument("--subset", action="store_true",
                    help="the 90-minute fallback: every 10th chain plus B, plain and combo2's top 10")
    ap.add_argument("--no-combo2-check", action="store_true")
    args = ap.parse_args(argv)
    out = functools.partial(print, flush=True)
    t0 = time.perf_counter()

    if not args.no_combo2_check:
        check_combo2_b(out)
    data = load()
    meta = data["meta"]
    convs = list(meta["per_conversation"])
    opts = B2.options(C2.kept_options())
    combos = B2.combinations(opts)
    if args.subset:
        keep = set(combos[::10]) | {BASE, PLAIN} | set(COMBO2_TOP10)
        combos = [c for c in combos if c in keep]
    assert BASE in combos and PLAIN in combos
    keys = settings(combos)
    out(f"data: LoCoMo {meta['sha256'][:12]}, {meta['n_conversations']} conversations, "
        f"{meta['n_episodes']} episodes, {meta['n_queries']} queries ({meta['n_dropped']} dropped); "
        f"split seed {meta['seed']}")
    out("counts: " + ", ".join(f"{k} {v}" for k, v in meta["counts"].items()))
    out("options: " + "; ".join(f"{k}={','.join(v)}" for k, v in opts.items()))
    out(f"chains: {len(combos)}{' (fallback subset)' if args.subset else ''}; "
        f"(S1..S6a) settings: {len(keys)}")

    # every setting on every conversation (parallel), concatenated in conversation order
    t1 = time.perf_counter()
    # largest conversations first, so the last ones to finish are short
    order = sorted(convs, key=lambda c: -meta["per_conversation"][c]["episodes"]
                   * meta["per_conversation"][c]["queries"])
    jobs = [(conversation_data(data, c), keys) for c in order]
    with mp.get_context("spawn").Pool(args.jobs) as pool:
        done = dict(zip(order, pool.map(_evaluate, jobs, chunksize=1)))
    parts = [done[c] for c in convs]
    del done
    for c, (_, sec, mg) in zip(convs, parts):
        out(f"  {c}: {sec:.1f} s; turns merged into an earlier group per S1: "
            + ", ".join(f"{k} {v}" for k, v in mg.items()))
    out("  merged in all: " + ", ".join(
        f"{k} {sum(p[2][k] for p in parts)}" for k in parts[0][2]) + f" of {meta['n_episodes']} turns")
    queries = [q for c in convs for q in data["queries"] if q["conv"] == c]
    pre = {}
    for k in keys:
        cols = [[], [], [], []]
        for res, _, _ in parts:
            for j in range(4):
                cols[j].extend(res[k][j])
        pre[k] = tuple(cols)
    del parts
    out(f"evaluated in {time.perf_counter() - t1:.1f} s")
    pool_ = Pooled(queries, pre)
    dev, test = pool_.idx[("all", "dev")], pool_.idx[("all", "test")]

    # B and plain
    for label, c in (("B", BASE), ("plain", PLAIN)):
        out(f"\n== {label} {B.name(c)} (pooled dev fit {pool_.fitted(c)})")
        for scope in ("all",) + KINDS:
            out(f"  {scope:<9} dev {fmt(pool_.m(c, scope, 'dev'))}   test {fmt(pool_.m(c, scope, 'test'))}")

    # the whole grid
    rows = [(c, pool_.m(c, "all", "dev")["acc"], pool_.m(c, "all", "test")["acc"]) for c in combos]
    accs = sorted(r[2] for r in rows)
    out(f"\n== all {len(combos)} chains: test acc@1 min {accs[0]:.3f} median "
        f"{statistics.median(accs):.3f} max {accs[-1]:.3f}")

    # top 10 classes by dev (combo2's key: dev hits, dev MRR, fewer components, name)
    cl = B2.classes(combos, lambda c: [pool_.outcome(c)[2][i] for i in dev],
                    lambda c: (B.components(c), B.name(c)))

    def ckey(cm):
        m = pool_.m(cm[0], "all", "dev")
        return (-m["hits"], -round(m["mrr"], 12), B.components(cm[0]), B.name(cm[0]))

    cl.sort(key=ckey)
    rs = B2.resamples(len(test))
    out(f"\n== top 10 classes by dev acc@1 ({len(cl)} classes of identical dev predictions; ties: "
        f"dev MRR, fewer components, name)")
    out(f"{'#':>2}  {'representative (S1/S2/S3/S4/S5/S6a/S6b)':<58} {'n':>4} {'dev':>6} {'test':>6} "
        f"{'MRR dev':>7} {'MRR test':>8}  test 95% CI")
    for k, (rep, mem) in enumerate(cl[:10], 1):
        d, e = pool_.m(rep, "all", "dev"), pool_.m(rep, "all", "test")
        lo, hi = B2.interval(pool_.outcome(rep)[0], test, rs)
        out(f"{k:>2}  {B.name(rep):<58} {len(mem):>4} {d['acc']:>6.3f} {e['acc']:>6.3f} "
            f"{d['mrr']:>7.3f} {e['mrr']:>8.3f}  [{lo:.3f}, {hi:.3f}]")
    blo, bhi = B2.interval(pool_.outcome(BASE)[0], test, rs)
    out(f"  B test 95% [{blo:.3f}, {bhi:.3f}]")

    # per kind: B and the best-dev chain of the kind
    out("\n== per kind: B and the best-dev chain of each kind (dev hits, dev MRR, fewer components, "
        "name); test 95% bootstrap interval, 1000 resamples, seed 7")
    best_kind = {}
    for k in KINDS:
        kt = pool_.idx[(k, "test")]
        krs = B2.resamples(len(kt))

        def kkey(c, k=k):
            m = pool_.m(c, k, "dev")
            return (-m["hits"], -round(m["mrr"], 12), B.components(c), B.name(c))

        best = min(combos, key=kkey)
        best_kind[k] = best
        for label, c in (("B", BASE), ("best", best)):
            d, e = pool_.m(c, k, "dev"), pool_.m(c, k, "test")
            lo, hi = B2.interval(pool_.outcome(c)[0], kt, krs)
            out(f"  {k:<9} {label:<4} {B.name(c):<58} dev {d['acc']:.3f}  test {e['acc']:.3f} "
                f"[{lo:.3f}, {hi:.3f}]")

    # per-slot option means and the expectations, LoCoMo beside combo2
    c2rows = combo2_rows()
    if args.subset:
        c2rows = [r for r in c2rows if r[0] in set(combos)]
    ex, ex2 = expectations(rows, opts), expectations(c2rows, opts)
    dm = slot_means(rows, opts, lambda r: r[1])
    dm2 = slot_means(c2rows, opts, lambda r: r[1])
    out("\n== per-slot option means over chains (acc@1; combo2 from docs/bench/combo2_all.tsv, "
        "pooled fits)")
    out(f"   {'slot':<4} {'option':<17} {'LoCoMo dev':>10} {'LoCoMo test':>11} {'combo2 dev':>10} "
        f"{'combo2 test':>11}")
    for slot in SLOTS:
        for o in ex["means"][slot]:
            out(f"   {slot:<4} {str(o or '-'):<17} {dm[slot][o]:>10.3f} {ex['means'][slot][o]:>11.3f} "
                f"{dm2[slot][o]:>10.3f} {ex2['means'][slot][o]:>11.3f}")
    out("   swing (max - min over the slot's options, test): " + "  ".join(
        f"{s} {ex['swing'][s]:.3f}/{ex2['swing'][s]:.3f}" for s in SLOTS) + "  (LoCoMo/combo2)")

    out("\n== expectations (LoCoMo; combo2 in brackets)")
    out(f"  E1 B test {ex['b_test']:.3f}, {ex['better']} of {ex['n']} chains strictly higher, rank "
        f"{ex['b_rank']} ({ex['b_pct']:.1%}); top 10%: {'holds' if ex['E1'] else 'FAILS'}   "
        f"[combo2: test {ex2['b_test']:.3f}, {ex2['better']} higher, {ex2['b_pct']:.1%}: "
        f"{'holds' if ex2['E1'] else 'fails'}]")
    out(f"  E2 largest swing {ex['top_slot']} {ex['swing'][ex['top_slot']]:.3f}, S6b "
        f"{ex['swing']['s6b']:.3f}: {'holds' if ex['E2'] else 'FAILS'}   [combo2: {ex2['top_slot']} "
        f"{ex2['swing'][ex2['top_slot']]:.3f}, S6b {ex2['swing']['s6b']:.3f}: "
        f"{'holds' if ex2['E2'] else 'fails'}]")
    s, s2 = ex["s6b"], ex2["s6b"]
    out(f"  E3 mean test fixed {s['fixed']:.3f}, always {s['always']:.3f}, conformal "
        f"{s['conformal']:.3f}: {'holds' if ex['E3'] else 'FAILS'}   [combo2: {s2['fixed']:.3f}, "
        f"{s2['always']:.3f}, {s2['conformal']:.3f}: {'holds' if ex2['E3'] else 'fails'}]")
    out(f"  E4 B dev {ex['b_dev']:.3f} test {ex['b_test']:.3f} |gap| {abs(ex['gap']):.3f} <= 0.05: "
        f"{'holds' if ex['E4'] else 'FAILS'}   [combo2: {ex2['b_dev']:.3f}/{ex2['b_test']:.3f} "
        f"|gap| {abs(ex2['gap']):.3f}: {'holds' if ex2['E4'] else 'fails'}]")

    out("\n== Korean-only parts: how often each fires on LoCoMo")
    for k, (hit, n) in trigger_counts(data["queries"], data["episodes"]).items():
        out(f"  {k:<58} {hit:>5} / {n}")

    if args.table:
        with open(args.table, "w", encoding="utf-8") as f:
            cols = [(sc, sp, m) for sc in ("all",) + KINDS for sp in SPLITS for m in ("acc", "r3", "mrr")]
            f.write("combination\tcomponents\t" + "\t".join(f"{a}_{b}_{c}" for a, b, c in cols) + "\n")
            for c in combos:
                f.write(B.name(c) + f"\t{B.components(c)}\t" + "\t".join(
                    f"{pool_.m(c, sc, sp)[m]:.4f}" for sc, sp, m in cols) + "\n")
        out(f"\nfull table written to {args.table}")
    out(f"\ntotal {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
