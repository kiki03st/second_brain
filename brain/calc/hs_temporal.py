"""A temporal retrieval arm in runs, re-implemented from hindsight's temporal arm (MIT).

Rule-based window parsing from Korean query text, proximity to the window, spreading over
temporal and causal links, and reciprocal rank fusion with a BM25 ranking. Pure functions:
the current run, the episodes and the BM25 scores are all passed in.

An episode is a dict with "id", "run" (int or None) and "caused_by" (list of ids).
A window is (start_run, end_run), inclusive, or None.
"""

import re

# Rules, most specific first. Each returns a window from the match and the current run.
# now_run is the run in progress, so the last finished run is now_run - 1.
_RULES = [
    # "N번째부터 M번째 실행"
    (re.compile(r"(\d+)\s*번째\s*부터\s*(\d+)\s*번째\s*실행"),
     lambda m, now: (int(m.group(1)), int(m.group(2)))),
    # "실행 N~M"
    (re.compile(r"실행\s*(\d+)\s*~\s*(\d+)"),
     lambda m, now: (int(m.group(1)), int(m.group(2)))),
    # "실행 N"
    (re.compile(r"실행\s*(\d+)"),
     lambda m, now: (int(m.group(1)), int(m.group(1)))),
    # "최근 K번": the last K finished runs
    (re.compile(r"최근\s*(\d+)\s*번"),
     lambda m, now: (now - int(m.group(1)), now - 1)),
    # "처음 K번"
    (re.compile(r"처음\s*(\d+)\s*번"),
     lambda m, now: (1, int(m.group(1)))),
    # "지난 실행" / "직전 실행"
    (re.compile(r"(?:지난|직전)\s*실행"),
     lambda m, now: (now - 1, now - 1)),
]

TEMPORAL_MAX_DIFF = 2
CAUSAL_WEIGHT = 1.0
CAUSAL_BOOST = 2.0
DECAY = 0.7
FRONTIER_MIN = 0.2
MAX_ITERATIONS = 5
LINKS_PER_NODE = 10
ENTRY_POINTS = 10
NO_RUN_PROXIMITY = 0.5
RRF_K = 60


def parse_window(text, now_run):
    """The (start, end) run window named in `text`, or None when no rule matches."""
    for pattern, make in _RULES:
        m = pattern.search(text)
        if m:
            a, b = make(m, now_run)
            return (min(a, b), max(a, b))
    return None


def proximity(run, window):
    """1.0 inside the window, falling linearly to 0 at half a window length outside it.

    An episode with no run scores 0.5.
    """
    if run is None:
        return NO_RUN_PROXIMITY
    start, end = window
    if start <= run <= end:
        return 1.0
    length = max(1, end - start + 1)
    dist = start - run if run < start else run - end
    return 1.0 - min(dist / (length / 2), 1.0)


def temporal_weight(diff):
    """Weight of a temporal link between runs `diff` apart."""
    return max(0.3, 1.0 - diff / 3)


def build_links(episodes):
    """Per episode id, its outgoing links as (neighbour id, weight, boost), best first.

    Temporal links join episodes whose runs differ by at most 2, in both directions.
    Causal links run from an episode to each id in its caused_by (towards the cause).
    Each node keeps its 10 strongest links (weight * boost, ties by neighbour id).
    """
    links = {e["id"]: [] for e in episodes}
    timed = [e for e in episodes if e.get("run") is not None]
    for i, a in enumerate(timed):
        for b in timed[i + 1:]:
            diff = abs(a["run"] - b["run"])
            if diff <= TEMPORAL_MAX_DIFF:
                w = temporal_weight(diff)
                links[a["id"]].append((b["id"], w, 1.0))
                links[b["id"]].append((a["id"], w, 1.0))
    for e in episodes:
        for cause in e.get("caused_by") or []:
            if cause in links:
                links[e["id"]].append((cause, CAUSAL_WEIGHT, CAUSAL_BOOST))
    return {k: sorted(v, key=lambda x: (-x[1] * x[2], x[0]))[:LINKS_PER_NODE]
            for k, v in links.items()}


def temporal_arm(episodes, window, bm25_by_id, spread=True, links=None):
    """The arm's ranking: episode ids with a positive score, best first.

    Entry points are the up-to-10 episodes with the best positive proximity (ties by BM25
    score, then id). With `spread`, scores propagate over links: propagated = parent *
    weight * boost * 0.7, node score = max(own proximity, propagated); a node joins the
    next frontier only if its score is above 0.2; at most 5 iterations. Without `spread`
    the arm is the entry points alone. No window: an empty ranking.
    """
    if window is None:
        return []

    def bm(i):
        return bm25_by_id.get(i, 0.0)

    own = {e["id"]: proximity(e.get("run"), window) for e in episodes}
    entries = sorted((i for i, p in own.items() if p > 0), key=lambda i: (-own[i], -bm(i), i))
    entries = entries[:ENTRY_POINTS]
    score = {i: own[i] for i in entries}
    if spread:
        if links is None:
            links = build_links(episodes)
        frontier = sorted(i for i in entries if score[i] > FRONTIER_MIN)
        for _ in range(MAX_ITERATIONS):
            if not frontier:
                break
            nxt = set()
            for parent in frontier:
                for nb, w, boost in links.get(parent, []):
                    new = max(own.get(nb, 0.0), score[parent] * w * boost * DECAY)
                    if new > score.get(nb, 0.0):
                        score[nb] = new
                        if new > FRONTIER_MIN:
                            nxt.add(nb)
            frontier = sorted(nxt)
    return sorted((i for i, s in score.items() if s > 0), key=lambda i: (-score[i], -bm(i), i))


def bm25_ranking(ids, scores):
    """Ids with a positive BM25 score, best first, ties in dataset order."""
    order = sorted(range(len(ids)), key=lambda i: (-scores[i], i))
    return [ids[i] for i in order if scores[i] > 0]


def rrf(rankings, k=RRF_K):
    """Reciprocal rank fusion: id -> sum over rankings of 1 / (k + rank), rank from 1."""
    fused = {}
    for ranking in rankings:
        for pos, i in enumerate(ranking, 1):
            fused[i] = fused.get(i, 0.0) + 1.0 / (k + pos)
    return fused


def fused_order(ids, rankings, k=RRF_K):
    """Every id: fused ones by RRF score (ties in dataset order), then the rest in dataset order."""
    fused = rrf(rankings, k)
    pos = {i: n for n, i in enumerate(ids)}
    head = sorted(fused, key=lambda i: (-fused[i], pos[i]))
    return head + [i for i in ids if i not in fused]
