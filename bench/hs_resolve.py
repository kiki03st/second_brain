"""Benchmark: hindsight-style entity resolution score against exact-normalised matching.

Run from the repo root: python bench/hs_resolve.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import hs_resolve as hr  # noqa: E402


def load():
    with open(os.path.join(ROOT, "bench", "data", "mentions.json"), encoding="utf-8") as f:
        return json.load(f)["mentions"]


def main():
    mentions = load()
    deg = hr.degrees(mentions)
    entities = {m["entity"] for m in mentions}

    def resolve(a, b):
        return hr.same_entity(a, b, deg)

    base = hr.pair_metrics(mentions, hr.baseline_same)
    res = hr.pair_metrics(mentions, resolve)
    xs_res, xs_n = hr.cross_script_recall(mentions, resolve)
    xs_base, _ = hr.cross_script_recall(mentions, hr.baseline_same)

    print(f"mentions {len(mentions)}, entities {len(entities)}, "
          f"pairs {len(mentions) * (len(mentions) - 1) // 2}, "
          f"true pairs {base['tp'] + base['fn']}, cross-script true pairs {xs_n}")
    print()
    print(f"{'method':<10} {'tp':>4} {'fp':>4} {'fn':>4} {'precision':>9} {'recall':>7} {'F1':>6} {'xs-recall':>9}")
    for name, m, xs in (("baseline", base, xs_base), ("resolve", res, xs_res)):
        print(f"{name:<10} {m['tp']:>4} {m['fp']:>4} {m['fn']:>4} {m['precision']:>9.4f} "
              f"{m['recall']:>7.4f} {m['f1']:>6.4f} {xs:>9.4f}")
    print()

    fps, fns = [], []
    n = len(mentions)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = mentions[i], mentions[j]
            pred, truth = resolve(a, b), a["entity"] == b["entity"]
            if pred != truth:
                s = hr.score(a, b, deg)
                j3 = hr.trigram_jaccard(a["text"], b["text"])
                (fps if pred else fns).append((a, b, s, j3))
    print(f"false merges ({len(fps)}):")
    for a, b, s, j3 in fps:
        print(f"  {a['text']!r} [{a['entity']}] ~ {b['text']!r} [{b['entity']}]  score {s:.4f}  3gram {j3:.3f}")
    blocked = sum(1 for *_, j3 in fns if j3 < hr.PREFILTER)
    print(f"missed true pairs: {len(fns)} ({blocked} stopped by the 3-gram pre-filter, "
          f"{len(fns) - blocked} below the score threshold)")
    print()

    c1 = res["f1"] >= base["f1"] + 0.3
    c2 = res["precision"] >= 0.9
    c3 = xs_res < 0.5
    print("criteria")
    print(f"1. F1 >= baseline F1 + 0.3: {res['f1']:.4f} vs {base['f1'] + 0.3:.4f} -> "
          f"{'met' if c1 else 'lower than expected'}")
    print(f"2. precision >= 0.9: {res['precision']:.4f} -> {'met' if c2 else 'lower than expected'}")
    print(f"3. predicted weakness, cross-script recall < 0.5: {xs_res:.4f} -> "
          f"{'met (weakness confirmed)' if c3 else 'not confirmed'}")


if __name__ == "__main__":
    main()
