"""Repair variant of `brain.calc.ppr.episode_scores`: soft seeds for paraphrased queries.

The original walk restarts only at the query's own morphemes, so a query that names a thing with
a synonym (노트북 / 컴퓨터) never reaches it. This variant also restarts at every store term whose
similarity to a query term is >= `threshold` (Kiwi's CoNg `morpheme_similarity`, through a
`sim(a, b)` callable that returns None when the lookup fails, as in nx_contrast; the threshold is
nx_contrast.SOFT_MATCH, 0.7). The graph and the walk are the original's, unchanged.
"""

from brain.calc import nx_contrast, ppr


def soft_seeds(query_tokens, vocab, sim, threshold=nx_contrast.SOFT_MATCH):
    """The query's tokens, then each store term (in `vocab` order) similar to one of them."""
    seeds = list(dict.fromkeys(query_tokens))
    have = set(seeds)
    for v in vocab:
        if v in have:
            continue
        for q in seeds[:len(set(query_tokens))]:
            s = sim(q, v)
            if s is not None and s >= threshold:
                seeds.append(v)
                have.add(v)
                break
    return seeds


def episode_scores(adj, n_docs, query_tokens, sim, threshold=nx_contrast.SOFT_MATCH):
    """One PPR score per document, seeded by the query's tokens and their soft matches."""
    vocab = [node[1] for node in adj if node[0] == "t"]
    seeds = soft_seeds(query_tokens, vocab, sim, threshold)
    scores, _ = ppr.personalized_pagerank(adj, [("t", t) for t in seeds])
    return [scores.get(("d", i), 0.0) for i in range(n_docs)]
