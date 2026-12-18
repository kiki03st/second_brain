"""Evolve-only probe: where the r3 graph second hop fires and what separates helpful fires."""
import json, sys
sys.path.insert(0, sys.argv[1])  # evaluator checkout
from bench import rrsi_eval as E
root = sys.argv[2]
h = E.load_harness(root)
pl = h.pipeline if hasattr(h, "pipeline") else __import__("brain.calc.harness.pipeline", fromlist=["x"])
kiwi = E._kiwi()
log = []
inner = pl.second_hop
def counted(store, nv, *a):
    out = inner(store, nv, *a)
    bridge_pos = a[-2]; terms = a[-1]
    index = store["bm25"][nv]
    links = pl.graph.link_terms(store["tokens"][bridge_pos], terms, store["proper"], index["df"])
    log.append({"bridge_pos": bridge_pos, "links": sorted(links), "out": out,
                "cov": pl.coverage(pl.query_terms(store, nv, list(terms)) if False else {t: pl.bm25.idf(index, t) for t in terms}, store["tokens"][bridge_pos]),
                "nterms": len(terms), "df": {t: index["df"].get(t, 0) for t in links}})
    return out
pl.second_hop = counted
res = []
for name in ["combo2", "locomo"]:
    for st in E.load_data(name):
        qs = [q for q in st["queries"] if q["split"] == "dev"]
        if not qs: continue
        store = h.build(st["episodes"], kiwi)
        texts = store["texts"]
        for q in qs:
            log.clear()
            r = h.search(store, q["text"], q["now"])
            gold = set(q["gold"])
            rank = next((k for k, (_, m) in enumerate(r, 1) if gold & set(m)), 0)
            if log and log[0]["out"]:
                L = log[0]
                res.append({"set": name, "kind": q["kind"], "q": q["text"], "rank": rank,
                            "top1": r[0][1], "top2": r[1][1] if len(r) > 1 else None, "gold": sorted(gold),
                            "cov_bridge": round(L["cov"], 3), "links": L["links"], "df": L["df"],
                            "bridge_text": texts[L["bridge_pos"]][:150],
                            "hop_text": (texts[L["out"][0]] if isinstance(L["out"][0], int) and L["out"][0] < len(texts) else str(L["out"][0]))[:150]})
json.dump(res, open(sys.argv[3], "w"), ensure_ascii=False, indent=1)
print(len(res))
