# calc-om-recency: agent-memory's recall score (rel * weight * recency) against relevance only

Criteria: `docs/bench/om_criteria.md` (om-recency). Run: `python bench/om_recency.py`.

## What was measured

- Technique (`brain/calc/om_recency.py`), re-implemented from agent-memory's description (not
  installed, no code copied): final = rel * w * recency. rel = BM25 (calc-bm25) divided by the
  query's top BM25 score (0 when the top is 0); recency = max(0.25, 0.5 ** (age / 50)),
  age = now_run - last_retrieved_run (design: 180-day half-life -> 50 runs); w = 1.5 for an
  important episode (`memory_score.importance`: failure or |reward| >= 1), else 1.0 (design).
  Ties in dataset order.
- Baselines on the same tokens and index: relevance only (BM25), run here. Hindsight's
  multiplicative rerank is not re-run: its numbers are read from calc-hs-rerank's
  `docs/bench/hs_rerank.md` (score_cases 0.556, importance 0/6, shared MRR 0.6133).
- Data, all from the base, unchanged: `bench/data/score_cases.json` (18 cases of 3 near-identical
  episodes; 6 recency, 6 importance, 6 relevance; each case its own BM25 index; now_run = 100) and
  the shared 60 episodes / 50 queries (now_run = 100). No new data; the first commit holds only the
  criteria file.

## Output (exact)

```
score_cases: 18 cases, 3 episodes each, now_run=100

| case | kind | expected | relevance-only top | recall-score top |
|---|---|---|---|---|
| c01 | recency | c01-2 | c01-1 miss | c01-2 ok |
| c02 | recency | c02-2 | c02-1 miss | c02-2 ok |
| c03 | recency | c03-2 | c03-1 miss | c03-2 ok |
| c04 | recency | c04-2 | c04-1 miss | c04-2 ok |
| c05 | recency | c05-2 | c05-1 miss | c05-2 ok |
| c06 | recency | c06-2 | c06-3 miss | c06-2 ok |
| c07 | importance | c07-2 | c07-1 miss | c07-3 miss |
| c08 | importance | c08-2 | c08-1 miss | c08-2 ok |
| c09 | importance | c09-2 | c09-1 miss | c09-3 miss |
| c10 | importance | c10-2 | c10-1 miss | c10-2 ok |
| c11 | importance | c11-2 | c11-1 miss | c11-1 miss |
| c12 | importance | c12-2 | c12-1 miss | c12-3 miss |
| c13 | relevance | c13-1 | c13-1 ok | c13-1 ok |
| c14 | relevance | c14-1 | c14-1 ok | c14-3 miss |
| c15 | relevance | c15-1 | c15-1 ok | c15-2 miss |
| c16 | relevance | c16-1 | c16-1 ok | c16-2 miss |
| c17 | relevance | c17-1 | c17-1 ok | c17-1 ok |
| c18 | relevance | c18-1 | c18-1 ok | c18-2 miss |

| kind | n | relevance-only top-1 | recall-score top-1 |
|---|---|---|---|
| recency | 6 | 0.000 | 1.000 |
| importance | 6 | 0.000 | 0.333 |
| relevance | 6 | 1.000 | 0.333 |
| all | 18 | 0.333 | 0.556 |
relevance-only top-1 if ties were broken at random (expected value): 0.407; recall score minus that: +0.148
hindsight multiplicative (reported in hs_rerank.md): all 0.556, importance 0.000

parts per episode (rel scaled by top, recency, weight, final):
  c01 recency    exp=c01-2: c01-1 rel=1.000 rec=0.330 w=1.0 fin=0.330; c01-2 rel=1.000 rec=0.933 w=1.0 fin=0.933; c01-3 rel=1.000 rec=0.574 w=1.0 fin=0.574
  c02 recency    exp=c02-2: c02-1 rel=1.000 rec=0.287 w=1.0 fin=0.287; c02-2 rel=1.000 rec=0.871 w=1.0 fin=0.871; c02-3 rel=1.000 rec=0.500 w=1.0 fin=0.500
  c03 recency    exp=c03-2: c03-1 rel=1.000 rec=0.379 w=1.0 fin=0.379; c03-2 rel=0.911 rec=0.959 w=1.0 fin=0.874; c03-3 rel=1.000 rec=0.660 w=1.0 fin=0.660
  c04 recency    exp=c04-2: c04-1 rel=1.000 rec=0.308 w=1.0 fin=0.308; c04-2 rel=1.000 rec=0.895 w=1.0 fin=0.895; c04-3 rel=1.000 rec=0.536 w=1.0 fin=0.536
  c05 recency    exp=c05-2: c05-1 rel=1.000 rec=0.435 w=1.0 fin=0.435; c05-2 rel=1.000 rec=0.986 w=1.0 fin=0.986; c05-3 rel=1.000 rec=0.660 w=1.0 fin=0.660
  c06 recency    exp=c06-2: c06-1 rel=0.918 rec=0.268 w=1.0 fin=0.246; c06-2 rel=0.849 rec=0.812 w=1.0 fin=0.689; c06-3 rel=1.000 rec=0.467 w=1.0 fin=0.467
  c07 importance exp=c07-2: c07-1 rel=1.000 rec=0.758 w=1.0 fin=0.758; c07-2 rel=0.806 rec=0.660 w=1.5 fin=0.797; c07-3 rel=1.000 rec=0.871 w=1.0 fin=0.871
  c08 importance exp=c08-2: c08-1 rel=1.000 rec=0.812 w=1.0 fin=0.812; c08-2 rel=0.843 rec=0.707 w=1.5 fin=0.894; c08-3 rel=1.000 rec=0.574 w=1.0 fin=0.574
  c09 importance exp=c09-2: c09-1 rel=1.000 rec=0.847 w=1.0 fin=0.847; c09-2 rel=0.789 rec=0.737 w=1.5 fin=0.872; c09-3 rel=1.000 rec=0.895 w=1.0 fin=0.895
  c10 importance exp=c10-2: c10-1 rel=1.000 rec=0.758 w=1.0 fin=0.758; c10-2 rel=0.887 rec=0.660 w=1.5 fin=0.877; c10-3 rel=1.000 rec=0.871 w=1.0 fin=0.871
  c11 importance exp=c11-2: c11-1 rel=1.000 rec=0.871 w=1.0 fin=0.871; c11-2 rel=0.789 rec=0.616 w=1.5 fin=0.729; c11-3 rel=1.000 rec=0.812 w=1.0 fin=0.812
  c12 importance exp=c12-2: c12-1 rel=1.000 rec=0.812 w=1.0 fin=0.812; c12-2 rel=0.814 rec=0.660 w=1.5 fin=0.806; c12-3 rel=0.898 rec=0.933 w=1.0 fin=0.838
  c13 relevance  exp=c13-1: c13-1 rel=1.000 rec=0.268 w=1.0 fin=0.268; c13-2 rel=0.183 rec=0.933 w=1.5 fin=0.256; c13-3 rel=0.183 rec=0.871 w=1.5 fin=0.239
  c14 relevance  exp=c14-1: c14-1 rel=1.000 rec=0.287 w=1.0 fin=0.287; c14-2 rel=0.136 rec=0.946 w=1.5 fin=0.192; c14-3 rel=0.400 rec=0.908 w=1.5 fin=0.544
  c15 relevance  exp=c15-1: c15-1 rel=1.000 rec=0.279 w=1.0 fin=0.279; c15-2 rel=0.196 rec=0.959 w=1.5 fin=0.282; c15-3 rel=0.196 rec=0.920 w=1.5 fin=0.270
  c16 relevance  exp=c16-1: c16-1 rel=1.000 rec=0.261 w=1.0 fin=0.261; c16-2 rel=0.214 rec=0.973 w=1.5 fin=0.312; c16-3 rel=0.214 rec=0.883 w=1.5 fin=0.283
  c17 relevance  exp=c17-1: c17-1 rel=1.000 rec=0.295 w=1.0 fin=0.295; c17-2 rel=0.196 rec=0.933 w=1.5 fin=0.274; c17-3 rel=0.196 rec=0.847 w=1.5 fin=0.249
  c18 relevance  exp=c18-1: c18-1 rel=1.000 rec=0.275 w=1.0 fin=0.275; c18-2 rel=0.197 rec=0.986 w=1.5 fin=0.291; c18-3 rel=0.182 rec=0.871 w=1.5 fin=0.237

shared queries: episodes=60 queries=50 now_run=100; important episodes=19; recency range 0.257..0.986

| category | n | relevance R@1 | recall R@1 | relevance MRR | recall MRR |
|---|---|---|---|---|---|
| morph | 10 | 1.000 | 0.900 | 1.0000 | 0.9500 |
| exact | 10 | 1.000 | 1.000 | 1.0000 | 1.0000 |
| synonym | 10 | 0.000 | 0.000 | 0.0393 | 0.0393 |
| multihop | 10 | 0.000 | 0.000 | 0.0271 | 0.0271 |
| distractor | 10 | 1.000 | 0.600 | 1.0000 | 0.8000 |
| all | 50 | 0.600 | 0.500 | 0.6133 | 0.5633 |
hindsight multiplicative shared MRR (reported in hs_rerank.md): 0.6133
queries whose rank changed (relevance -> recall): 5
  q11 morph 1 -> 2
  q42 distractor 1 -> 2
  q43 distractor 1 -> 2
  q47 distractor 1 -> 2
  q50 distractor 1 -> 2

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | shared queries: recall MRR >= relevance MRR - 0.05 | 0.5633 vs 0.6133 (diff -0.0500) | met |
| 2 | score_cases: recall top-1 >= relevance-only + 0.2 | 0.556 vs 0.333 (diff +0.222) | met |
| 3 | importance cases: recall top-1 >= 0.5 | 0.333 (hindsight 0.000) | lower than expected |
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | shared queries: MRR >= relevance-only MRR - 0.05 | 0.5633 vs 0.6133, -0.0500 | met, exactly on the bar (no margin) |
| 2 | score_cases: top-1 >= relevance-only + 0.2 | 0.556 vs 0.333, +0.222 | met (net of gains and losses; see below) |
| 3 | importance cases: top-1 >= 0.5 | 0.333 (2/6); hindsight 0/6 | lower than expected |

The prediction was "criterion 3 may pass but criterion 1 may fail". The reverse happened at the
edges: criterion 3 failed (2/6) and criterion 1 passed with zero margin.

## Reading the numbers (measured, from the parts printed above)

- Recency cases 6/6 (hindsight 4/6). The 0.25..1.0 recency range is wide enough that the fresh copy
  wins even where its rel is 0.911 (c03) or 0.849 (c06), the two cases hindsight's +-10% lost.
- Importance cases 2/6 (c08, c10). The important copy's rel is 0.79-0.89 and its recency is the
  lowest or middle of the three (0.62-0.74); x1.5 lifts it to 0.73-0.89, but an unimportant copy
  with rel 1.0 and recency 0.81-0.90 still beats it in c07, c09, c11, c12. The weight is large
  enough; the data put the important copy at an older age, and recency works against it.
- Relevance cases dropped from 6/6 to 2/6. The expected copy has rel 1.0 but recency 0.26-0.30
  (near the floor); the others have rel 0.14-0.40 with recency 0.85-0.99 and w = 1.5, so
  0.2 * 1.5 * 0.95 ~ 0.28 beats 1.0 * 0.28. This is the "factor range overturns relevance gaps"
  weakness predicted in the criteria, and it shows here rather than on the shared set.
- Criterion 2's +0.222 is the net of +6 recency, +2 importance and -4 relevance cases (10/18 vs
  6/18). Same total as hindsight (0.556) but a different mix: hindsight kept relevance at 6/6 and
  won recency only on ties.
- Shared queries: 5 of 50 first-hit ranks moved from 1 to 2 (q11 morph; q42, q43, q47, q50
  distractor), each costing 0.5 of a reciprocal rank, so exactly 5 * 0.5 / 50 = 0.05 MRR. In each,
  a less relevant episode (scaled rel 0.37-0.70) that is fresher and/or important beats the target
  (rel 1.0, recency 0.28-0.58). Distractor R@1 fell from 1.000 to 0.600. No query improved (the
  synonym and multihop misses are BM25 zeros that no multiplier can lift).

## What limits these numbers

- Criterion 1 is met with no margin: one more query moved from rank 1 to 2 would fail it. The
  shared set's ages are fixed by the base data; a different now_run or age spread would move this.
- The run-based constants (half-life 50, floor 0.25 reached at age 100, w = 1.5) are design
  mappings, not agent-memory's own units; the age spread in score_cases (now_run 100, ages 1-90)
  spans almost the whole recency range, which favours a strong recency factor.
- relevance-only's 0.333 depends on tie order (ties go to the first copy). With ties broken at
  random its expected top-1 is 0.407, and the recall score is +0.148 above that, below the 0.2 bar.
  The criterion as fixed compares with the deterministic baseline, so the verdict stays "met".
- 18 cases (6 per kind) and 50 queries: one case is 0.167 of a kind and 0.056 of score_cases.
- Hindsight's figures are quoted, not re-run on this branch.
- No dataset item was found mislabelled.
