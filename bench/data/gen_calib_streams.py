"""Deterministic generator for bench/data/calib_streams.json (ex-conformal, docs/bench/ex_criteria.md).

Run from the repo root: python bench/data/gen_calib_streams.py
Writes bench/data/calib_streams.json. Standard library only; all randomness from SEED.

Calibration set for conformal alarm thresholds: 40 Bernoulli streams of 1000 steps with NO change.
Base rates are drawn the same way as bench/data/gen_streams.py (uniform in [0.05, 0.5], rounded to
3 decimals); the seed differs from that generator's (20261217). One shared seeded stream draws, per
stream, the base rate and then the flags (flag[t] = 1 with probability base rate).
Flags are stored as a string of '0'/'1' characters, as in streams.json.
"""

import json
import os
import random

SEED = 20261218
N_STREAMS = 40
LENGTH = 1000
RATE_LO, RATE_HI = 0.05, 0.5


def generate(seed=SEED):
    rng = random.Random(seed)
    streams = []
    for i in range(N_STREAMS):
        base = round(rng.uniform(RATE_LO, RATE_HI), 3)
        flags = "".join("1" if rng.random() < base else "0" for _ in range(LENGTH))
        streams.append({"id": i, "base_rate": base, "changes": [], "flags": flags})
    return {
        "seed": seed,
        "generator": "bench/data/gen_calib_streams.py",
        "n_streams": N_STREAMS,
        "length": LENGTH,
        "streams": streams,
    }


def main():
    data = generate()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calib_streams.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()
