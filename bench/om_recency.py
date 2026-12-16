"""Benchmark: agent-memory's recall score (rel * weight * recency) against relevance only.

Run from the repo root: python bench/om_recency.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bench"))

from kiwipiepy import Kiwi  # noqa: E402

from bm25 import CATEGORIES, evaluate, load, summary  # noqa: E402
from brain.calc import bm25, memory_score as ms, om_recency as om  # noqa: E402

# Hindsight multiplicative rerank, as reported in calc-hs-rerank's docs/bench/hs_rerank.md.
HS_TOP1 = 0.556
HS_IMPORTANCE_TOP1 = 0.0
HS_SHARED_MRR = 0.6133


def score_fns(eps, now_run, kiwi):
    """(relevance-only, recall score) score functions over one memory of episodes."""
    index = bm25.bm25_index([bm25.tokenize(e["text"], kiwi) for e in eps])
    w = [om.weight(ms.importance(e["failure"], e["reward"]) == 1.0) for e in eps]
    rec = [om.recency(now_run, e["last_retrieved_run"]) for e in eps]

    def rel(q):
        return bm25.bm25_scores(index, bm25.tokenize(q, kiwi))

    def recall(q):
        return om.recall_scores(rel(q), w, rec)

    return rel, recall, w, rec


def main():
    kiwi = Kiwi()
    with open(os.path.join(ROOT, "bench", "data", "score_cases.json"), encoding="utf-8") as f:
        sc = json.load(f)
    now = sc["now_run"]
    rows, detail, ties = [], [], []
    for case in sc["cases"]:
        eps = case["episodes"]
        ids = [e["id"] for e in eps]
        rel, recall, w, rec = score_fns(eps, now, kiwi)
        r, f = rel(case["query"]), recall(case["query"])
        tops = [ids[bm25.rank(s)[0]] for s in (r, f)]
        rows.append((case, [t == case["expected"] for t in tops], tops))
        e = ids.index(case["expected"])
        ties.append((1 / sum(1 for x in r if x == max(r))) if r[e] == max(r) else 0.0)
        detail.append((case, ids, om.scale_by_top(r), rec, w, f))

    print(f"score_cases: {len(rows)} cases, 3 episodes each, now_run={now}")
    print()
    print("| case | kind | expected | relevance-only top | recall-score top |")
    print("|---|---|---|---|---|")
    for case, oks, tops in rows:
        cells = " | ".join(f"{t} {'ok' if ok else 'miss'}" for t, ok in zip(tops, oks))
        print(f"| {case['id']} | {case['kind']} | {case['expected']} | {cells} |")
    print()
    print("| kind | n | relevance-only top-1 | recall-score top-1 |")
    print("|---|---|---|---|")
    acc = {}
    for kind in ["recency", "importance", "relevance", "all"]:
        sel = [x for x in rows if kind == "all" or x[0]["kind"] == kind]
        a = [sum(x[1][j] for x in sel) / len(sel) for j in range(2)]
        acc[kind] = a
        print(f"| {kind} | {len(sel)} | {a[0]:.3f} | {a[1]:.3f} |")
    exp_r = sum(ties) / len(ties)
    print(f"relevance-only top-1 if ties were broken at random (expected value): {exp_r:.3f}; "
          f"recall score minus that: {acc['all'][1] - exp_r:+.3f}")
    print(f"hindsight multiplicative (reported in hs_rerank.md): all {HS_TOP1:.3f}, "
          f"importance {HS_IMPORTANCE_TOP1:.3f}")
    print()
    print("parts per episode (rel scaled by top, recency, weight, final):")
    for case, ids, rel_s, rec, w, fin in detail:
        parts = "; ".join(f"{i} rel={r:.3f} rec={a:.3f} w={x:.1f} fin={v:.3f}"
                          for i, r, a, x, v in zip(ids, rel_s, rec, w, fin))
        print(f"  {case['id']} {case['kind']:<10} exp={case['expected']}: {parts}")
    print()

    data, queries = load()
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    rel, recall, w, rec = score_fns(eps, data["now_run"], kiwi)
    res = [evaluate(queries, ids, fn) for fn in (rel, recall)]
    print(f"shared queries: episodes={len(eps)} queries={len(queries)} now_run={data['now_run']}; "
          f"important episodes={sum(1 for x in w if x > 1)}; "
          f"recency range {min(rec):.3f}..{max(rec):.3f}")
    print()
    print("| category | n | relevance R@1 | recall R@1 | relevance MRR | recall MRR |")
    print("|---|---|---|---|---|---|")
    table = {}
    for label, cats in [(c, [c]) for c in CATEGORIES] + [("all", CATEGORIES)]:
        s = [summary(r, cats) for r in res]
        table[label] = s
        print(f"| {label} | {s[0]['n']} | {s[0]['r1']:.3f} | {s[1]['r1']:.3f} | "
              f"{s[0]['mrr']:.4f} | {s[1]['mrr']:.4f} |")
    print(f"hindsight multiplicative shared MRR (reported in hs_rerank.md): {HS_SHARED_MRR:.4f}")
    changed = [(q["id"], q["category"], a[1], c[1]) for q, a, c in zip(queries, res[0], res[1])
               if a[1] != c[1]]
    print(f"queries whose rank changed (relevance -> recall): {len(changed)}")
    for qid, cat, a, c in changed:
        print(f"  {qid} {cat} {a} -> {c}")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    m_r, m_f = table["all"][0]["mrr"], table["all"][1]["mrr"]
    a_r, a_f = acc["all"]
    i_f = acc["importance"][1]
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | shared queries: recall MRR >= relevance MRR - 0.05 | {m_f:.4f} vs {m_r:.4f} "
          f"(diff {m_f - m_r:+.4f}) | {verdict(m_f >= m_r - 0.05 - 1e-12)} |")
    print(f"| 2 | score_cases: recall top-1 >= relevance-only + 0.2 | {a_f:.3f} vs {a_r:.3f} "
          f"(diff {a_f - a_r:+.3f}) | {verdict(a_f - a_r >= 0.2 - 1e-12)} |")
    print(f"| 3 | importance cases: recall top-1 >= 0.5 | {i_f:.3f} "
          f"(hindsight {HS_IMPORTANCE_TOP1:.3f}) | {verdict(i_f >= 0.5 - 1e-12)} |")


if __name__ == "__main__":
    main()
