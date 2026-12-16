"""Benchmark: MemoryOS segment heat + LFU against LRU and FIFO segment caches (om-heat).

Run from the repo root: python bench/om_heat.py
Criteria: docs/bench/om_criteria.md, branch om-heat.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import om_heat  # noqa: E402


def load():
    with open(os.path.join(ROOT, "bench", "data", "access.json"), encoding="utf-8") as f:
        return json.load(f)


def phase_of(phases, t):
    for p in phases:
        if p["start"] <= t < p["end"]:
            return p
    raise ValueError(t)


def main():
    data = load()
    req = data["requests"]
    phases = data["phases"]
    cap = data["capacity"]
    burst_topics = {b["topic"] for b in data["bursts"]}

    mos = om_heat.simulate_memoryos(req, capacity=cap)
    lru = om_heat.simulate_lru(req, capacity=cap)
    fifo = om_heat.simulate_fifo(req, capacity=cap)

    print(f"requests={len(req)} topics={data['n_topics']} distinct_requested={len(set(req))} "
          f"capacity={cap} stm={om_heat.STM_SIZE} tau={om_heat.TAU} threshold={om_heat.THRESHOLD} "
          f"seed={data['seed']} bursts={len(data['bursts'])}")
    print()
    print("| phase | n | MemoryOS mid-term | LRU | FIFO | MemoryOS - LRU | "
          "MemoryOS mid+STM (info) |")
    print("|---|---|---|---|---|---|---|")
    rates = {}
    for p in phases:
        a, b = p["start"], p["end"]
        r = {
            "mos": om_heat.hit_rate(mos["hits"], a, b),
            "lru": om_heat.hit_rate(lru, a, b),
            "fifo": om_heat.hit_rate(fifo, a, b),
            "stm": om_heat.hit_rate(mos["stm_hits"], a, b),
        }
        rates[p["name"]] = r
        print(f"| {p['name']} | {b - a} | {r['mos']:.3f} | {r['lru']:.3f} | {r['fifo']:.3f} | "
              f"{r['mos'] - r['lru']:+.3f} | {r['stm']:.3f} |")

    print()
    print("| phase | promotions | in phase top-20 | share | of a burst topic (burst phase) | "
          "distinct segments | distinct in top-20 |")
    print("|---|---|---|---|---|---|---|")
    total = total_in = 0
    for p in phases:
        events = [(t, k) for t, k in mos["promotions"] if p["start"] <= t < p["end"]]
        top = set(p["top20"])
        n_in = sum(1 for _, k in events if k in top)
        n_burst = (str(sum(1 for _, k in events if k in burst_topics))
                   if p["name"] == "burst" else "-")
        segs = {k for _, k in events}
        share = n_in / len(events) if events else float("nan")
        total += len(events)
        total_in += n_in
        print(f"| {p['name']} | {len(events)} | {n_in} | {share:.3f} | {n_burst} | "
              f"{len(segs)} | {len(segs & top)} |")
    promo_share = total_in / total if total else float("nan")
    all_segs = {(phase_of(phases, t)["name"], k) for t, k in mos["promotions"]}
    all_in = sum(1 for n, k in all_segs if k in set(next(p for p in phases if p["name"] == n)["top20"]))
    print(f"| all | {total} | {total_in} | {promo_share:.3f} | | {len(all_segs)} | {all_in} |")

    print()
    old_top = set(phases[0]["top20"])
    for p in phases:
        state = om_heat.simulate_memoryos(req[:p["end"]], capacity=cap)["final_mid"]
        n_ev = sum(1 for t, _ in mos["evictions"] if p["start"] <= t < p["end"])
        print(f"end of {p['name']}: mid-term {len(state)} segments, "
              f"{len(set(state) & old_top)} from the stationary top-20, "
              f"{len(set(state) & set(p['top20']))} from this phase's top-20; "
              f"evictions in phase {n_ev}")

    print()
    s, d = rates["stationary"], rates["drift"]
    c1 = s["mos"] >= s["lru"] + 0.05
    c2 = d["mos"] >= d["lru"] - 0.05
    c3 = total > 0 and promo_share >= 0.8
    v = {True: "met", False: "lower than expected"}
    print(f"criterion 1 stationary hit {s['mos']:.3f} >= LRU {s['lru']:.3f} + 0.05 "
          f"({s['lru'] + 0.05:.3f}): {v[c1]}")
    print(f"criterion 2 drift hit {d['mos']:.3f} >= LRU {d['lru']:.3f} - 0.05 "
          f"({d['lru'] - 0.05:.3f}): {v[c2]}")
    if total == 0:
        print("criterion 3 promotion: not measurable (no promotions)")
    else:
        print(f"criterion 3 promoted in phase top-20 {promo_share:.3f} ({total_in}/{total} events) "
              f">= 0.8: {v[c3]}; per distinct (phase, segment) {all_in / len(all_segs):.3f} "
              f"({all_in}/{len(all_segs)})")


if __name__ == "__main__":
    main()
