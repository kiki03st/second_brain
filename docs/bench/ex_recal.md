# ex-recal result: post-hoc recalibration of FSRS predicted retrievability

Criteria: `docs/bench/ex_criteria.md`, branch ex-recal (fixed before the code, first commit).
Code: `brain/calc/ex_recal.py` (isotonic, histogram, Platt, Brier, closed-loop scheduler) on top of
`brain/calc/nx_fsrs.py` and `brain/calc/nx_fsrs2.py` (unchanged). Benchmark: `python bench/ex_recal.py`.
Data: the base's `bench/data/review_sim2.json`, unchanged; no new data (so the first commit holds only
the criteria).

## What was measured

The base's (a2) FSRS due-first scheduler (`fsrs` 6.3.4, threshold 0.9) run through the base's
`simulate` on review_sim2.json (100 items, 200 runs, budget 5/run). Each review gives (FSRS's raw
predicted R at review time, pass/fail). Reviews in runs 0..99 (n = 485) fit three maps; reviews in
runs 100..199 (n = 500) evaluate them. Calibration error is the base's `calibration_error` (0.1 bins,
review-count-weighted mean |bin mean prediction - observed pass rate|); Brier is the mean squared
difference between prediction and 0/1 outcome. Closed loop: a second simulation in which the
scheduler is raw FSRS due-first for runs 0..99 and, from run 100, applies the isotonic map (fitted on
the raw run's 0..99 reviews, frozen) to every candidate's R before the unchanged due-first rule
(due if mapped R <= 0.9, highest mapped R first, ties to the lowest item id). FSRS's own card updates
are unchanged. Runs 0..99 of the closed loop are checked to be identical to the raw run (they are),
so fitting on the raw run equals fitting on the loop's own first 100 runs.

## Design choices (open in the criteria)

- Isotonic prediction: linear interpolation between the fitted points (one per distinct training
  prediction), clipped to the end values outside the training range [0.4958, 0.8999].
- Histogram bins [0, 0.1), ..., [0.9, 1.0]; a bin's value is its training pass rate; empty bins return
  the raw prediction.
- Platt: plain 0/1 labels (no Platt target smoothing), R clipped to [1e-6, 1 - 1e-6] before the logit,
  Newton's method from (a, b) = (1, 0) with step halving.
- Criterion 3's reference is the base's recorded a2 value 0.4299; the rerun here reproduces it exactly.

## Output (exact)

```
dataset: 100 items, 200 runs, budget 5/run, seed 20261217; scheduler (a2) FSRS due-first, threshold 0.9
fit: reviews in runs 0..99 (n = 485, pass rate 0.563); evaluate: runs 100..199 (n = 500, pass rate 0.604)
Platt fit: a = 1.3078, b = -2.1678

| method | calibration error, test (100..199) | Brier, test | calibration error, in-sample (0..99) | Brier, in-sample |
|---|---|---|---|---|
| raw FSRS (baseline) | 0.1797 | 0.2205 | 0.2884 | 0.3113 |
| (i) isotonic (PAV) | 0.1570 | 0.1973 | 0.0000 | 0.2180 |
| (ii) histogram, 10 bins | 0.1603 | 0.2059 | 0.0000 | 0.2213 |
| (iii) Platt scaling | 0.1499 | 0.1933 | 0.0338 | 0.2245 |

Isotonic map (fitted on runs 0..99), by raw predicted R bin:

| raw R bin | train reviews | train pass rate | test reviews | test pass rate | mean mapped R on test | abs diff (test) |
|---|---|---|---|---|---|---|
| 0.4-0.5 | 1 | 0.000 | 31 | 0.161 | 0.000 | 0.161 |
| 0.5-0.6 | 14 | 0.143 | 39 | 0.154 | 0.074 | 0.080 |
| 0.6-0.7 | 27 | 0.111 | 60 | 0.400 | 0.161 | 0.239 |
| 0.7-0.8 | 34 | 0.324 | 75 | 0.387 | 0.315 | 0.071 |
| 0.8-0.9 | 409 | 0.628 | 295 | 0.807 | 0.635 | 0.172 |

Closed loop (runs 0..99 raw FSRS due-first; runs 100..199 due rule on isotonic R, map frozen):

| scheduler | mean true recall 100..199 | reviews in window | pass rate in window | calibration error in window (isotonic R) |
|---|---|---|---|---|
| raw FSRS due-first (a2, rerun) | 0.4299 | 500 | 0.604 | - |
| recalibrated due-first | 0.2955 | 500 | 1.000 | 0.3304 |
runs 0..99 reviews identical to raw rerun: True

| # | criterion | measured | target | verdict |
|---|---|---|---|---|
| 1 | (i) isotonic (PAV) calibration error (test) <= 0.1 | 0.1570 | <= 0.1 | lower than expected |
| 1-ii | (ii) histogram, 10 bins calibration error (test) <= 0.1 (report) | 0.1603 | <= 0.1 | lower than expected |
| 1-iii | (iii) Platt scaling calibration error (test) <= 0.1 (report) | 0.1499 | <= 0.1 | lower than expected |
| 2 | (i) isotonic (PAV) Brier (test) <= raw Brier - 0.01 | 0.1973 (raw 0.2205, diff -0.0231) | <= 0.2105 | met |
| 2-ii | (ii) histogram, 10 bins Brier (test) <= raw Brier - 0.01 (report) | 0.2059 (raw 0.2205, diff -0.0146) | <= 0.2105 | met |
| 2-iii | (iii) Platt scaling Brier (test) <= raw Brier - 0.01 (report) | 0.1933 (raw 0.2205, diff -0.0272) | <= 0.2105 | met |
| 3 | closed loop: mean true recall 100..199 >= base a2 (0.4299) - 0.01 | 0.2955 | >= 0.4199 | lower than expected |
```

## Verdicts

1. Isotonic calibration error on runs 100..199: **0.1570**, target <= 0.1: **lower than expected**.
   It is lower than raw (0.1797) but far from 0.1. In-sample (runs 0..99) it is 0.0000 by construction.
   Histogram 0.1603 and Platt 0.1499 also miss.
2. Isotonic Brier on runs 100..199: **0.1973** vs raw 0.2205 (diff -0.0231), target <= 0.2105: **met**.
   Histogram 0.2059 (-0.0146) and Platt 0.1933 (-0.0272) also meet it.
3. Closed loop mean true recall over runs 100..199: **0.2955**, target >= 0.4199: **lower than
   expected** (0.134 below the raw scheduler's 0.4299).

## Why, and what limits the numbers

- Drift, as predicted. Every bin's pass rate rose from the fit window to the test window (0.8-0.9 bin:
  0.628 -> 0.807; 0.6-0.7: 0.111 -> 0.400), so the map fitted on runs 0..99 now under-predicts: the
  over-confidence of raw FSRS becomes under-confidence after the map. The fitted maps help Brier (the
  ranking and the overall level move the right way) but not the bin-wise error below 0.1.
- The training data are thin outside the top bin: 409 of 485 fit reviews have raw R in 0.8-0.9; the
  0.4-0.5 bin has a single (failed) review, so the isotonic map sends all test R below ~0.5 to 0.000.
  The test-set error rests on 500 reviews; bin rates in the small bins have wide sampling error.
- Closed loop failure mechanism (measured): the isotonic map's maximum is 0.6696 < 0.9, so after run 100
  every item is always due; due-first then picks the highest mapped R, and all items with raw R above the
  training maximum tie at 0.6696 and go to the lowest ids. The loop spent all 500 window reviews on the
  same 5 easy items (pass rate 1.000) and neglected the other 95. The criterion fixes the threshold at
  0.9, so this is the result of the criterion as written; a threshold re-expressed on the recalibrated
  scale was not tried (it would be a different experiment).
- One deterministic simulation (single seed set from the data file); no confidence intervals. The
  outcome depends on this simulation's hidden model, not on real review logs.
