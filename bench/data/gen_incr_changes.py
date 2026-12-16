"""Generate bench/data/incr_changes.json: the change sequence for the ex-incr benchmark.

Deterministic: run `python bench/data/gen_incr_changes.py` from the repo root; the seed is stored in
the output. The structure is the model's own, loaded with brain.load.load().

A connection is keyed (a, b, directed), as in the data files. The graph is a multiset of these keys:
removing a connection removes one occurrence, so a pair that two rows connect stays connected.
Directed connections give the edge a -> b; undirected ones give a -> b and b -> a.

Changes 0..199 ("ordinary"): 100 removals and 100 additions, in a seeded random interleaving.
- removal: a connection drawn uniformly from those present at that point in the sequence.
- addition: two distinct existing regions drawn uniformly, redrawn until the pair has no connection
  in either direction; directed with the base structure's share of directed connections (55/854).
Changes 200..219 ("hub"): the 5 regions with the highest degree in the base structure (degree =
number of connection rows touching the region; ties by id). Each hub gets 4 changes, round-robin
over the hubs, alternating add / remove (add first). A hub removal removes a connection present at
that point that touches the hub; a hub addition connects the hub to a region it has no connection with.
"""

import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from brain.load import load  # noqa: E402

SEED = 20261216
N_REMOVE = 100
N_ADD = 100
N_HUBS = 5
HUB_CHANGES_EACH = 4


def generate(seed: int = SEED) -> dict:
    brain = load()
    rng = random.Random(seed)
    regions = sorted(brain.regions)
    base = [(c.a, c.b, c.directed) for c in brain.connections]
    p_directed = sum(1 for k in base if k[2]) / len(base)
    present = Counter(base)

    def connected(a, b):
        return any(present[(x, y, d)] for x, y in ((a, b), (b, a)) for d in (True, False))

    def remove_from(pool):
        key = rng.choice(sorted(pool))
        present[key] -= 1
        if not present[key]:
            del present[key]
        return {"op": "remove", "a": key[0], "b": key[1], "directed": key[2]}

    def add(a=None):
        while True:
            x = a if a is not None else rng.choice(regions)
            y = rng.choice(regions)
            if x != y and not connected(x, y):
                break
        if a is not None and rng.random() < 0.5:
            x, y = y, x  # the hub is on either end
        directed = rng.random() < p_directed
        present[(x, y, directed)] += 1
        return {"op": "add", "a": x, "b": y, "directed": directed}

    ops = ["remove"] * N_REMOVE + ["add"] * N_ADD
    rng.shuffle(ops)
    changes = []
    for op in ops:
        changes.append(remove_from(present) if op == "remove" else add())
        changes[-1]["kind"] = "ordinary"

    degree = Counter()
    for a, b, _ in base:
        degree[a] += 1
        degree[b] += 1
    hubs = sorted(regions, key=lambda r: (-degree[r], r))[:N_HUBS]
    for i in range(N_HUBS * HUB_CHANGES_EACH):
        hub = hubs[i % N_HUBS]
        if (i // N_HUBS) % 2 == 0:
            change = add(hub)
        else:
            change = remove_from([k for k in present if hub in (k[0], k[1])])
        change["kind"] = "hub"
        change["hub"] = hub
        changes.append(change)

    return {
        "seed": seed,
        "generator": "bench/data/gen_incr_changes.py",
        "base": {"regions": len(regions), "connections": len(base), "p_directed": p_directed},
        "hubs": [{"id": h, "degree": degree[h]} for h in hubs],
        "changes": changes,
    }


if __name__ == "__main__":
    out = Path(__file__).with_name("incr_changes.json")
    out.write_text(json.dumps(generate(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")
