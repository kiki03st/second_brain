"""nocturne_memory-style resurfacing of stale memories, and version chains.

Re-implemented from the description in docs/bench/om_criteria.md (branch om-resurface).
Pure functions: no file IO, no clock, no global state. Randomness comes only from the
`random.Random` passed in, so a fixed seed gives a fixed result.

Time is counted in runs (design: nocturne_memory counts days).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from typing import Mapping, Optional, Sequence

DEFAULT_PRIORITY = 2
MAX_PRIORITY = 20


# ---------------------------------------------------------------- resurfacing

def effective_priority(p: Optional[int]) -> int:
    """Missing priority counts as 2; otherwise clamp to 0..20."""
    if p is None:
        return DEFAULT_PRIORITY
    return min(max(int(p), 0), MAX_PRIORITY)


def threshold(p: Optional[int]) -> int:
    """Staleness threshold T(p) in runs: 3 for p == 0, else int(3.5 * 2**p)."""
    q = effective_priority(p)
    return 3 if q == 0 else int(3.5 * 2 ** q)


def is_stale(now: int, last_access: int, p: Optional[int]) -> bool:
    return now - last_access >= threshold(p)


def stale_runs(now: int, last_access: int, p: Optional[int]) -> int:
    """Runs past the threshold (0 on the run the item becomes stale)."""
    return (now - last_access) - threshold(p)


def weight(now: int, last_access: int, p: Optional[int]) -> float:
    """Draw weight w = max(stale_runs, 0.5) * 0.5**p."""
    return max(stale_runs(now, last_access, p), 0.5) * 0.5 ** effective_priority(p)


def weighted_sample(weights: Sequence[tuple[str, float]], k: int, rng: random.Random) -> list[str]:
    """Draw up to k ids without replacement, each draw proportional to weight.

    `weights` is taken in the order given; callers pass it sorted by id for determinism.
    """
    pool = [(i, w) for i, w in weights if w > 0]
    out: list[str] = []
    while pool and len(out) < k:
        total = sum(w for _, w in pool)
        x = rng.random() * total
        acc = 0.0
        pick = len(pool) - 1
        for j, (_, w) in enumerate(pool):
            acc += w
            if x < acc:
                pick = j
                break
        out.append(pool.pop(pick)[0])
    return out


def review_session(now: int, last_access: Mapping[str, int], priority: Mapping[str, Optional[int]],
                   r: int, rng: random.Random) -> list[str]:
    """One review session at run `now`: draw r stale items. Does not change its inputs."""
    cands = [(i, weight(now, last_access[i], priority.get(i)))
             for i in sorted(last_access) if is_stale(now, last_access[i], priority.get(i))]
    return weighted_sample(cands, r, rng)


def simulate(last_access: Mapping[str, int], priority: Mapping[str, Optional[int]],
             runs: int, r: int, seed: int) -> list[list[str]]:
    """Runs 1..runs, one session each; a drawn item's last access becomes that run.

    Returns the items reviewed at each run (index 0 = run 1).
    """
    rng = random.Random(seed)
    last = dict(last_access)
    out = []
    for now in range(1, runs + 1):
        picked = review_session(now, last, priority, r, rng)
        for i in picked:
            last[i] = now
        out.append(picked)
    return out


def simulate_uniform(ids: Sequence[str], runs: int, r: int, seed: int) -> list[list[str]]:
    """Baseline: each run draw r items uniformly without replacement from all items."""
    rng = random.Random(seed)
    pool = sorted(ids)
    return [rng.sample(pool, min(r, len(pool))) for _ in range(runs)]


# ---------------------------------------------------------------- versioning

@dataclass(frozen=True)
class Version:
    id: str
    key: str
    content: str
    deprecated: bool = False
    migrated_to: Optional[str] = None


Store = Mapping[str, Version]


def active_versions(store: Store, key: str) -> list[str]:
    """Ids of the key's versions that are not deprecated (exactly one in a sound store)."""
    return sorted(v.id for v in store.values() if v.key == key and not v.deprecated)


def active(store: Store, key: str) -> Optional[str]:
    """The key's single active version, or None if there is not exactly one."""
    act = active_versions(store, key)
    return act[0] if len(act) == 1 else None


def resolve(store: Store, vid: str) -> Optional[str]:
    """Follow migrated_to from vid to the end of the chain (None if broken or cyclic)."""
    seen = set()
    cur = vid
    while cur in store and cur not in seen:
        seen.add(cur)
        nxt = store[cur].migrated_to
        if nxt is None:
            return cur
        cur = nxt
    return None


def create(store: Store, key: str, vid: str, content: str) -> dict[str, Version]:
    if vid in store:
        raise ValueError(f"version {vid} exists")
    if active_versions(store, key):
        raise ValueError(f"key {key} already has an active version")
    out = dict(store)
    out[vid] = Version(vid, key, content)
    return out


def edit(store: Store, key: str, vid: str, content: str) -> dict[str, Version]:
    """Add a new version; the old active one is deprecated and migrated to it."""
    old = active(store, key)
    if old is None:
        raise ValueError(f"key {key} has no single active version")
    if vid in store:
        raise ValueError(f"version {vid} exists")
    out = dict(store)
    out[old] = replace(out[old], deprecated=True, migrated_to=vid)
    out[vid] = Version(vid, key, content)
    return out


def rollback(store: Store, target: str) -> dict[str, Version]:
    """Reactivate target; deprecate the current active version, migrated to target."""
    if target not in store:
        raise ValueError(f"version {target} not found")
    key = store[target].key
    cur = active(store, key)
    if cur is None:
        raise ValueError(f"key {key} has no single active version")
    if cur == target:
        return dict(store)
    out = dict(store)
    out[cur] = replace(out[cur], deprecated=True, migrated_to=target)
    out[target] = replace(out[target], deprecated=False, migrated_to=None)
    return out


def delete(store: Store, vid: str) -> dict[str, Version]:
    """Remove a deprecated version; versions migrated to it are relinked to its successor."""
    if vid not in store:
        raise ValueError(f"version {vid} not found")
    gone = store[vid]
    if not gone.deprecated:
        raise ValueError(f"version {vid} is active; roll back or edit first")
    out = {}
    for i, v in store.items():
        if i == vid:
            continue
        if v.migrated_to == vid:
            v = replace(v, migrated_to=gone.migrated_to)
        out[i] = v
    return out
