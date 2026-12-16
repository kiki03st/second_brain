"""Hindsight's multiplicative rerank of a relevance score by recency and evidence.

final = rel * (1 + 0.2 * (recency - 0.5)) * (1 + 0.1 * (evidence - 0.5)), where
rel = the episode's relevance divided by the query's top relevance (0 when the top is 0),
recency = max(0.1, 1 - (now_run - last_run) / 100) (hindsight: days / 365; runs / 100 here),
evidence = 1.0 for an important episode, else 0.5 (standing in for hindsight's proof count).
Baselines (relevance only, min-max sum) are in `brain.calc.memory_score` and `brain.calc.bm25`.
"""

RECENCY_WEIGHT = 0.2
EVIDENCE_WEIGHT = 0.1
RECENCY_SPAN = 100
RECENCY_FLOOR = 0.1


def scale_by_top(scores):
    """Each score divided by the largest; all zeros when the largest is 0 or below."""
    top = max(scores) if scores else 0.0
    if top <= 0:
        return [0.0] * len(scores)
    return [s / top for s in scores]


def recency(now_run, last_run, span=RECENCY_SPAN, floor=RECENCY_FLOOR):
    """Linear decay over `span` runs, never below `floor`."""
    return max(floor, 1.0 - (now_run - last_run) / span)


def evidence(important):
    """1.0 for an important episode, else 0.5."""
    return 1.0 if important else 0.5


def rerank_score(rel, rec, ev):
    """rel * (1 + 0.2 (rec - 0.5)) * (1 + 0.1 (ev - 0.5))."""
    return rel * (1 + RECENCY_WEIGHT * (rec - 0.5)) * (1 + EVIDENCE_WEIGHT * (ev - 0.5))


def rerank_scores(relevances, recencies, evidences):
    """Final scores for one query: relevance scaled by its top, then the two boosts."""
    rel = scale_by_top(relevances)
    return [rerank_score(r, a, e) for r, a, e in zip(rel, recencies, evidences)]
