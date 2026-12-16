"""Benchmark ex-incr: incremental 3-hop reach vs full recomputation over the model's structure.

Run from the repo root: python bench/ex_incr.py
Data: the structure from brain.load.load() and bench/data/incr_changes.json (220 changes).
"""

import json
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from brain.calc.ex_incr import Graph, IncrementalReach, bfs_reach, full_reach  # noqa: E402
from brain.load import load  # noqa: E402

HOPS = 3
RUNS = 5


def setup():
    brain = load()
    nodes = sorted(brain.regions)
    keys = [(c.a, c.b, c.directed) for c in brain.connections]
    data = json.loads((ROOT / "bench/data/incr_changes.json").read_text(encoding="utf-8"))
    changes = [(c["op"], (c["a"], c["b"], c["directed"]), c["kind"]) for c in data["changes"]]
    return nodes, keys, changes


def run_once(nodes, keys, changes, check):
    """One pass of the whole sequence for both methods. Returns per-change times (ns) for each,
    the engine's per-change stats, and the equality results when `check`."""
    eng = IncrementalReach(nodes, keys, HOPS)
    base = Graph(nodes, keys)
    full = full_reach(nodes, base.out, HOPS)
    t_eng, t_full, stats, equal = [], [], [], []
    for op, key, _ in changes:
        t0 = time.perf_counter_ns()
        s = eng.apply(op, key)
        t1 = time.perf_counter_ns()
        base.apply(op, key)
        full = full_reach(nodes, base.out, HOPS)
        t2 = time.perf_counter_ns()
        t_eng.append(t1 - t0)
        t_full.append(t2 - t1)
        stats.append(s)
        if check:
            equal.append(eng.result() == full)
    if check:
        bfs_ok = all(full[v] == bfs_reach(base.out, v, HOPS) for v in nodes)
    else:
        bfs_ok = None
    return t_eng, t_full, stats, equal, bfs_ok


def peak_memory(fn):
    tracemalloc.start()
    fn()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak


def main():
    nodes, keys, changes = setup()
    runs = [run_once(nodes, keys, changes, check=(r == 0)) for r in range(RUNS)]
    _, _, stats, equal, bfs_ok = runs[0]
    n = len(changes)
    med_eng = [statistics.median(r[0][i] for r in runs) for i in range(n)]
    med_full = [statistics.median(r[1][i] for r in runs) for i in range(n)]
    groups = {k: [i for i, c in enumerate(changes) if c[2] == k] for k in ("ordinary", "hub")}

    def eng_only():
        eng = IncrementalReach(nodes, keys, HOPS)
        for op, key, _ in changes:
            eng.apply(op, key)

    def full_only():
        g = Graph(nodes, keys)
        full_reach(nodes, g.out, HOPS)
        for op, key, _ in changes:
            g.apply(op, key)
            full_reach(nodes, g.out, HOPS)

    mem_eng = peak_memory(eng_only)
    mem_full = peak_memory(full_only)

    print(f"# ex-incr: {len(nodes)} regions, {len(keys)} connections, {n} changes, hops={HOPS}, runs={RUNS}")
    print(f"# python {platform.python_version()} on {platform.machine()}; times are machine-dependent")
    print()
    print("| changes | n | engine median us | full median us | ratio full/engine | engine recomputed nodes (mean) | changed nodes (mean) | dirty nodes (mean) |")
    print("|---|---|---|---|---|---|---|---|")
    meds = {}
    for name, idx in groups.items():
        me = statistics.median(med_eng[i] for i in idx) / 1000
        mf = statistics.median(med_full[i] for i in idx) / 1000
        meds[name] = (me, mf)
        rec = statistics.mean(stats[i]["recomputed"] for i in idx)
        chg = statistics.mean(stats[i]["changed"] for i in idx)
        drt = statistics.mean(stats[i]["dirty"] for i in idx)
        print(f"| {name} | {len(idx)} | {me:.1f} | {mf:.1f} | {mf / me:.1f} | {rec:.1f} | {chg:.1f} | {drt:.1f} |")
    print(f"\nfull recomputation computes {HOPS * len(nodes)} nodes per change")
    print(f"max engine recomputed nodes in one change: ordinary {max(stats[i]['recomputed'] for i in groups['ordinary'])}, "
          f"hub {max(stats[i]['recomputed'] for i in groups['hub'])}")
    print(f"peak memory (tracemalloc, build + all {n} changes): engine {mem_eng / 1e6:.2f} MB, full {mem_full / 1e6:.2f} MB")
    print(f"full recomputation equals BFS after the last change: {bfs_ok}")
    print()
    eq = sum(equal)
    me_o, mf_o = meds["ordinary"]
    me_h, mf_h = meds["hub"]
    rows = [
        ("1. identical after every change", f"{eq}/{n}", eq == n),
        ("2. ordinary median <= full / 5", f"{me_o:.1f} us vs {mf_o / 5:.1f} us (full/engine {mf_o / me_o:.1f}x)", me_o <= mf_o / 5),
        ("3. hub median <= 1.5 x full", f"{me_h:.1f} us vs {1.5 * mf_h:.1f} us (engine/full {me_h / mf_h:.3f})", me_h <= 1.5 * mf_h),
    ]
    print("| criterion | measured | verdict |")
    print("|---|---|---|")
    for name, measured, ok in rows:
        print(f"| {name} | {measured} | {'met' if ok else 'lower than expected'} |")


if __name__ == "__main__":
    main()
