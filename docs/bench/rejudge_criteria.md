# Re-judging failed techniques with a refit decision (idea 13)

Fixed before any code. The first commit on the branch holds only this file (as
docs/bench/rejudge_criteria.md). Branch base: claude/calc-combo2.

## Question
In combo2, the decision parameter (threshold) mattered more than the technique. Earlier
rounds judged each technique with decision parameters (thresholds, cutoffs, quantiles,
alpha levels, fixed rule constants) set a priori. Did some techniques fail because of
such a parameter, and not because of the technique?

## Scope
Every claude/calc-* branch except combo, combo2 and hop. For each, read its criteria and
results docs (docs/bench/*.md on that branch) and list every pass criterion it did not
meet, including "not measurable".

## Classification of each failed criterion (written before any rerun)
- D: the failure depends on a decision parameter fixed a priori (a threshold, cutoff,
  quantile, alpha, confounding rule constant, review threshold, etc.). Name the parameter
  and where it is set.
- I: the failure does not depend on any such parameter (the technique's ranking or
  output itself fell short).
- U: the criterion was not measurable for a reason unrelated to a parameter (data scale,
  design). These are not rerun.
Record the classification table in docs/bench/rejudge.md before any rerun commit.

## Re-judging D items
For each D item:
1. Bring the technique's module, bench and data onto this branch unchanged
   (git checkout origin/<branch> -- <paths>), under their original paths. Do not edit
   the technique's logic.
2. Split that bench's evaluation items into two halves by a seeded deterministic split
   (seed 7; by item id order if items have ids). If the original bench already has a
   dev/test split, use it.
3. Refit only the named parameter on the first half by a grid of at most 9 values
   spanning the original value (include the original). Fit by the bench's own metric.
   If the criterion compares against a baseline that also has such a parameter, refit
   the baseline's parameter the same way.
4. Judge the original criterion, with its original threshold for passing, on the second
   half only. Also report the original-parameter result on the second half.
Verdict per D item: "masked" if the refit passes on the second half and the original
parameter fails there; "intrinsic" if the refit also fails; "inconclusive" if the second
half is too small to compute the criterion's statistic as the original bench did.

## Expected effect
At least 1 of the D items is "masked". Report the count of D, I, U and, among D,
masked / intrinsic / inconclusive. A masked verdict says only that the technique was
judged unfairly; it does not wire anything in.

## Layout
bench/rejudge.py (python -m bench.rejudge, deterministic, runs all D reruns),
docs/bench/rejudge.md (classification table, per-item results, every number from the bench
output), docs/bench/rejudge_criteria.md, tests/test_rejudge.py (at least: the split is
deterministic and disjoint; the refit grid contains the original value). Not wired into
run.py, the CLI or the roles. Full pytest passes; if a brought-in test conflicts with an
existing test file, keep both under distinct names.
