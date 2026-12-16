"""Ontology cardinality (SHACL sh:maxCount 1) on the bi-temporal store, vs the base rule and append-only.

Run from the repo root: python bench/nx_cardinality.py
Data: bench/data/edges.json (base) and bench/data/schema.ttl. Criteria: docs/bench/nx_criteria.md,
branch nx-cardinality.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc import nx_cardinality as nc  # noqa: E402
from brain.calc import om_bitemporal as bt  # noqa: E402

BASE_SINGLE = 0.939  # base's measured single-valued accuracy (docs/bench/om_bitemporal.md)
BASE_MULTI = 0.333


def main() -> None:
    data = json.loads((ROOT / "bench" / "data" / "edges.json").read_text(encoding="utf-8"))
    schema, shapes = nc.parse_schema((ROOT / "bench" / "data" / "schema.ttl").read_text(encoding="utf-8"))
    stream = [(e["subject"], e["relation"], e["object"], e["valid_at"])
              for e in sorted(data["edges"], key=lambda e: e["arrival"])]
    queries = data["queries"]
    late_keys = {(e["subject"], e["relation"]) for e in data["edges"] if e["late"]}

    card = nc.build(stream, schema.single)
    base = bt.build(stream)
    ap = bt.append_build(stream)
    methods = {
        "cardinality": lambda s, r, t: nc.as_of(card, s, r, t),
        "base rule": lambda s, r, t: bt.as_of(base, s, r, t),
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
    acc = {}
    for g, qs in groups.items():
        for m, f in methods.items():
            ok = sum(f(q["subject"], q["relation"], q["t"]) == frozenset(q["expected"]) for q in qs)
            acc[(g, m)] = ok / len(qs)

    # schema vs the dataset's own labels (read only after the schema was written; reported, not used)
    data_single = set(data["single_relations"])
    agree = sum((r in schema.single) == (r in data_single) for r in schema.iri)

    print(f"dataset: {len(stream)} arriving edges, {len(data['timeline'])} keys, {len(queries)} "
          f"as-of queries; schema: {len(schema.single)} single-valued, {len(schema.multi)} "
          f"multi-valued relations ({agree}/{len(schema.iri)} agree with the generator's labels)")
    print(f"cardinality store: {len(card)} edges, {sum(not e.live for e in card)} expired; "
          f"base store: {len(base)} edges, {sum(not e.live for e in base)} expired")
    print()
    print("| query group | n | cardinality | base rule | append-only |")
    print("|---|---|---|---|---|")
    for g, qs in groups.items():
        print(f"| {g} | {len(qs)} | " + " | ".join(f"{acc[(g, m)]:.3f}" for m in methods) + " |")

    # criterion 3: one snapshot per query = the queried key's as-of view of the cardinality store
    rows = []
    for q in queries:
        s, r, t = q["subject"], q["relation"], q["t"]
        got = nc.as_of(card, s, r, t)
        conforms, _ = nc.validate(nc.snapshot_graph(card, t, schema, keys=[(s, r)]), shapes)
        rows.append((q, got, not conforms))
    multi_obj = [x for x in rows if x[0]["relation"] in schema.single and len(x[1]) >= 2]
    correct = [x for x in rows if x[1] == frozenset(x[0]["expected"])]
    other_wrong = [x for x in rows if x not in multi_obj and x not in correct]
    tp = sum(x[2] for x in multi_obj)
    fp = sum(x[2] for x in correct)
    ow = sum(x[2] for x in other_wrong)

    # secondary: whole-store snapshots at every distinct query time
    times = sorted({q["t"] for q in queries})
    keys = sorted({e.key for e in card})
    whole_bad = whole_flag = whole_agree = 0
    for t in times:
        bad = any(r in schema.single and len(nc.as_of(card, s, r, t)) >= 2 for s, r in keys)
        conforms, _ = nc.validate(nc.snapshot_graph(card, t, schema), shapes)
        whole_bad += bad
        whole_flag += not conforms
        whole_agree += bad == (not conforms)

    print()
    print("SHACL on per-query snapshots of the cardinality store:")
    print(f"  snapshots with >= 2 objects on a single-valued key: {len(multi_obj)}, flagged {tp}")
    print(f"  correct snapshots: {len(correct)}, flagged {fp}")
    print(f"  other wrong snapshots (not >= 2 on a single key): {len(other_wrong)}, flagged {ow}")
    print(f"SHACL on whole-store snapshots at {len(times)} distinct query times: "
          f"{whole_bad} contain a single-valued key with >= 2 objects, {whole_flag} flagged, "
          f"{whole_agree}/{len(times)} agree")
    print()
    print("cardinality misses:")
    for q, got, flagged in rows:
        if got != frozenset(q["expected"]):
            print(f"  [{q['kind']}] {q['subject']} / {q['relation']} @ {q['t']}: expected "
                  f"{sorted(q['expected'])}, got {sorted(got)}, SHACL "
                  f"{'violation' if flagged else 'conforms'}")

    m = acc[("multi", "cardinality")]
    s1 = acc[("single", "cardinality")]
    v1 = "met" if m >= 0.9 else "lower than expected"
    s_base = acc[("single", "base rule")]  # exact re-run fraction (107/114); 0.939 is it rounded
    v2 = "met" if s1 >= s_base else "lower than expected"
    v3 = "met" if multi_obj and tp == len(multi_obj) and fp == 0 else (
        "not measurable (no such snapshot)" if not multi_obj else "lower than expected")
    print()
    print("| criterion | target | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1. multi-valued as-of accuracy | >= 0.9 (base {BASE_MULTI:.3f}) | {m:.3f} | {v1} |")
    print(f"| 2. single-valued as-of accuracy | >= base {BASE_SINGLE:.3f} (re-run "
          f"{acc[('single', 'base rule')]:.3f}) | {s1:.3f} | {v2} |")
    print(f"| 3. SHACL flags every >=2-object single snapshot, no correct one | {len(multi_obj)}/"
          f"{len(multi_obj)} flagged, 0/{len(correct)} | {tp}/{len(multi_obj)} flagged, "
          f"{fp}/{len(correct)} | {v3} |")


if __name__ == "__main__":
    main()
