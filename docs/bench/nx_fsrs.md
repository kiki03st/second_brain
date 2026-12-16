# nx-fsrs result: FSRS and MemoryBank as review schedulers

Criteria: `docs/bench/nx_criteria.md`, branch nx-fsrs (fixed before the code, first commit).
Code: `brain/calc/nx_fsrs.py`. Benchmark: `python bench/nx_fsrs.py`. Data: `bench/data/review_sim.json`
from `bench/data/gen_review_sim.py` (seed 20261216).

## What was measured

A hidden true memory model (not FSRS, not MemoryBank) over 300 items (100 easy, 100 mid, 100 hard),
200 runs, 5 new items per run in runs 0..59, review budget 5 per run. Four schedulers each see only their
own review log: FSRS (`fsrs` 6.3.4, default parameters, desired retention 0.9, lowest retrievability
first, Good on pass / Again on fail), MemoryBank (exp(-t/S), S starts 1, +1 per pass, unchanged on fail),
round-robin (least recently reviewed) and uniform random (seeded). Outcomes come from one seeded stream
per item, so the k-th review of an item uses the same draw for every scheduler.
Measure: mean true recall p = exp(-t/S_true) over all introduced items, at the start of each run,
averaged over runs 100..199 (100 runs x 300 items). Calibration: FSRS's predicted retrievability at each
of its 500 reviews in runs 100..199, binned by 0.1, weighted mean |bin mean prediction - pass rate|.

Design choices (written in the generator's docstring before any scheduler code): the introduction is the
first review, logged as a pass, with no random draw; reviews pick among items introduced in earlier runs;
recall is measured before that run's introductions and reviews. FSRS fuzzing is off only to keep global
random state untouched (it changes due dates, which are not used). In a calibration bin the predicted
side is the bin's mean prediction.

## Output (exact)

```
dataset: 300 items, 200 runs, budget 5/run, seed 20261216; recall averaged over runs 100..199

| scheduler | mean true recall | reviews in window | pass rate in window |
|---|---|---|---|
| fsrs | 0.0006 | 500 | 0.022 |
| memorybank | 0.0030 | 500 | 0.000 |
| round-robin | 0.0056 | 500 | 0.004 |
| uniform | 0.0042 | 500 | 0.002 |

FSRS calibration bins (reviews in the window):

| predicted R bin | reviews | mean predicted | observed pass rate | abs diff |
|---|---|---|---|---|
| 0.3-0.4 | 340 | 0.355 | 0.024 | 0.331 |
| 0.4-0.5 | 158 | 0.440 | 0.019 | 0.421 |
| 0.5-0.6 | 2 | 0.504 | 0.000 | 0.504 |

(for reference, MemoryBank calibration error, same rule: 0.0000; no criterion)

| # | criterion | measured | target | verdict |
|---|---|---|---|---|
| 1 | FSRS >= round-robin + 0.05 | -0.0049 | >= 0.05 | lower than expected |
| 2 | FSRS >= uniform + 0.05 | -0.0036 | >= 0.05 | lower than expected |
| 3 | MemoryBank >= round-robin + 0.05 | -0.0026 | >= 0.05 | lower than expected |
| 4 | FSRS calibration error <= 0.1 | +0.3604 | <= 0.1 | lower than expected |
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | FSRS >= round-robin + 0.05 | 0.0006 vs 0.0056 (-0.0049) | lower than expected |
| 2 | FSRS >= uniform + 0.05 | 0.0006 vs 0.0042 (-0.0036) | lower than expected |
| 3 | MemoryBank >= round-robin + 0.05 | 0.0030 vs 0.0056 (-0.0026) | lower than expected |
| 4 | FSRS calibration error <= 0.1 | 0.3604 | lower than expected |

All four criteria come in lower than expected. FSRS is the worst of the four schedulers on mean recall.

## What limits these numbers

- Capacity bound, as predicted in the criteria: 300 items and 5 reviews per run means each item is
  reviewed about once every 60 runs, while true stabilities start at 0.7-3 runs. After run 60 every
  scheduler holds mean true recall below 0.01, so all differences in criteria 1-3 are within a range of
  about 0.005. The criteria's +0.05 margin cannot be reached by any scheduler in this regime; the
  dataset is not changed (rule 3). Measured in a side run, not part of the criteria: over runs 1..59
  (while items are still arriving) mean recall was FSRS 0.094, MemoryBank 0.109, round-robin 0.116,
  uniform 0.116, so the order is the same there.
- Why FSRS is lowest (inferred from the measured pass rates): "review the lowest predicted
  retrievability" spends the budget on the items that are most forgotten. Its pass rate in the window
  is 0.022, each fail is rated Again and lowers FSRS stability, and those items stay at the front of
  the queue. Round-robin and uniform spread reviews no better in outcome (pass rates 0.004 / 0.002),
  so the gap comes from which items' recall is left decaying, not from more passes.
- Calibration: FSRS predicts retrievability 0.33-0.50 for reviews whose observed pass rate is about
  0.02. Default parameters are fitted to human Anki data, where forgetting is far slower than in this
  generator; that is the predicted weakness, and it is confirmed. FSRS never sees enough reviews per
  item here (about 3) for its stability to adapt, and the parameters were not fitted (no optimizer run,
  by the criteria).
- MemoryBank's calibration (0.0000, for reference only) is not a strength: it predicts near 0 and the
  items fail, in a regime where everything fails.
- One dataset, one seed for the item streams and the uniform baseline; no confidence intervals.
