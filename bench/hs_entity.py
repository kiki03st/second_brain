"""Benchmark: entity link expansion (BM25 seeds) against BM25 on the shared queries.

Run from the repo root: python bench/hs_entity.py
PPR numbers are read from docs/bench/ppr.md on origin/claude/calc-ppr (not run here).
"""

import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kiwipiepy import Kiwi  # noqa: E402

from brain.calc import bm25, hs_entity  # noqa: E402

CATEGORIES = ["morph", "exact", "synonym", "multihop", "distractor"]
PPR_MULTIHOP_R3 = 0.700   # docs/bench/ppr.md on origin/claude/calc-ppr
PPR_MEDIAN_MS = 9.18      # as given in the criteria (ppr.md prints 9.19)
RUNS = 20


def load():
    with open(os.path.join(ROOT, "bench", "data", "episodes.json"), encoding="utf-8") as f:
        episodes = json.load(f)["episodes"]
    with open(os.path.join(ROOT, "bench", "data", "queries.json"), encoding="utf-8") as f:
        queries = json.load(f)["queries"]
    return episodes, queries


def summary(rows, cats):
    ranks = [r for c, r in rows if c in cats]
    return {"n": len(ranks), "r1": bm25.recall_at(ranks, 1), "r3": bm25.recall_at(ranks, 3),
            "mrr": bm25.mrr(ranks)}


def main():
    eps, queries = load()
    ids = [e["id"] for e in eps]
    texts = [e["text"] for e in eps]
    pos = {e: i for i, e in enumerate(ids)}
    kiwi = Kiwi()
    index = bm25.bm25_index([bm25.tokenize(t, kiwi) for t in texts])

    t0 = time.perf_counter()
    ents = hs_entity.episode_entities(texts, kiwi)
    eidx = hs_entity.entity_index(ents)
    build_ms = (time.perf_counter() - t0) * 1000

    def run(q):
        scores = bm25.bm25_scores(index, bm25.tokenize(q, kiwi))
        order, exp = hs_entity.entity_rank(scores, ents, eidx, ids)
        return scores, order, exp

    res_b, res_e, per_q, costs = [], [], [], []
    for q in queries:
        scores, order, exp = run(q["text"])
        targets = {pos[t] for t in q["targets"]}
        rb = bm25.first_hit_rank(bm25.rank(scores), targets)
        re_ = bm25.first_hit_rank(order, targets)
        res_b.append((q["category"], rb))
        res_e.append((q["category"], re_))
        seeds = [ids[i] for i in order[:3] if scores[i] > 0]
        per_q.append((q, rb, re_, seeds, len(exp)))
        times = []
        for _ in range(RUNS):
            t = time.perf_counter()
            run(q["text"])
            times.append((time.perf_counter() - t) * 1000)
        costs.append(statistics.median(times))

    n_links = sum(len(v) for v in eidx.values())
    shared = sum(1 for v in eidx.values() if len(v) >= 2)
    print(f"episodes={len(eps)} queries={len(queries)} entities={len(eidx)} "
          f"(in >= 2 episodes: {shared}) entity-episode links={n_links} built in {build_ms:.1f} ms")
    print()
    print("| category | n | bm25 R@1 | ent R@1 | bm25 R@3 | ent R@3 | bm25 MRR | ent MRR |")
    print("|---|---|---|---|---|---|---|---|")
    table = {}
    non_multi = [c for c in CATEGORIES if c != "multihop"]
    for label, cats in [(c, [c]) for c in CATEGORIES] + [("non-multihop", non_multi),
                                                         ("all", CATEGORIES)]:
        a, b = summary(res_b, cats), summary(res_e, cats)
        table[label] = (a, b)
        print(f"| {label} | {a['n']} | {a['r1']:.3f} | {b['r1']:.3f} | {a['r3']:.3f} | {b['r3']:.3f}"
              f" | {a['mrr']:.4f} | {b['mrr']:.4f} |")
    print()
    med = statistics.median(costs)
    print(f"cost per query (Kiwi tokenisation + BM25 + expansion, median of {RUNS} runs each): "
          f"median over queries {med:.3f} ms, slowest query {max(costs):.3f} ms")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    mb, me = table["multihop"][0]["r3"], table["multihop"][1]["r3"]
    diffs = {c: table[c][1]["mrr"] - table[c][0]["mrr"] for c in non_multi}
    worst = min(diffs, key=lambda c: diffs[c])
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | multihop: ent R@3 >= bm25 R@3 + 0.2 | {me:.3f} vs {mb:.3f} (diff {me - mb:+.3f}) "
          f"| {verdict(me - mb >= 0.2 - 1e-12)} |")
    print(f"| 2 | multihop: ent R@3 >= PPR 0.700 - 0.1 | {me:.3f} vs {PPR_MULTIHOP_R3 - 0.1:.3f} "
          f"| {verdict(me >= PPR_MULTIHOP_R3 - 0.1 - 1e-12)} |")
    print(f"| 3 | every non-multihop category: ent MRR >= bm25 MRR - 0.02 | worst {worst} "
          f"{diffs[worst]:+.4f}; " + ", ".join(f"{c} {d:+.4f}" for c, d in diffs.items())
          + f" | {verdict(all(d >= -0.02 - 1e-12 for d in diffs.values()))} |")
    print(f"| 4 | median cost <= half of PPR's ({PPR_MEDIAN_MS / 2:.2f} ms) | {med:.3f} ms "
          f"| {verdict(med <= PPR_MEDIAN_MS / 2)} |")
    print()
    print("per-query ranks (bm25, entity) and seeds, number of expanded episodes:")
    for q, rb, re_, seeds, n in per_q:
        print(f"  {q['id']} {q['category']:<10} bm25={rb} ent={re_} seeds={','.join(seeds) or '-'} "
              f"expanded={n}  {q['text']}")


if __name__ == "__main__":
    main()
