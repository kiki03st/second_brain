"""Deterministic generator for bench/data/nk.json (branch ex-qd).

NK landscape: N = 20 binary choices, K = 3. Choice i's contribution depends on choices
i, i+1, i+2, i+3 (indices mod N). Its table has 2**(K+1) = 16 entries drawn uniformly in [0, 1).
Table index = sum(x[(i + j) % N] << (K - j) for j in 0..K), i.e. choice i is the most significant bit.
Fitness = mean of the N contributions, in [0, 1].

Run: python bench/data/gen_nk.py   (rewrites bench/data/nk.json; output is byte-identical each time)
"""

import json
import random
from pathlib import Path

SEED = 20261216
N = 20
K = 3
N_RUN_SEEDS = 10


def generate(seed=SEED):
    rng = random.Random(seed)
    tables = [[round(rng.random(), 6) for _ in range(2 ** (K + 1))] for _ in range(N)]
    run_seeds = [rng.randrange(1, 2**31) for _ in range(N_RUN_SEEDS)]
    return {
        "description": "NK landscape for the quality-diversity experiment (ex-qd)",
        "generator": "bench/data/gen_nk.py",
        "seed": seed,
        "N": N,
        "K": K,
        "neighbourhood": "choice i depends on choices i..i+K, cyclic (mod N)",
        "table_index": "sum(x[(i+j) % N] << (K-j) for j in 0..K); choice i is the most significant bit",
        "fitness": "mean of the N contributions",
        "tables": tables,
        "descriptor": "(number of 1s in x[0:10], number of 1s in x[10:20]); 11 x 11 grid",
        "budget": 20000,
        "run_seeds": run_seeds,
    }


if __name__ == "__main__":
    out = Path(__file__).with_name("nk.json")
    out.write_text(json.dumps(generate(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")
