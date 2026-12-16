"""Benchmark: W-TinyLFU and ARC against LRU (and the base's MemoryOS) on the access stream.

Run from the repo root: python bench/nx_tinylfu.py
Criteria: docs/bench/nx_criteria.md, branch nx-tinylfu.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import nx_tinylfu, om_heat  # noqa: E402


def load():
    with open(os.path.join(ROOT, "bench", "data", "access.json"), encoding="utf-8") as f:
        return json.load(f)


def main():
    data = load()
    req = data["requests"]
    phases = data["phases"]
    cap = data["capacity"]

    w, prot, prob = nx_tinylfu.wtinylfu_sizes(cap)
    wt = nx_tinylfu.simulate_wtinylfu(req, capacity=cap)
    arc = nx_tinylfu.simulate_arc(req, capacity=cap)
    lru = om_heat.simulate_lru(req, capacity=cap)
    fifo = om_heat.simulate_fifo(req, capacity=cap)
    mos = om_heat.simulate_memoryos(req, capacity=cap)["hits"]

    print(f"requests={len(req)} topics={data['n_topics']} capacity={cap} seed={data['seed']} "
          f"window={w} protected={prot} probation={prob} sketch={nx_tinylfu.SKETCH_ROWS}x"
          f"{nx_tinylfu.SKETCH_WIDTH} counter_max={nx_tinylfu.COUNTER_MAX} "
          f"halve_every={10 * cap} sketch_seed={nx_tinylfu.SKETCH_SEED}")
    print(f"W-TinyLFU admissions won={wt['admitted']} rejected={wt['rejected']}")
    print()
    print("| phase | n | W-TinyLFU | ARC | LRU | MemoryOS (base, re-run) | FIFO | "
          "W-TinyLFU - LRU | ARC - LRU | ARC mean p |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    rates = {}
    for ph in phases:
        a, b = ph["start"], ph["end"]
        r = {k: om_heat.hit_rate(h, a, b) for k, h in
             (("wt", wt["hits"]), ("arc", arc["hits"]), ("lru", lru), ("mos", mos),
              ("fifo", fifo))}
        rates[ph["name"]] = r
        mean_p = sum(arc["p"][a:b]) / (b - a)
        print(f"| {ph['name']} | {b - a} | {r['wt']:.3f} | {r['arc']:.3f} | {r['lru']:.3f} | "
              f"{r['mos']:.3f} | {r['fifo']:.3f} | {r['wt'] - r['lru']:+.3f} | "
              f"{r['arc'] - r['lru']:+.3f} | {mean_p:.2f} |")

    print()
    print("W-TinyLFU sketch-seed spread (information only, verdicts use sketch_seed "
          f"{nx_tinylfu.SKETCH_SEED}):")
    print("| phase | min over seeds 0..9 | max over seeds 0..9 |")
    print("|---|---|---|")
    runs = [nx_tinylfu.simulate_wtinylfu(req, capacity=cap, seed=s)["hits"] for s in range(10)]
    for ph in phases:
        a, b = ph["start"], ph["end"]
        vals = [om_heat.hit_rate(h, a, b) for h in runs]
        print(f"| {ph['name']} | {min(vals):.3f} | {max(vals):.3f} |")

    print()
    v = {True: "met", False: "lower than expected"}
    s, d, u = rates["stationary"], rates["drift"], rates["burst"]
    n = 0
    for key, name in (("wt", "W-TinyLFU"), ("arc", "ARC")):
        n += 1
        c1 = s[key] >= s["lru"] + 0.03
        print(f"{name} criterion 1 stationary hit {s[key]:.3f} >= LRU {s['lru']:.3f} + 0.03 "
              f"({s['lru'] + 0.03:.3f}): {v[c1]}")
        c2 = d[key] >= d["lru"] - 0.02
        print(f"{name} criterion 2 drift hit {d[key]:.3f} >= LRU {d['lru']:.3f} - 0.02 "
              f"({d['lru'] - 0.02:.3f}): {v[c2]}")
        c3 = u[key] >= u["lru"] - 0.02
        print(f"{name} criterion 3 burst hit {u[key]:.3f} >= LRU {u['lru']:.3f} - 0.02 "
              f"({u['lru'] - 0.02:.3f}): {v[c3]}")


if __name__ == "__main__":
    main()
