"""Bi-temporal fact edges with rule-based invalidation (after graphiti), plus two baselines.

Each fact is an edge (subject, relation, object) with valid_at / invalid_at (valid time) and
created_at / expired_at (transaction time). Time unit: runs (design); "now" is the arrival index.

graphiti asks an LLM which existing edges a new edge contradicts. Here the rule is fixed:
candidates are the live (not expired) edges with the same subject and relation and a different
object. Pure functions over tuples; no IO, no clock, no global state.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Iterable

INF = float("inf")


@dataclass(frozen=True)
class Edge:
    subject: str
    relation: str
    obj: str
    valid_at: int
    invalid_at: int | None = None
    created_at: int = 0
    expired_at: int | None = None

    @property
    def key(self) -> tuple[str, str]:
        return (self.subject, self.relation)

    @property
    def live(self) -> bool:
        return self.expired_at is None


def _end(e: Edge) -> float:
    return INF if e.invalid_at is None else e.invalid_at


def overlaps(a: Edge, b: Edge) -> bool:
    """Half-open valid-time intervals [valid_at, invalid_at) intersect."""
    return a.valid_at < _end(b) and b.valid_at < _end(a)


def add_edge(store: tuple[Edge, ...], subject: str, relation: str, obj: str,
             valid_at: int, now: int) -> tuple[Edge, ...]:
    """Return the store after adding one edge at arrival index `now`."""
    for e in store:
        if (e.subject, e.relation, e.obj, e.valid_at) == (subject, relation, obj, valid_at):
            return store  # exact duplicate: not added again
    new = Edge(subject, relation, obj, valid_at, created_at=now)
    cand = [i for i, e in enumerate(store)
            if e.live and e.key == new.key and e.obj != obj]
    # older news arriving late: closed by the earliest later-starting candidate
    later = [store[i].valid_at for i in cand if store[i].valid_at > valid_at]
    if later:
        new = replace(new, invalid_at=min(later), expired_at=now)
    out = list(store)
    for i in cand:
        c = out[i]
        if c.valid_at < new.valid_at and overlaps(c, new):
            out[i] = replace(c, invalid_at=new.valid_at, expired_at=now)
    out.append(new)
    return tuple(out)


def build(stream: Iterable[tuple[str, str, str, int]]) -> tuple[Edge, ...]:
    """Add (subject, relation, object, valid_at) facts in arrival order; now = arrival index."""
    store: tuple[Edge, ...] = ()
    for now, (s, r, o, v) in enumerate(stream):
        store = add_edge(store, s, r, o, v, now)
    return store


def as_of(store: Iterable[Edge], subject: str, relation: str, t: int) -> frozenset[str]:
    """Objects valid at t: valid_at <= t and (invalid_at is None or invalid_at > t)."""
    return frozenset(e.obj for e in store
                     if e.subject == subject and e.relation == relation
                     and e.valid_at <= t and (e.invalid_at is None or e.invalid_at > t))


# --- baselines ---------------------------------------------------------------------------

def overwrite_build(stream: Iterable[tuple[str, str, str, int]]) -> dict[tuple[str, str], str]:
    """One object per key; the last arrival wins; no history."""
    out: dict[tuple[str, str], str] = {}
    for s, r, o, _v in stream:
        out[(s, r)] = o
    return out


def overwrite_as_of(store: dict[tuple[str, str], str], subject: str, relation: str,
                    t: int) -> frozenset[str]:
    """The overwrite store has no time: it answers its current object for every t."""
    o = store.get((subject, relation))
    return frozenset() if o is None else frozenset({o})


def append_build(stream: Iterable[tuple[str, str, str, int]]) -> tuple[tuple[str, str, str, int], ...]:
    """Keep every fact as it arrived."""
    return tuple(stream)


def append_as_of(store: Iterable[tuple[str, str, str, int]], subject: str, relation: str,
                 t: int) -> frozenset[str]:
    """Objects of the latest valid_at <= t for the key (all of them on a tie)."""
    rows = [(v, o) for s, r, o, v in store if s == subject and r == relation and v <= t]
    if not rows:
        return frozenset()
    top = max(v for v, _ in rows)
    return frozenset(o for v, o in rows if v == top)
