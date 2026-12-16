"""Benchmark: hindsight's multiplicative rerank against relevance only and the min-max sum.

Run from the repo root: python bench/hs_rerank.py
"""

import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bench"))

from kiwipiepy import Kiwi  # noqa: E402

from bm25 import CATEGORIES, evaluate, load, summary  # noqa: E402
from brain.calc import bm25, hs_rerank as hr, memory_score as ms  # noqa: E402

MINMAX_TOP1_REPORTED = 0.222  # docs/bench/memory_score.md on the base


def score_fns(eps, now_run, kiwi):
    """(relevance-only, min-max sum, multiplicative rerank) score functions over one memory."""
    index = bm25.bm25_index([bm25.tokenize(e["text"], kiwi) for e in eps])
    imp = [ms.importance(e["failure"], e["reward"]) for e in eps]
    rec_ms = [ms.recency(now_run, e["last_retrieved_run"]) for e in eps]
    rec_hr = [hr.recency(now_run, e["last_retrieved_run"]) for e in eps]
    ev = [hr.evidence(i == 1.0) for i in imp]

    def rel(q):
        return bm25.bm25_scores(index, bm25.tokenize(q, kiwi))

    def minmax(q):
        return [p["total"] for p in ms.combined_scores(rel(q), rec_ms, imp)]

    def mult(q):
        return hr.rerank_scores(rel(q), rec_hr, ev)

    return rel, minmax, mult


def main():
    kiwi = Kiwi()
    with open(os.path.join(ROOT, "bench", "data", "score_cases.json"), encoding="utf-8") as f:
        sc = json.load(f)
    now = sc["now_run"]
    rows = []
    detail = []
    ties = []
    for case in sc["cases"]:
        eps = case["episodes"]
        ids = [e["id"] for e in eps]
        fns = score_fns(eps, now, kiwi)
        scores = [fn(case["query"]) for fn in fns]
        tops = [ids[bm25.rank(s)[0]] for s in scores]
        rows.append((case, [t == case["expected"] for t in tops], tops))
        e = ids.index(case["expected"])
        r = scores[0]
        ties.append((1 / sum(1 for x in r if x == max(r))) if r[e] == max(r) else 0.0)
        rel_scaled = hr.scale_by_top(scores[0])
        detail.append((case, ids, rel_scaled, scores[2],
                       [hr.recency(now, e["last_retrieved_run"]) for e in eps],
                       [ms.importance(e["failure"], e["reward"]) for e in eps]))

    print(f"score_cases: {len(rows)} cases, 3 episodes each, now_run={now}")
    print()
    print("| case | kind | expected | relevance-only top | min-max sum top | multiplicative top |")
    print("|---|---|---|---|---|---|")
    for case, oks, tops in rows:
        cells = " | ".join(f"{t} {'ok' if ok else 'miss'}" for t, ok in zip(tops, oks))
        print(f"| {case['id']} | {case['kind']} | {case['expected']} | {cells} |")
    print()
    print("| kind | n | relevance-only top-1 | min-max sum top-1 | multiplicative top-1 |")
    print("|---|---|---|---|---|")
    acc = {}
    for kind in ["recency", "importance", "relevance", "all"]:
        sel = [x for x in rows if kind == "all" or x[0]["kind"] == kind]
        a = [sum(x[1][j] for x in sel) / len(sel) for j in range(3)]
        acc[kind] = a
        print(f"| {kind} | {len(sel)} | {a[0]:.3f} | {a[1]:.3f} | {a[2]:.3f} |")
    exp_r = sum(ties) / len(ties)
    print(f"relevance-only top-1 if ties were broken at random (expected value): {exp_r:.3f}; "
          f"multiplicative minus that: {acc['all'][2] - exp_r:+.3f}")
    print()
    print("parts per episode (rel scaled by top, recency, importance, final):")
    for case, ids, rel, fin, rec, imp in detail:
        parts = "; ".join(f"{i} rel={r:.3f} rec={a:.2f} imp={int(m)} fin={x:.3f}"
                          for i, r, a, m, x in zip(ids, rel, rec, imp, fin))
        print(f"  {case['id']} {case['kind']:<10} exp={case['expected']}: {parts}")
    print()

    data, queries = load()
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    rel, minmax, mult = score_fns(eps, data["now_run"], kiwi)
    res = [evaluate(queries, ids, fn) for fn in (rel, minmax, mult)]
    print(f"shared queries: episodes={len(eps)} queries={len(queries)}")
    print()
    print("| category | n | relevance R@1 | min-max R@1 | mult R@1 | relevance MRR | min-max MRR | mult MRR |")
    print("|---|---|---|---|---|---|---|---|")
    table = {}
    for label, cats in [(c, [c]) for c in CATEGORIES] + [("all", CATEGORIES)]:
        s = [summary(r, cats) for r in res]
        table[label] = s
        print(f"| {label} | {s[0]['n']} | {s[0]['r1']:.3f} | {s[1]['r1']:.3f} | {s[2]['r1']:.3f} | "
              f"{s[0]['mrr']:.4f} | {s[1]['mrr']:.4f} | {s[2]['mrr']:.4f} |")
    changed = [(q["id"], a[1], c[1]) for q, a, c in zip(queries, res[0], res[2]) if a[1] != c[1]]
    print(f"queries whose rank changed (relevance -> mult): {len(changed)}")
    for qid, a, c in changed:
        print(f"  {qid} {a} -> {c}")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    m_r, m_h = table["all"][0]["mrr"], table["all"][2]["mrr"]
    a_r, a_mm, a_h = acc["all"]
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | shared queries: mult MRR >= relevance MRR - 0.05 | {m_h:.4f} vs {m_r:.4f} "
          f"(diff {m_h - m_r:+.4f}) | {verdict(m_h >= m_r - 0.05)} |")
    print(f"| 2 | score_cases: mult top-1 >= relevance-only + 0.2 | {a_h:.3f} vs {a_r:.3f} "
          f"(diff {a_h - a_r:+.3f}) | {verdict(a_h - a_r >= 0.2 - 1e-12)} |")
    print(f"| 3 | score_cases: mult top-1 >= min-max sum top-1 (0.222) | {a_h:.3f} vs {a_mm:.3f} "
          f"(reported {MINMAX_TOP1_REPORTED}) | "
          f"{verdict(a_h >= a_mm - 1e-12 and a_h >= MINMAX_TOP1_REPORTED - 1e-12)} |")


if __name__ == "__main__":
    main()
