# Combination experiment, second run: the two design defects fixed (fixed before implementation)

The human's words: "결함 고쳐 재실험" (fix the defects and run the experiment again).

Everything in `docs/bench/combo_criteria.md` (the first run's criteria, on branch claude/calc-combo)
still holds, except the changes below. Where the two files disagree, this one wins.

## The two defects of the first run and their fixes

Defect 1: the answer threshold was fitted once over all tiers pooled, so a repair that only changed
complex-tier scores moved the threshold and flipped an easy-tier no-answer query; the keep rule then
reverted repairs that clearly helped (A1 calendar parser, A2 recency without top-division).
Fix 1:
- a. Thresholds (fixed and conformal) are fitted per tier on that tier's dev queries for routed
  candidates (the router decides the tier at run time, so a per-tier threshold is usable).
  Single combinations keep one threshold fitted on the pooled dev split (they do not know the tier).
- b. Repair keep rule: a repair is judged with every combination's thresholds frozen at their
  pre-repair values, so the comparison shows only what the repaired technique changes. The rule
  itself is unchanged and strict: keep only if, for the initial chain and for each tier's best dev
  combination over ALL combinations (literal reading; also log the "best among those using the
  technique" reading), no tier's dev accuracy@1 drops (even by one query) and at least one rises;
  otherwise revert. After a repair is kept, thresholds are refitted for the next step.
- c. The first run's five attempts (A1 Korean calendar parser beside parse_window, A2 recency without
  dividing by the top, A3 PPR seeds by Kiwi similarity, A4 half-life 25, A5 one entity seed) are
  re-tried first under the fixed rule, in that order, then up to 3 new attempts (8 in total).

Defect 2: 40 queries per tier and split were too few for picking the best of 2400+ candidates; the
top 10 lost 0.112 from dev to test.
Fix 2:
- a. New, larger data (bench/data/combo2/, written by a new worker who does not read the technique code
  or the first run's data): 480 episodes over runs 1..120; queries 3 tiers x (100 dev + 100 test) = 600;
  15% no-answer per tier and split (15 each), so per-tier conformal calibration can reach p <= 0.1;
  every kind at least 15 per split in its tier. Same tier and kind definitions as the first run.
  Calendar convention stated in the data's meta (run 1 = Monday 2026-03-02, as in the first run).
- b. Equivalent combinations are merged before ranking: combinations whose dev predictions are
  identical on every dev query form one class; the class is ranked once and shown with its
  simplest member (fewest active components, then name order) and its member count. The top 10 are
  ten distinct classes.
- c. Ties are broken deterministically: dev MRR, then fewer components, then name order (no timing).
- d. Report for each of the top 10 the 95% bootstrap interval of test full-range accuracy@1 (1000
  resamples of test queries, seed 7), and the plain baseline chain's test accuracy with its interval.

## Pre-registered checks (reported, not fixed)

1. Baseline T1 dev accuracy@1 >= 0.8.
2. Baseline dev accuracy@1 falls from T1 to T2 to T3.
3. Top-10 mean test full-range accuracy within 0.05 of their mean dev accuracy.
4. New: the best candidate's test full-range accuracy exceeds the plain baseline's by more than the
   half-width of the baseline's 95% interval; otherwise say that no candidate clearly beats the
   baseline.

## Rules

Branch `claude/calc-combo2` from `origin/claude/calc-combo`. First commit: this file as
`docs/bench/combo2_criteria.md` plus bench/data/combo2/ (generator and JSON), nothing else; do not edit
them afterwards. The first run's code may be reused and extended; the first run's files and results
stay unchanged. Benchmark `bench/combo2.py` (runnable as `python -m bench.combo2` from the repo root),
results `docs/bench/combo2.md`, tests `tests/test_calc_combo2.py`; the full suite must pass. Same commit
trailers, no model names elsewhere, push with `git push -u origin claude/calc-combo2`.
