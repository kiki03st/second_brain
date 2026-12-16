"""Generative Agents retrieval score: recency + importance + relevance, each min-max normalised.

recency = 0.995 ** (runs since last retrieval); importance = 1 if the episode came with a failure
or a reward of magnitude >= 1, else 0; relevance = a given score (here BM25). Weights are 1.
"""


def recency(now_run, last_run, decay=0.995):
    """decay ** (runs since last retrieval)."""
    return decay ** (now_run - last_run)


def importance(failure, reward):
    """1.0 for a failure or a reward of magnitude >= 1, else 0.0."""
    return 1.0 if failure or abs(reward) >= 1 else 0.0


def min_max(values):
    """Scale to 0..1; a constant list scales to all zeros."""
    lo, hi = min(values), max(values)
    if hi == lo:
        return [0.0] * len(values)
    return [(v - lo) / (hi - lo) for v in values]


def combined_scores(relevances, recencies, importances, weights=(1.0, 1.0, 1.0)):
    """Per item: the parts (recency, importance, relevance) after min-max and their weighted sum."""
    rec, imp, rel = min_max(recencies), min_max(importances), min_max(relevances)
    wr, wi, wv = weights
    return [{"recency": a, "importance": b, "relevance": c, "total": wr * a + wi * b + wv * c}
            for a, b, c in zip(rec, imp, rel)]
