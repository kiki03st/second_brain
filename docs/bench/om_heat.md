# calc-om-heat: MemoryOS segment heat + LFU against LRU and FIFO

Criteria: `docs/bench/om_criteria.md` (branch om-heat). Run: `python bench/om_heat.py`.

## What was measured

- Technique (`brain/calc/om_heat.py`), re-implemented from the criteria's description of MemoryOS
  (BAI-LAB/MemoryOS 587ed77), no LLM and no embeddings. One request = one run (design).
  - Short-term FIFO of 10 items. Every request becomes an item; on overflow the oldest item moves into
    the mid-term segment of its topic (the topic id from the data stands in for MemoryOS's
    embedding/LLM segmenting). A new segment starts with N_visit 0, L_interaction 1, access count 0.
  - Hit = the requested topic has a segment in mid-term, checked before the push. A hit adds 1 to
    N_visit and to the access count and sets the last visit to now.
  - Heat H = N_visit + L_interaction + exp(-dt/24), alpha = beta = gamma = 1, dt = runs since the
    last visit (or since creation).
  - Mid-term holds C = 20 segments; making room evicts the lowest access count (LFU), ties by oldest
    last visit, then lowest topic id.
  - After every request the hottest segment (ties by lowest topic id) is promoted if H >= 5: marked
    long-term, N_visit and L_interaction reset to 0. It stays in mid-term, and the LFU access count is
    not reset (MemoryOS keeps it apart from N_visit; design reading).
- Baselines (same module): LRU and FIFO caches of 20 segments, inserting on the miss itself.
- Hit rate = mid-term hits / requests in the phase. The "mid+STM" column also counts a request whose
  topic is still in the short-term FIFO; it is information only and not used by any criterion
  (it gives MemoryOS 10 extra item slots the baselines do not have).
- Criterion 3 counts promotion events, each judged against the top-20 of the phase it happened in.
  The per-distinct-(phase, segment) share is printed as well.
- Dataset: `bench/data/access.json`, made by `bench/data/gen_access.py` (seed 20261216), committed
  with the criteria before any code. 5000 requests over 200 topic ids: stationary Zipf s = 1.1
  (2000), drift (1500; a new ranking whose top 20 shares no topic with the old top 20), burst (1500;
  the drift ranking plus 50 one-off bursts of 5..12 consecutive requests for topics ranked below 100).
  198 of the 200 topic ids are requested at least once.

## Output (exact)

```
requests=5000 topics=200 distinct_requested=198 capacity=20 stm=10 tau=24.0 threshold=5.0 seed=20261216 bursts=50

| phase | n | MemoryOS mid-term | LRU | FIFO | MemoryOS - LRU | MemoryOS mid+STM (info) |
|---|---|---|---|---|---|---|
| stationary | 2000 | 0.603 | 0.540 | 0.480 | +0.062 | 0.625 |
| drift | 1500 | 0.091 | 0.556 | 0.493 | -0.465 | 0.412 |
| burst | 1500 | 0.082 | 0.617 | 0.565 | -0.535 | 0.483 |

| phase | promotions | in phase top-20 | share | of a burst topic (burst phase) | distinct segments | distinct in top-20 |
|---|---|---|---|---|---|---|
| stationary | 531 | 510 | 0.960 | - | 19 | 13 |
| drift | 21 | 3 | 0.143 | - | 15 | 1 |
| burst | 94 | 2 | 0.021 | 85 | 56 | 1 |
| all | 646 | 515 | 0.797 | | 90 | 15 |

end of stationary: mid-term 20 segments, 13 from the stationary top-20, 13 from this phase's top-20; evictions in phase 759
end of drift: mid-term 20 segments, 13 from the stationary top-20, 0 from this phase's top-20; evictions in phase 1355
end of burst: mid-term 20 segments, 13 from the stationary top-20, 0 from this phase's top-20; evictions in phase 1034

criterion 1 stationary hit 0.603 >= LRU 0.540 + 0.05 (0.591): met
criterion 2 drift hit 0.091 >= LRU 0.556 - 0.05 (0.506): lower than expected
criterion 3 promoted in phase top-20 0.797 (515/646 events) >= 0.8: lower than expected; per distinct (phase, segment) 0.167 (15/90)
```

## Verdicts

| # | criterion | number | verdict |
|---|---|---|---|
| 1 | stationary hit rate >= LRU + 0.05 | 0.603 vs 0.540 + 0.05 = 0.591 | met |
| 2 | drift hit rate >= LRU - 0.05 | 0.091 vs 0.556 - 0.05 = 0.506 | lower than expected |
| 3 | promoted segments in phase top-20 >= 0.8 | 0.797 (515/646 events); 0.167 (15/90) per distinct segment | lower than expected |

## Reading

- Criterion 1: under a stationary Zipf stream LFU beats LRU by 0.062 hit rate, as expected of LFU on
  stationary skew. The margin over the bar is 0.012 on one seed.
- Criterion 2 (the predicted weakness, measured): after the drift the 13 stationary top-20 segments
  that were in mid-term keep their access counts and are never evicted again; the mid-term holds 0
  of the drift top-20 at the end of the drift and of the burst phase. The 7 remaining slots churn
  (1355 evictions in 1500 drift requests): a new segment starts with access count 0, so it is the
  next victim before it can be hit. Hit rate falls to 0.091 against LRU's 0.556, and stays at 0.082
  in the burst phase. The heat score does not affect eviction (the criteria say LFU, as MemoryOS
  does), so the recency term exp(-dt/24) cannot rescue this.
- Criterion 3: the event share 0.797 is carried by the stationary phase, where the same 19 segments
  are promoted again and again (531 events, 0.960 in the top-20). After the drift only 3/21 and
  2/94 events hit the phase's top-20. In the burst phase 85 of 94 promotions are of burst topics.
  Inferred from the model, not separately measured: a burst of 5..12 items lands in one segment
  through the short-term overflow, so L_interaction alone reaches 5; the bursts inflate
  L_interaction rather than N_visit as the criteria predicted.
- The "mid+STM" column (information only) shows the short-term FIFO absorbs much of the drift loss
  (0.412), still under LRU.

## Limits

- One generated stream, one seed; no confidence interval. Criterion 1's margin (0.012) and criterion
  3's gap (0.003) are small enough that another seed could flip them; criterion 2's gap is not.
- Time unit: one request = one run, so with tau = 24 the recency term is near 0 for any segment not
  visited in the last few dozen requests; heat is in practice N_visit + L_interaction.
- Hits count mid-term only; MemoryOS also answers from short-term and long-term memory. The
  baselines insert on the miss, while MemoryOS inserts 10 requests later through the FIFO; this is
  part of the technique as specified.
- Promoted segments stay in mid-term and keep their access count. If MemoryOS moved them out of
  mid-term on promotion, the drift result would differ (not measured).
