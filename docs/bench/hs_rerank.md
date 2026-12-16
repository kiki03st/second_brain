# calc-hs-rerank: hindsight's multiplicative rerank against relevance only and the min-max sum

Criteria: `docs/bench/hs_criteria.md` (hs-rerank). Run: `python bench/hs_rerank.py`.

## What was measured

- Technique (`brain/calc/hs_rerank.py`): final = rel * (1 + 0.2*(recency - 0.5)) * (1 + 0.1*(evidence - 0.5)).
  rel = BM25 (calc-bm25) divided by the query's top BM25 score (0 when the top is 0);
  recency = max(0.1, 1 - (now_run - last_retrieved_run)/100); evidence = 1.0 if the episode is
  important (`memory_score.importance`: failure or |reward| >= 1) else 0.5. Ties in dataset order.
- Baselines on the same tokens and index: relevance only (BM25), and the base branch's min-max sum
  (`memory_score.combined_scores`, unchanged).
- Data, all from the base, unchanged: `bench/data/score_cases.json` (18 cases of 3 near-identical
  episodes; 6 recency, 6 importance, 6 relevance; each case its own BM25 index) and the shared 60
  episodes / 50 queries with `now_run` = 100. No new data.

## Output (exact)

```
score_cases: 18 cases, 3 episodes each, now_run=100

| case | kind | expected | relevance-only top | min-max sum top | multiplicative top |
|---|---|---|---|---|---|
| c01 | recency | c01-2 | c01-1 miss | c01-2 ok | c01-2 ok |
| c02 | recency | c02-2 | c02-1 miss | c02-2 ok | c02-2 ok |
| c03 | recency | c03-2 | c03-1 miss | c03-3 miss | c03-3 miss |
| c04 | recency | c04-2 | c04-1 miss | c04-2 ok | c04-2 ok |
| c05 | recency | c05-2 | c05-1 miss | c05-2 ok | c05-2 ok |
| c06 | recency | c06-2 | c06-3 miss | c06-3 miss | c06-3 miss |
| c07 | importance | c07-2 | c07-1 miss | c07-3 miss | c07-3 miss |
| c08 | importance | c08-2 | c08-1 miss | c08-1 miss | c08-1 miss |
| c09 | importance | c09-2 | c09-1 miss | c09-3 miss | c09-3 miss |
| c10 | importance | c10-2 | c10-1 miss | c10-3 miss | c10-3 miss |
| c11 | importance | c11-2 | c11-1 miss | c11-1 miss | c11-1 miss |
| c12 | importance | c12-2 | c12-1 miss | c12-1 miss | c12-1 miss |
| c13 | relevance | c13-1 | c13-1 ok | c13-2 miss | c13-1 ok |
| c14 | relevance | c14-1 | c14-1 ok | c14-3 miss | c14-1 ok |
| c15 | relevance | c15-1 | c15-1 ok | c15-2 miss | c15-1 ok |
| c16 | relevance | c16-1 | c16-1 ok | c16-2 miss | c16-1 ok |
| c17 | relevance | c17-1 | c17-1 ok | c17-2 miss | c17-1 ok |
| c18 | relevance | c18-1 | c18-1 ok | c18-2 miss | c18-1 ok |

| kind | n | relevance-only top-1 | min-max sum top-1 | multiplicative top-1 |
|---|---|---|---|---|
| recency | 6 | 0.000 | 0.667 | 0.667 |
| importance | 6 | 0.000 | 0.000 | 0.000 |
| relevance | 6 | 1.000 | 0.000 | 1.000 |
| all | 18 | 0.333 | 0.222 | 0.556 |
relevance-only top-1 if ties were broken at random (expected value): 0.407; multiplicative minus that: +0.148

parts per episode (rel scaled by top, recency, importance, final):
  c01 recency    exp=c01-2: c01-1 rel=1.000 rec=0.20 imp=0 fin=0.940; c01-2 rel=1.000 rec=0.95 imp=0 fin=1.090; c01-3 rel=1.000 rec=0.60 imp=0 fin=1.020
  c02 recency    exp=c02-2: c02-1 rel=1.000 rec=0.10 imp=0 fin=0.920; c02-2 rel=1.000 rec=0.90 imp=0 fin=1.080; c02-3 rel=1.000 rec=0.50 imp=0 fin=1.000
  c03 recency    exp=c03-2: c03-1 rel=1.000 rec=0.30 imp=0 fin=0.960; c03-2 rel=0.911 rec=0.97 imp=0 fin=0.997; c03-3 rel=1.000 rec=0.70 imp=0 fin=1.040
  c04 recency    exp=c04-2: c04-1 rel=1.000 rec=0.15 imp=0 fin=0.930; c04-2 rel=1.000 rec=0.92 imp=0 fin=1.084; c04-3 rel=1.000 rec=0.55 imp=0 fin=1.010
  c05 recency    exp=c05-2: c05-1 rel=1.000 rec=0.40 imp=0 fin=0.980; c05-2 rel=1.000 rec=0.99 imp=0 fin=1.098; c05-3 rel=1.000 rec=0.70 imp=0 fin=1.040
  c06 recency    exp=c06-2: c06-1 rel=0.918 rec=0.10 imp=0 fin=0.845; c06-2 rel=0.849 rec=0.85 imp=0 fin=0.908; c06-3 rel=1.000 rec=0.45 imp=0 fin=0.990
  c07 importance exp=c07-2: c07-1 rel=1.000 rec=0.80 imp=0 fin=1.060; c07-2 rel=0.806 rec=0.70 imp=1 fin=0.880; c07-3 rel=1.000 rec=0.90 imp=0 fin=1.080
  c08 importance exp=c08-2: c08-1 rel=1.000 rec=0.85 imp=0 fin=1.070; c08-2 rel=0.843 rec=0.75 imp=1 fin=0.929; c08-3 rel=1.000 rec=0.60 imp=0 fin=1.020
  c09 importance exp=c09-2: c09-1 rel=1.000 rec=0.88 imp=0 fin=1.076; c09-2 rel=0.789 rec=0.78 imp=1 fin=0.875; c09-3 rel=1.000 rec=0.92 imp=0 fin=1.084
  c10 importance exp=c10-2: c10-1 rel=1.000 rec=0.80 imp=0 fin=1.060; c10-2 rel=0.887 rec=0.70 imp=1 fin=0.968; c10-3 rel=1.000 rec=0.90 imp=0 fin=1.080
  c11 importance exp=c11-2: c11-1 rel=1.000 rec=0.90 imp=0 fin=1.080; c11-2 rel=0.789 rec=0.65 imp=1 fin=0.853; c11-3 rel=1.000 rec=0.85 imp=0 fin=1.070
  c12 importance exp=c12-2: c12-1 rel=1.000 rec=0.85 imp=0 fin=1.070; c12-2 rel=0.814 rec=0.70 imp=1 fin=0.889; c12-3 rel=0.898 rec=0.95 imp=0 fin=0.979
  c13 relevance  exp=c13-1: c13-1 rel=1.000 rec=0.10 imp=0 fin=0.920; c13-2 rel=0.183 rec=0.95 imp=1 fin=0.209; c13-3 rel=0.183 rec=0.90 imp=1 fin=0.207
  c14 relevance  exp=c14-1: c14-1 rel=1.000 rec=0.10 imp=0 fin=0.920; c14-2 rel=0.136 rec=0.96 imp=1 fin=0.155; c14-3 rel=0.400 rec=0.93 imp=1 fin=0.456
  c15 relevance  exp=c15-1: c15-1 rel=1.000 rec=0.10 imp=0 fin=0.920; c15-2 rel=0.196 rec=0.97 imp=1 fin=0.225; c15-3 rel=0.196 rec=0.94 imp=1 fin=0.224
  c16 relevance  exp=c16-1: c16-1 rel=1.000 rec=0.10 imp=0 fin=0.920; c16-2 rel=0.214 rec=0.98 imp=1 fin=0.246; c16-3 rel=0.214 rec=0.91 imp=1 fin=0.243
  c17 relevance  exp=c17-1: c17-1 rel=1.000 rec=0.12 imp=0 fin=0.924; c17-2 rel=0.196 rec=0.95 imp=1 fin=0.224; c17-3 rel=0.196 rec=0.88 imp=1 fin=0.221
  c18 relevance  exp=c18-1: c18-1 rel=1.000 rec=0.10 imp=0 fin=0.920; c18-2 rel=0.197 rec=0.99 imp=1 fin=0.227; c18-3 rel=0.182 rec=0.90 imp=1 fin=0.206

shared queries: episodes=60 queries=50

| category | n | relevance R@1 | min-max R@1 | mult R@1 | relevance MRR | min-max MRR | mult MRR |
|---|---|---|---|---|---|---|---|
| morph | 10 | 1.000 | 0.200 | 1.000 | 1.0000 | 0.3089 | 1.0000 |
| exact | 10 | 1.000 | 0.500 | 1.000 | 1.0000 | 0.6108 | 1.0000 |
| synonym | 10 | 0.000 | 0.100 | 0.000 | 0.0393 | 0.1459 | 0.0393 |
| multihop | 10 | 0.000 | 0.000 | 0.000 | 0.0271 | 0.0472 | 0.0271 |
| distractor | 10 | 1.000 | 0.400 | 1.000 | 1.0000 | 0.5727 | 1.0000 |
| all | 50 | 0.600 | 0.240 | 0.600 | 0.6133 | 0.3371 | 0.6133 |
queries whose rank changed (relevance -> mult): 0

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | shared queries: mult MRR >= relevance MRR - 0.05 | 0.6133 vs 0.6133 (diff +0.0000) | met |
| 2 | score_cases: mult top-1 >= relevance-only + 0.2 | 0.556 vs 0.333 (diff +0.222) | met |
| 3 | score_cases: mult top-1 >= min-max sum top-1 (0.222) | 0.556 vs 0.222 (reported 0.222) | met |
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | shared queries: MRR >= relevance-only MRR - 0.05 | 0.6133 vs 0.6133, +0.0000 | met |
| 2 | score_cases: top-1 >= relevance-only + 0.2 | 0.556 vs 0.333, +0.222 | met (narrowly; see limits) |
| 3 | score_cases: top-1 >= min-max sum top-1 (0.222) | 0.556 vs 0.222 | met |

## Reading the numbers (measured, from the parts printed above)

- Relevance cases (6/6, the min-max sum had 0/6): the expected episode's rel is 1.0 against
  0.14-0.40; the largest boost (x1.155) cannot close that gap. This is where the multiplicative form
  fixes the min-max sum's failure.
- Recency cases (4/6, same as the min-max sum): in c01, c02, c04, c05 BM25 ties all three copies,
  so recency alone decides (+-10%). In c03 and c06 the expected copy's rel is 0.911 and 0.849; a
  9-15% relevance gap beats its recency lead, and an older copy wins.
- Importance cases (0/6, as stated in advance): the important copy is the longer text, so its rel is
  0.79-0.89, and the evidence factor is at most +5% (1.05 vs 1.025 at evidence 0.5 -> about +2.4%
  relative). It never overturns that gap. This is the expected weak spot and it showed exactly.
- Shared queries: no query's rank changed (0 of 50). The factors range 0.92-1.155, and no first
  correct hit on this set sits within that margin of the episode above it.

## What limits these numbers

- Criterion 2 is met by +0.222 against a 0.2 bar, and that margin comes from tie order. Relevance
  only misses the 4 tied recency cases because ties go to dataset order (the first copy, never the
  expected one). With ties broken at random its expected top-1 is 0.407 (printed), and the rerank
  is +0.148 above that, which would be below the 0.2 bar. The criterion as fixed compares with the
  deterministic baseline, so the verdict stays "met", but the gain it records rests on 4 tie cases.
- All of the rerank's gain over relevance only is recency deciding exact ties; it won no case where
  relevance differed and the criteria wanted the less relevant episode (c03, c06, all importance
  cases lost).
- recency per 100 runs and evidence 1.0/0.5 are the design mappings fixed in the criteria, not
  hindsight's days/365 and proof count; constants were not tuned.
- 18 cases: one case moves overall top-1 by 0.056. No case or episode was found mislabelled.
