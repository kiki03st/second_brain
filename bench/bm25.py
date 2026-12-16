"""Benchmark: Kiwi + BM25 against character 2-gram Jaccard on the shared queries.

Run from the repo root: python bench/bm25.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kiwipiepy import Kiwi  # noqa: E402

from brain.calc import baseline, bm25  # noqa: E402

CATEGORIES = ["morph", "exact", "synonym", "multihop", "distractor"]


def load():
    """(episodes, queries) from bench/data."""
    with open(os.path.join(ROOT, "bench", "data", "episodes.json"), encoding="utf-8") as f:
        episodes = json.load(f)
    with open(os.path.join(ROOT, "bench", "data", "queries.json"), encoding="utf-8") as f:
        queries = json.load(f)["queries"]
    return episodes, queries


def evaluate(queries, ids, score_fn):
    """Per query: (category, 1-based rank of the first target or None, top score)."""
    pos = {e: i for i, e in enumerate(ids)}
    out = []
    for q in queries:
        scores = score_fn(q["text"])
        order = bm25.rank(scores)
        r = bm25.first_hit_rank(order, {pos[t] for t in q["targets"]})
        out.append((q["category"], r, scores[order[0]]))
    return out


def summary(results, cats):
    rows = [x for x in results if x[0] in cats]
    ranks = [x[1] for x in rows]
    return {"n": len(rows), "r1": bm25.recall_at(ranks, 1), "r3": bm25.recall_at(ranks, 3),
            "mrr": bm25.mrr(ranks), "zero": sum(1 for x in rows if x[2] == 0)}


def main():
    data, queries = load()
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    texts = [e["text"] for e in eps]
    kiwi = Kiwi()
    index = bm25.bm25_index([bm25.tokenize(t, kiwi) for t in texts])
    res_bm25 = evaluate(queries, ids, lambda q: bm25.bm25_scores(index, bm25.tokenize(q, kiwi)))
    res_base = evaluate(queries, ids, lambda q: baseline.bigram_jaccard_scores(q, texts))

    print(f"episodes={len(eps)} queries={len(queries)}")
    print()
    print("| category | n | base R@1 | bm25 R@1 | base R@3 | bm25 R@3 | base MRR | bm25 MRR |")
    print("|---|---|---|---|---|---|---|---|")
    table = {}
    for label, cats in [(c, [c]) for c in CATEGORIES] + [("all", CATEGORIES)]:
        a, b = summary(res_base, cats), summary(res_bm25, cats)
        table[label] = (a, b)
        print(f"| {label} | {a['n']} | {a['r1']:.3f} | {b['r1']:.3f} | {a['r3']:.3f} | {b['r3']:.3f}"
              f" | {a["mrr"]:.4f} | {b["mrr"]:.4f} |")
    print()
    print(f"queries with top score 0 (no match, rank by dataset order): "
          f"base={table['all'][0]['zero']} bm25={table['all'][1]['zero']}")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    m_b, m_k = table["morph"][0]["r1"], table["morph"][1]["r1"]
    e_b, e_k = table["exact"][0]["r1"], table["exact"][1]["r1"]
    s_k = table["synonym"][1]["r1"]
    a_b, a_k = table["all"][0]["mrr"], table["all"][1]["mrr"]
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | morph: bm25 R@1 >= base R@1 + 0.15 | {m_k:.3f} vs {m_b:.3f} (diff {m_k - m_b:+.3f}) "
          f"| {verdict(m_k - m_b >= 0.15 - 1e-12)} |")
    print(f"| 2 | exact: bm25 R@1 >= base R@1 | {e_k:.3f} vs {e_b:.3f} | {verdict(e_k >= e_b)} |")
    print(f"| 3 | synonym: bm25 R@1 < 0.5 (predicted weakness) | {s_k:.3f} | {verdict(s_k < 0.5)} |")
    print(f"| 4 | all: bm25 MRR > base MRR | {a_k:.4f} vs {a_b:.4f} (diff {a_k - a_b:+.4f}) | {verdict(a_k > a_b)} |")
    print()
    print("per-query ranks (base, bm25):")
    for q, a, b in zip(queries, res_base, res_bm25):
        print(f"  {q['id']} {q['category']:<10} base={a[1]} bm25={b[1]}  {q['text']}")


if __name__ == "__main__":
    main()
