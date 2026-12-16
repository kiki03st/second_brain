# calc-ddm: results

Criteria: [criteria.md](criteria.md), section calc-ddm (fixed before the code).
Code: `brain/calc/ddm.py`. Benchmark: `python bench/ddm.py`. Tests: `tests/test_calc_ddm.py`.

## What was measured

- Simulated trials (`bench/data/ddm_settings.json`): drift v in {0.05, 0.1, 0.2}, sigma = 1,
  theta in {1, 2, 4, 8}, 2000 trials per setting (24,000 trials). Each step the difference A - B moves
  by v + N(0, 1) (A and B each get noise of sd 1/sqrt(2)). Trial i uses seed i at every theta.
  Accuracy = share of trials ending at +theta (A is correct). Steps = steps until the bound.
- `bench/data/options.json`: 24 Korean decision items (3 or 4 runs each). Evidence per run =
  char 2-gram Jaccard (whitespace removed) to A minus to B; theta = 0.3 (fixed in the data file before
  the code). If the runs end before the bound, the sign of the sum decides; 0 counts as wrong.
  Baseline = argmax on the first run alone (fixed in the data file). Last-run argmax is an extra number.
  10 of 24 items (synonym, negation, late_switch) were written as cases where character overlap is
  expected to fail.

## Benchmark output (exact)

```
## Simulated trials
sigma=1.0, 2000 trials per setting, seeds 0..

| drift | theta | accuracy | mean steps | forced at max_steps |
|---|---|---|---|---|
| 0.05 | 1 | 0.5305 | 2.8 | 0 |
| 0.05 | 2 | 0.5655 | 7.0 | 0 |
| 0.05 | 4 | 0.6225 | 21.2 | 0 |
| 0.05 | 8 | 0.6975 | 70.1 | 0 |
| 0.1 | 1 | 0.5690 | 2.8 | 0 |
| 0.1 | 2 | 0.6370 | 6.9 | 0 |
| 0.1 | 4 | 0.7210 | 19.9 | 0 |
| 0.1 | 8 | 0.8380 | 60.3 | 0 |
| 0.2 | 1 | 0.6400 | 2.8 | 0 |
| 0.2 | 2 | 0.7410 | 6.5 | 0 |
| 0.2 | 4 | 0.8630 | 17.1 | 0 |
| 0.2 | 8 | 0.9675 | 40.3 | 0 |

## options.json
24 items, theta=0.3

| id | category | label | accumulated | reached | steps | diff | first-run argmax | last-run argmax |
|---|---|---|---|---|---|---|---|---|
| o01 | consistent | A | A | False | 3 | +0.275 | A | A |
| o02 | consistent | A | A | False | 3 | +0.187 | A | B |
| o03 | consistent | A | A | False | 3 | +0.220 | A | A |
| o04 | consistent | A | A | True | 3 | +0.402 | A | A |
| o05 | consistent | A | A | False | 3 | +0.139 | None | A |
| o06 | noisy_first | A | B | False | 3 | -0.011 | B | A |
| o07 | noisy_first | A | A | True | 3 | +0.646 | B | A |
| o08 | noisy_first | A | A | False | 3 | +0.070 | B | A |
| o09 | noisy_first | A | A | False | 3 | +0.113 | B | A |
| o10 | noisy_first | A | A | False | 3 | +0.282 | B | A |
| o11 | synonym | A | None | False | 3 | +0.000 | None | None |
| o12 | synonym | A | None | False | 3 | +0.000 | None | None |
| o13 | synonym | A | None | False | 3 | +0.000 | None | None |
| o14 | synonym | A | None | False | 3 | +0.000 | None | None |
| o15 | negation | B | A | True | 2 | +0.385 | A | B |
| o16 | negation | B | A | True | 2 | +0.341 | A | B |
| o17 | negation | B | A | False | 3 | +0.269 | A | None |
| o18 | late_switch | B | A | True | 1 | +0.623 | A | B |
| o19 | late_switch | B | A | True | 2 | +0.420 | A | None |
| o20 | late_switch | B | A | True | 1 | +0.317 | A | B |
| o21 | consistent | A | A | True | 3 | +0.528 | A | A |
| o22 | consistent | A | A | True | 2 | +0.300 | A | A |
| o23 | near_options | A | A | False | 3 | +0.059 | None | A |
| o24 | consistent | A | A | False | 3 | +0.091 | B | A |

| category | n | accumulated | first-run argmax | last-run argmax |
|---|---|---|---|---|
| consistent | 8 | 1.000 | 0.750 | 0.875 |
| noisy_first | 5 | 0.800 | 0.000 | 1.000 |
| synonym | 4 | 0.000 | 0.000 | 0.000 |
| negation | 3 | 0.000 | 0.000 | 0.667 |
| late_switch | 3 | 0.000 | 0.000 | 0.667 |
| near_options | 1 | 1.000 | 0.000 | 1.000 |
| all | 24 | 0.542 | 0.250 | 0.708 |

## Criteria

| # | criterion | number | verdict |
|---|---|---|---|
| 1 | speed-accuracy trade-off monotonic for every drift | drift 0.05: accuracy non-decreasing=True, steps rising=True; drift 0.1: accuracy non-decreasing=True, steps rising=True; drift 0.2: accuracy non-decreasing=True, steps rising=True | met |
| 2 | drift 0.05: acc(theta=8) - acc(theta=1) >= 0.15 | 0.6975 - 0.5305 = +0.1670 | met |
| 3 | options: accumulated >= 0.70 and >= first-run argmax + 0.1 | 0.542 vs 0.250 (diff +0.292); >=0.70: False, +0.1: True | lower than expected |
```

## Verdicts

1. Speed-accuracy trade-off: **met**. For each drift, accuracy rises and mean steps rise across
   theta 1, 2, 4, 8 (e.g. drift 0.05: 0.5305 -> 0.5655 -> 0.6225 -> 0.6975; 2.8 -> 7.0 -> 21.2 -> 70.1 steps).
2. Accuracy gain at drift 0.05, theta 8 vs 1: **met**, +0.167 (0.6975 vs 0.5305; the bar is 0.15).
3. options.json: **lower than expected**. Accumulated accuracy 0.542 (13/24), below the 0.70 bar.
   The second half holds: it beats first-run argmax (0.250) by +0.292.

## What limits these numbers

- Criteria 1 and 2 are close to guaranteed by the maths: for a continuous diffusion
  P(correct) = 1 / (1 + exp(-2 v theta / sigma^2)), which gives 0.525 and 0.690 for drift 0.05 at
  theta 1 and 8 (inferred, analytic). The simulation matches this (0.5305, 0.6975), so the result
  checks the implementation more than it shows anything new. The margin on criterion 2 (+0.017 above
  the bar) is within what the analytic formula predicts, not a lucky seed: the analytic gain is +0.165.
- With sigma = 1 and unit steps, small thresholds overshoot: at theta = 1 a trial needs 2.8 steps on
  average, against about 1.0 in continuous time. Steps are discrete-time counts, not reaction times.
- options.json: the 11 misses are the 10 items written to fail (4 synonym items have zero overlap with
  both options and end at a tie; 3 negation and 3 late_switch items point the wrong way) plus o06,
  where "배포 계속" in the first run outweighs "멈춰"/"멈춤" later (diff -0.011). On the 14 items not
  written to fail, accumulated accuracy is 13/14. So the 0.70 miss comes from the share of failure
  cases in the dataset together with the evidence measure (character overlap cannot read negation,
  synonyms or a change of plan), not from the accumulation rule. That reading is inferred from the
  per-item table.
- theta = 0.3 was larger than most items' evidence: 13 of 24 decisions were forced at the end of the
  runs (reached = False), so on those items the rule is "sum all runs", not "stop at a bound".
- The first-run baseline is weak by design (5 noisy_first items mislead on the first run). The last-run
  argmax, reported as an extra and not a criterion, scored 0.708, higher than accumulation (0.542): on
  late_switch and negation items the latest run carries the decisive word. Accumulation is the wrong
  tool when the newest input should override the old one.
- 24 items: one item is about 0.04 of accuracy.
- No dataset item was found mislabelled.
