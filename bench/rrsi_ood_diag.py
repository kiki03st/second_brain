"""Diagnose the RRSI harness's collapse on KLUE-MRC (out of distribution). Measurement only.

    python -m bench.rrsi_ood_diag [--data sample|full|korquad|realtimeqa|v_kq|v_rt|t_kq|t_rt|t_kq2]
                                  [--korquad PATH]
                                  [--korquad-set dev|train] [--korquad-offset N]
                                  [--realtimeqa PATH] [--commits C1,C2,...]
                                  [--ablations base,hop_off,...] [--jobs 2]
                                  [--dump PER_QUERY.jsonl] --json OUT

--data korquad runs the same measurement on KorQuAD 1.0 dev (bench/korquad.py: not committed,
read from PATH, a file or the directory holding it, after its sha256 check; every query is
answerable, the dev half is every other article by sorted title). With --korquad-set train it
reads KorQuAD 1.0 train instead and keeps its sample (bench/korquad.py: the 280 articles with the
smallest sha256 of the UTF-8 title, the dev half the even hash ranks; docs/bench/rrsi_nohop_criteria.md);
--korquad-offset 280 takes the second train sample instead (hash ranks 281-560,
docs/bench/rrsi_coord_criteria.md).

--data realtimeqa reads Ko-RealtimeQA (bench/realtimeqa.py: not committed, read from PATH, its
release directory or the repo root, after the sha256 check of every file; a third of the articles
are left out of the store and their questions are no-answer; the dev half is the even rank of the
sha256 of the id; docs/bench/rrsi_newdist_criteria.md).

--data v_kq | t_kq | v_rt | t_rt are the selection-rule rerun's sets
(docs/bench/rrsi_rule_criteria.md): v_kq the 100 KorQuAD train articles at sha256-of-title ranks
561-660, t_kq the 280 at ranks 841-1120 (--korquad: the train file or its directory); v_rt
Ko-RealtimeQA 2026-06..08, t_rt 2026-09..11, each built over its own months (--realtimeqa).
--data t_kq2 is the R1 live rounds' fresh test set (docs/bench/rrsi_r1_criteria.md): the 300
KorQuAD train articles at ranks 1121-1420, built as t_kq.

--dump FILE writes one JSON line per run with each query's id, split, kind, gold rank, hit,
answered and correct (ids and numbers only), for per-query comparisons such as sign tests.

For each incumbent commit the harness package (brain/calc/harness/) is extracted with
`git archive` into a temporary directory and evaluated on KLUE with this checkout's evaluator
functions (bench.rrsi_eval.search_store, metrics) and technique modules, exactly as
`bench.rrsi_eval --harness-root` does.

Dedup patch (the only source change): in pipeline.py the one line

    "root": dedup_roots(texts, analyser),
becomes
    "root": list(range(len(texts))),

so every position is its own group (identity roots). The contrast dedup costs 60-85 ms per pair
(about 14M pairs on the full set) and merges 6 of 5310 KLUE positions. A commit without that line
(d716534 onward, which removed the dedup) is used unchanged. Any other count of the line aborts.

Ablations (applied to the loaded modules, one at a time; `n/a` when the commit lacks the stage):

  base       the commit as it is (with identity roots)
  hop_off    graph second hop never fires (pipeline.second_hop returns [])
  coord_off  COORD_POWER = 0 (the coord factor is 1)
  qdisc_off  Q_DISCOUNT = 0 (no discount of asked evidence)
  attr_off   ATTR_WEIGHT = 1 and ATTRIBUTION_GRID = (1.0,)
  gate_off   COVERAGE_GRID = (0.0,) (calibration: no coverage gate)
  kstop_off  korean.normalise is the identity (no Korean stop-morphemes)
  recency_off  recency.asks_for_current is always False

Ablations combine with '+', e.g. hop_off+coord_off.

Per run it reports, for all queries (dev and test, the scored set of `--set ood`): acc@1 overall
and per kind, R@3, MRR, hit@1 of answerable queries (the top group holds gold), the fitted
params, the dev acc@1 under them, the dev acc@1 of every (attribution, gate) cell of the commit's
own calibration grid, and the plain top-score threshold fitted on dev (answer iff top >= t, the
H_0 decision) with its dev and all-query acc@1. It also counts how often the second hop fired,
and, for a commit with the link-share check (graph.names_only, the hop fix), how often that check
blocked a hop the unchecked rule would have made (`hop_blocked`).

Temporal links (measurement only, exact): hs_temporal.temporal_arm rebuilds its link graph with
build_links on every query that has a time window, materialising every pair of episodes whose runs
differ by at most 2 before keeping each node's 10 best. On KLUE full (5310 paragraphs, all run 1)
that is about 28M link tuples per such query, past the 5 GB per-process cap. run_one replaces
hs_temporal.build_links with `lazy_build_links`: the same output (each node's links generated in
the original order and cut with heapq.nsmallest, which equals sorted(...)[:n]; ties keep the
original order), memoised per episode set. Every commit's harness uses the checkout's hs_temporal,
so every arm gets the same replacement.

KLUE files are read as JSON data only.
"""

import argparse
import heapq
import json
import math
import multiprocessing as mp
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KLUE = ROOT / "bench" / "data" / "klue"

INCUMBENTS = [("H_0", "44eb003"), ("r0", "cc1b132"), ("r1", "3cd68a1"), ("r2", "31759a0"),
              ("r3", "ce7feee"), ("r4", "cdfd485"), ("r5", "1f9cca8"), ("r6", "41a0f83"),
              ("r7", "d716534")]
# labels accepted by --commits that are not in the default sweep (F_nohop: the hop-removal
# replay final, docs/bench/rrsi_nohop.md)
ALIASES = {"F_old": "d716534", "F_fix": "ac58822", "F_nohop": "034dc62",
           # the coord rerun's arms (docs/bench/rrsi_coord_criteria.md); N is F_nohop
           "N": "034dc62", "K1": "8da3b53", "K2": "dad12c8", "K3": "7528425", "K4": "e79c818"}
DEDUP_LINE = '"root": dedup_roots(texts, analyser),'
IDENTITY_LINE = '"root": list(range(len(texts))),'
ABLATIONS = ("base", "hop_off", "coord_off", "qdisc_off", "attr_off", "gate_off", "kstop_off",
             "recency_off")


# ---------------------------------------------------------------- harness extraction

def extract(commit, dest):
    """brain/calc/harness/ of `commit` under dest, with identity roots. Returns the patch note."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    tar = subprocess.run(["git", "-C", str(ROOT), "archive", commit, "brain/calc/harness"],
                         check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=tar, check=True)
    p = dest / "brain" / "calc" / "harness" / "pipeline.py"
    src = p.read_text(encoding="utf-8")
    n = src.count(DEDUP_LINE)
    if n == 1:
        p.write_text(src.replace(DEDUP_LINE, IDENTITY_LINE), encoding="utf-8")
        return "identity roots (dedup_roots call replaced)"
    if n == 0 and "dedup_roots(" not in src:
        return "no dedup in this commit (unchanged)"
    raise SystemExit(f"{commit}: expected one dedup line, found {n}")


# ---------------------------------------------------------------- data

# the selection-rule rerun's sets (docs/bench/rrsi_rule_criteria.md): V_* validation (read by
# the rules), T_* test. *_kq: KorQuAD train hash-rank samples; *_rt: Ko-RealtimeQA month subsets.
RULE_SETS = ("v_kq", "v_rt", "t_kq", "t_rt", "t_kq2")
KQ_SETS = ("v_kq", "t_kq", "t_kq2")


def load_store(data, korquad=None, korquad_set="dev", korquad_offset=0, realtimeqa=None):
    """The store of `data` (bench.rrsi_eval shape): KLUE (`sample` or `full`), KorQuAD
    (`korquad_set` dev, or the train sample from hash rank `korquad_offset`), Ko-RealtimeQA
    (from `realtimeqa`), or a selection-rule set (RULE_SETS: v_kq / t_kq / t_kq2 from the KorQuAD train
    file at `korquad`, v_rt / t_rt from the Ko-RealtimeQA clone at `realtimeqa`)."""
    if data in KQ_SETS:
        from bench import korquad as K
        from bench.rrsi_eval import _store
        off, n = {"v_kq": K.V_KQ, "t_kq": K.T_KQ, "t_kq2": K.T_KQ2}[data]
        eps, qs, _ = K.load(korquad, which="train", offset=off, n=n)
        return _store(eps, qs)
    if data in ("v_rt", "t_rt"):
        from bench import realtimeqa as R
        from bench.rrsi_eval import _store
        eps, qs, _ = R.load(realtimeqa, months=R.MONTHS_V if data == "v_rt" else R.MONTHS_T)
        return _store(eps, qs)
    if data == "realtimeqa":
        from bench import realtimeqa as R
        from bench.rrsi_eval import _store
        eps, qs, _ = R.load(realtimeqa)
        return _store(eps, qs)
    if data == "korquad":
        from bench import korquad as K
        from bench.rrsi_eval import _store
        eps, qs, _ = K.load(korquad, which=korquad_set, offset=korquad_offset)
        return _store(eps, qs)
    return klue_store(data)


def klue_store(data):
    """The KLUE store (bench.rrsi_eval shape); `sample`: only meta.json's sample documents."""
    read = lambda n: json.loads((KLUE / n).read_text(encoding="utf-8"))  # noqa: E731
    eps, qs = read("episodes.json"), read("queries.json")
    if data == "sample":
        keep = set(read("meta.json")["sample"]["documents"])
        eps = [e for e in eps if e["doc"] in keep]
        qs = [q for q in qs if q["doc"] in keep]
    from bench.rrsi_eval import _store
    return _store(eps, qs)


# ---------------------------------------------------------------- ablations

def ablate(name):
    """Apply ablation `name` (several joined by '+') to the loaded harness modules; False when
    the commit lacks one of them."""
    if "+" in name:
        return all([ablate(n) for n in name.split("+")])
    mods = sys.modules
    pl = mods["brain.calc.harness.pipeline"]
    if name == "base":
        return True
    if name == "hop_off":
        if not hasattr(pl, "second_hop"):
            return False
        pl.second_hop = lambda *a, **k: []
        return True
    if name == "coord_off":
        if not hasattr(pl, "COORD_POWER"):
            return False
        pl.COORD_POWER = 0.0
        return True
    if name == "qdisc_off":
        if not hasattr(pl, "Q_DISCOUNT"):
            return False
        pl.Q_DISCOUNT = 0.0
        return True
    if name == "attr_off":
        if not hasattr(pl, "ATTR_WEIGHT"):
            return False
        pl.ATTR_WEIGHT = 1.0
        pl.ATTRIBUTION_GRID = (1.0,)
        return True
    if name == "gate_off":
        if not hasattr(pl, "COVERAGE_GRID"):
            return False
        pl.COVERAGE_GRID = (0.0,)
        return True
    if name == "kstop_off":
        k = mods.get("brain.calc.harness.korean")
        if k is None or not hasattr(pl, "korean"):
            return False
        k.normalise = lambda tokens: list(tokens)
        return True
    if name == "recency_off":
        r = mods.get("brain.calc.harness.recency")
        if r is None or not hasattr(pl, "recency"):
            return False
        r.asks_for_current = lambda *a, **k: False
        return True
    raise ValueError(name)


# ---------------------------------------------------------------- decision analysis

def plain_threshold(tops, correct, empty):
    """(t, hits): answer iff top >= t, best calibration hits; candidates -inf, every finite top
    and +inf (abstain always); ties to the smallest."""
    cands = sorted({t for t in tops if t > -math.inf})
    best = None
    for t in [-math.inf] + cands + [math.inf]:
        hits = sum((c if (s > -math.inf and s >= t) else e) for s, c, e in zip(tops, correct, empty))
        if best is None or hits > best[1]:
            best = (t, hits)
    return best


def grid_cells(pl, calib):
    """Dev hits of each (attribution, gate) cell of the commit's own calibration grid, with that
    cell's thresholds fitted the harness's way (pl.calibrate restricted to the cell)."""
    if not hasattr(pl, "COVERAGE_GRID"):
        return None
    saved = (pl.COVERAGE_GRID, getattr(pl, "ATTRIBUTION_GRID", None))
    out = []
    rankings = [r["ranking"] for r in calib]
    corr = [r["hit"] for r in calib]
    empty = [r["no_answer"] for r in calib]
    try:
        for f in (saved[1] or (None,)):
            for g in saved[0]:
                pl.COVERAGE_GRID = (g,)
                if f is not None:
                    pl.ATTRIBUTION_GRID = (f,)
                params = pl.calibrate(rankings, corr, empty)
                hits = sum((r["hit"] if pl.decide(r["ranking"], params) else r["no_answer"])
                           for r in calib)
                out.append({"attribution": f, "gate": g, "dev_hits": hits})
    finally:
        pl.COVERAGE_GRID = saved[0]
        if saved[1] is not None:
            pl.ATTRIBUTION_GRID = saved[1]
    return out


def hop_detail(rows):
    """Where gold sits in the rankings the second hop led: rank 1 is the hop itself, rank 2 the
    bridge it displaced (which was the top before the hop)."""
    ans = [r for r in rows if not r["no_answer"]]
    by_kind = {}
    for r in rows:
        by_kind[r["q"]["kind"]] = by_kind.get(r["q"]["kind"], 0) + 1
    return {"fired": len(rows), "by_kind": by_kind, "answerable": len(ans),
            "gold_is_hop": sum(r["rank"] == 1 for r in ans),
            "gold_is_bridge": sum(r["rank"] == 2 for r in ans),
            "gold_lower_or_absent": sum(r["rank"] not in (1, 2) for r in ans),
            "answered": sum(r["answered"] for r in rows)}


def blocked_detail(rows):
    """Where gold sits in the rankings where the check kept the bridge on top (answerable)."""
    ans = [r for r in rows if not r["no_answer"]]
    by_kind = {}
    for r in rows:
        by_kind[r["q"]["kind"]] = by_kind.get(r["q"]["kind"], 0) + 1
    return {"blocked": len(rows), "by_kind": by_kind, "answerable": len(ans),
            "gold_at_1": sum(r["rank"] == 1 for r in ans),
            "gold_at_2": sum(r["rank"] == 2 for r in ans),
            "gold_lower_or_absent": sum(r["rank"] not in (1, 2) for r in ans),
            "answered": sum(r["answered"] for r in rows),
            "correct": sum(r["correct"] for r in rows)}


def _num(x):
    return None if isinstance(x, float) and math.isinf(x) else x


# ---------------------------------------------------------------- temporal links (exact, lazy)

def lazy_build_links(episodes, _memo={}):
    """hs_temporal.build_links(episodes), without materialising every pair: per episode its
    links in the original append order (temporal neighbours by position, then causes), cut to
    the LINKS_PER_NODE best by heapq.nsmallest (stable, = sorted(...)[:n]). Memoised on the
    episodes' (id, run, caused_by)."""
    from brain.calc import hs_temporal as T
    key = tuple((e["id"], e.get("run"), tuple(e.get("caused_by") or ())) for e in episodes)
    if key in _memo:
        return _memo[key]
    ids = {e["id"] for e in episodes}
    timed = [e for e in episodes if e.get("run") is not None]
    pos = {id(e): k for k, e in enumerate(timed)}
    sort_key = lambda x: (-x[1] * x[2], x[0])  # noqa: E731

    def gen(e):
        k = pos.get(id(e))
        if k is not None:
            for j, b in enumerate(timed):
                if j != k:
                    diff = abs(e["run"] - b["run"])
                    if diff <= T.TEMPORAL_MAX_DIFF:
                        yield (b["id"], T.temporal_weight(diff), 1.0)
        for cause in e.get("caused_by") or []:
            if cause in ids:
                yield (cause, T.CAUSAL_WEIGHT, T.CAUSAL_BOOST)
    out = {}
    for e in episodes:
        out[e["id"]] = heapq.nsmallest(T.LINKS_PER_NODE, gen(e), key=sort_key)
    if len(_memo) > 8:
        _memo.clear()
    _memo[key] = out
    return out


# ---------------------------------------------------------------- one run

def run_one(task):
    label, commit, harness_root, ablation, data, korquad, korquad_set, korquad_offset = task[:8]
    realtimeqa, dump = (tuple(task[8:]) + (None, False))[:2]
    from bench import rrsi_eval as E
    t0 = time.perf_counter()
    h = E.load_harness(harness_root)
    pl = sys.modules["brain.calc.harness.pipeline"]
    from brain.calc import hs_temporal
    hs_temporal.build_links = lazy_build_links
    if not ablate(ablation):
        return {"label": label, "commit": commit, "ablation": ablation, "data": data,
                "applicable": False}
    # which queries the second hop fired on (search is called once per query, in order)
    fired, calls = [], [0]
    inner_search = pl.search

    def numbered(*a, **k):
        calls[0] += 1
        return inner_search(*a, **k)
    pl.search = numbered
    h.search = numbered
    # queries where the link-share check (graph.names_only) stopped a hop that the unchecked
    # rule would have made: second_hop is called again with the check passing every bridge
    blocked = []
    graph = sys.modules.get("brain.calc.harness.graph")
    checks = (graph is not None and hasattr(graph, "names_only")
              and "hop_off" not in ablation.split("+"))
    if hasattr(pl, "second_hop"):
        inner = pl.second_hop

        def counted(*a, **k):
            out = inner(*a, **k)
            if out:
                fired.append(calls[0] - 1)
            elif checks:
                saved = graph.names_only
                graph.names_only = lambda *x, **y: True
                try:
                    if inner(*a, **k):
                        blocked.append(calls[0] - 1)
                finally:
                    graph.names_only = saved
            return out
        pl.second_hop = counted
    store = load_store(data, korquad, korquad_set, korquad_offset, realtimeqa)
    rows, _ = E.search_store(h, store, "all", E._kiwi())
    calib = [r for r in rows if r["q"]["split"] == "dev"]
    params = h.calibrate([r["ranking"] for r in calib], [r["hit"] for r in calib],
                         [r["no_answer"] for r in calib])
    for r in rows:
        r["answered"] = bool(h.decide(r["ranking"], params))
        r["correct"] = r["hit"] if r["answered"] else r["no_answer"]
    m = E.metrics(rows)
    kinds = {}
    for k in sorted({r["q"]["kind"] for r in rows}):
        km = E.metrics([r for r in rows if r["q"]["kind"] == k])
        kinds[k] = {"acc": km["acc"], "hits": km["hits"], "n": km["n"]}
    ans = [r for r in rows if not r["no_answer"]]
    dev = calib
    tops = [r["ranking"][0][0] if r["ranking"] else -math.inf for r in dev]
    t, dev_plain = plain_threshold(tops, [r["hit"] for r in dev], [r["no_answer"] for r in dev])
    all_plain = sum((r["hit"] if (r["ranking"] and r["ranking"][0][0] >= t) else r["no_answer"])
                    for r in rows)
    cells = grid_cells(pl, dev)
    cov_dev = [getattr(r["ranking"], "coverage", None) for r in dev if r["ranking"]]
    out = {
        "label": label, "commit": commit, "ablation": ablation, "data": data, "applicable": True,
        "n": m["n"], "acc": m["acc"], "hits": m["hits"], "r3": m["r3"], "mrr": m["mrr"],
        "per_kind": kinds,
        "hit1_answerable": sum(r["hit"] for r in ans) / len(ans),
        "answered": sum(r["answered"] for r in rows),
        "params": {k: _num(v) for k, v in params.items()},
        "dev_n": len(dev),
        "dev_hits": sum(r["correct"] for r in dev),
        "dev_acc": sum(r["correct"] for r in dev) / len(dev),
        "plain_threshold": _num(t),
        "plain_dev_acc": dev_plain / len(dev),
        "plain_all_acc": all_plain / len(rows),
        "grid": cells,
        "grid_best_dev_hits": max(c["dev_hits"] for c in cells) if cells else None,
        "hop_fired": len(fired) if hasattr(pl, "second_hop") else None,
        "hop_detail": hop_detail([rows[i] for i in fired]) if fired else None,
        "hop_blocked": len(blocked) if checks else None,
        "hop_blocked_detail": blocked_detail([rows[i] for i in blocked]) if blocked else None,
        "n_queries_searched": len(rows),
        "other_author_dev": sum(bool(getattr(r["ranking"], "other_author", False)) for r in dev),
        "dev_coverage_mean": (sum(c for c in cov_dev if c is not None) / len(cov_dev)
                              if cov_dev and cov_dev[0] is not None else None),
        "seconds": time.perf_counter() - t0,
    }
    if dump:
        out["per_query"] = per_query(rows)
    return out


def per_query(rows):
    """[id, split, kind, rank, hit, answered, correct] per query (ids and numbers only)."""
    return [[r["q"]["id"], r["q"]["split"], r["q"]["kind"], r["rank"], int(r["hit"]),
             int(r["answered"]), int(r["correct"])] for r in rows]


# ---------------------------------------------------------------- CLI

def line(r):
    if not r["applicable"]:
        return f"{r['label']:<5} {r['ablation']:<11} n/a"
    kinds = " ".join(f"{k[:5]} {v['acc']:.3f}" for k, v in r["per_kind"].items())
    p = r["params"]
    return (f"{r['label']:<5} {r['ablation']:<11} acc {r['acc']:.4f} {kinds} R@3 {r['r3']:.4f} "
            f"MRR {r['mrr']:.4f} hit1 {r['hit1_answerable']:.4f} answered {r['answered']} "
            f"dev {r['dev_acc']:.4f} plain dev {r['plain_dev_acc']:.4f} all {r['plain_all_acc']:.4f} "
            f"hop {r['hop_fired']} blocked {r['hop_blocked']} params {p} ({r['seconds']:.0f} s)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", choices=("sample", "full", "korquad", "realtimeqa") + RULE_SETS,
                    default="sample")
    ap.add_argument("--realtimeqa", help="Ko-RealtimeQA release directory or repo root "
                    "(--data realtimeqa)")
    ap.add_argument("--dump", help="per-query outcomes, one JSON line per run (ids, numbers)")
    ap.add_argument("--korquad", help="KorQuAD 1.0 raw file, or its directory (--data korquad)")
    ap.add_argument("--korquad-set", choices=("dev", "train"), default="dev",
                    help="KorQuAD dev, or the train sample (--data korquad)")
    ap.add_argument("--korquad-offset", type=int, default=0,
                    help="train sample from this hash rank (0: the first sample; 280: the second)")
    ap.add_argument("--commits", help="comma list of labels or shas (default: all incumbents)")
    ap.add_argument("--ablations", default="base", help=f"comma list of {', '.join(ABLATIONS)}")
    ap.add_argument("--jobs", type=int, default=2, help="processes (at most 2 on a shared box)")
    ap.add_argument("--json", required=True)
    args = ap.parse_args(argv)
    if args.data in ("korquad",) + KQ_SETS and not args.korquad:
        ap.error(f"--data {args.data} needs --korquad PATH")
    if args.data in ("realtimeqa", "v_rt", "t_rt") and not args.realtimeqa:
        ap.error(f"--data {args.data} needs --realtimeqa PATH")
    if args.korquad_offset and not (args.data == "korquad" and args.korquad_set == "train"):
        ap.error("--korquad-offset needs --data korquad --korquad-set train")
    known = {**dict(INCUMBENTS), **ALIASES}
    picks = INCUMBENTS if not args.commits else [
        (c, known[c]) if c in known else (next((l for l, s in INCUMBENTS if s == c), c), c)
        for c in args.commits.split(",")]
    abl = args.ablations.split(",")
    for a in (x for y in abl for x in y.split("+")):
        if a not in ABLATIONS:
            ap.error(f"unknown ablation {a}")
    tmp = tempfile.TemporaryDirectory(prefix="rrsi_ood_diag_")
    tasks, notes = [], {}
    for label, sha in picks:
        dest = Path(tmp.name) / sha
        notes[sha] = extract(sha, dest)
        print(f"{label} {sha}: {notes[sha]}", flush=True)
        tasks += [(label, sha, str(dest), a, args.data, args.korquad, args.korquad_set,
                   args.korquad_offset, args.realtimeqa, bool(args.dump)) for a in abl]
    results = []
    ctx = mp.get_context("spawn")
    with ProcessPoolExecutor(max(1, min(2, args.jobs)), mp_context=ctx,
                             max_tasks_per_child=1) as pool:
        for r in pool.map(run_one, tasks):
            print(line(r), flush=True)
            pq = r.pop("per_query", None)
            if args.dump and pq is not None:
                Path(args.dump).parent.mkdir(parents=True, exist_ok=True)
                with open(args.dump, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"label": r["label"], "commit": r["commit"],
                                        "ablation": r["ablation"], "data": args.data,
                                        "per_query": pq}) + "\n")
            results.append(r)
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    data = "korquad/train" if args.data == "korquad" and args.korquad_set == "train" else args.data
    if args.korquad_offset:
        data += f"@{args.korquad_offset}"
    Path(args.json).write_text(json.dumps({"data": data, "patch": notes, "runs": results},
                                          ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.cleanup()
    return 0


if __name__ == "__main__":
    sys.exit(main())
