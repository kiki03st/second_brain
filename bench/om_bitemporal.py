"""Bi-temporal invalidation (graphiti rule) vs overwrite and append-only stores.

Run from the repo root: python bench/om_bitemporal.py
Data: bench/data/edges.json. Criteria: docs/bench/om_criteria.md, branch om-bitemporal.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc import om_bitemporal as bt  # noqa: E402


def main() -> None:
    data = json.loads((ROOT / "bench" / "data" / "edges.json").read_text(encoding="utf-8"))
    stream = [(e["subject"], e["relation"], e["object"], e["valid_at"])
              for e in sorted(data["edges"], key=lambda e: e["arrival"])]
    queries = data["queries"]
    late_keys = {(e["subject"], e["relation"]) for e in data["edges"] if e["late"]}

    store = bt.build(stream)
    ow = bt.overwrite_build(stream)
    ap = bt.append_build(stream)

    methods = {
        "bitemporal": lambda s, r, t: bt.as_of(store, s, r, t),
        "overwrite": lambda s, r, t: bt.overwrite_as_of(ow, s, r, t),
        "append-only": lambda s, r, t: bt.append_as_of(ap, s, r, t),
    }
    groups = {
        "single": [q for q in queries if q["kind"] == "single"],
        "single, key with late arrival": [q for q in queries if q["kind"] == "single"
                                          and (q["subject"], q["relation"]) in late_keys],
        "single, key all in order": [q for q in queries if q["kind"] == "single"
                                     and (q["subject"], q["relation"]) not in late_keys],
        "multi": [q for q in queries if q["kind"] == "multi"],
    }
    acc: dict[tuple[str, str], float] = {}
    for g, qs in groups.items():
        for m, f in methods.items():
            ok = sum(f(q["subject"], q["relation"], q["t"]) == frozenset(q["expected"]) for q in qs)
            acc[(g, m)] = ok / len(qs) if qs else float("nan")

    n_dup_in = sum(e["duplicate"] for e in data["edges"])
    n_expired = sum(not e.live for e in store)
    print(f"dataset: {len(stream)} arriving edges ({n_dup_in} exact duplicates, "
          f"{sum(e['late'] for e in data['edges'])} late), {len(data['timeline'])} keys "
          f"({sum(t['kind'] == 'single' for t in data['timeline'])} single-valued, "
          f"{sum(t['kind'] == 'multi' for t in data['timeline'])} multi-valued), "
          f"{len(queries)} as-of queries")
    print(f"bitemporal store: {len(store)} edges kept ({len(stream) - len(store)} duplicates "
          f"dropped), {n_expired} expired")
    print()
    print("| query group | n | bitemporal | overwrite | append-only |")
    print("|---|---|---|---|---|")
    for g, qs in groups.items():
        print(f"| {g} | {len(qs)} | " + " | ".join(f"{acc[(g, m)]:.3f}" for m in methods) + " |")

    print()
    print("bitemporal misses:")
    for q in queries:
        got = bt.as_of(store, q["subject"], q["relation"], q["t"])
        if got != frozenset(q["expected"]):
            print(f"  [{q['kind']}] {q['subject']} / {q['relation']} @ {q['t']}: "
                  f"expected {sorted(q['expected'])}, got {sorted(got)}")

    s_bt = acc[("single", "bitemporal")]
    s_ow = acc[("single", "overwrite")]
    s_ap = acc[("single", "append-only")]
    m_bt = acc[("multi", "bitemporal")]
    v1 = "met" if s_bt >= 0.95 and s_bt >= s_ow + 0.4 else "lower than expected"
    v2 = "met" if s_bt >= s_ap else "lower than expected"
    v3 = "met (weakness confirmed)" if m_bt < 0.7 else "not confirmed (multi-valued accuracy >= 0.7)"
    print()
    print("| criterion | target | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1. single-valued as-of accuracy | >= 0.95 and >= overwrite + 0.4 ({s_ow + 0.4:.3f}) "
          f"| {s_bt:.3f} (overwrite {s_ow:.3f}) | {v1} |")
    print(f"| 2. single-valued vs append-only | >= {s_ap:.3f} | {s_bt:.3f} | {v2} |")
    print(f"| 3. predicted weakness, multi-valued | < 0.7 | {m_bt:.3f} | {v3} |")


if __name__ == "__main__":
    main()
