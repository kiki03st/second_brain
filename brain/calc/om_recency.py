"""agent-memory's recall score: relevance times an importance weight times a recency factor.

final = rel * w * recency, where
rel = the episode's relevance (here BM25) divided by the query's top relevance (0 when the top is 0),
recency = max(0.25, 0.5 ** (age / 50)), age = now_run - last_retrieved_run
(agent-memory: a 180-day half-life; 50 runs here, design),
w = 1.5 for an important episode, else 1.0 (design: one sleep with one read gives +0.5).
Baseline (relevance only) is `brain.calc.bm25`; "important" is `brain.calc.memory_score.importance`.
"""

HALF_LIFE = 50
RECENCY_FLOOR = 0.25
IMPORTANT_WEIGHT = 1.5
DEFAULT_WEIGHT = 1.0


def scale_by_top(scores):
    """Each score divided by the largest; all zeros when the largest is 0 or below."""
    top = max(scores) if scores else 0.0
    if top <= 0:
        return [0.0] * len(scores)
    return [s / top for s in scores]


def recency(now_run, last_run, half_life=HALF_LIFE, floor=RECENCY_FLOOR):
    """0.5 ** (age / half_life), never below `floor`."""
    return max(floor, 0.5 ** ((now_run - last_run) / half_life))


def weight(important):
    """1.5 for an important episode, else 1.0."""
    return IMPORTANT_WEIGHT if important else DEFAULT_WEIGHT


def recall_score(rel, w, rec):
    """rel * w * rec."""
    return rel * w * rec


def recall_scores(relevances, weights, recencies):
    """Final scores for one query: relevance scaled by its top, times weight and recency."""
    rel = scale_by_top(relevances)
    return [recall_score(r, w, a) for r, w, a in zip(rel, weights, recencies)]
