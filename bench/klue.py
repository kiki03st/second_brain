"""The combo2 combination grid replayed on KLUE-MRC (docs/bench/klue_criteria.md).

    python -m bench.klue [--table docs/bench/klue_all.tsv] [--full-table docs/bench/klue_full.tsv]
                         [--jobs 4]

Data: bench/data/klue/ (converted by its convert.py): one memory store of 5310 paragraphs (run 1)
and 5841 questions (now 2). The chain is combo2's, unchanged, as in bench/locomo.py:

- combo2's cached evaluation (bench.combo2.Bench2 with the combo2 implementation tables
  C2.tables()) gives every query's top score, whether the top group holds a gold paragraph, the
  rank of the first gold group and the top answer, for every (S1..S6a) setting;
- S6b is fitted once on the pooled dev split with C2.fit and applied with C.answers, as combo2
  does for single combinations (bench.locomo.Pooled);
- metrics by bench.combo.Bench.metrics; bootstrap intervals by bench.combo2.resamples/interval.

Size (criteria "Run"): the run first measures the parts on the full store and projects the full
grid; over 90 minutes it runs the whole grid on the seeded sample of 1000 documents
(meta.json "sample") and, on the full set, B, plain, combo2's and LoCoMo's top 10 and B with
each single slot swapped.

Harness-only changes for this store size (results unchanged, see docs/bench/klue.md):

- Queries are evaluated in parallel processes in contiguous chunks (a query's results do not
  depend on the other queries); S1 stores are built once in the parent and handed to the workers.
- S1 contrast: a pair is skipped only when the contrast veto is certain without any similarity
  lookup (negation on one side only, or on both sides a token of the same veto tag, SN / NNP /
  SL, whose form Kiwi's similarity cannot look up and which the other side does not hold as
  often; such a token can only be aligned with a zero score, and two of them, one per side, are
  aligned to each other or to another token of that tag, a veto). Every other pair is decided by
  the original nx_contrast.decide_tokens (through C.S1_RULES' contrast rule), in parallel.
- On the full set only, the PPR arm is computed by FastPPR, the same iteration as
  brain.calc.ppr.personalized_pagerank in numpy (the original takes 50-60 s a query there). It is
  checked against the original on the sample: every PPR setting's per-query outcome must match.

Decisions use the dev split only; test numbers are reported, never used to choose.
"""

import argparse
import collections
import concurrent.futures as cf
import csv
import functools
import hashlib
import json
import multiprocessing as mp
import pickle
import random
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from bench import combo as B
from bench import combo2 as B2
from bench import locomo as L
from brain.calc import combo as C
from brain.calc import combo2 as C2
from brain.calc import nx_contrast

DATA = Path(__file__).resolve().parent / "data" / "klue"
LOCOMO_TSV = Path(__file__).resolve().parent.parent / "docs" / "bench" / "locomo_all.tsv"
KINDS = ("lexical", "paraphrase", "noanswer")
SPLITS = B.SPLITS
SLOTS = C2.SLOTS
BASE = L.BASE
PLAIN = L.PLAIN
COMBO2_TOP10 = L.COMBO2_TOP10
# LoCoMo's top 10 classes by dev, their representatives (docs/bench/locomo.md)
LOCOMO_TOP10 = (
    ("minhash", "bm25", "ppr", "none", "rrf1", "none", "fixed"),
    ("none", "bm25", "ppr", "none", "rrf1", "none", "fixed"),
    ("minhash", "bigram", "ppr", "none", "additive", "none", "fixed"),
    ("none", "bigram", "ppr", "none", "additive", "none", "fixed"),
    ("minhash", "bm25", "ppr", "none", "additive", "none", "fixed"),
    ("none", "bm25", "ppr", "none", "additive", "none", "fixed"),
    ("minhash", "bigram", "ppr", "none", "additive", "none", "always"),
    ("none", "bigram", "ppr", "none", "additive", "none", "always"),
    ("minhash", "bm25", "ppr", "none", "additive", "rerank", "always"),
    ("none", "bm25", "ppr", "none", "additive", "rerank", "always"),
)
LIMIT_MIN = 90
FULL_CHUNKS = 96  # query chunks on the full set (fixed, so a resumed run finds its chunks)


def load(path=DATA):
    path = Path(path)
    read = lambda n: json.loads((path / n).read_text(encoding="utf-8"))  # noqa: E731
    return {"episodes": read("episodes.json"), "queries": read("queries.json"),
            "meta": read("meta.json")}


def subset(data, docs=None):
    """(episodes, queries) of the documents `docs` (None: all) in the shape Bench2 reads:
    episodes (id, run, text, important), queries (id, tier None, split, kind, kinds, text, now,
    gold), file order."""
    keep = (lambda d: True) if docs is None else set(docs).__contains__
    eps = [{k: e[k] for k in B2.EPISODE_FIELDS} for e in data["episodes"] if keep(e["doc"])]
    qs = [{"id": q["id"], "tier": None, "split": q["split"], "kind": q["kind"], "kinds": [q["kind"]],
           "text": q["text"], "now": q["now"], "gold": q["gold"]}
          for q in data["queries"] if keep(q["doc"])]
    return eps, qs


def swaps(base=BASE, opts=None):
    """`base` with each single slot set to each of its other options (S5 follows the arms: None
    without arms, base's fusion when an arm appears)."""
    opts = opts or B2.options(C2.kept_options())
    out = []
    for si, slot in enumerate(SLOTS):
        for o in opts[slot]:
            if o == base[si]:
                continue
            c = list(base)
            c[si] = o
            if c[2] == "none" and c[3] == "none":
                if si == 4:
                    continue
                c[4] = None
            elif c[4] is None:
                c[4] = "additive"
            out.append(tuple(c))
    return out


def full_set_chains(opts):
    return list(dict.fromkeys([BASE, PLAIN, *COMBO2_TOP10, *LOCOMO_TOP10, *swaps(BASE, opts)]))


# ---------------------------------------------------------------- S1 stores

def contrast_prefilter(toks, similar):
    """skip(i, j): True when nx_contrast.decide_tokens(toks[i], toks[j]) is certain to keep the
    pair apart by its veto, without a similarity lookup. `similar(form)` tells whether Kiwi's
    similarity can look the form up (a form it cannot gets no soft match with any other form)."""
    neg = [any(f in nx_contrast.NEGATIONS for f, _ in t) for t in toks]
    cnt = [collections.Counter(f for f, _ in t) for t in toks]
    lone = [collections.Counter((f, g) for f, g in t
                                if g in nx_contrast.CONTRAST_TAGS and not similar(f)) for t in toks]

    def free(a, b, tag):
        # a token of `tag` in a that stays unaligned until the zero-score pairs: its form has
        # no soft match, and b holds it fewer times than a does
        cb = cnt[b]
        return any(g == tag and c > cb.get(f, 0) for (f, g), c in lone[a].items())

    def skip(i, j):
        if not toks[i] or not toks[j]:
            return False
        if neg[i] != neg[j]:
            return True
        return any(free(i, j, t) and free(j, i, t) for t in nx_contrast.CONTRAST_TAGS)

    return skip


def kiwi_can_look_up(kiwi):
    @functools.lru_cache(maxsize=None)
    def similar(form):
        try:
            kiwi.morpheme_similarity(form, form)
            return True
        except Exception:  # noqa: BLE001 - Kiwi raises ValueError for unknown / ambiguous forms
            return False
    return similar


_CW = {}


def _contrast_init(texts):
    from kiwipiepy import Kiwi
    kiwi = Kiwi()  # each text is tokenised once by the rule: no token memo (memory)
    _CW["texts"] = texts
    _CW["kiwi"] = kiwi
    _CW["sim"] = functools.lru_cache(maxsize=500_000)(nx_contrast.kiwi_similarity(kiwi))
    _CW["merges"] = C2.tables()["rules"]["contrast"](texts, kiwi, _CW["sim"])


def _contrast_pairs(pairs):
    """The pairs the original contrast rule merges."""
    m = _CW["merges"]
    out = [(i, j) for i, j in pairs if m(i, j)]
    _CW["sim"].cache_clear()
    return out


def _ingest_task(args):
    episodes, s1 = args
    t = time.perf_counter()
    st = C.ingest(episodes, s1, _CW["kiwi"], None, C2.tables()["rules"])
    return s1, st["root"], time.perf_counter() - t


def _digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def build_stores(episodes, jobs, out, cache=None):
    """{S1 option: store} as Bench2 builds them, and info. hash, jaccard and minhash run the
    original rules in parallel processes; contrast runs the original rule on the pairs the
    prefilter does not skip, in parallel, then C.ingest with those decisions. With `cache` (a
    directory), the S1 roots are kept there and reused by a later run on the same episodes."""
    from kiwipiepy import Kiwi
    t0 = time.perf_counter()
    kiwi = L.TokenMemoKiwi(Kiwi())
    base = C.ingest(episodes, "none", kiwi, None, C2.tables()["rules"])
    path = Path(cache) / f"stores_{_digest(episodes)}.json" if cache else None
    if path and path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        stores = {s: {**base, "root": saved["roots"][s]} for s in C.S1}
        out(f"  S1 stores: loaded from {path} (built by an earlier run: {saved['line']})")
        return stores, saved["info"]
    texts = base["texts"]
    n = len(texts)
    toks = [nx_contrast.tokens(t, kiwi) for t in texts]
    skip = contrast_prefilter(toks, kiwi_can_look_up(kiwi))
    pairs = [(i, j) for j in range(n) for i in range(j) if not skip(i, j)]
    t_pre = time.perf_counter() - t0
    chunks = [pairs[k::32] for k in range(32)]
    files = [Path(cache) / f"contrast_{_digest(texts)}_{k:02d}.json" if cache else None
             for k in range(32)]
    done = {k: json.loads(f.read_text()) for k, f in enumerate(files) if f and f.exists()}
    t1 = time.perf_counter()
    # a process pool that fails (BrokenProcessPool) rather than hangs if a worker is killed;
    # with `cache`, each finished chunk of pairs is kept, so a run cut short resumes
    with cf.ProcessPoolExecutor(jobs, mp.get_context("spawn"), _contrast_init, (texts,)) as pool:
        ing = [pool.submit(_ingest_task, (episodes, s)) for s in ("hash", "jaccard", "minhash")]
        futs = {pool.submit(_contrast_pairs, chunks[k]): k for k in range(32) if k not in done}
        for fut in cf.as_completed(futs):
            k = futs[fut]
            done[k] = fut.result()
            if files[k]:
                files[k].parent.mkdir(parents=True, exist_ok=True)
                files[k].write_text(json.dumps(done[k]))
        merged = {tuple(p) for part in done.values() for p in part}
        roots = {s: (r, sec) for s, r, sec in (f.result() for f in ing)}
    t_c = time.perf_counter() - t1
    rules = dict(C2.tables()["rules"])
    rules["contrast"] = lambda texts_, kiwi_, sim_: (lambda i, j: (i, j) in merged)
    stores = {"none": base}
    stores["contrast"] = {**base, "root": C.ingest(episodes, "contrast", kiwi, None, rules)["root"]}
    for s, (r, _) in roots.items():
        stores[s] = {**base, "root": r}
    stores = {s: stores[s] for s in C.S1}
    info = {"pairs": n * (n - 1) // 2, "checked": len(pairs), "contrast_merging_pairs": len(merged),
            "seconds": time.perf_counter() - t0,
            "merged": {s: sum(1 for j, r in enumerate(st["root"]) if r != j) for s, st in stores.items()}}
    line = (f"{info['merged']} positions merged into an earlier group, of {n}; contrast: "
        f"{info['checked']} of {info['pairs']} pairs left by the prefilter ({t_pre:.1f} s) and "
        f"decided by the original rule, {len(merged)} merge ({t_c:.1f} s with hash/jaccard/minhash "
        f"in parallel: " + ", ".join(f"{s} {sec:.1f} s" for s, (_, sec) in roots.items())
        + f"); {info['seconds']:.1f} s in all")
    out(f"  S1 stores: {line}")
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"roots": {s: st["root"] for s, st in stores.items()},
                                    "info": info, "line": line}), encoding="utf-8")
    return stores, info


# ---------------------------------------------------------------- PPR in numpy

class FastPPR:
    """brain.calc.ppr.episode_scores over brain.calc.ppr.build_graph(ctx['toks']) seeded by
    ctx['qtok'], the same iteration (restart at the query's terms, damping 0.85, L1 change below
    1e-8, at most 1000 iterations) with numpy arrays instead of dicts."""

    def __init__(self, damping=0.85, tol=1e-8, max_iter=1000):
        self.damping, self.tol, self.max_iter = damping, tol, max_iter
        self._g = None

    def graph(self, toks):
        key = (len(toks), id(toks[0]) if toks else None)
        if self._g is None or self._g[0] != key:
            term = {}
            src, dst = [], []
            for i, ts in enumerate(toks):
                for t in dict.fromkeys(ts):
                    k = term.setdefault(t, len(term))
                    src.append(i)
                    dst.append(len(toks) + k)
            n_nodes = len(toks) + len(term)
            s, d = np.array(src + dst, dtype=np.int64), np.array(dst + src, dtype=np.int64)
            deg = np.bincount(s, minlength=n_nodes).astype(float)
            self._g = (key, term, s, d, deg, n_nodes, toks)
        return self._g

    def __call__(self, ctx):
        toks = ctx["toks"]
        _, term, s, d, deg, n_nodes, _ = self.graph(toks)
        n = len(toks)
        seeds = [n + term[t] for t in dict.fromkeys(ctx["qtok"]) if t in term]
        if not seeds:
            return [0.0] * n
        restart = np.zeros(n_nodes)
        restart[seeds] = 1.0 / len(seeds)
        p = restart.copy()
        safe = np.where(deg > 0, deg, 1.0)
        lone = deg == 0
        for _ in range(self.max_iter):
            share = np.where(lone, 0.0, self.damping * p / safe)
            nxt = (1 - self.damping) * restart + np.bincount(d, weights=share[s], minlength=n_nodes)
            dangling = p[lone].sum()
            if dangling:
                nxt += self.damping * dangling * restart
            diff = np.abs(nxt - p).sum()
            p = nxt
            if diff < self.tol:
                break
        return p[:n].tolist()


# ---------------------------------------------------------------- evaluation

_W = {}


def _worker_init(episodes, stores, fast_ppr):
    from kiwipiepy import Kiwi
    _W["episodes"] = episodes
    _W["stores"] = stores
    _W["kiwi"] = L.TokenMemoKiwi(Kiwi())
    tabs = C2.tables()
    if fast_ppr:
        tabs = {k: dict(v) for k, v in tabs.items()}
        tabs["arms"]["ppr"] = FastPPR()
    _W["tabs"] = tabs


def _evaluate(args):
    """Every setting's per-query (tops, hits, ranks, answers) on one chunk of queries."""
    queries, keys = args
    t0 = time.perf_counter()
    bench = B2.Bench2({"episodes": _W["episodes"], "queries": queries}, _W["kiwi"], _W["tabs"])
    bench._stores = dict(_W["stores"])
    out = {}
    for k in keys:
        tops, hits, ranks = bench.pre(k)
        out[k] = (tops, hits, ranks, bench._ans[k])
    return out, time.perf_counter() - t0


def evaluate(episodes, queries, stores, keys, jobs, fast_ppr, n_chunks=None, cache=None,
             out=None):
    """{setting: (tops, hits, ranks, answers)} over `queries` in order, and the chunk seconds.
    With `cache` (a directory) each finished chunk is kept there, and a later run with the same
    inputs computes only the chunks not yet kept (a run cut short, e.g. by a worker killed for
    memory, resumes)."""
    n_chunks = n_chunks or max(1, min(len(queries), jobs * 8))
    bounds = [round(k * len(queries) / n_chunks) for k in range(n_chunks + 1)]
    chunks = [queries[bounds[k]:bounds[k + 1]] for k in range(n_chunks)]
    tag = _digest(episodes, queries, keys, fast_ppr, n_chunks,
                  {s: st["root"] for s, st in stores.items()})
    files = [Path(cache) / f"chunk_{tag}_{k:03d}.pkl" if cache else None for k in range(n_chunks)]
    parts = [None] * n_chunks
    for k, f in enumerate(files):
        if f and f.exists():
            parts[k] = pickle.loads(f.read_bytes())
    todo = [k for k in range(n_chunks) if parts[k] is None]
    if out and cache:
        out(f"  chunks: {n_chunks - len(todo)} of {n_chunks} loaded from {cache}, {len(todo)} to compute")
    if todo:
        # the order of chunks does not change any result
        with cf.ProcessPoolExecutor(jobs, mp.get_context("spawn"), _worker_init,
                                    (episodes, stores, fast_ppr)) as pool:
            futs = {pool.submit(_evaluate, (chunks[k], keys)): k for k in todo}
            for fut in cf.as_completed(futs):
                k = futs[fut]
                parts[k] = fut.result()
                if files[k]:
                    files[k].parent.mkdir(parents=True, exist_ok=True)
                    tmp = files[k].with_suffix(".tmp")
                    tmp.write_bytes(pickle.dumps(parts[k]))
                    tmp.replace(files[k])
    pre = {}
    for k in keys:
        cols = [[], [], [], []]
        for res, _ in parts:
            for j in range(4):
                cols[j].extend(res[k][j])
        pre[k] = tuple(cols)
    return pre, [sec for _, sec in parts]


class Pooled(L.Pooled):
    """bench.locomo.Pooled with KLUE's kinds."""

    def __init__(self, queries, pre):
        super().__init__(queries, pre)
        n = len(queries)
        for k in KINDS:
            for s in SPLITS:
                self.idx[(k, s)] = [i for i in range(n) if queries[i]["kind"] == k
                                    and queries[i]["split"] == s]


# ---------------------------------------------------------------- projection

def project(data, jobs, n_settings, out, n_q=20, n_ppr=2, seed=7):
    """Measured cost of each part on the full store, and the projected wall time of the full grid
    (seconds)."""
    from kiwipiepy import Kiwi
    eps, qs = subset(data)
    qs = random.Random(seed).sample(qs, n_q)
    kiwi = L.TokenMemoKiwi(Kiwi())
    bench = B2.Bench2({"episodes": eps, "queries": qs}, kiwi, C2.tables())
    t = time.perf_counter()
    bench.store("none")
    tok = time.perf_counter() - t
    per = {}
    for label, f in (("ctx bigram", lambda q: bench.ctx(q, "bigram")),
                     ("ctx bm25", lambda q: bench.ctx(q, "bm25")),
                     ("entity bigram", lambda q: bench.arm(q, "bigram", "entity")),
                     ("entity bm25", lambda q: bench.arm(q, "bm25", "entity"))):
        t = time.perf_counter()
        for q in range(n_q):
            f(q)
        per[label] = (time.perf_counter() - t) / n_q
    for a in ("temporal", "temporal_kr", "temporal_kr_week"):
        for s2 in ("bigram", "bm25"):
            for q in range(n_q):
                bench.arm(q, s2, a)
    t = time.perf_counter()
    for q in range(n_ppr):
        bench.arm(q, "bm25", "ppr")
    per["ppr (original)"] = (time.perf_counter() - t) / n_ppr
    keep = bench.queries
    bench.queries = keep[:n_ppr]
    t = time.perf_counter()
    probe = [("none", "bm25", "ppr", "temporal_kr_week", "additive", "rerank"),
             ("none", "bigram", "ppr", "temporal", "rrf60", "actr")]
    for k in probe:
        bench.pre(k)
    per["one setting (pre)"] = (time.perf_counter() - t) / n_ppr / len(probe)
    bench.queries = keep
    nq = len(data["queries"])
    cpu = {k: v * nq for k, v in per.items()}
    cpu["all settings (pre)"] = cpu.pop("one setting (pre)") * n_settings
    n = len(eps)
    total = sum(cpu.values())
    out(f"  full store: {n} paragraphs, {nq} queries; tokenising the store {tok:.1f} s; "
        f"measured on {n_q} queries ({n_ppr} for PPR and the settings), seconds per query: "
        + ", ".join(f"{k} {v:.3f}" for k, v in per.items()))
    out("  projected CPU for the full grid: " + ", ".join(f"{k} {v / 3600:.1f} h" for k, v in cpu.items())
        + f"; S1 contrast over {n * (n - 1) // 2} pairs (measured 60-85 ms a pair before the "
        f"prefilter) not counted")
    wall = total / jobs
    out(f"  projected wall time of the full grid with {jobs} processes: {wall / 60:.0f} min "
        f"(limit {LIMIT_MIN} min)")
    return wall


# ---------------------------------------------------------------- reports

def rows_of(pool_, combos):
    return [(c, pool_.m(c, "all", "dev")["acc"], pool_.m(c, "all", "test")["acc"]) for c in combos]


def table_rows(path):
    """(combo, dev acc, test acc) of every chain of a TSV written by bench.locomo / bench.klue."""
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            parts = r["combination"].split("/")
            parts[4] = None if parts[4] == "-" else parts[4]
            rows.append((tuple(parts), float(r["all_dev_acc"]), float(r["all_test_acc"])))
    return rows


def write_table(path, pool_, combos):
    with open(path, "w", encoding="utf-8") as f:
        cols = [(sc, sp, m) for sc in ("all",) + KINDS for sp in SPLITS for m in ("acc", "r3", "mrr")]
        f.write("combination\tcomponents\t" + "\t".join(f"{a}_{b}_{c}" for a, b, c in cols) + "\n")
        for c in combos:
            f.write(B.name(c) + f"\t{B.components(c)}\t" + "\t".join(
                f"{pool_.m(c, sc, sp)[m]:.4f}" for sc, sp, m in cols) + "\n")


def report_set(label, pool_, combos, out, top=True):
    """B, plain, the grid summary, the top 10 classes, the per-kind best chains."""
    fmt = L.fmt
    dev, test = pool_.idx[("all", "dev")], pool_.idx[("all", "test")]
    floor = len(pool_.idx[("noanswer", "test")]) / len(test)
    out(f"\n== [{label}] always-abstain floor: noanswer share of test {floor:.3f} "
        f"({len(pool_.idx[('noanswer', 'test')])}/{len(test)}); dev "
        f"{len(pool_.idx[('noanswer', 'dev')]) / len(dev):.3f}")
    rs = B2.resamples(len(test))
    for name_, c in (("B", BASE), ("plain", PLAIN)):
        lo, hi = B2.interval(pool_.outcome(c)[0], test, rs)
        out(f"\n== [{label}] {name_} {B.name(c)} (pooled dev fit {pool_.fitted(c)}); test 95% "
            f"[{lo:.3f}, {hi:.3f}]")
        for scope in ("all",) + KINDS:
            out(f"  {scope:<10} dev {fmt(pool_.m(c, scope, 'dev'))}   test {fmt(pool_.m(c, scope, 'test'))}")
    rows = rows_of(pool_, combos)
    accs = sorted(r[2] for r in rows)
    out(f"\n== [{label}] all {len(combos)} chains: test acc@1 min {accs[0]:.3f} median "
        f"{statistics.median(accs):.3f} max {accs[-1]:.3f}")
    if top:
        cl = B2.classes(combos, lambda c: [pool_.outcome(c)[2][i] for i in dev],
                        lambda c: (B.components(c), B.name(c)))

        def ckey(cm):
            m = pool_.m(cm[0], "all", "dev")
            return (-m["hits"], -round(m["mrr"], 12), B.components(cm[0]), B.name(cm[0]))

        cl.sort(key=ckey)
        out(f"\n== [{label}] top 10 classes by dev acc@1 ({len(cl)} classes of identical dev "
            f"predictions; ties: dev MRR, fewer components, name)")
        out(f"{'#':>2}  {'representative (S1/S2/S3/S4/S5/S6a/S6b)':<60} {'n':>4} {'dev':>6} "
            f"{'test':>6} {'MRR dev':>7} {'MRR test':>8}  test 95% CI")
        for k, (rep, mem) in enumerate(cl[:10], 1):
            d, e = pool_.m(rep, "all", "dev"), pool_.m(rep, "all", "test")
            lo, hi = B2.interval(pool_.outcome(rep)[0], test, rs)
            out(f"{k:>2}  {B.name(rep):<60} {len(mem):>4} {d['acc']:>6.3f} {e['acc']:>6.3f} "
                f"{d['mrr']:>7.3f} {e['mrr']:>8.3f}  [{lo:.3f}, {hi:.3f}]")
    out(f"\n== [{label}] per kind: B and the best-dev chain of each kind (dev hits, dev MRR, fewer "
        f"components, name); test 95% bootstrap interval, 1000 resamples, seed 7")
    for k in KINDS:
        kt = pool_.idx[(k, "test")]
        krs = B2.resamples(len(kt))

        def kkey(c, k=k):
            m = pool_.m(c, k, "dev")
            return (-m["hits"], -round(m["mrr"], 12), B.components(c), B.name(c))

        best = min(combos, key=kkey)
        for name_, c in (("B", BASE), ("best", best)):
            d, e = pool_.m(c, k, "dev"), pool_.m(c, k, "test")
            lo, hi = B2.interval(pool_.outcome(c)[0], kt, krs)
            out(f"  {k:<10} {name_:<4} {B.name(c):<60} dev {d['acc']:.3f}  test {e['acc']:.3f} "
                f"[{lo:.3f}, {hi:.3f}]")
    return rows


def e1_e4(rows):
    by = {r[0]: r for r in rows}
    b = by[BASE]
    better = sum(1 for r in rows if r[2] > b[2])
    ties = sum(1 for r in rows if r[2] == b[2]) - 1
    return {"n": len(rows), "b_dev": b[1], "b_test": b[2], "better": better, "ties": ties,
            "E1": better < 0.10 * len(rows), "gap": b[1] - b[2], "E4": abs(b[1] - b[2]) <= 0.05}


def report_expectations(rows, pool_, opts, out, full_rows=None, full_pool=None):
    ex = L.expectations(rows, opts)
    e14 = e1_e4(rows)
    c2 = L.combo2_rows()
    lo_rows = table_rows(LOCOMO_TSV)
    m_c2 = L.slot_means(c2, opts, lambda r: r[2])
    m_lo = L.slot_means(lo_rows, opts, lambda r: r[2])
    dm = L.slot_means(rows, opts, lambda r: r[1])
    dm_c2 = L.slot_means(c2, opts, lambda r: r[1])
    dm_lo = L.slot_means(lo_rows, opts, lambda r: r[1])
    out("\n== [sample grid] per-slot option means over chains (acc@1; combo2 and LoCoMo from "
        "docs/bench/combo2_all.tsv and docs/bench/locomo_all.tsv)")
    out(f"   {'slot':<4} {'option':<17} {'KLUE dev':>8} {'KLUE test':>9} {'combo2 dev':>10} "
        f"{'combo2 test':>11} {'LoCoMo dev':>10} {'LoCoMo test':>11}")
    for slot in SLOTS:
        for o in ex["means"][slot]:
            out(f"   {slot:<4} {str(o or '-'):<17} {dm[slot][o]:>8.3f} {ex['means'][slot][o]:>9.3f} "
                f"{dm_c2[slot][o]:>10.3f} {m_c2[slot][o]:>11.3f} {dm_lo[slot][o]:>10.3f} "
                f"{m_lo[slot][o]:>11.3f}")
    sw2 = {s: L.swing(m_c2, s) for s in SLOTS}
    swl = {s: L.swing(m_lo, s) for s in SLOTS}
    out("   swing (test, max - min over the slot's options) KLUE/combo2/LoCoMo: " + "  ".join(
        f"{s} {ex['swing'][s]:.3f}/{sw2[s]:.3f}/{swl[s]:.3f}" for s in SLOTS))

    s = ex["s6b"]
    s2 = ex["means"]["s2"]
    out("\n== expectations (sample grid; the full set where it applies)")
    out(f"  E1 B test {ex['b_test']:.3f}, {ex['better']} of {ex['n']} chains strictly higher "
        f"({e14['ties']} tie), rank {ex['b_rank']} ({ex['b_pct']:.1%}); top 10%: "
        f"{'holds' if ex['E1'] else 'FAILS'}")
    if full_rows:
        f14 = e1_e4(full_rows)
        out(f"     full set: B test {f14['b_test']:.3f}, {f14['better']} of {f14['n']} chains run "
            f"strictly higher ({f14['ties']} tie): {'holds' if f14['E1'] else 'FAILS'}")
    out(f"  E2 largest swing {ex['top_slot']} {ex['swing'][ex['top_slot']]:.3f}, S6b "
        f"{ex['swing']['s6b']:.3f}: {'holds' if ex['E2'] else 'FAILS'}")
    out(f"  E3 mean test fixed {s['fixed']:.3f}, always {s['always']:.3f}, conformal "
        f"{s['conformal']:.3f}: {'holds' if ex['E3'] else 'FAILS'}")
    out(f"  E4 B dev {ex['b_dev']:.3f} test {ex['b_test']:.3f} |gap| {abs(ex['gap']):.3f} <= 0.05: "
        f"{'holds' if ex['E4'] else 'FAILS'}")
    if full_rows:
        out(f"     full set: B dev {f14['b_dev']:.3f} test {f14['b_test']:.3f} |gap| "
            f"{abs(f14['gap']):.3f}: {'holds' if f14['E4'] else 'FAILS'}")
    e5 = s2["bm25"] > s2["bigram"]
    out(f"  E5 S2 mean test bm25 {s2['bm25']:.3f} vs bigram {s2['bigram']:.3f}: "
        f"{'holds' if e5 else 'FAILS'}; B test by kind: " + ", ".join(
            f"{k} {pool_.m(BASE, k, 'test')['acc']:.3f}" for k in KINDS)
        + (("; full set: " + ", ".join(f"{k} {full_pool.m(BASE, k, 'test')['acc']:.3f}"
                                         for k in KINDS)) if full_pool else ""))
    return ex


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", help="sample grid: every chain's dev/test numbers, overall and per kind (TSV)")
    ap.add_argument("--full-table", help="full set: the chains run there (TSV)")
    ap.add_argument("--jobs", type=int, default=4, help="parallel processes (sample grid)")
    ap.add_argument("--full-jobs", type=int, default=3,
                    help="parallel processes on the full set (each needs up to ~3 GB)")
    ap.add_argument("--no-combo2-check", action="store_true")
    ap.add_argument("--cache", help="directory for S1 roots and finished query chunks, so a run "
                                    "cut short resumes (results do not depend on it)")
    ap.add_argument("--grid", choices=("auto", "full", "sample"), default="auto",
                    help="auto: the full grid on the full set if projected under 90 minutes, else "
                         "the sample grid and the chosen chains on the full set")
    args = ap.parse_args(argv)
    out = functools.partial(print, flush=True)
    t0 = time.perf_counter()

    if not args.no_combo2_check:
        L.check_combo2_b(out)
    data = load()
    meta = data["meta"]
    opts = B2.options(C2.kept_options())
    combos = B2.combinations(opts)
    keys = L.settings(combos)
    assert BASE in combos and PLAIN in combos
    out(f"data: KLUE-MRC {meta['version']} dev {meta['sha256'][:12]}, {meta['n_documents']} documents, "
        f"{meta['n_episodes']} paragraphs, {meta['n_queries']} queries; split seed {meta['seed']}")
    out("counts: " + ", ".join(f"{k} {v}" for k, v in meta["counts"].items()))
    out("options: " + "; ".join(f"{k}={','.join(v)}" for k, v in opts.items()))
    out(f"grid: {len(combos)} chains, {len(keys)} (S1..S6a) settings")

    out("\n== projection (full grid on the full set)")
    t = time.perf_counter()
    wall = project(data, args.jobs, len(keys), out)
    grid = args.grid if args.grid != "auto" else ("full" if wall / 60 <= LIMIT_MIN else "sample")
    out(f"  -> {'the full grid on the full set' if grid == 'full' else 'the sample grid, and the chosen chains on the full set'} "
        f"({time.perf_counter() - t:.1f} s)")

    if grid == "full":
        eps, qs = subset(data)
        out("\n== full set: full grid")
        stores, _ = build_stores(eps, args.jobs, out, args.cache)
        t = time.perf_counter()
        pre, secs = evaluate(eps, qs, stores, keys, args.jobs, fast_ppr=False, cache=args.cache, out=out)
        out(f"  evaluated in {time.perf_counter() - t:.1f} s")
        pool_ = Pooled(qs, pre)
        rows = report_set("full set", pool_, combos, out)
        report_expectations(rows, pool_, opts, out)
        full_rows = None
    else:
        sm = meta["sample"]
        eps, qs = subset(data, sm["documents"])
        out(f"\n== sample: {sm['n_documents']} documents (seed {sm['seed']}), {len(eps)} paragraphs, "
            f"{len(qs)} queries; " + ", ".join(
                f"{k}/{s} {sum(1 for q in qs if q['kind'] == k and q['split'] == s)}"
                for k in KINDS for s in SPLITS))
        stores, _ = build_stores(eps, args.jobs, out, args.cache)
        t = time.perf_counter()
        pre, secs = evaluate(eps, qs, stores, keys, args.jobs, fast_ppr=False, cache=args.cache, out=out)
        out(f"  evaluated the full grid in {time.perf_counter() - t:.1f} s (chunks {min(secs):.0f}-"
            f"{max(secs):.0f} s)")
        pool_ = Pooled(qs, pre)
        rows = report_set("sample grid", pool_, combos, out)

        # FastPPR against the original PPR on the sample, every setting with a PPR arm
        pkeys = [k for k in keys if k[2] == "ppr"]
        t = time.perf_counter()
        pre_f, _ = evaluate(eps, qs, stores, pkeys, args.jobs, fast_ppr=True, cache=args.cache, out=out)
        pool_f = Pooled(qs, {**pre, **pre_f})
        pc = [c for c in combos if c[2] == "ppr"]
        same_q = sum(1 for k in pkeys for x, y in zip(zip(*pre[k][1:]), zip(*pre_f[k][1:])) if x == y)
        gap = max((abs(x - y) for k in pkeys for x, y in zip(pre[k][0], pre_f[k][0])
                   if np.isfinite(x) or np.isfinite(y)), default=0.0)
        chain_diff = [c for c in pc if pool_.outcome(c)[0] != pool_f.outcome(c)[0]
                      or pool_.outcome(c)[2] != pool_f.outcome(c)[2]]
        out(f"\n== FastPPR check on the sample ({time.perf_counter() - t:.1f} s): {len(pkeys)} PPR "
            f"settings x {len(qs)} queries, (hit, rank, answer) equal in {same_q} of "
            f"{len(pkeys) * len(qs)}; largest top-score difference {gap:.2e}; {len(chain_diff)} of "
            f"{len(pc)} PPR chains differ in any query's outcome or answer after their own fit")
        del pool_f, pre_f

        # the chosen chains on the full set
        chosen = full_set_chains(opts)
        ckeys = L.settings(chosen)
        feps, fqs = subset(data)
        out(f"\n== full set: {len(chosen)} chains (B, plain, combo2's top 10, LoCoMo's top 10, B with "
            f"each slot swapped), {len(ckeys)} settings, {len(feps)} paragraphs, {len(fqs)} queries; "
            f"PPR by FastPPR")
        fstores, _ = build_stores(feps, args.full_jobs, out, args.cache)
        t = time.perf_counter()
        fpre, fsecs = evaluate(feps, fqs, fstores, ckeys, args.full_jobs, fast_ppr=True,
                               n_chunks=FULL_CHUNKS, cache=args.cache, out=out)
        out(f"  evaluated in {time.perf_counter() - t:.1f} s (chunks {min(fsecs):.0f}-{max(fsecs):.0f} s)")
        full_pool = Pooled(fqs, fpre)
        full_rows = report_set("full set", full_pool, chosen, out)
        out("\n== [full set] every chain run (dev, test acc@1; R@3 / MRR test)")
        for c in sorted(chosen, key=lambda c: (-full_pool.m(c, "all", "dev")["hits"], B.name(c))):
            d, e = full_pool.m(c, "all", "dev"), full_pool.m(c, "all", "test")
            tag = ("B" if c == BASE else "plain" if c == PLAIN else
                   "+".join(x for x, s in (("combo2", COMBO2_TOP10), ("LoCoMo", LOCOMO_TOP10)) if c in s)
                   or "swap")
            out(f"  {B.name(c):<60} {tag:<13} dev {d['acc']:.3f}  test {e['acc']:.3f}  "
                f"R@3 {e['r3']:.3f}  MRR {e['mrr']:.3f}")
        report_expectations(rows, pool_, opts, out, full_rows, full_pool)
        if args.full_table:
            write_table(args.full_table, full_pool, chosen)
            out(f"\nfull-set table written to {args.full_table}")

    out("\n== Korean-only parts: how often each fires on KLUE-MRC (all queries and paragraphs)")
    for k, (hit, n) in L.trigger_counts(data["queries"], data["episodes"]).items():
        out(f"  {k:<58} {hit:>5} / {n}")
    if args.table:
        write_table(args.table, pool_, combos)
        out(f"\n{'sample-grid' if grid == 'sample' else 'full'} table written to {args.table}")
    out(f"\ntotal {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
