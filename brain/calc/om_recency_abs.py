"""Repair variant of `brain.calc.om_recency.recall_scores`: relevance kept on its own scale.

The original divides each query's relevances by the query's top relevance, so the top candidate's
final score is weight * recency whatever the match quality, and a threshold on it cannot tell an
answered query from an unanswerable one. This variant multiplies the relevance as given
(final = rel * w * recency); weight and recency are the original's, unchanged. Within one query
the order is the same as the original's.
"""

from brain.calc import om_recency


def recall_scores(relevances, weights, recencies):
    """Final scores for one query: relevance (unscaled) times weight and recency."""
    return [om_recency.recall_score(r, w, a) for r, w, a in zip(relevances, weights, recencies)]
