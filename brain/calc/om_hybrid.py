"""Two ways to fuse the BM25 and PPR arms, re-implemented from descriptions (no code copied).

(a) graphiti reciprocal rank fusion (Apache-2.0, commit 7a8efd5): score(d) = sum over arms of
    1 / (rank0 + 1), rank0 counted from 0, i.e. k = 1 with 0-based ranks.
(b) mem0 additive fusion (Apache-2.0, commit 0cb85ae): the raw BM25 score goes through a logistic
    curve whose centre and slope depend on the number of query tokens; the PPR score is divided by
    the query's top PPR score; the two are averaged.

Both use the same arm rule as calc-hs-fusion: an episode with score 0 in an arm is absent from that
arm and gets nothing from it. Ties by episode id; episodes in no arm score 0 and come last, by id.
"""

import math

# (max query tokens, centre m, slope s); the last row covers everything longer.
MEM0_SIGMOID = ((3, 5.0, 0.7), (6, 7.0, 0.6), (9, 9.0, 0.5), (15, 10.0, 0.5), (None, 12.0, 0.5))


def arm_ranking(scores, ids):
    """One arm's ranked ids: documents with a positive score, highest first, ties by id."""
    present = [i for i, s in enumerate(scores) if s > 0]
    present.sort(key=lambda i: (-scores[i], ids[i]))
    return [ids[i] for i in present]


def rrf0_scores(rankings):
    """{id: sum over rankings of 1 / (rank0 + 1)} with rank0 counted from 0 (graphiti, k = 1)."""
    fused = {}
    for ranking in rankings:
        for rank0, doc in enumerate(ranking):
            fused[doc] = fused.get(doc, 0.0) + 1.0 / (rank0 + 1)
    return fused


def order_by(fused, all_ids):
    """Every id in `all_ids` by fused score, highest first, ties by id; missing ids score 0."""
    return sorted(all_ids, key=lambda d: (-fused.get(d, 0.0), d))


def mem0_params(n_query_tokens):
    """(m, s) of mem0's BM25 logistic curve for a query of `n_query_tokens` tokens."""
    for limit, m, s in MEM0_SIGMOID:
        if limit is None or n_query_tokens <= limit:
            return m, s
    raise AssertionError("unreachable")


def mem0_bm25_norm(raw, n_query_tokens):
    """1 / (1 + exp(-s * (raw - m))) with (m, s) from the query length."""
    m, s = mem0_params(n_query_tokens)
    return 1.0 / (1.0 + math.exp(-s * (raw - m)))


def mem0_scores(bm25_raw, ppr_raw, ids, n_query_tokens):
    """{id: (bm25_n + ppr_n) / 2}. bm25_n is the logistic of the raw BM25 score, ppr_n the PPR score
    over the query's top PPR score; an arm where the episode scores 0 contributes 0."""
    top_ppr = max(ppr_raw) if ppr_raw else 0.0
    fused = {}
    for doc, b, p in zip(ids, bm25_raw, ppr_raw):
        bn = mem0_bm25_norm(b, n_query_tokens) if b > 0 else 0.0
        pn = p / top_ppr if p > 0 and top_ppr > 0 else 0.0
        if b > 0 or p > 0:
            fused[doc] = (bn + pn) / 2.0
    return fused
