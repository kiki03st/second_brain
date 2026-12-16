# nx-fsrs2 result: FSRS and MemoryBank review schedulers, second attempt

Criteria: `docs/bench/nx2_criteria.md`, branch nx-fsrs2 (fixed before the code, first commit).
Code: `brain/calc/nx_fsrs2.py` (due-first policy) on top of `brain/calc/nx_fsrs.py` (schedulers,
simulation, calibration, unchanged). Benchmark: `python bench/nx_fsrs2.py`. Data:
`bench/data/review_sim2.json` from `bench/data/gen_review_sim2.py` (seed 20261217).
The first attempt's verdicts (`docs/bench/nx_fsrs.md`) stand as they were; this is a separate result.

## What was measured

Hidden true model (not FSRS, not MemoryBank): recall exp(-t/S_true), initial S_true 10 / 5 / 2.5 runs
(easy / mid / hard), pass multiplier 2.5 / 2.0 / 1.5, fail multiplier 0.5 with floor 1.0. 100 items
(34 easy, 33 mid, 33 hard), introduced 5 per run in runs 0..19, 200 runs, review budget 5 per run.
One seeded random stream per item, identical for every scheduler. Six schedulers, each seeing only
its own log:

- (a1) FSRS lowest-R: the 5 items with the lowest predicted retrievability (`fsrs` 6.3.4, default
  parameters, desired retention 0.9, Good on pass / Again on fail, fuzzing off).
- (a2) FSRS due-first: items with predicted R <= 0.9 are due; up to 5 due items, highest predicted R
  first; unused budget stays unused.
- (b1) MemoryBank lowest-R and (b2) MemoryBank due-first: same two policies with MemoryBank's
  exp(-t/S), S starting at 1, +1 per pass, unchanged on fail, and the same 0.9 threshold.
- Baselines: round-robin (least recently reviewed first) and uniform random (seeded).

Measure: mean true recall over all introduced items at the start of each run, averaged over runs
100..199 (100 runs x 100 items); reviews spent (in the window and in total). Calibration of (a2):
its predicted R at each of its reviews in runs 100..199, 0.1 bins, review-count-weighted mean
|bin mean prediction - observed pass rate|. The calibration column for the other schedulers uses the
same rule and is for reference only (no criterion).

## Output (exact)

```
dataset: 100 items, 200 runs, budget 5/run, seed 20261217; recall averaged over runs 100..199; due threshold 0.9

| scheduler | mean true recall | minus round-robin | reviews in window | reviews total | pass rate in window | calibration error in window |
|---|---|---|---|---|---|---|
| (a1) fsrs lowest-R | 0.0341 | -0.1130 | 500 | 995 | 0.096 | 0.4098 |
| (a2) fsrs due-first | 0.4299 | +0.2827 | 500 | 985 | 0.604 | 0.1797 |
| (b1) memorybank lowest-R | 0.0607 | -0.0865 | 500 | 995 | 0.006 | 0.0060 |
| (b2) memorybank due-first | 0.1523 | +0.0051 | 500 | 995 | 0.742 | 0.0507 |
| round-robin | 0.1472 | +0.0000 | 500 | 995 | 0.112 | n/a |
| uniform | 0.1495 | +0.0023 | 500 | 995 | 0.132 | n/a |

FSRS (a2) due-first calibration bins (reviews in the window):

| predicted R bin | reviews | mean predicted | observed pass rate | abs diff |
|---|---|---|---|---|
| 0.4-0.5 | 31 | 0.461 | 0.161 | 0.300 |
| 0.5-0.6 | 39 | 0.559 | 0.154 | 0.405 |
| 0.6-0.7 | 60 | 0.653 | 0.400 | 0.253 |
| 0.7-0.8 | 75 | 0.757 | 0.387 | 0.370 |
| 0.8-0.9 | 295 | 0.881 | 0.807 | 0.074 |

| # | criterion | measured | target | verdict |
|---|---|---|---|---|
| 1 | better FSRS policy [(a2) fsrs due-first] >= round-robin + 0.05 | +0.2827 | >= +0.05 | not measurable |
| 2 | better MemoryBank policy [(b2) memorybank due-first] >= round-robin + 0.05 | +0.0051 | >= +0.05 | not measurable |
| 3 | FSRS (a2) calibration error <= 0.1 | 0.1797 | <= 0.1 | lower than expected |
| 4 | sanity: round-robin recall in [0.2, 0.9] | 0.1472 | 0.2..0.9 | lower than expected |
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | better FSRS policy >= round-robin + 0.05 | (a2) due-first, +0.2827 (0.4299 vs 0.1472) | not measurable (criterion 4 failed) |
| 2 | better MemoryBank policy >= round-robin + 0.05 | (b2) due-first, +0.0051 (0.1523 vs 0.1472) | not measurable (criterion 4 failed) |
| 3 | FSRS (a2) calibration error <= 0.1 | 0.1797 over 500 reviews | lower than expected |
| 4 | sanity: round-robin recall in [0.2, 0.9] | 0.1472 | lower than expected (below 0.2) |

Criterion 4 failed, so by the fixed rule criteria 1 and 2 are reported as not measurable, not as met.
The raw differences are still measured: FSRS due-first beat round-robin by +0.283, which is far above
the +0.05 bar and far above the first attempt's largest difference (under 0.006); MemoryBank due-first
beat it by only +0.005, which would be below the bar if the setting had passed the sanity check.

## What limits these numbers

- The sanity check failed narrowly (0.147 vs 0.2). Inferred: with 100 items and 5 reviews per run,
  round-robin reaches each item about once every 20 runs, while hard items start at S_true 2.5 and only
  grow by 1.5x per pass, so round-robin's reviews in the window mostly fail (pass rate 0.112) and its
  stabilities stay low. The setting now separates the methods (spread 0.03 to 0.43) but its baseline is
  still below the floor the criteria set.
- The prediction made with the criteria held for both systems: due-first beat lowest-R (FSRS 0.430 vs
  0.034, MemoryBank 0.152 vs 0.061). Lowest-R spends the budget on items already forgotten (pass rate
  in window 0.096 for FSRS, 0.006 for MemoryBank).
- FSRS (a2) is over-confident below 0.8: in the 0.4-0.8 bins it predicted 0.46-0.76 and observed
  0.15-0.40. Only the 0.8-0.9 bin (295 of 500 reviews) is within 0.1. Default FSRS parameters are not
  fitted to this generator, as the criteria anticipated.
- MemoryBank's low calibration errors for (b1) 0.006 and (b2) 0.051 are not a strength claim: (b1)
  mostly reviews items it predicts near 0 that do fail; no criterion covers them.
- FSRS due-first left 10 of 995 review slots unused in total (985 reviews), all outside the window;
  in runs 100..199 every scheduler spent 500 reviews, so the comparison is at equal spend.
- One dataset, one seed per item stream; no confidence interval was computed.
