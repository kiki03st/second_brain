"""Evaluate the retrieval harness for the RRSI loop (docs/bench/rrsi_criteria.md).

    python -m bench.rrsi_eval --set evolve|id|ood [--harness-root PATH] [--runs 3]
                              [--traces N] [--traces-out FILE] [--json OUT]
                              [--jobs N] [--label A] [--edits EDITS.json] [--commit SHA]
                              [--diff FILE]
    python -m bench.rrsi_eval --set evolve|id|ood --chain s1/s2/s3/s4/s5/s6a/s6b [--json OUT]
    python -m bench.rrsi_eval --argmax [--json OUT]

Sets (accuracy@1: the top group holds a gold id, or the query has no gold and the harness
abstains):

  evolve  combo2 dev (300) and LoCoMo dev (987): the only data the loop scores
  id      combo2 test and LoCoMo test: ID held-out, never used in selection
  ood     KLUE-MRC, all queries (bench/data/klue/, from claude/calc-klue)

S = mean of the per-set accuracies@1 (equal weight). The answer decision is calibrated, per data
set, on that data set's dev queries (as combo2 does for single combinations); for evolve these
are the scored queries themselves. C = mean wall seconds per searched query, the median of
--runs timed runs, each from a fresh analyser memo (build + search + calibrate + decide); the
runs must give identical outcomes, else the harness is not deterministic (exit 3).

--jobs N searches the stores (combo2: 1, LoCoMo: 10, KLUE: 1) in N processes.

--harness-root PATH evaluates brain/calc/harness/ of another checkout (a candidate's worktree)
with this checkout's evaluator, data and technique modules. --chain scores one combo2-grid chain
through the same evaluator (brain.calc.combo with the combo2 tables). --argmax finds the chain of
the 5100 with the best evolve S from the grid tables written by bench.combo2 and bench.locomo
(docs/bench/combo2_all.tsv pooled dev, docs/bench/locomo_all.tsv dev; hits recovered exactly
from the 4-decimal accuracies); ties: fewer components, then name.

--traces N writes, from the evolve set only, up to N failing and 5 passing traces (query, top-3
texts, scores, decision) and per-kind failure counts for the analyst.
"""

import argparse
import csv
import functools
import hashlib
import importlib.util
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "bench" / "data"
KLUE = DATA / "klue"
COMBO2_TSV = ROOT / "docs" / "bench" / "combo2_all.tsv"
LOCOMO_TSV = ROOT / "docs" / "bench" / "locomo_all.tsv"
EPISODE_FIELDS = ("id", "run", "text", "important")

# set -> [(data set, scored split)]; "all" = every query
SETS = {"evolve": [("combo2", "dev"), ("locomo", "dev")],
        "id": [("combo2", "test"), ("locomo", "test")],
        "ood": [("klue", "all")]}
N_PASSING = 5
TRACE_SEED = 7


# ---------------------------------------------------------------- data

def _store(episodes, queries):
    return {"episodes": [{k: e[k] for k in EPISODE_FIELDS} for e in episodes],
            "queries": [{"text": q["text"], "now": q["now"], "gold": list(q["gold"]),
                         "kind": q["kind"], "split": q["split"], "id": q["id"]} for q in queries]}


def load_data(name):
    """A data set as a list of memory stores, each {episodes, queries}; a query is searched only
    in its own store."""
    if name == "combo2":
        from bench import combo2 as B2
        d = B2.load()
        return [_store(d["episodes"], d["queries"])]
    if name == "locomo":
        from bench import locomo as L
        d = L.load()
        return [_store([e for e in d["episodes"] if e["conv"] == c],
                       [q for q in d["queries"] if q["conv"] == c])
                for c in d["meta"]["per_conversation"]]
    if name == "klue":
        if not (KLUE / "queries.json").exists():
            raise SystemExit(f"--set ood needs KLUE-MRC at {KLUE.relative_to(ROOT)}/ (episodes.json, "
                             "queries.json) from branch claude/calc-klue; it is not there yet")
        read = lambda n: json.loads((KLUE / n).read_text(encoding="utf-8"))  # noqa: E731
        return [_store(read("episodes.json"), read("queries.json"))]
    raise ValueError(name)


# ---------------------------------------------------------------- harnesses

def load_harness(root=None):
    """brain.calc.harness of this checkout, or of the checkout at `root` (loaded under the same
    module name; its imports of other brain modules resolve to this checkout's)."""
    if root is None:
        import brain.calc.harness as h
        return h
    pkg = Path(root).resolve() / "brain" / "calc" / "harness"
    if not (pkg / "__init__.py").exists():
        raise SystemExit(f"no harness at {pkg}")
    import brain.calc  # noqa: F401  (the parent package, from this checkout)
    for k in [k for k in sys.modules if k == "brain.calc.harness" or k.startswith("brain.calc.harness.")]:
        del sys.modules[k]
    spec = importlib.util.spec_from_file_location("brain.calc.harness", pkg / "__init__.py",
                                                  submodule_search_locations=[str(pkg)])
    mod = importlib.util.module_from_spec(spec)
    sys.modules["brain.calc.harness"] = mod
    spec.loader.exec_module(mod)
    return mod


def harness_digest(root=None):
    """sha256 over the harness package's .py files (relative path and bytes), first 16 hex."""
    pkg = (Path(root).resolve() if root else ROOT) / "brain" / "calc" / "harness"
    h = hashlib.sha256()
    for p in sorted(pkg.rglob("*.py")):
        h.update(str(p.relative_to(pkg)).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:16]


class ChainHarness:
    """A combo2-grid chain behind the harness interface: brain.calc.combo with the combo2
    implementation tables, S6b fitted with combo2's fit (as bench.combo2 / bench.locomo)."""

    def __init__(self, chain):
        from brain.calc import combo2 as C2
        self.chain = tuple(None if x in ("-", "None") else x for x in chain)
        if len(self.chain) != 7:
            raise SystemExit("a chain has 7 slots: s1/s2/s3/s4/s5/s6a/s6b")
        self.tabs = C2.tables()

    def build(self, episodes, kiwi):
        from brain.calc import combo as C
        from brain.calc import nx_contrast
        from bench.combo import MemoKiwi
        k = MemoKiwi(kiwi)
        sim = functools.lru_cache(maxsize=None)(nx_contrast.kiwi_similarity(k))
        st = C.ingest(episodes, self.chain[0], k, sim, self.tabs["rules"])
        st["kiwi"] = k
        return st

    def search(self, store, query, now):
        from brain.calc import combo as C
        nv, scores = C.episode_scores(self.chain, store, query, now, store["kiwi"],
                                      self.tabs["arms"])
        root = store["root"][:nv]
        ranked = C.ranked_groups(C.group_candidates(scores, root), store, now, self.chain[5],
                                 self.tabs["rescore"])
        members = {}
        for pos, g in enumerate(root):
            members.setdefault(g, []).append(store["ids"][pos])
        return [(s, members[g]) for s, g in ranked]

    def calibrate(self, rankings, correct_if_answered, no_answer):
        from brain.calc import combo2 as C2
        tops = [r[0][0] if r else -math.inf for r in rankings]
        return C2.fit(self.chain[6], tops, correct_if_answered, no_answer)

    def decide(self, ranking, params):
        from brain.calc import combo as C
        return C.answers(self.chain[6], ranking[0][0] if ranking else -math.inf, params)


def chain_name(chain):
    return "/".join(x or "-" for x in chain)


# ---------------------------------------------------------------- evaluation

def _wanted(q, split):
    return q["split"] == "dev" or split == "all" or q["split"] == split


def search_store(h, st, split, kiwi):
    """Build one store and search its dev queries and the queries of `split`. Returns (rows,
    seconds): per query its ranking, the rank of the first group holding a gold id (0: none),
    whether that is the top group, and the representative texts of the top 3."""
    t0 = time.perf_counter()
    qs = [q for q in st["queries"] if _wanted(q, split)]
    rows = []
    if qs:
        store = h.build(st["episodes"], kiwi)
        for q in qs:
            ranking = h.search(store, q["text"], q["now"])
            gold = set(q["gold"])
            rank = next((k for k, (_, m) in enumerate(ranking, 1) if gold & set(m)), 0)
            rows.append({"q": q, "ranking": ranking, "rank": rank, "hit": rank == 1,
                         "no_answer": not gold})
        del store
    sec = time.perf_counter() - t0
    texts = {e["id"]: e["text"] for e in st["episodes"]}
    for r in rows:
        r["top3"] = [(s, len(m), texts[m[-1]]) for s, m in r["ranking"][:3]]
    return rows, sec


def _job(args):
    """Worker: one store with its own analyser (built outside the timed part)."""
    spec, st, split = args
    h = ChainHarness(spec[1]) if spec[0] == "chain" else load_harness(spec[1])
    return search_store(h, st, split, _kiwi())


def evaluate_data(h, stores, split, kiwi, pool=None, spec=None):
    """One pass over one data set: the calibration (dev) and scored rows, the calibration params,
    the number of searched queries and the seconds taken (the sum over stores of build + search,
    plus calibrate + decide; so it does not depend on the number of processes)."""
    if pool is None:
        parts = [search_store(h, st, split, kiwi) for st in stores]
    else:
        parts = list(pool.map(_job, [(spec, st, split) for st in stores]))
    rows = [r for rs, _ in parts for r in rs]
    t0 = time.perf_counter()
    calib = [r for r in rows if r["q"]["split"] == "dev"]
    scored = [r for r in rows if split == "all" or r["q"]["split"] == split]
    params = h.calibrate([r["ranking"] for r in calib], [r["hit"] for r in calib],
                         [r["no_answer"] for r in calib])
    for r in scored:
        r["answered"] = bool(h.decide(r["ranking"], params))
        r["correct"] = r["hit"] if r["answered"] else r["no_answer"]
    sec = sum(x for _, x in parts) + time.perf_counter() - t0
    for r in rows:
        del r["ranking"]
    return scored, params, len(rows), sec


def metrics(rows):
    ans = [r for r in rows if not r["no_answer"]]
    return {"n": len(rows), "hits": sum(r["correct"] for r in rows),
            "acc": sum(r["correct"] for r in rows) / len(rows) if rows else 0.0,
            "r3": sum(1 for r in ans if 0 < r["rank"] <= 3) / len(ans) if ans else 0.0,
            "mrr": sum(1 / r["rank"] for r in ans if r["rank"]) / len(ans) if ans else 0.0}


def _jsonable(params):
    return {k: (None if isinstance(v, float) and math.isinf(v) else v) for k, v in params.items()
            if not isinstance(v, list)}


def evaluate(h, set_name, runs=3, jobs=1, spec=None):
    """Score harness `h` on a set. Returns (result dict, rows per data set of the first run).
    With jobs > 1 the stores are searched in `jobs` processes (`spec` names the harness for
    them: ("root", path or None) or ("chain", slots))."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    kiwi = _kiwi() if jobs <= 1 else None
    # a worker killed (e.g. out of memory) raises BrokenProcessPool instead of hanging
    pool = (ProcessPoolExecutor(jobs, mp_context=mp.get_context("spawn")) if jobs > 1 else None)
    datas = {name: load_data(name) for name, _ in SETS[set_name]}
    times, first, signature = [], None, None
    for _ in range(max(1, runs)):
        total, searched, per, sig = 0.0, 0, {}, []
        for name, split in SETS[set_name]:
            rows, params, n, sec = evaluate_data(h, datas[name], split, kiwi, pool, spec)
            total += sec
            searched += n
            per[f"{name}/{split}"] = (rows, params)
            sig.append(tuple((r["correct"], r["rank"], r["answered"]) for r in rows))
        if signature is None:
            signature, first = sig, per
        elif sig != signature:
            raise SystemExit(3)
        times.append(total / searched)
    if pool is not None:
        pool.shutdown()
    out = {"set": set_name, "sets": {}, "outcomes": {}}
    for key, (rows, params) in first.items():
        m = metrics(rows)
        kinds = {}
        for k in sorted({r["q"]["kind"] for r in rows}):
            km = metrics([r for r in rows if r["q"]["kind"] == k])
            kinds[k] = {"acc": km["acc"], "hits": km["hits"], "n": km["n"]}
        out["sets"][key] = {**m, "per_kind": kinds, "params": _jsonable(params)}
        out["outcomes"][key] = [int(r["correct"]) for r in rows]
    out["S"] = statistics.mean(v["acc"] for v in out["sets"].values())
    out["C"] = statistics.median(times)
    out["C_runs"] = times
    out["runs"] = len(times)
    return out, {k: v[0] for k, v in first.items()}


def _kiwi():
    from kiwipiepy import Kiwi
    return Kiwi()


# ---------------------------------------------------------------- traces

def _trace(key, r):
    return {"set": key, "kind": r["q"]["kind"], "query": r["q"]["text"], "now": r["q"]["now"],
            "decision": "answered" if r["answered"] else "abstained",
            "top3": [{"score": round(s, 6), "text": text, "group_size": n}
                     for s, n, text in r["top3"]]}


def traces(rows_by_set, n_fail, n_pass=N_PASSING, seed=TRACE_SEED):
    """Up to n_fail failing and n_pass passing traces, a seeded sample over the evolve set, and
    per (set, kind) failure counts."""
    fails = [(k, r) for k, rows in rows_by_set.items() for r in rows if not r["correct"]]
    passes = [(k, r) for k, rows in rows_by_set.items() for r in rows if r["correct"]]
    rng = random.Random(seed)
    pick = lambda xs, n: [xs[i] for i in sorted(rng.sample(range(len(xs)), min(n, len(xs))))]  # noqa: E731
    counts = {}
    for k, rows in rows_by_set.items():
        for r in rows:
            c = counts.setdefault(f"{k} {r['q']['kind']}", {"failing": 0, "n": 0})
            c["n"] += 1
            c["failing"] += not r["correct"]
    return {"per_kind": counts,
            "failing": [_trace(k, r) for k, r in pick(fails, n_fail)],
            "passing": [_trace(k, r) for k, r in pick(passes, n_pass)]}


# ---------------------------------------------------------------- dev argmax over the grid

def _hits(acc, n):
    return round(float(acc) * n)


def grid_rows(combo2_tsv=COMBO2_TSV, locomo_tsv=LOCOMO_TSV, n_combo2=300, n_locomo=987):
    """(chain, combo2 dev hits, LoCoMo dev hits, components) for every chain of the grid."""
    def read(path, col):
        with open(path, encoding="utf-8") as f:
            return {r["combination"]: (r[col], int(r["components"]))
                    for r in csv.DictReader(f, delimiter="\t")}
    c2 = read(combo2_tsv, "pooled_all_dev_acc")
    lo = read(locomo_tsv, "all_dev_acc")
    if set(c2) != set(lo):
        raise SystemExit("the two grid tables do not hold the same chains")
    return [(c, _hits(c2[c][0], n_combo2), _hits(lo[c][0], n_locomo), c2[c][1]) for c in c2]


def dev_argmax(rows, n_combo2=300, n_locomo=987):
    """The chain with the best evolve S (ties: fewer components, then name) and its S."""
    s = lambda r: (r[1] / n_combo2 + r[2] / n_locomo) / 2  # noqa: E731
    best = min(rows, key=lambda r: (-s(r), r[3], r[0]))
    return best[0], s(best), best


# ---------------------------------------------------------------- report

def report(out, res):
    out(f"set {res['set']}  S {res['S']:.4f}  C {res['C'] * 1000:.2f} ms/query "
        f"(median of {res['runs']}: {', '.join(f'{x * 1000:.2f}' for x in res['C_runs'])})")
    for key, m in res["sets"].items():
        out(f"  {key:<14} acc@1 {m['acc']:.4f} ({m['hits']}/{m['n']})  R@3 {m['r3']:.4f}  "
            f"MRR {m['mrr']:.4f}  params {m['params']}")
        for k, km in m["per_kind"].items():
            out(f"      {k:<12} {km['acc']:.4f} ({km['hits']}/{km['n']})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--set", choices=sorted(SETS))
    ap.add_argument("--harness-root", help="checkout whose brain/calc/harness/ is evaluated")
    ap.add_argument("--chain", help="score one combo2-grid chain instead of the harness")
    ap.add_argument("--argmax", action="store_true",
                    help="the grid chain with the best evolve S (from the grid tables)")
    ap.add_argument("--runs", type=int, default=3, help="timed runs; C is their median")
    ap.add_argument("--jobs", type=int, default=1,
                    help="processes, one store each (C sums per-store seconds, so it does not "
                         "depend on this; each process needs up to ~1.5 GB on LoCoMo)")
    ap.add_argument("--traces", type=int, metavar="N", help="dump N failing traces (evolve only)")
    ap.add_argument("--traces-out", default=str(ROOT / "runs" / "rrsi" / "traces.json"))
    ap.add_argument("--json", help="write the result here")
    ap.add_argument("--label", help="a name carried into the JSON (e.g. the candidate variant)")
    ap.add_argument("--edits", help="JSON list of tagged edits carried into the JSON")
    ap.add_argument("--commit", help="the candidate's commit, carried into the JSON")
    ap.add_argument("--diff", help="the candidate's diff file, carried into the JSON")
    args = ap.parse_args(argv)
    out = functools.partial(print, flush=True)

    if args.argmax:
        chain, s, row = dev_argmax(grid_rows())
        res = {"argmax": chain, "S": s, "combo2_dev_hits": row[1], "locomo_dev_hits": row[2],
               "components": row[3], "n_chains": len(grid_rows())}
        out(f"dev-argmax over {res['n_chains']} chains: {chain}  evolve S {s:.4f} "
            f"(combo2 dev {row[1]}/300, LoCoMo dev {row[2]}/987)")
        if args.json:
            Path(args.json).write_text(json.dumps(res, indent=1) + "\n")
        return 0
    if not args.set:
        ap.error("--set is required")
    if args.traces and args.set != "evolve":
        ap.error("--traces is for the evolve set only")
    if args.chain:
        h = ChainHarness(args.chain.split("/"))
        who = {"chain": chain_name(h.chain)}
        spec = ("chain", args.chain.split("/"))
    else:
        h = load_harness(args.harness_root)
        who = {"harness_root": str(Path(args.harness_root).resolve()) if args.harness_root else "."
               , "harness_digest": harness_digest(args.harness_root)}
        spec = ("root", args.harness_root)
    t0 = time.perf_counter()
    try:
        res, rows = evaluate(h, args.set, args.runs, args.jobs, spec)
    except SystemExit as e:
        if e.code == 3:
            out("NOT DETERMINISTIC: the timed runs gave different outcomes")
        raise
    res.update(who)
    if args.label:
        res["label"] = args.label
    if args.edits:
        res["edits"] = json.loads(Path(args.edits).read_text(encoding="utf-8"))
    for k in ("commit", "diff"):
        if getattr(args, k):
            res[k] = getattr(args, k)
    report(out, res)
    if args.traces:
        tr = traces(rows, args.traces)
        Path(args.traces_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.traces_out).write_text(json.dumps(tr, ensure_ascii=False, indent=1) + "\n",
                                         encoding="utf-8")
        out(f"traces: {len(tr['failing'])} failing, {len(tr['passing'])} passing -> {args.traces_out}")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")
    out(f"total {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
