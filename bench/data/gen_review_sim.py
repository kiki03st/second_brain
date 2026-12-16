"""Deterministic generator for bench/data/review_sim.json (nx-fsrs benchmark).

Run from the repo root:  python bench/data/gen_review_sim.py

The file describes a hidden "true" memory model that is neither FSRS nor
MemoryBank. Schedulers never see it; the benchmark uses it to draw review
outcomes and to score true recall.

True model (per item):
  recall p = exp(-t / S_true), t = runs since the item's last review
  initial S_true by difficulty: easy 3, mid 1.5, hard 0.7 (runs)
  pass: S_true *= 2.5 / 2.0 / 1.5 (easy/mid/hard); fail: S_true *= 0.5, floor 0.3
  outcome of the k-th review of an item: pass iff u_k < p, where u_k is the
  k-th draw of random.Random(item_seed) (one stream per item, the same for
  every scheduler).

Design choices written down here before any scheduler code:
  - 1 run = 1 day.
  - Introduction (the first review) happens at the item's intro_run, sets
    S_true to its initial value, consumes no random draw, and is logged as a
    pass for every scheduler.
  - In each run: introduce that run's 5 new items, then each scheduler picks
    R = 5 items among those introduced in earlier runs.
  - True recall for run r is measured at the start of run r (before that
    run's introductions and reviews), over the items introduced before r.
  - The uniform-random baseline draws from random.Random(uniform_seed).
"""

import json
import random
from pathlib import Path

SEED = 20261216
N_ITEMS = 300
N_RUNS = 200
BUDGET = 5
INTRO_PER_RUN = 5
LEVELS = ["easy", "mid", "hard"]


def generate(seed=SEED):
    rng = random.Random(seed)
    difficulties = [LEVELS[i % 3] for i in range(N_ITEMS)]
    rng.shuffle(difficulties)
    items = []
    for i in range(N_ITEMS):
        items.append({
            "id": i,
            "difficulty": difficulties[i],
            "intro_run": i // INTRO_PER_RUN,
            "seed": rng.randrange(2**31),
        })
    return {
        "generator": "bench/data/gen_review_sim.py",
        "seed": seed,
        "n_runs": N_RUNS,
        "budget": BUDGET,
        "measure_runs": [100, 199],
        "true_model": {
            "recall": "exp(-t / S_true)",
            "initial_stability": {"easy": 3.0, "mid": 1.5, "hard": 0.7},
            "pass_multiplier": {"easy": 2.5, "mid": 2.0, "hard": 1.5},
            "fail_multiplier": 0.5,
            "stability_floor": 0.3,
        },
        "uniform_seed": rng.randrange(2**31),
        "items": items,
    }


if __name__ == "__main__":
    out = Path(__file__).with_name("review_sim.json")
    out.write_text(json.dumps(generate(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")
