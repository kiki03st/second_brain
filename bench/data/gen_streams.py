"""Deterministic generator for bench/data/streams.json (nx-bocpd, docs/bench/nx_criteria.md).

Run from the repo root: python bench/data/gen_streams.py
Writes bench/data/streams.json. Standard library only; all randomness from SEED.

100 Bernoulli streams (e.g. run failure flags) of 1000 steps each.
- 20 streams (chosen at random) have no change; the other 80 have 1, 2 or 3 change points
  (uniform).
- Change positions: steps in [150, 950], at least 100 apart (design: the first change leaves the
  two-window baseline its full 130-step history, the last leaves a full 50-step detection window).
  A change at step c means flags[c] is the first flag drawn at the new rate.
- Base rate uniform in [0.05, 0.5] (rounded to 3 decimals).
- Each change: magnitude uniform from {0.1, 0.2, 0.3, 0.5}, direction up or down chosen uniformly
  among the directions that keep the new rate in [0.01, 0.99]; if neither does, the magnitude is
  drawn again (design).
- Flags: flag[t] = 1 with probability rate(t), one shared seeded stream.
Flags are stored as a string of '0'/'1' characters.
"""

import json
import os
import random

SEED = 20261217
N_STREAMS = 100
LENGTH = 1000
N_NO_CHANGE = 20
MAGNITUDES = (0.1, 0.2, 0.3, 0.5)
FIRST, LAST, GAP = 150, 950, 100
RATE_LO, RATE_HI = 0.05, 0.5
NEW_LO, NEW_HI = 0.01, 0.99


def change_positions(rng, n):
    while True:
        pos = sorted(rng.sample(range(FIRST, LAST + 1), n))
        if all(b - a >= GAP for a, b in zip(pos, pos[1:])):
            return pos


def next_rate(rng, rate):
    while True:
        m = rng.choice(MAGNITUDES)
        dirs = [d for d in (1, -1) if NEW_LO <= round(rate + d * m, 3) <= NEW_HI]
        if dirs:
            d = rng.choice(dirs)
            return m, round(rate + d * m, 3)


def generate(seed=SEED):
    rng = random.Random(seed)
    no_change = set(rng.sample(range(N_STREAMS), N_NO_CHANGE))
    streams = []
    for i in range(N_STREAMS):
        n = 0 if i in no_change else rng.randint(1, 3)
        base = round(rng.uniform(RATE_LO, RATE_HI), 3)
        changes, rate = [], base
        for c in change_positions(rng, n) if n else []:
            m, new = next_rate(rng, rate)
            changes.append({"t": c, "from": rate, "to": new, "magnitude": m})
            rate = new
        flags, rate, k = [], base, 0
        for t in range(LENGTH):
            if k < len(changes) and changes[k]["t"] == t:
                rate = changes[k]["to"]
                k += 1
            flags.append("1" if rng.random() < rate else "0")
        streams.append({"id": i, "base_rate": base, "changes": changes, "flags": "".join(flags)})
    return {
        "seed": seed,
        "generator": "bench/data/gen_streams.py",
        "n_streams": N_STREAMS,
        "length": LENGTH,
        "magnitudes": list(MAGNITUDES),
        "streams": streams,
    }


def main():
    data = generate()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "streams.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()
