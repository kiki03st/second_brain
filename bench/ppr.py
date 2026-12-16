"""Benchmark: Personalized PageRank over the concept graph against BM25 on the shared queries.

Run from the repo root: python bench/ppr.py
"""

import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bench"))

from kiwipiepy import Kiwi  # noqa: E402

from bm25 import CATEGORIES, evaluate, load, summary  # noqa: E402
from brain.calc import bm25, ppr  # noqa: E402


def main():
    data, queries = load()
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    kiwi = Kiwi()
    docs = [bm25.tokenize(e["text"], kiwi) for e in eps]
    index = bm25.bm25_index(docs)
    t0 = time.perf_counter()
    adj = ppr.build_graph(docs)
    build_ms = (time.perf_counter() - t0) * 1000
    n = len(docs)

    res_bm25 = evaluate(queries, ids, lambda q: bm25.bm25_scores(index, bm25.tokenize(q, kiwi)))
    res_ppr = evaluate(queries, ids, lambda q: ppr.episode_scores(adj, n, bm25.tokenize(q, kiwi)))

    terms = sum(1 for k in adj if k[0] == "t")
    edges = sum(len(v) for k, v in adj.items() if k[0] == "d")
    print(f"episodes={n} queries={len(queries)} graph: {terms} term nodes, {n} episode nodes, "
          f"{edges} edges, built in {build_ms:.2f} ms")
    print()
    print("| category | n | bm25 R@1 | ppr R@1 | bm25 R@3 | ppr R@3 | bm25 MRR | ppr MRR |")
    print("|---|---|---|---|---|---|---|---|")
    other = [c for c in CATEGORIES if c != "multihop"]
    table = {}
    for label, cats in [(c, [c]) for c in CATEGORIES] + [("non-multihop", other), ("all", CATEGORIES)]:
        a, b = summary(res_bm25, cats), summary(res_ppr, cats)
        table[label] = (a, b)
        print(f"| {label} | {a['n']} | {a['r1']:.3f} | {b['r1']:.3f} | {a['r3']:.3f} | {b['r3']:.3f}"
              f" | {a['mrr']:.4f} | {b['mrr']:.4f} |")
    print()

    # Cost: one query end to end (tokenise + PPR + rank) on the prebuilt graph, 20 runs per query.
    per_query, iters = [], []
    for q in queries:
        runs = []
        for _ in range(20):
            t0 = time.perf_counter()
            toks = bm25.tokenize(q["text"], kiwi)
            s = ppr.episode_scores(adj, n, toks)
            bm25.rank(s)
            runs.append((time.perf_counter() - t0) * 1000)
        per_query.append(statistics.median(runs))
        iters.append(ppr.personalized_pagerank(adj, [("t", t) for t in toks])[1])
    med = statistics.median(per_query)
    worst = max(per_query)
    print(f"cost per query (median of 20 runs each): median over queries {med:.2f} ms, "
          f"slowest query {worst:.2f} ms; power iterations median {statistics.median(iters)}, "
          f"max {max(iters)}")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    mh_b, mh_p = table["multihop"][0]["r3"], table["multihop"][1]["r3"]
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | multihop: ppr R@3 >= bm25 R@3 + 0.2 | {mh_p:.3f} vs {mh_b:.3f} (diff {mh_p - mh_b:+.3f}) "
          f"| {verdict(mh_p - mh_b >= 0.2 - 1e-12)} |")
    worst_cat, worst_gap = None, None
    for c in other:
        gap = table[c][0]["mrr"] - table[c][1]["mrr"]
        if worst_gap is None or gap > worst_gap:
            worst_cat, worst_gap = c, gap
    ob, op = table["non-multihop"][0]["mrr"], table["non-multihop"][1]["mrr"]
    print(f"| 2 | other categories: ppr MRR >= bm25 MRR - 0.1 | pooled {op:.4f} vs {ob:.4f} "
          f"(diff {op - ob:+.4f}); worst single category {worst_cat} {-worst_gap:+.4f} "
          f"| {verdict(op >= ob - 0.1 and worst_gap <= 0.1)} |")
    print(f"| 3 | cost: one query < 50 ms (median of 20 runs) | {med:.2f} ms median, {worst:.2f} ms slowest "
          f"| {verdict(worst < 50)} |")
    print()
    print("per-query ranks (bm25, ppr):")
    for q, a, b in zip(queries, res_bm25, res_ppr):
        print(f"  {q['id']} {q['category']:<10} bm25={a[1]} ppr={b[1]}  {q['text']}")


if __name__ == "__main__":
    main()
