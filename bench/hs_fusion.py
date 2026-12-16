"""Benchmark: reciprocal rank fusion of BM25 and PPR against each arm alone on the shared queries.

Run from the repo root: python bench/hs_fusion.py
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
from brain.calc import bm25, hs_fusion, ppr  # noqa: E402

BUDGET = 200


def fused_order(q_text, kiwi, index, adj, ids):
    """Fused ranking (ids) for one query: tokenise, both arms, RRF."""
    toks = bm25.tokenize(q_text, kiwi)
    s_bm25 = bm25.bm25_scores(index, toks)
    s_ppr = ppr.episode_scores(adj, len(ids), toks)
    arms = [hs_fusion.arm_ranking(s_bm25, ids), hs_fusion.arm_ranking(s_ppr, ids)]
    return hs_fusion.rrf_rank(arms, ids)


def main():
    data, queries = load()
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    kiwi = Kiwi()
    docs = [bm25.tokenize(e["text"], kiwi) for e in eps]
    index = bm25.bm25_index(docs)
    adj = ppr.build_graph(docs)
    n = len(docs)

    res_bm25 = evaluate(queries, ids, lambda q: bm25.bm25_scores(index, bm25.tokenize(q, kiwi)))
    res_ppr = evaluate(queries, ids, lambda q: ppr.episode_scores(adj, n, bm25.tokenize(q, kiwi)))
    res_fus, orders = [], []
    for q in queries:
        order = fused_order(q["text"], kiwi, index, adj, ids)
        orders.append(order)
        r = None
        for pos, d in enumerate(order, 1):
            if d in q["targets"]:
                r = pos
                break
        res_fus.append((q["category"], r, None))

    print(f"episodes={n} queries={len(queries)} arms=bm25,ppr k={hs_fusion.RRF_K}")
    print()
    print("| category | n | bm25 R@1 | ppr R@1 | fusion R@1 | bm25 R@3 | ppr R@3 | fusion R@3 "
          "| bm25 MRR | ppr MRR | fusion MRR |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    other = [c for c in CATEGORIES if c != "multihop"]
    table = {}
    for label, cats in [(c, [c]) for c in CATEGORIES] + [("non-multihop", other), ("all", CATEGORIES)]:
        a, b, f = summary(res_bm25, cats), summary(res_ppr, cats), summary(res_fus, cats)
        table[label] = (a, b, f)
        print(f"| {label} | {a['n']} | {a['r1']:.3f} | {b['r1']:.3f} | {f['r1']:.3f} "
              f"| {a['r3']:.3f} | {b['r3']:.3f} | {f['r3']:.3f} "
              f"| {a['mrr']:.4f} | {b['mrr']:.4f} | {f['mrr']:.4f} |")
    print()

    # Cost: one query end to end (tokenise, BM25, PPR, both arm rankings, RRF) on the prebuilt
    # index and graph, 20 runs per query, median per query.
    per_query = []
    for q in queries:
        runs = []
        for _ in range(20):
            t0 = time.perf_counter()
            fused_order(q["text"], kiwi, index, adj, ids)
            runs.append((time.perf_counter() - t0) * 1000)
        per_query.append(statistics.median(runs))
    med = statistics.median(per_query)
    worst = max(per_query)
    print(f"cost per query (median of 20 runs each): median over queries {med:.2f} ms, "
          f"slowest query {worst:.2f} ms")
    print()

    # Token budget: Kiwi tokens per episode text (every morpheme), fused order, 200-token budget.
    counts = {e["id"]: hs_fusion.kiwi_token_count(e["text"], kiwi) for e in eps}
    fits = [len(hs_fusion.token_budget_trim(o, counts, BUDGET)) for o in orders]
    hit_kept = 0
    for q, o, k in zip(queries, orders, fits):
        if any(d in q["targets"] for d in o[:k]):
            hit_kept += 1
    cv = sorted(counts.values())
    print(f"token budget {BUDGET} (Kiwi tokens per episode: median {statistics.median(cv)}, "
          f"min {cv[0]}, max {cv[-1]}): results kept per query median {statistics.median(fits)}, "
          f"min {min(fits)}, max {max(fits)}; queries whose first target is inside the kept "
          f"results {hit_kept}/{len(queries)}")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    mh_f = table["multihop"][2]["r3"]
    mh_r1 = table["multihop"][2]["r1"]
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | multihop: fusion R@3 >= 0.6 | {mh_f:.3f} (bm25 {table['multihop'][0]['r3']:.3f}, "
          f"ppr {table['multihop'][1]['r3']:.3f}) | {verdict(mh_f >= 0.6 - 1e-12)} |")
    worst_cat, worst_gap = None, None
    parts = []
    for c in other:
        d = table[c][2]["mrr"] - table[c][0]["mrr"]
        parts.append(f"{c} {d:+.4f}")
        if worst_gap is None or d < worst_gap:
            worst_cat, worst_gap = c, d
    print(f"| 2 | each non-multihop category: fusion MRR >= bm25 MRR - 0.02 | {', '.join(parts)}; "
          f"worst {worst_cat} {worst_gap:+.4f} | {verdict(worst_gap >= -0.02 - 1e-12)} |")
    print(f"| 3 | cost: median per query < 50 ms (both arms) | {med:.2f} ms median, {worst:.2f} ms slowest "
          f"| {verdict(med < 50)} |")
    print(f"| - | expected weak spot: multihop fusion R@1 stays 0 | {mh_r1:.3f} "
          f"| {'as predicted' if mh_r1 == 0 else 'not as predicted'} |")
    print()
    print("per-query ranks (bm25, ppr, fusion; kept under budget):")
    for q, a, b, f, k in zip(queries, res_bm25, res_ppr, res_fus, fits):
        print(f"  {q['id']} {q['category']:<10} bm25={a[1]} ppr={b[1]} fusion={f[1]} kept={k}  {q['text']}")


if __name__ == "__main__":
    main()
