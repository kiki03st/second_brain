"""Deterministic generator for bench/data/bandits.json (branch nx-bandit).

Run from the repo root: python bench/data/make_bandits.py
Writes the arm means of every scenario instance plus the seeds of the reward and
policy random streams. The benchmark draws rewards from reward_seed (K uniforms per
step, the same for every method) and gives each method its own policy_seed.

Scenarios (K = 5 Bernoulli arms, T = 5000 steps, 20 seeds each):
  S  stationary: each arm's mean drawn once, uniform in [0, 1].
  A  abrupt: all means re-drawn uniform in [0, 1] every 1000 steps (5 segments).
  D  drift: mean_k(t) = 0.5 + 0.4 * sin(2*pi*t / 2500 + phase_k), phases evenly
     spaced 2*pi*k/K plus one per-seed offset drawn uniform in [0, 2*pi).
These shapes and constants (segment length 1000 from the criteria; amplitude 0.4,
period 2500 = two cycles over T) are design, fixed before any method code.
"""

import json
import math
import random
from pathlib import Path

SEED = 20261216
K = 5
T = 5000
N_SEEDS = 20
SEGMENT = 1000
AMPLITUDE = 0.4
PERIOD = 2500


def build() -> dict:
    rng = random.Random(SEED)
    scenarios = {}
    for name in ("S", "A", "D"):
        instances = []
        for i in range(N_SEEDS):
            inst = {"index": i, "reward_seed": rng.randrange(2**31), "policy_seed": rng.randrange(2**31)}
            if name == "S":
                inst["means"] = [round(rng.random(), 4) for _ in range(K)]
            elif name == "A":
                inst["segment_means"] = [
                    [round(rng.random(), 4) for _ in range(K)] for _ in range(T // SEGMENT)
                ]
            else:
                offset = rng.random() * 2 * math.pi
                inst["phases"] = [round(offset + 2 * math.pi * k / K, 6) for k in range(K)]
            instances.append(inst)
        scenarios[name] = instances
    return {
        "generator": "bench/data/make_bandits.py",
        "seed": SEED,
        "K": K,
        "T": T,
        "n_seeds": N_SEEDS,
        "segment": SEGMENT,
        "drift": {"center": 0.5, "amplitude": AMPLITUDE, "period": PERIOD},
        "scenarios": scenarios,
    }


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "bandits.json"
    out.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")
