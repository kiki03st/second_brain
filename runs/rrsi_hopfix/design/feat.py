import json, sys
from bench import rrsi_eval as E
h = E.load_harness(sys.argv[1]); pl = h.pipeline
kiwi = E._kiwi()
st = E.load_data("combo2")[0]
store = h.build(st["episodes"], kiwi)
for q in [q for q in st["queries"] if q["split"]=="dev"]:
    nv = pl.visible_count(store["runs"], q["now"])
    r = h.search(store, q["text"], q["now"])
    qtok = pl.lexical_tokens(q["text"], store["analyser"])
    index = store["bm25"][nv]
    terms = {t: pl.bm25.idf(index, t) for t in qtok}
    # bridge = top lexical group's best member: recompute from ranking second item if hop fired
    ids = store["ids"]
    top = r[0][1] if r else None
    if not r: continue
    for cand in (0, 1):
        if cand >= len(r): break
        pos = ids.index(r[cand][1][-1])
        links = pl.graph.link_terms(store["tokens"][pos], set(terms), store["proper"], index["df"])
        if links and cand == 1 and r[0][0] == r[1][0]:
            btoks = set(store["tokens"][pos]); idf = lambda t: pl.bm25.idf(index, t)
            qm = sum(idf(t) for t in btoks if t in terms); lm = sum(idf(t) for t in btoks & links)
            om = sum(idf(t) for t in btoks if t not in terms and t not in links)
            allnnp = [t for t in btoks if t in store["proper"]]
            print(q["kind"], "nlinks", len(links), "ntok", len(btoks), "q/l/o mass %.1f %.1f %.1f" % (qm, lm, om), "nnp", allnnp, "|", store["texts"][pos][:40])
