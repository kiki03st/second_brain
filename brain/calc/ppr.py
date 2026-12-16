"""Concept graph plus Personalized PageRank, implemented by hand.

Nodes are content morphemes and episodes; an undirected edge joins a morpheme to each episode it
appears in. The walk restarts at the query's morphemes.
"""


def build_graph(doc_tokens):
    """Adjacency lists over nodes ("t", term) and ("d", index) from tokenised documents."""
    adj = {}
    for i, toks in enumerate(doc_tokens):
        d = ("d", i)
        adj.setdefault(d, [])
        for term in dict.fromkeys(toks):
            t = ("t", term)
            adj.setdefault(t, []).append(d)
            adj[d].append(t)
    return adj


def personalized_pagerank(adj, seeds, damping=0.85, tol=1e-8, max_iter=1000):
    """Stationary scores of a walk that follows an edge with probability `damping` and jumps back
    to a seed otherwise. `seeds` are nodes; those not in the graph are ignored. Iterates until the
    L1 change is below `tol`. Returns (scores, iterations); scores are empty with no seed."""
    seeds = [s for s in dict.fromkeys(seeds) if s in adj]
    if not seeds:
        return {}, 0
    restart = {s: 1.0 / len(seeds) for s in seeds}
    p = dict(restart)
    for it in range(1, max_iter + 1):
        nxt = {s: (1 - damping) * w for s, w in restart.items()}
        dangling = 0.0
        for node, mass in p.items():
            nbrs = adj[node]
            if not nbrs:
                dangling += mass
                continue
            share = damping * mass / len(nbrs)
            for n in nbrs:
                nxt[n] = nxt.get(n, 0.0) + share
        if dangling:
            for s, w in restart.items():
                nxt[s] = nxt.get(s, 0.0) + damping * dangling * w
        diff = sum(abs(nxt.get(k, 0.0) - p.get(k, 0.0)) for k in set(nxt) | set(p))
        p = nxt
        if diff < tol:
            return p, it
    return p, max_iter


def episode_scores(adj, n_docs, query_tokens, damping=0.85, tol=1e-8):
    """One PPR score per document, seeded by the query's tokens."""
    scores, _ = personalized_pagerank(adj, [("t", t) for t in query_tokens], damping, tol)
    return [scores.get(("d", i), 0.0) for i in range(n_docs)]
