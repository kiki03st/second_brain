"""Reciprocal rank fusion of ranked lists, and a token-budget trim of a ranked list.

Re-implemented from the description of hindsight's retrieval fusion (MIT, commit 39803fb):
score(d) = sum over arms of 1 / (k + rank_arm(d)), ranks from 1, equal weights, k = 60.
A document missing from an arm contributes nothing for that arm.
"""

RRF_K = 60


def arm_ranking(scores, ids):
    """One arm's ranked list of ids: documents with a positive score, highest first,
    ties by id. A document with score 0 (no match, not reached) is not in the arm."""
    present = [i for i, s in enumerate(scores) if s > 0]
    present.sort(key=lambda i: (-scores[i], ids[i]))
    return [ids[i] for i in present]


def rrf_scores(rankings, k=RRF_K):
    """{id: fused score} over every id in at least one ranked list (rank 1 is the first item)."""
    fused = {}
    for ranking in rankings:
        for pos, doc in enumerate(ranking, 1):
            fused[doc] = fused.get(doc, 0.0) + 1.0 / (k + pos)
    return fused


def rrf_rank(rankings, all_ids, k=RRF_K):
    """Every id in `all_ids` ordered by fused score, highest first, ties by id.
    Ids in no ranking score 0 and come last, by id."""
    fused = rrf_scores(rankings, k)
    return sorted(all_ids, key=lambda d: (-fused.get(d, 0.0), d))


def token_budget_trim(ranked, token_counts, budget):
    """The longest prefix of `ranked` whose total token count is <= `budget`.
    Stops at the first item that would exceed it (later, shorter items are not pulled forward)."""
    kept, used = [], 0
    for doc in ranked:
        cost = token_counts[doc]
        if used + cost > budget:
            break
        kept.append(doc)
        used += cost
    return kept


def kiwi_token_count(text, kiwi):
    """Number of Kiwi tokens (every morpheme, punctuation included) in `text`."""
    return len(kiwi.tokenize(text))
