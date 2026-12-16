"""Deterministic generator for bench/data/review_sim2.json (nx-fsrs2 benchmark).

Run from the repo root:  python bench/data/gen_review_sim2.py

Second attempt of the nx-fsrs review simulation (criteria:
docs/bench/nx2_criteria.md). Same form as bench/data/review_sim.json; only the
hidden model's scale, the item count and the seed change.

True model (per item):
  recall p = exp(-t / S_true), t = runs since the item's last review
  initial S_true by difficulty: easy 10, mid 5, hard 2.5 (runs)
  pass: S_true *= 2.5 / 2.0 / 1.5 (easy/mid/hard); fail: S_true *= 0.5, floor 1.0
  outcome of the k-th review of an item: pass iff u_k < p, where u_k is the
  k-th draw of random.Random(item_seed) (one stream per item, the same for
  every scheduler).

Design choices (unchanged from the first attempt):
  - 1 run = 1 day.
  - 100 items (34 easy, 33 mid, 33 hard, shuffled), introduced at runs 0..19,
    5 per run. Introduction (the first review) happens at the item's
    intro_run, sets S_true to its initial value, consumes no random draw, and
    is logged as a pass for every scheduler.
  - In each run: introduce that run's new items, then each scheduler picks up
    to R = 5 items among those introduced in earlier runs.
  - True recall for run r is measured at the start of run r (before that
    run's introductions and reviews), over the items introduced before r.
  - The uniform-random baseline draws from random.Random(uniform_seed).
"""

import json
import random
from pathlib import Path

SEED = 20261217
N_ITEMS = 100
N_RUNS = 200
BUDGET = 5
INTRO_PER_RUN = 5
COUNTS = {"easy": 34, "mid": 33, "hard": 33}


def generate(seed=SEED):
    rng = random.Random(seed)
    difficulties = [level for level, n in COUNTS.items() for _ in range(n)]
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
        "generator": "bench/data/gen_review_sim2.py",
        "seed": seed,
        "n_runs": N_RUNS,
        "budget": BUDGET,
        "measure_runs": [100, 199],
        "due_threshold": 0.9,
        "true_model": {
            "recall": "exp(-t / S_true)",
            "initial_stability": {"easy": 10.0, "mid": 5.0, "hard": 2.5},
            "pass_multiplier": {"easy": 2.5, "mid": 2.0, "hard": 1.5},
            "fail_multiplier": 0.5,
            "stability_floor": 1.0,
        },
        "uniform_seed": rng.randrange(2**31),
        "items": items,
    }


if __name__ == "__main__":
    out = Path(__file__).with_name("review_sim2.json")
    out.write_text(json.dumps(generate(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")
