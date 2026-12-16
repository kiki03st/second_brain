"""MemoryOS-style segment heat with LFU eviction, and LRU / FIFO segment caches as baselines.

Re-implemented from the description in docs/bench/om_criteria.md (om-heat); no MemoryOS code.
Pure functions: no file IO, no global state, no clock. Time is the request index ("run").

Model of one request for topic x at time t (MemoryOS order, LLM and embedding steps left out):
1. Hit if x has a segment in mid-term. On a hit: N_visit += 1, access count += 1, last visit = t.
2. The request becomes an item in the short-term FIFO (size 10). On overflow the oldest item moves
   into the mid-term segment of its topic (L_interaction += 1); a missing segment is created
   (N_visit 0, L_interaction 1, access count 0, last visit t). Mid-term holds at most C segments;
   creating one when full evicts the lowest access count (LFU), ties by oldest last visit, then
   lowest topic id.
3. Heat H = N_visit + L_interaction + exp(-dt / tau), dt = t - last visit. If the hottest segment
   (ties by lowest topic id) has H >= threshold it is promoted: marked long-term, N_visit and
   L_interaction reset to 0. It stays in mid-term; the access count is not reset (MemoryOS keeps the
   LFU counter apart from N_visit).
"""

import math
from collections import OrderedDict, deque

STM_SIZE = 10
TAU = 24.0
THRESHOLD = 5.0


def heat(n_visit, l_interaction, dt, tau=TAU, alpha=1.0, beta=1.0, gamma=1.0):
    """Segment heat: alpha*N_visit + beta*L_interaction + gamma*exp(-dt/tau)."""
    return alpha * n_visit + beta * l_interaction + gamma * math.exp(-dt / tau)


def lfu_victim(segments):
    """Topic to evict: lowest access count, then oldest last visit, then lowest topic id."""
    return min(segments, key=lambda k: (segments[k]["access"], segments[k]["last"], k))


def hottest(segments, now, tau=TAU):
    """(topic, heat) of the hottest segment, ties by lowest topic id; (None, None) if empty."""
    best, best_h = None, None
    for k in sorted(segments):
        s = segments[k]
        h = heat(s["n_visit"], s["l_inter"], now - s["last"], tau)
        if best_h is None or h > best_h:
            best, best_h = k, h
    return best, best_h


def simulate_memoryos(requests, capacity=20, stm_size=STM_SIZE, tau=TAU, threshold=THRESHOLD):
    """Run the request stream through the heat model.

    Returns a dict:
      hits: list of bool, mid-term hit per request;
      stm_hits: list of bool, hit in mid-term or in the short-term FIFO (before the push);
      promotions: list of (time, topic);
      evictions: list of (time, topic);
      final_mid: sorted topics in mid-term after the last request.
    """
    mid = {}
    stm = deque()
    hits, stm_hits, promotions, evictions = [], [], [], []
    for t, x in enumerate(requests):
        hit = x in mid
        hits.append(hit)
        stm_hits.append(hit or x in stm)
        if hit:
            s = mid[x]
            s["n_visit"] += 1
            s["access"] += 1
            s["last"] = t
        stm.append(x)
        if len(stm) > stm_size:
            y = stm.popleft()
            if y in mid:
                mid[y]["l_inter"] += 1
            else:
                if len(mid) >= capacity:
                    v = lfu_victim(mid)
                    del mid[v]
                    evictions.append((t, v))
                mid[y] = {"n_visit": 0, "l_inter": 1, "access": 0, "last": t, "long": False}
        k, h = hottest(mid, t, tau)
        if k is not None and h >= threshold:
            s = mid[k]
            s["long"] = True
            s["n_visit"] = 0
            s["l_inter"] = 0
            promotions.append((t, k))
    return {"hits": hits, "stm_hits": stm_hits, "promotions": promotions, "evictions": evictions,
            "final_mid": sorted(mid)}


def simulate_lru(requests, capacity=20):
    """Hit per request for an LRU cache of `capacity` segments."""
    cache = OrderedDict()
    hits = []
    for x in requests:
        if x in cache:
            hits.append(True)
            cache.move_to_end(x)
        else:
            hits.append(False)
            if len(cache) >= capacity:
                cache.popitem(last=False)
            cache[x] = True
    return hits


def simulate_fifo(requests, capacity=20):
    """Hit per request for a FIFO cache of `capacity` segments (a hit does not refresh)."""
    cache = OrderedDict()
    hits = []
    for x in requests:
        if x in cache:
            hits.append(True)
        else:
            hits.append(False)
            if len(cache) >= capacity:
                cache.popitem(last=False)
            cache[x] = True
    return hits


def hit_rate(hits, start, end):
    """Share of hits among requests start..end-1 (0.0 for an empty range)."""
    n = end - start
    return sum(hits[start:end]) / n if n > 0 else 0.0
