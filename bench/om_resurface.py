"""nocturne_memory resurfacing and version chains vs a uniform-draw baseline.

Run from the repo root: python bench/om_resurface.py
Data: bench/data/items.json. Criteria: docs/bench/om_criteria.md, branch om-resurface.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc import om_resurface as om  # noqa: E402


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def stale_waits(items, schedule, runs):
    """Per item: list of (wait, censored) for each stale spell under the technique.

    A spell starts at the run the item becomes stale (not before run 1) and ends at the run it
    is reviewed; a spell still open after the last run is censored at its observed length.
    """
    last = {i["id"]: i["last_access"] for i in items}
    pri = {i["id"]: i["priority"] for i in items}
    waits = {i: [] for i in last}
    for now, picked in enumerate(schedule, start=1):
        for i in picked:
            start = max(last[i] + om.threshold(pri[i]), 1)
            waits[i].append((now - start, False))
            last[i] = now
    for i in last:
        start = max(last[i] + om.threshold(pri[i]), 1)
        if start <= runs:
            waits[i].append((runs - start, True))
    return waits


def review_gaps(ids, schedule):
    """Per item: gaps in runs between consecutive reviews."""
    seen = {i: [] for i in ids}
    for now, picked in enumerate(schedule, start=1):
        for i in picked:
            seen[i].append(now)
    return {i: [b - a for a, b in zip(r, r[1:])] for i, r in seen.items()}, seen


def versioning(script):
    store = {}
    ok = chain_ok = single_ok = 0
    errors = []
    for n, step in enumerate(script):
        try:
            if step["op"] == "create":
                store = om.create(store, step["key"], step["id"], step["content"])
            elif step["op"] == "edit":
                store = om.edit(store, step["key"], step["id"], step["content"])
            elif step["op"] == "rollback":
                store = om.rollback(store, step["target"])
            elif step["op"] == "delete":
                store = om.delete(store, step["target"])
        except ValueError as e:
            errors.append(f"step {n}: {e}")
        got = om.active(store, step["key"])
        ok += got == step["expected_active"]
        keys = {v.key for v in store.values()}
        single_ok += all(len(om.active_versions(store, k)) == 1 for k in keys)
        chain_ok += all(om.resolve(store, v.id) == om.active(store, v.key) for v in store.values())
    return ok, single_ok, chain_ok, errors, store


def main() -> None:
    data = json.loads((ROOT / "bench" / "data" / "items.json").read_text(encoding="utf-8"))
    items = data["items"]
    runs, r, seed = data["runs"], data["review_size"], data["sim_seed"]
    ids = [i["id"] for i in items]
    pri = {i["id"]: i["priority"] for i in items}
    last0 = {i["id"]: i["last_access"] for i in items}

    tech = om.simulate(last0, pri, runs, r, seed)
    base = om.simulate_uniform(ids, runs, r, seed)

    waits = stale_waits(items, tech, runs)
    t_gaps, t_seen = review_gaps(ids, tech)
    b_gaps, b_seen = review_gaps(ids, base)

    print(f"dataset: {len(items)} items, {runs} runs, R = {r}, sim seed {seed}, "
          f"{len(data['script'])} versioning steps")
    print()
    print("| priority | T(p) | items | tech reviews | tech covered | tech wait (closed) | "
          "open spells | tech wait (incl. open) | tech gap | base reviews | base covered | base gap |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for p in range(6):
        grp = [i for i in ids if pri[i] == p]
        closed = [w for i in grp for w, c in waits[i] if not c]
        allw = [w for i in grp for w, _ in waits[i]]
        n_open = sum(c for i in grp for _, c in waits[i])
        print(f"| {p} | {om.threshold(p)} | {len(grp)} | {sum(len(t_seen[i]) for i in grp)} | "
              f"{sum(bool(t_seen[i]) for i in grp)} | {mean(closed):.2f} | {n_open} | "
              f"{mean(allw):.2f} | {mean([g for i in grp for g in t_gaps[i]]):.2f} | "
              f"{sum(len(b_seen[i]) for i in grp)} | {sum(bool(b_seen[i]) for i in grp)} | "
              f"{mean([g for i in grp for g in b_gaps[i]]):.2f} |")
    print()

    hi = [i for i in ids if pri[i] <= 1]
    c1_closed = mean([w for i in hi for w, c in waits[i] if not c])
    c1_all = mean([w for i in hi for w, _ in waits[i]])
    c1_base = mean([g for i in hi for g in b_gaps[i]])
    cov = sum(bool(t_seen[i]) for i in ids) / len(ids)
    cov_b = sum(bool(b_seen[i]) for i in ids) / len(ids)
    script = data["script"]
    ok, single_ok, chain_ok, errors, _ = versioning(script)
    acc = ok / len(script)

    print("| measure | value |")
    print("|---|---|")
    print(f"| p0-1 stale-to-review wait, closed spells only | {c1_closed:.2f} |")
    print(f"| p0-1 stale-to-review wait, open spells counted to run {runs} | {c1_all:.2f} |")
    print(f"| baseline p0-1 mean runs between reviews | {c1_base:.2f} |")
    print(f"| 0.5 x baseline | {0.5 * c1_base:.2f} |")
    print(f"| coverage, technique | {cov:.3f} |")
    print(f"| coverage, uniform baseline | {cov_b:.3f} |")
    print(f"| versioning: active correct | {ok}/{len(script)} = {acc:.3f} |")
    print(f"| versioning: every key has exactly one active | {single_ok}/{len(script)} |")
    print(f"| versioning: every version's chain ends at its key's active | {chain_ok}/{len(script)} |")
    print(f"| versioning: operations refused | {len(errors)} |")
    for e in errors:
        print(f"|  {e} | |")
    print()

    def verdict(met):
        return "met" if met else "lower than expected"

    c1 = max(c1_closed, c1_all) <= 0.5 * c1_base
    print("| criterion | number | verdict |")
    print("|---|---|---|")
    print(f"| 1. p0-1 wait <= 0.5 x baseline gap | {c1_all:.2f} (closed {c1_closed:.2f}) vs "
          f"{0.5 * c1_base:.2f} | {verdict(c1)} |")
    print(f"| 2. coverage >= 0.9 | {cov:.3f} | {verdict(cov >= 0.9)} |")
    print(f"| 3. versioning active correct = 1.0 | {acc:.3f} | {verdict(acc == 1.0)} |")
    print()

    # Not a criterion: the same measures over the next 10 simulation seeds, to show how much
    # the fixed-seed numbers move. Verdicts above use the dataset's seed only.
    print("seed sweep (not a criterion; same items, sim seeds seed+1 .. seed+10):")
    print()
    print("| sim seed | p0-1 wait (incl. open) | 0.5 x baseline gap | coverage |")
    print("|---|---|---|---|")
    for s in range(seed + 1, seed + 11):
        t = om.simulate(last0, pri, runs, r, s)
        b = om.simulate_uniform(ids, runs, r, s)
        w = stale_waits(items, t, runs)
        bg, _ = review_gaps(ids, b)
        _, ts = review_gaps(ids, t)
        print(f"| {s} | {mean([x for i in hi for x, _ in w[i]]):.2f} | "
              f"{0.5 * mean([g for i in hi for g in bg[i]]):.2f} | "
              f"{sum(bool(ts[i]) for i in ids) / len(ids):.3f} |")


if __name__ == "__main__":
    main()
