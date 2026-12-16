"""Benchmark: recency + importance + relevance against relevance only (BM25).

Run from the repo root: python bench/memory_score.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bench"))

from kiwipiepy import Kiwi  # noqa: E402

from bm25 import CATEGORIES, evaluate, load, summary  # noqa: E402
from brain.calc import bm25, memory_score as ms  # noqa: E402


def score_fns(eps, now_run, kiwi):
    """(relevance-only, combined) score functions over one memory of episodes."""
    index = bm25.bm25_index([bm25.tokenize(e["text"], kiwi) for e in eps])
    rec = [ms.recency(now_run, e["last_retrieved_run"]) for e in eps]
    imp = [ms.importance(e["failure"], e["reward"]) for e in eps]

    def rel(q):
        return bm25.bm25_scores(index, bm25.tokenize(q, kiwi))

    def comb(q):
        return [p["total"] for p in ms.combined_scores(rel(q), rec, imp)]

    return rel, comb


def main():
    kiwi = Kiwi()
    with open(os.path.join(ROOT, "bench", "data", "score_cases.json"), encoding="utf-8") as f:
        sc = json.load(f)
    now = sc["now_run"]
    rows = []
    for case in sc["cases"]:
        eps = case["episodes"]
        rel, comb = score_fns(eps, now, kiwi)
        r, c = rel(case["query"]), comb(case["query"])
        top_r, top_c = bm25.rank(r)[0], bm25.rank(c)[0]
        tied_r = sum(1 for x in r if x == r[top_r])
        exp = [e["id"] for e in eps].index(case["expected"])
        rows.append((case, top_r == exp, top_c == exp, tied_r, exp, r, c))

    print(f"score_cases: {len(rows)} cases, 3 episodes each, now_run={now}")
    print()
    print("| case | kind | expected | relevance-only top | combined top | relevance tied at top |")
    print("|---|---|---|---|---|---|")
    for case, okr, okc, tied, exp, r, c in rows:
        ids = [e["id"] for e in case["episodes"]]
        print(f"| {case['id']} | {case['kind']} | {case['expected']} | {ids[bm25.rank(r)[0]]} "
              f"{'ok' if okr else 'miss'} | {ids[bm25.rank(c)[0]]} {'ok' if okc else 'miss'} | {tied} |")
    print()
    print("| kind | n | relevance-only top-1 | combined top-1 |")
    print("|---|---|---|---|")
    acc = {}
    for kind in ["recency", "importance", "relevance", "all"]:
        sel = [x for x in rows if kind == "all" or x[0]["kind"] == kind]
        a_r = sum(x[1] for x in sel) / len(sel)
        a_c = sum(x[2] for x in sel) / len(sel)
        acc[kind] = (a_r, a_c)
        print(f"| {kind} | {len(sel)} | {a_r:.3f} | {a_c:.3f} |")
    # Relevance-only with ties broken at random, as an expectation (no sampling).
    exp_r = sum((1 / x[3]) if x[5][x[4]] == max(x[5]) else 0 for x in rows) / len(rows)
    print(f"relevance-only top-1 if ties were broken at random (expected value): {exp_r:.3f}")
    print()

    data, queries = load()
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    rel, comb = score_fns(eps, data["now_run"], kiwi)
    res_r = evaluate(queries, ids, rel)
    res_c = evaluate(queries, ids, comb)
    print(f"shared queries: episodes={len(eps)} queries={len(queries)}")
    print()
    print("| category | n | relevance R@1 | combined R@1 | relevance MRR | combined MRR |")
    print("|---|---|---|---|---|---|")
    table = {}
    for label, cats in [(c, [c]) for c in CATEGORIES] + [("all", CATEGORIES)]:
        a, b = summary(res_r, cats), summary(res_c, cats)
        table[label] = (a, b)
        print(f"| {label} | {a['n']} | {a['r1']:.3f} | {b['r1']:.3f} | {a['mrr']:.4f} | {b['mrr']:.4f} |")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    a_r, a_c = acc["all"]
    m_r, m_c = table["all"][0]["mrr"], table["all"][1]["mrr"]
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | score_cases: combined top-1 >= relevance-only + 0.2 | {a_c:.3f} vs {a_r:.3f} "
          f"(diff {a_c - a_r:+.3f}) | {verdict(a_c - a_r >= 0.2 - 1e-12)} |")
    print(f"| 2 | shared queries: combined MRR >= relevance MRR - 0.05 | {m_c:.4f} vs {m_r:.4f} "
          f"(diff {m_c - m_r:+.4f}) | {verdict(m_c >= m_r - 0.05)} |")
    print()
    print("per-query ranks (relevance, combined):")
    for q, a, b in zip(queries, res_r, res_c):
        print(f"  {q['id']} {q['category']:<10} rel={a[1]} comb={b[1]}  {q['text']}")


if __name__ == "__main__":
    main()
