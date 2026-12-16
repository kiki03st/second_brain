# Decoy-memory answer decision criteria (idea 1)

Fixed before any code. The first commit on the branch holds only this file (as
docs/bench/decoy_criteria.md). Data reused unchanged from claude/calc-combo2. Branch base:
claude/calc-combo2.

## Question
The answer/abstain step (S6b) decided most of the accuracy in combo2. conformal collapsed
(best chain 0.680 -> 0.197) when upstream slots changed the score scale, and the fixed
threshold needs labelled dev queries per chain. Can decoy memories, scored by the same
chain, set the decision in the chain's own score units, with no labels?

## Decoy store
For each query's visible store, build a decoy store of the same size: decoy episode i
has the same token count as real episode i, its tokens drawn from the pooled tokens of
all visible real episodes by a seeded permutation (seed fixed: 7; one permutation per
store snapshot, deterministic). Decoys carry the real episode's time stamp. Decoy texts
are built from the analysed tokens, so the same analyser output feeds every slot.
The decoy store goes through the same chain (all slots, including S1 dedup) as the real
store, for the same query and `now`.

## Two decision rules, both label-free
- D1 competition (no parameter): answer iff the real top score > the decoy top score
  for the same query.
- D2 quantile: answer iff the real top score > the (1 - a) quantile of decoy top scores
  over all dev queries, with a in {0.05, 0.10}. a is chosen on dev by accuracy (tie: 0.05).
  This is the only choice made on dev, and it uses no gold label except for the choice
  itself.
Pick between D1 and D2 on dev accuracy for B (tie: D1). Report both anyway.

## Chains evaluated
- B: contrast/bm25/none/temporal_kr_week/additive/none/fixed (reproduce dev 0.710,
  test 0.680 with the fixed decision first, or stop and report).
- The panel: every combination in docs/bench/combo2_all.tsv whose S6b is "fixed", with
  S6b replaced by the decoy decision. If one pass over all of them exceeds 60 minutes
  of bench time, take every 5th in table order and record that.
For each panel chain compare test accuracy under fixed, conformal (from the tsv) and
decoy.

## Measures
B: dev/test accuracy, per-kind accuracy, noanswer accuracy, answered fraction, bootstrap
CI, paired CI of decoy - fixed. Panel: mean and median test accuracy per decision rule;
count of chains with test accuracy < 0.30 ("collapse") per rule; per-slot breakdown of
where decoy loses most to fixed.

## Expected effects (pass criteria)
1. B: decoy test accuracy >= 0.660 (fixed is 0.680) with no labelled threshold.
2. Panel: decoy mean test accuracy >= fixed mean - 0.02.
3. Panel: decoy collapse count <= fixed collapse count, and decoy mean > conformal mean + 0.15.
4. Overfitting: |dev - test| for B with decoy at most 0.05.

## Layout
brain/calc/decoy.py, bench/decoy.py (python -m bench.decoy), docs/bench/decoy.md,
docs/bench/decoy_criteria.md, tests/test_calc_decoy.py. Not wired into run.py, the CLI or
the roles. Full pytest passes.
