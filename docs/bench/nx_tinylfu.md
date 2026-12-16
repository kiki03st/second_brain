# calc-nx-tinylfu: W-TinyLFU and ARC against LRU

Criteria: `docs/bench/nx_criteria.md` (branch nx-tinylfu). Run: `python bench/nx_tinylfu.py`.

## What was measured

- Techniques (`brain/calc/nx_tinylfu.py`), re-implemented from the criteria's description, no
  library code:
  - W-TinyLFU, capacity 20: window LRU of 1, main SLRU of 19 (protected at most 15, probation the
    rest, 4 when protected is full). Every request is counted in a count-min sketch (4 rows x 64
    counters, 4-bit saturating at 15, hashes ((a*k + b) mod 2^61-1) mod 64 with (a, b) per row drawn
    from seed 0; design, the criteria name no seed). Every 200 requests all counters are halved.
    A miss enters the window; the window's evicted entry is the candidate. If main has room it
    enters probation; otherwise it replaces the probation LRU only if its estimate is strictly
    higher, else it is dropped. A probation hit moves to protected; protected overflow demotes its
    LRU to probation. No doorkeeper and no random admission jitter (Caffeine has both; not in the
    criteria).
  - ARC (Megiddo & Modha 2003, Fig. 4) with c = 20: T1, T2, ghost lists B1, B2 (|T1|+|B1| <= c,
    total <= 2c), p adapted by max(|B2|/|B1|, 1) on a B1 ghost hit and by max(|B1|/|B2|, 1) on a
    B2 ghost hit. Only T1/T2 hits count.
- Baselines: LRU, FIFO and MemoryOS from the base's `brain/calc/om_heat.py`, re-run unchanged.
- Hit rate = hits / requests in the phase. One continuous run over all 5000 requests, starting
  from an empty cache, so the stationary phase includes the cold start for every method.
- Dataset: the base's `bench/data/access.json` (seed 20261216), no new data: 5000 requests over
  200 topics; stationary Zipf s = 1.1 (2000), drift (1500, new top 20 disjoint from the old one),
  burst (1500, drift ranking plus 50 one-off bursts of 5..12 consecutive requests, 423 burst
  requests in all).
- The sketch-seed table is information only: the verdicts use seed 0, fixed before the run.

## Output (exact)

```
requests=5000 topics=200 capacity=20 seed=20261216 window=1 protected=15 probation=4 sketch=4x64 counter_max=15 halve_every=200 sketch_seed=0
W-TinyLFU admissions won=170 rejected=1573

| phase | n | W-TinyLFU | ARC | LRU | MemoryOS (base, re-run) | FIFO | W-TinyLFU - LRU | ARC - LRU | ARC mean p |
|---|---|---|---|---|---|---|---|---|---|
| stationary | 2000 | 0.650 | 0.612 | 0.540 | 0.603 | 0.480 | +0.110 | +0.071 | 1.64 |
| drift | 1500 | 0.618 | 0.601 | 0.556 | 0.091 | 0.493 | +0.062 | +0.045 | 3.14 |
| burst | 1500 | 0.673 | 0.649 | 0.617 | 0.082 | 0.565 | +0.056 | +0.032 | 2.39 |

W-TinyLFU sketch-seed spread (information only, verdicts use sketch_seed 0):
| phase | min over seeds 0..9 | max over seeds 0..9 |
|---|---|---|
| stationary | 0.630 | 0.652 |
| drift | 0.603 | 0.618 |
| burst | 0.669 | 0.691 |

W-TinyLFU criterion 1 stationary hit 0.650 >= LRU 0.540 + 0.03 (0.571): met
W-TinyLFU criterion 2 drift hit 0.618 >= LRU 0.556 - 0.02 (0.536): met
W-TinyLFU criterion 3 burst hit 0.673 >= LRU 0.617 - 0.02 (0.597): met
ARC criterion 1 stationary hit 0.612 >= LRU 0.540 + 0.03 (0.571): met
ARC criterion 2 drift hit 0.601 >= LRU 0.556 - 0.02 (0.536): met
ARC criterion 3 burst hit 0.649 >= LRU 0.617 - 0.02 (0.597): met
```

## Verdicts

| # | criterion | W-TinyLFU | verdict | ARC | verdict |
|---|---|---|---|---|---|
| 1 | stationary hit >= LRU + 0.03 (0.571) | 0.650 (+0.110) | met | 0.612 (+0.071) | met |
| 2 | drift hit >= LRU - 0.02 (0.536) | 0.618 (+0.062) | met | 0.601 (+0.045) | met |
| 3 | burst hit >= LRU - 0.02 (0.597) | 0.673 (+0.056) | met | 0.649 (+0.032) | met |

All six criteria are met; both predicted weaknesses did not show on this stream.

## Reading

- ARC on Zipf (predicted to stay near LRU): it beats LRU by 0.071. ARC's target p for T1 stays
  low (mean 1.64 in the stationary phase, at most 3.14 per phase), so nearly all of the cache is
  T2, the keys seen at least twice; on a skewed stream that is what LRU lacks (inferred from the p
  trace, not separately measured).
- W-TinyLFU on bursts (predicted to suffer from the 1-entry window): it does not. Measured
  separately (not printed by the benchmark): of the 423 burst requests W-TinyLFU and ARC hit 373 and
  LRU 374, i.e. every method misses only the first request of each burst. A burst is consecutive,
  so its repeats hit the 1-entry window itself; the admission filter is never asked. Bursts of
  repeated but interleaved requests would test the window; this stream has none.
- Drift: the sketch is halved every 200 requests, so the old top 20 lose their counts within a few
  hundred requests and W-TinyLFU stays 0.062 above LRU. MemoryOS (the base's LFU without aging)
  stays at 0.091 / 0.082, as on the base.
- Reference points computed once for this report (inferred bound, not in the benchmark): Belady's
  optimal cache restarted empty at each phase reaches 0.728 / 0.729 / 0.749; W-TinyLFU closes
  0.59 / 0.36 / 0.42 of the gap between LRU and that bound.
- The margins are wide compared with the sketch-seed spread (stationary 0.630..0.652, drift
  0.603..0.618, burst 0.669..0.691): every seed 0..9 passes all three W-TinyLFU criteria.

## Limits

- One generated stream, one data seed, no confidence interval. The sketch-seed spread shows only
  the hash's effect, not the data's.
- The bursts are runs of identical consecutive requests, which any cache with at least one slot of
  recency absorbs; the burst phase therefore says little about burst handling and mostly measures
  the drift ranking's background traffic.
- Capacity 20 forces the window to its design minimum of 1 and the sketch to 64 counters for
  roughly 200 keys, so collisions are frequent (the count-min estimate is an over-count). A larger
  cache with a proportionate sketch was not measured.
- The cache holds topic ids, so hit rate is the only quantity measured; nothing here says what a
  hit is worth to the brain model.
