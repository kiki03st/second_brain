"""Benchmark: hindsight-style temporal arm fused with BM25, against BM25 alone.

Run from the repo root: python bench/hs_temporal.py
"""

import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kiwipiepy import Kiwi  # noqa: E402

from brain.calc import bm25, hs_temporal  # noqa: E402

CATEGORIES = ["temporal", "causal", "plain"]


def load():
    with open(os.path.join(ROOT, "bench", "data", "timeline.json"), encoding="utf-8") as f:
        return json.load(f)


def first_rank(order, targets):
    for pos, i in enumerate(order, 1):
        if i in targets:
            return pos
    return None


def summary(rows):
    ranks = [r for r in rows]
    return {"n": len(ranks), "r1": bm25.recall_at(ranks, 1), "r3": bm25.recall_at(ranks, 3),
            "mrr": bm25.mrr(ranks)}


def main():
    data = load()
    now = data["now_run"]
    eps = data["episodes"]
    ids = [e["id"] for e in eps]
    kiwi = Kiwi()
    index = bm25.bm25_index([bm25.tokenize(e["text"], kiwi) for e in eps])
    links = hs_temporal.build_links(eps)

    # 1. window parsing
    parse_ok = []
    for p in data["parse"]:
        got = hs_temporal.parse_window(p["text"], now)
        want = tuple(p["window"]) if p["window"] is not None else None
        parse_ok.append((p["text"], want, got, got == want))
    acc = sum(x[3] for x in parse_ok) / len(parse_ok)

    # 2. retrieval
    res = {"bm25": {}, "prox": {}, "fused": {}}
    per_query = []
    costs = []
    for q in data["queries"]:
        t0 = time.perf_counter()
        scores = bm25.bm25_scores(index, bm25.tokenize(q["text"], kiwi))
        by_id = dict(zip(ids, scores))
        bm_rank = hs_temporal.bm25_ranking(ids, scores)
        window = hs_temporal.parse_window(q["text"], now)
        arm = hs_temporal.temporal_arm(eps, window, by_id, spread=True, links=links)
        fused = hs_temporal.fused_order(ids, [bm_rank, arm])
        costs.append((time.perf_counter() - t0) * 1000)
        arm_p = hs_temporal.temporal_arm(eps, window, by_id, spread=False)
        prox = hs_temporal.fused_order(ids, [bm_rank, arm_p])
        bm_full = bm_rank + [i for i in ids if i not in set(bm_rank)]
        t = set(q["targets"])
        r = {"bm25": first_rank(bm_full, t), "prox": first_rank(prox, t), "fused": first_rank(fused, t)}
        for k, v in r.items():
            res[k].setdefault(q["category"], []).append(v)
        per_query.append((q, window, r, fused[:3]))

    print(f"episodes={len(eps)} (no run: {sum(e['run'] is None for e in eps)}) "
          f"queries={len(data['queries'])} parse items={len(parse_ok)} now_run={now}")
    print()
    print(f"window parsing: {sum(x[3] for x in parse_ok)}/{len(parse_ok)} = {acc:.3f}")
    for text, want, got, ok in parse_ok:
        if not ok:
            print(f"  miss: {text!r} expected={want} got={got}")
    print()
    print("| category | n | bm25 R@1 | prox R@1 | fused R@1 | bm25 R@3 | prox R@3 | fused R@3 "
          "| bm25 MRR | prox MRR | fused MRR |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    tab = {}
    for c in CATEGORIES + ["all"]:
        cats = CATEGORIES if c == "all" else [c]
        s = {k: summary([x for cc in cats for x in res[k][cc]]) for k in res}
        tab[c] = s
        print(f"| {c} | {s['bm25']['n']} | {s['bm25']['r1']:.3f} | {s['prox']['r1']:.3f} | "
              f"{s['fused']['r1']:.3f} | {s['bm25']['r3']:.3f} | {s['prox']['r3']:.3f} | "
              f"{s['fused']['r3']:.3f} | {s['bm25']['mrr']:.4f} | {s['prox']['mrr']:.4f} | "
              f"{s['fused']['mrr']:.4f} |")
    print()
    print(f"cost per query (bm25 + parse + arm + fusion), median: {statistics.median(costs):.2f} ms "
          "(no criterion; varies by machine)")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    eps_ = 1e-12
    t_b, t_f = tab["temporal"]["bm25"]["r3"], tab["temporal"]["fused"]["r3"]
    c_b, c_p, c_f = (tab["causal"][k]["r3"] for k in ("bm25", "prox", "fused"))
    p_b, p_f = tab["plain"]["bm25"]["mrr"], tab["plain"]["fused"]["mrr"]
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | window parsing accuracy >= 0.9 | {acc:.3f} | {verdict(acc >= 0.9 - eps_)} |")
    print(f"| 2 | temporal: fused R@3 >= bm25 R@3 + 0.3 | {t_f:.3f} vs {t_b:.3f} (diff {t_f - t_b:+.3f}) "
          f"| {verdict(t_f - t_b >= 0.3 - eps_)} |")
    ok3 = c_f - c_b >= 0.2 - eps_ and c_f - c_p >= 0.1 - eps_
    print(f"| 3 | causal: fused R@3 >= bm25 R@3 + 0.2 and >= prox-only R@3 + 0.1 | {c_f:.3f} vs bm25 "
          f"{c_b:.3f} (diff {c_f - c_b:+.3f}), vs prox {c_p:.3f} (diff {c_f - c_p:+.3f}) | {verdict(ok3)} |")
    print(f"| 4 | plain: fused MRR >= bm25 MRR - 0.02 | {p_f:.4f} vs {p_b:.4f} (diff {p_f - p_b:+.4f}) "
          f"| {verdict(p_f - p_b >= -0.02 - eps_)} |")
    print()
    print("per-query first-target ranks (bm25, prox, fused) and fused top 3:")
    for q, window, r, top in per_query:
        w = f"{window[0]}-{window[1]}" if window else "none"
        print(f"  {q['id']} {q['category']:<8} window={w:<6} bm25={r['bm25']} prox={r['prox']} "
              f"fused={r['fused']} top3={','.join(top)} target={','.join(q['targets'])}  {q['text']}")


if __name__ == "__main__":
    main()
