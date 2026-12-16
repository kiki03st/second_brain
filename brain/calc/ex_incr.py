"""Incremental computation over the structure graph (experiment ex-incr).

The computation: for every region v, reach_k(v), the regions reachable from v in at most k hops,
v itself included:
    reach_0(v) = {v}
    reach_k(v) = {v} | union(reach_{k-1}(u) for u in out(v))
Edges follow the data: a directed connection gives a -> b, an undirected one a -> b and b -> a.
The graph is a multiset of connection keys (a, b, directed); an edge exists while any key gives it.

Two ways to keep reach_H current while connections change one at a time:
- full recomputation: `full_reach` over every region after each change (the baseline);
- `IncrementalReach`: an Adapton-style engine. Each (region, k) is a memoised node that records
  which (neighbour, k-1) nodes it read. A change to a region's out-edges marks the nodes that read
  that input dirty, and dirtiness spreads to their recorded dependents. Cleaning then walks the
  dirty nodes level by level and recomputes a node only if its input changed or a node it read
  actually changed value; otherwise its stored value is reused (change propagation with cutoff).
  Since every node is demanded after every change, cleaning is eager rather than on demand.

No file IO, no clock, no global state: the engine's state lives in its instance.
"""

from collections import Counter
from collections.abc import Iterable

Key = tuple[str, str, bool]


def edges_of(key: Key) -> tuple[tuple[str, str], ...]:
    a, b, directed = key
    return ((a, b),) if directed else ((a, b), (b, a))


def out_edges(nodes: Iterable[str], keys: Iterable[Key]) -> dict[str, set[str]]:
    out = {v: set() for v in nodes}
    for key in keys:
        for a, b in edges_of(key):
            out[a].add(b)
    return out


def full_reach(nodes: Iterable[str], out: dict[str, set[str]], hops: int = 3) -> dict[str, frozenset]:
    """reach_hops(v) for every v, computed from scratch level by level."""
    level = {v: frozenset((v,)) for v in nodes}
    for _ in range(hops):
        prev = level
        level = {}
        for v, succ in out.items():
            s = {v}
            for u in succ:
                s |= prev[u]
            level[v] = frozenset(s)
    return level


def bfs_reach(out: dict[str, set[str]], start: str, hops: int = 3) -> frozenset:
    """reach_hops(start) by breadth-first search: an independent reference for tests."""
    seen = {start}
    frontier = [start]
    for _ in range(hops):
        nxt = []
        for v in frontier:
            for u in out[v]:
                if u not in seen:
                    seen.add(u)
                    nxt.append(u)
        frontier = nxt
    return frozenset(seen)


class Graph:
    """A multiset of connection keys and the out-edge sets it gives."""

    def __init__(self, nodes: Iterable[str], keys: Iterable[Key]):
        self.nodes = list(nodes)
        self.keys = Counter(keys)
        self.out = out_edges(self.nodes, self.keys)

    def apply(self, op: str, key: Key) -> set[str]:
        """Add or remove one connection. Returns the regions whose out-edge set changed."""
        if op == "add":
            self.keys[key] += 1
        elif op == "remove":
            if not self.keys[key]:
                raise KeyError(f"no connection {key!r} to remove")
            self.keys[key] -= 1
            if not self.keys[key]:
                del self.keys[key]
        else:
            raise ValueError(f"unknown op {op!r}")
        changed = set()
        for a, b in edges_of(key):
            has = any(
                self.keys.get(k, 0) for k in ((a, b, True), (a, b, False), (b, a, False))
            )
            if has and b not in self.out[a]:
                self.out[a].add(b)
                changed.add(a)
            elif not has and b in self.out[a]:
                self.out[a].discard(b)
                changed.add(a)
        return changed


class IncrementalReach:
    """Memoised reach_k nodes with recorded reads; dirty marking and cleaning with cutoff."""

    def __init__(self, nodes: Iterable[str], keys: Iterable[Key], hops: int = 3):
        self.hops = hops
        self.graph = Graph(nodes, keys)
        nodes = self.graph.nodes
        # value[k][v] = reach_k(v); reads[k][v] = the u whose (u, k-1) node (v, k) read;
        # readers[k][u] = the v whose (v, k+1) node read (u, k).
        self.value = [{v: frozenset((v,)) for v in nodes}]
        self.reads = [None]
        self.readers = [{v: set() for v in nodes} for _ in range(hops)]
        for k in range(1, hops + 1):
            self.value.append({})
            self.reads.append({})
            for v in nodes:
                self._compute(k, v)

    def _compute(self, k: int, v: str) -> frozenset:
        prev = self.value[k - 1]
        succ = self.graph.out[v]
        s = {v}
        for u in succ:
            s |= prev[u]
        old_reads = self.reads[k].get(v, ())
        new_reads = tuple(succ)
        if set(old_reads) != set(new_reads):
            for u in old_reads:
                self.readers[k - 1][u].discard(v)
            for u in new_reads:
                self.readers[k - 1][u].add(v)
        self.reads[k][v] = new_reads
        value = frozenset(s)
        self.value[k][v] = value
        return value

    def apply(self, op: str, key: Key) -> dict[str, int]:
        """Apply one change and bring every reach_k up to date. Returns counts of nodes
        marked dirty, recomputed, and whose value changed."""
        inputs = self.graph.apply(op, key)
        # Dirty phase: nodes that read a changed input, then their recorded dependents.
        dirty = [set() for _ in range(self.hops + 1)]
        stack = [(k, v) for v in inputs for k in range(1, self.hops + 1)]
        while stack:
            k, v = stack.pop()
            if v in dirty[k]:
                continue
            dirty[k].add(v)
            if k < self.hops:
                stack.extend((k + 1, w) for w in self.readers[k][v])
        # Clean phase, level by level: recompute only where an input or a read node changed.
        changed_prev: set[str] = set()
        recomputed = changed = 0
        for k in range(1, self.hops + 1):
            changed_here = set()
            for v in dirty[k]:
                if v in inputs or any(u in changed_prev for u in self.reads[k][v]):
                    old = self.value[k][v]
                    recomputed += 1
                    if self._compute(k, v) != old:
                        changed_here.add(v)
            changed += len(changed_here)
            changed_prev = changed_here
        return {"dirty": sum(map(len, dirty)), "recomputed": recomputed, "changed": changed}

    def result(self) -> dict[str, frozenset]:
        return self.value[self.hops]
