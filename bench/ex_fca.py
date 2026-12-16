"""Benchmark: formal concept analysis vs average-linkage clustering for memory categories.

Run from the repo root: python bench/ex_fca.py
Criteria: docs/bench/ex_criteria.md, section "Branch ex-fca".
"""

import json
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.ex_fca import (  # noqa: E402
    average_linkage,
    concepts_incremental,
    concepts_next_closure,
    recovered,
    report_categories,
)

ORDER_SEEDS = [1, 2, 3]
TIMING_REPEATS = 7


def load(name):
    d = json.loads((ROOT / "bench" / "data" / name).read_text(encoding="utf-8"))
    ctx = {it["id"]: it["attrs"] for it in d["items"]}
    truth = {c["id"]: c["members"] for c in d["categories"]}
    doubles = {it["id"]: it["categories"] for it in d["items"] if len(it["categories"]) == 2}
    return ctx, truth, doubles


def median_time(fn, repeats=TIMING_REPEATS):
    ts = []
    for _ in range(repeats):
        t = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts)


def evaluate(name):
    ctx, truth, doubles = load(name)
    attrs = {a for v in ctx.values() for a in v}
    batch = concepts_next_closure(ctx, attrs)
    incr_sorted = concepts_incremental(ctx, attrs)
    incr_equal = [incr_sorted == batch]
    for s in ORDER_SEEDS:
        order = sorted(ctx)
        random.Random(s).shuffle(order)
        incr_equal.append(concepts_incremental(ctx, attrs, order) == batch)

    cross = None
    try:
        import concepts as concepts_lib

        objs, props = sorted(ctx), sorted(attrs)
        c = concepts_lib.Context(objs, props, [tuple(p in ctx[o] for p in props) for o in objs])
        lib = {(frozenset(e), frozenset(i)) for e, i in c.lattice}
        cross = lib == batch
    except ImportError:
        cross = None

    reported = report_categories(batch)
    rec = recovered(truth, [e for e, _ in reported])
    fca_recall = sum(ok for _, ok in rec.values()) / len(truth)
    matched = sum(1 for e, _ in reported
                  if any(len(set(e) & set(m)) / len(set(e) | set(m)) >= 0.8 for m in truth.values()))

    # Items in two categories: is the item inside a recovered extent for BOTH of its categories?
    best_ext = {}
    for cid, mem in truth.items():
        best = max(reported, key=lambda c: len(set(c[0]) & set(mem)) / len(set(c[0]) | set(mem)))
        best_ext[cid] = set(best[0]) if rec[cid][1] else set()
    both = sum(1 for i, cs in doubles.items() if all(i in best_ext[c] for c in cs))

    clusters = average_linkage(ctx, 0.5)
    base_cats = [c for c in clusters if len(c) >= 3]
    brec = recovered(truth, base_cats)
    base_recall = sum(ok for _, ok in brec.values()) / len(truth)

    sens = {}
    for cut in (0.6, 0.7, 0.8):
        cs = [c for c in average_linkage(ctx, cut) if len(c) >= 3]
        r = recovered(truth, cs)
        sens[cut] = (sum(ok for _, ok in r.values()) / len(truth), len(cs))

    t_batch = median_time(lambda: concepts_next_closure(ctx, attrs))
    t_incr = median_time(lambda: concepts_incremental(ctx, attrs))
    t_base = median_time(lambda: average_linkage(ctx, 0.5), repeats=3)

    return {
        "n_items": len(ctx), "n_attrs": len(attrs), "n_concepts": len(batch),
        "incr_equal": incr_equal, "cross": cross,
        "reported": reported, "rec": rec, "fca_recall": fca_recall, "fca_size": len(reported),
        "fca_matched": matched, "doubles": len(doubles), "doubles_both": both,
        "base_n_clusters": len(clusters), "base_size": len(base_cats), "brec": brec,
        "base_recall": base_recall, "sens": sens,
        "t_batch": t_batch, "t_incr": t_incr, "t_base": t_base,
    }


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    clean = evaluate("fca_items.json")
    noisy = evaluate("fca_items_noisy.json")

    print("ex-fca: formal concept analysis vs average-linkage (Jaccard, cut 0.5)")
    print()
    print("| measure | clean | noisy |")
    print("|---|---|---|")
    rows = [
        ("items / attributes", lambda r: f"{r['n_items']} / {r['n_attrs']}"),
        ("formal concepts (all)", lambda r: r["n_concepts"]),
        ("FCA reported categories (extent>=3, intent>=2)", lambda r: r["fca_size"]),
        ("  of which match a true category (J>=0.8)", lambda r: r["fca_matched"]),
        ("FCA recall (recovered / 8)", lambda r: f"{r['fca_recall']:.3f}"),
        ("FCA best Jaccard per category c1..c8",
         lambda r: " ".join(f"{r['rec'][c][0]:.2f}" for c in sorted(r["rec"]))),
        ("two-category items inside both recovered extents",
         lambda r: f"{r['doubles_both']} / {r['doubles']}"),
        ("baseline clusters (all / size>=3)", lambda r: f"{r['base_n_clusters']} / {r['base_size']}"),
        ("baseline recall (recovered / 8)", lambda r: f"{r['base_recall']:.3f}"),
        ("baseline best Jaccard per category c1..c8",
         lambda r: " ".join(f"{r['brec'][c][0]:.2f}" for c in sorted(r["brec"]))),
        ("supplementary: baseline recall / size at cut 0.6",
         lambda r: f"{r['sens'][0.6][0]:.3f} / {r['sens'][0.6][1]}"),
        ("supplementary: baseline recall / size at cut 0.7",
         lambda r: f"{r['sens'][0.7][0]:.3f} / {r['sens'][0.7][1]}"),
        ("supplementary: baseline recall / size at cut 0.8",
         lambda r: f"{r['sens'][0.8][0]:.3f} / {r['sens'][0.8][1]}"),
        ("incremental == batch (sorted order + 3 shuffled orders)",
         lambda r: f"{sum(r['incr_equal'])} / {len(r['incr_equal'])}"),
        ("cross-check: batch == `concepts` package lattice",
         lambda r: "n/a" if r["cross"] is None else str(r["cross"])),
        ("time batch Next Closure, median of 7 (ms)", lambda r: f"{r['t_batch'] * 1000:.2f}"),
        ("time incremental, median of 7 (ms)", lambda r: f"{r['t_incr'] * 1000:.2f}"),
        ("time baseline clustering, median of 3 (ms)", lambda r: f"{r['t_base'] * 1000:.1f}"),
    ]
    for label, f in rows:
        print(f"| {label} | {f(clean)} | {f(noisy)} |")
    print()
    print("Timings are wall-clock on this machine and vary between machines.")
    print()

    c1 = clean["fca_recall"] >= 0.9 and clean["fca_recall"] >= clean["base_recall"] + 0.2
    c2 = clean["fca_size"] <= 24
    c3 = all(clean["incr_equal"]) and all(noisy["incr_equal"])
    c4 = noisy["fca_recall"] >= 0.7
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | clean: FCA recall >= 0.9 and >= baseline + 0.2 | "
          f"FCA {clean['fca_recall']:.3f}, baseline {clean['base_recall']:.3f} | {verdict(c1)} |")
    print(f"| 2 | clean: reported categories <= 24 | {clean['fca_size']} | {verdict(c2)} |")
    print(f"| 3 | incremental == batch, clean and noisy | "
          f"clean {sum(clean['incr_equal'])}/{len(clean['incr_equal'])}, "
          f"noisy {sum(noisy['incr_equal'])}/{len(noisy['incr_equal'])} | {verdict(c3)} |")
    print(f"| 4 | noisy: FCA recall >= 0.7 | {noisy['fca_recall']:.3f} | {verdict(c4)} |")
    print()
    print("Reported FCA categories, clean (extent size: intent):")
    for e, i in clean["reported"]:
        print(f"  {len(e)}: {', '.join(sorted(i))}")
    print("Reported FCA categories, noisy (extent size: intent):")
    for e, i in noisy["reported"]:
        print(f"  {len(e)}: {', '.join(sorted(i))}")


if __name__ == "__main__":
    main()
