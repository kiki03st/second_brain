"""Benchmark: graphiti RRF (k = 1) and mem0 additive fusion of BM25 and PPR on the shared queries.

Run from the repo root: python bench/om_hybrid.py
"""

import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bench"))

from kiwipiepy import Kiwi  # noqa: E402

from bm25 import CATEGORIES, load  # noqa: E402
from brain.calc import bm25, om_hybrid, ppr  # noqa: E402

# calc-hs-fusion (RRF k = 60, ranks from 1), copied from its docs/bench/hs_fusion.md; not re-run.
HS_FUSION_K60 = {
    "morph": (1.000, 1.000, 1.0000), "exact": (1.000, 1.000, 1.0000),
    "synonym": (0.000, 0.000, 0.0347), "multihop": (0.000, 0.500, 0.3250),
    "distractor": (0.900, 1.000, 0.9500), "non-multihop": (0.725, 0.750, 0.7462),
    "all": (0.580, 0.700, 0.6619),
}
METHODS = ["bm25", "ppr", "k60", "rrf1", "mem0"]


def summary(ranks):
    return {"n": len(ranks), "r1": bm25.recall_at(ranks, 1), "r3": bm25.recall_at(ranks, 3),
            "mrr": bm25.mrr(ranks)}


def main():
    data, queries = load()
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    kiwi = Kiwi()
    docs = [bm25.tokenize(e["text"], kiwi) for e in eps]
    index = bm25.bm25_index(docs)
    adj = ppr.build_graph(docs)
    n = len(docs)

    ranks = {m: [] for m in METHODS}
    diag = []
    for q in queries:
        toks = bm25.tokenize(q["text"], kiwi)
        sb = bm25.bm25_scores(index, toks)
        sp = ppr.episode_scores(adj, n, toks)
        targets = set(q["targets"])
        arms = [om_hybrid.arm_ranking(sb, ids), om_hybrid.arm_ranking(sp, ids)]
        k60 = {}
        for arm in arms:
            for pos, d in enumerate(arm, 1):
                k60[d] = k60.get(d, 0.0) + 1.0 / (60 + pos)
        orders = {
            "bm25": [ids[i] for i in bm25.rank(sb)],
            "ppr": [ids[i] for i in bm25.rank(sp)],
            "k60": om_hybrid.order_by(k60, ids),
            "rrf1": om_hybrid.order_by(om_hybrid.rrf0_scores(arms), ids),
            "mem0": om_hybrid.order_by(om_hybrid.mem0_scores(sb, sp, ids, len(toks)), ids),
        }
        for m in METHODS:
            ranks[m].append(bm25.first_hit_rank(orders[m], targets))
        top_b = max(sb)
        mm, ss = om_hybrid.mem0_params(len(toks))
        diag.append((len(toks), mm, top_b, om_hybrid.mem0_bm25_norm(top_b, len(toks)) if top_b > 0 else 0.0))

    print(f"episodes={n} queries={len(queries)} arms=bm25,ppr  k60 = calc-hs-fusion rule re-run here")
    print()
    head = "| category | n | " + " | ".join(f"{m} {x}" for x in ("R@1", "R@3", "MRR") for m in METHODS) + " |"
    print(head)
    print("|" + "---|" * (2 + 3 * len(METHODS)))
    other = [c for c in CATEGORIES if c != "multihop"]
    groups = [(c, [c]) for c in CATEGORIES] + [("non-multihop", other), ("all", CATEGORIES)]
    table = {}
    for label, cats in groups:
        sel = [i for i, q in enumerate(queries) if q["category"] in cats]
        row = {m: summary([ranks[m][i] for i in sel]) for m in METHODS}
        table[label] = row
        cells = [f"{row[m]['r1']:.3f}" for m in METHODS] + [f"{row[m]['r3']:.3f}" for m in METHODS] \
            + [f"{row[m]['mrr']:.4f}" for m in METHODS]
        print(f"| {label} | {len(sel)} | " + " | ".join(cells) + " |")
    print()

    mismatch = [label for label, _ in groups
                if (round(table[label]["k60"]["r1"], 3), round(table[label]["k60"]["r3"], 3),
                    round(table[label]["k60"]["mrr"], 4)) != HS_FUSION_K60[label]]
    print("k60 re-run vs calc-hs-fusion's published numbers: "
          + ("identical in every row" if not mismatch else "differs in " + ", ".join(mismatch)))
    print()

    by_len = {}
    for nt, mm, tb, tn in diag:
        by_len.setdefault(nt, []).append((mm, tb, tn))
    print("mem0 BM25 curve per query length (tokens -> m; top raw BM25 median; top bm25_n median):")
    for nt in sorted(by_len):
        rows = by_len[nt]
        print(f"  {nt} tokens, {len(rows)} queries: m={rows[0][0]:g} top raw "
              f"{statistics.median(r[1] for r in rows):.2f} top bm25_n {statistics.median(r[2] for r in rows):.3f}")
    below = sum(1 for _, mm, tb, _ in diag if 0 < tb < mm)
    print(f"  queries whose top raw BM25 is below the curve centre m (top bm25_n < 0.5): {below}/{len(diag)}")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    bm = table
    print("| # | method | criterion | measured | verdict |")
    print("|---|---|---|---|---|")
    for m, name in (("rrf1", "(a) graphiti RRF k=1"), ("mem0", "(b) mem0 additive")):
        r3 = bm["multihop"][m]["r3"]
        print(f"| 1 | {name} | multihop R@3 >= 0.6 | {r3:.3f} (bm25 {bm['multihop']['bm25']['r3']:.3f}, "
              f"ppr {bm['multihop']['ppr']['r3']:.3f}, k60 {HS_FUSION_K60['multihop'][1]:.3f}) "
              f"| {verdict(r3 >= 0.6 - 1e-12)} |")
        gaps = [(c, bm[c][m]["mrr"] - bm[c]["bm25"]["mrr"]) for c in other]
        worst = min(gaps, key=lambda x: x[1])
        ok = all(g >= -0.02 - 1e-12 for _, g in gaps)
        print(f"| 2 | {name} | each non-multihop category MRR >= bm25 MRR - 0.02 | "
              + ", ".join(f"{c} {g:+.4f}" for c, g in gaps) + f"; worst {worst[0]} {worst[1]:+.4f} "
              f"| {verdict(ok)} |")
    print()
    print("per-query ranks (" + ", ".join(METHODS) + "; query tokens):")
    for i, q in enumerate(queries):
        cells = " ".join(f"{m}={ranks[m][i]}" for m in METHODS)
        print(f"  {q['id']} {q['category']:<10} {cells} t={diag[i][0]}  {q['text']}")


if __name__ == "__main__":
    main()
