"""Formal concept analysis for memory categories (experiment, kept off the run path).

A context is a mapping item id -> set of attribute tokens. A formal concept is a pair
(extent, intent): the extent is every item carrying all of the intent, and the intent is
every attribute shared by all of the extent. Concepts are returned as pairs of frozensets.

Everything here is pure: no file IO, no global state, no randomness.
"""

from __future__ import annotations

from typing import Iterable, Mapping


# ---------------------------------------------------------------------------
# Bitset encoding


def _encode(context: Mapping[str, Iterable[str]], attributes: Iterable[str] | None = None):
    objs = sorted(context)
    attrs = sorted(set(attributes) if attributes is not None else {a for o in objs for a in context[o]})
    aidx = {a: i for i, a in enumerate(attrs)}
    rows = []  # per object: bitset of attributes
    for o in objs:
        r = 0
        for a in context[o]:
            r |= 1 << aidx[a]
        rows.append(r)
    cols = [0] * len(attrs)  # per attribute: bitset of objects
    for j, r in enumerate(rows):
        for i in range(len(attrs)):
            if r >> i & 1:
                cols[i] |= 1 << j
    return objs, attrs, rows, cols


def _decode(bits: int, names: list[str]) -> frozenset:
    out, i = [], 0
    while bits:
        if bits & 1:
            out.append(names[i])
        bits >>= 1
        i += 1
    return frozenset(out)


def _extent(intent: int, cols: list[int], all_objs: int) -> int:
    e = all_objs
    i = 0
    b = intent
    while b:
        if b & 1:
            e &= cols[i]
        b >>= 1
        i += 1
    return e


def _intent(extent: int, rows: list[int], all_attrs: int) -> int:
    m = all_attrs
    j = 0
    b = extent
    while b:
        if b & 1:
            m &= rows[j]
        b >>= 1
        j += 1
    return m


# ---------------------------------------------------------------------------
# Batch: Next Closure (Ganter 1984)


def concepts_next_closure(context: Mapping[str, Iterable[str]], attributes: Iterable[str] | None = None) -> set:
    """All formal concepts of the context, by Ganter's Next Closure over the attributes.

    `attributes` fixes the attribute universe (default: every attribute any item carries).
    Returns a set of (extent, intent) frozenset pairs.
    """
    objs, attrs, rows, cols = _encode(context, attributes)
    n = len(attrs)
    all_o = (1 << len(objs)) - 1
    all_a = (1 << n) - 1

    def close(b: int) -> int:
        return _intent(_extent(b, cols, all_o), rows, all_a)

    # Lectic order: attribute 0 is the most significant (Ganter's convention with
    # attribute i < j meaning i comes first).
    out = set()
    a = close(0)
    while True:
        out.add((_decode(_extent(a, cols, all_o), objs), _decode(a, attrs)))
        if a == all_a:
            break
        nxt = None
        for i in range(n - 1, -1, -1):
            bit = 1 << i
            if a & bit:
                continue
            lower = a & ((1 << i) - 1)  # attributes before i
            b = close(lower | bit)
            # b must add no attribute before i
            if (b & ((1 << i) - 1)) == lower:
                nxt = b
                break
        if nxt is None:
            break
        a = nxt
    return out


# ---------------------------------------------------------------------------
# Incremental: add one item at a time (intent system closed under intersection)


def concepts_empty(attributes: Iterable[str]) -> dict:
    """The concept set of a context with no items: one concept (no items, all attributes).

    The incremental state is a dict intent(frozenset) -> extent(frozenset).
    """
    return {frozenset(attributes): frozenset()}


def concepts_add_item(state: Mapping[frozenset, frozenset], item: str, attrs: Iterable[str]) -> dict:
    """Return the concept state after adding one item (pure: the input is not modified).

    The intents of a context are exactly the intersections of item intents together with
    the full attribute set. Adding item g with attribute set I: every old intent X stays,
    gaining g in its extent when X is a subset of I; every new intersection Y = X & I that
    was not an intent becomes one, with extent = (extent of its old closure) + g. The old
    closure of Y is the generator X with the largest extent, so the union of the
    generators' extents equals it.
    """
    ig = frozenset(attrs)
    new = dict(state)
    candidates: dict = {}
    for x, ext in state.items():
        y = x & ig
        if y == x:
            new[x] = ext | {item}
        elif y not in state:
            candidates[y] = candidates.get(y, frozenset()) | ext
    for y, ext in candidates.items():
        new[y] = ext | {item}
    return new


def concepts_incremental(context: Mapping[str, Iterable[str]], attributes: Iterable[str] | None = None,
                         order: Iterable[str] | None = None) -> set:
    """All concepts, built by adding items one at a time in `order` (default: sorted ids)."""
    attrs = set(attributes) if attributes is not None else {a for o in context for a in context[o]}
    state = concepts_empty(attrs)
    for o in (order if order is not None else sorted(context)):
        state = concepts_add_item(state, o, context[o])
    return {(ext, intent) for intent, ext in state.items()}


# ---------------------------------------------------------------------------
# Reporting and the baseline


def report_categories(concepts: Iterable, min_extent: int = 3, min_intent: int = 2) -> list:
    """Concepts with |extent| >= min_extent and |intent| >= min_intent, keeping for each
    extent only the largest intent (in a full concept set each extent has one intent, so
    this only matters for inputs that are not closed). Sorted for determinism."""
    best: dict = {}
    for ext, intent in concepts:
        if len(ext) >= min_extent and len(intent) >= min_intent:
            cur = best.get(ext)
            if cur is None or len(intent) > len(cur) or (len(intent) == len(cur) and sorted(intent) < sorted(cur)):
                best[ext] = intent
    return sorted(((e, i) for e, i in best.items()), key=lambda c: (sorted(c[0]), sorted(c[1])))


def jaccard(a: Iterable, b: Iterable) -> float:
    a, b = set(a), set(b)
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def average_linkage(context: Mapping[str, Iterable[str]], cut: float = 0.5) -> list:
    """Average-linkage agglomerative clustering on Jaccard distance between attribute sets.

    Merges the closest pair while its average distance is <= cut (the flat-cluster rule
    of scipy's fcluster with criterion "distance"). Ties: the pair with the smallest
    sorted-index position. Returns a list of frozensets of item ids covering every item.
    """
    objs = sorted(context)
    sets = [set(context[o]) for o in objs]
    n = len(objs)
    d = [[1.0 - jaccard(sets[i], sets[j]) for j in range(n)] for i in range(n)]
    clusters = {i: [i] for i in range(n)}
    # Sum of pairwise distances between clusters; average = sum / (|A||B|).
    sums = {(i, j): d[i][j] for i in range(n) for j in range(i + 1, n)}
    while len(clusters) > 1:
        best, bp = None, None
        for (i, j), s in sums.items():
            avg = s / (len(clusters[i]) * len(clusters[j]))
            if best is None or avg < best - 1e-12:
                best, bp = avg, (i, j)
        if best > cut + 1e-12:
            break
        i, j = bp
        clusters[i] = clusters[i] + clusters.pop(j)
        new_sums = {}
        for (a, b), s in sums.items():
            if j in (a, b):
                continue
            new_sums[(a, b)] = s
        for k in clusters:
            if k == i:
                continue
            key = (min(i, k), max(i, k))
            sj = sums[(min(j, k), max(j, k))]
            new_sums[key] = sums[key] + sj
        sums = new_sums
    return sorted((frozenset(objs[m] for m in ms) for ms in clusters.values()), key=sorted)


def recovered(true_members: Mapping[str, Iterable[str]], reported_extents: Iterable[Iterable[str]],
              threshold: float = 0.8) -> dict:
    """For each true category id: the best Jaccard of any reported extent with its members,
    and whether it reaches `threshold`."""
    exts = [set(e) for e in reported_extents]
    out = {}
    for cid, mem in true_members.items():
        best = max((jaccard(mem, e) for e in exts), default=0.0)
        out[cid] = (best, best >= threshold)
    return out
