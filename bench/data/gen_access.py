"""Deterministic generator for bench/data/access.json (om-heat, docs/bench/om_criteria.md).

Run from the repo root: python bench/data/gen_access.py
Writes bench/data/access.json. Standard library only; all randomness from SEED.

Stream: 5000 requests over 200 topics (ids 0..199), three phases.
- stationary (2000 requests): Zipf s = 1.1 over a random ranking of the topics.
- drift (1500 requests): Zipf s = 1.1 over a new ranking whose top 20 shares no topic with the
  stationary top 20 (the popular set changes at the phase start).
- burst (1500 requests): the drift ranking continues; 50 one-off bursts are laid over it, each a
  run of 5..12 consecutive requests for a topic ranked below 100 in the drift ranking, every
  burst topic used once.
Each phase records its top-20 popular topics (ranks 1..20 of the ranking it samples from).
"""

import json
import os
import random

SEED = 20261216
N_TOPICS = 200
S = 1.1
STATIONARY, DRIFT, BURST = 2000, 1500, 1500
N_BURSTS = 50


def zipf_cum(n, s):
    w = [1.0 / (r ** s) for r in range(1, n + 1)]
    cum, acc = [], 0.0
    for x in w:
        acc += x
        cum.append(acc)
    return cum


def generate(seed=SEED):
    rng = random.Random(seed)
    cum = zipf_cum(N_TOPICS, S)
    topics = list(range(N_TOPICS))

    rank1 = topics[:]
    rng.shuffle(rank1)
    top1 = set(rank1[:20])
    # New ranking: the top 20 is drawn from topics outside the old top 20.
    others = [t for t in topics if t not in top1]
    rng.shuffle(others)
    new_top = others[:20]
    rest = others[20:] + sorted(top1)
    rng.shuffle(rest)
    rank2 = new_top + rest

    def draw(ranking, n):
        return [ranking[i] for i in rng.choices(range(N_TOPICS), cum_weights=cum, k=n)]

    requests = draw(rank1, STATIONARY) + draw(rank2, DRIFT)

    # Burst phase: background Zipf draws, with bursts inserted at random positions.
    burst_topics = rng.sample(rank2[100:], N_BURSTS)
    lengths = [rng.randint(5, 12) for _ in range(N_BURSTS)]
    background = draw(rank2, BURST - sum(lengths))
    slots = sorted(rng.sample(range(len(background) + 1), N_BURSTS))
    phase3, bursts, b = [], [], 0
    for i in range(len(background) + 1):
        while b < N_BURSTS and slots[b] == i:
            start = STATIONARY + DRIFT + len(phase3)
            bursts.append({"topic": burst_topics[b], "start": start, "length": lengths[b]})
            phase3.extend([burst_topics[b]] * lengths[b])
            b += 1
        if i < len(background):
            phase3.append(background[i])
    requests += phase3

    a, c = STATIONARY, STATIONARY + DRIFT
    return {
        "seed": seed,
        "generator": "bench/data/gen_access.py",
        "n_topics": N_TOPICS,
        "zipf_s": S,
        "capacity": 20,
        "phases": [
            {"name": "stationary", "start": 0, "end": a, "top20": rank1[:20]},
            {"name": "drift", "start": a, "end": c, "top20": rank2[:20]},
            {"name": "burst", "start": c, "end": len(requests), "top20": rank2[:20]},
        ],
        "bursts": bursts,
        "requests": requests,
    }


def main():
    data = generate()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "access.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()
