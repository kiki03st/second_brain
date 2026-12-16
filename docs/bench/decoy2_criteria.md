# Decoy decision, second run: find why it collapsed, then fix the decoy (criteria)

Fixed before any code. The first commit on the branch holds only this file (as
docs/bench/decoy2_criteria.md). Data reused unchanged: bench/data/combo2/* and, as the other
corpus, bench/data/combo/combo.json (240 episodes; no text shared with combo2). Branch base:
claude/calc-decoy (head 5927df1); reuse brain/calc/decoy.py and bench/decoy.py.

## Background (run 1, measured)
On B the decoy rule D2 matched the fixed threshold (test 0.690 vs 0.680). Over the 1700
fixed-decision chains it collapsed (mean test 0.209, 1635 chains below 0.30, answered
fraction 0.111). Worst chains were bigram + temporal arm + additive + recency. Run 1 decoys
draw tokens from the same store and carry the real episodes' time stamps (and important
flags).

## Step 1: diagnosis (before any variant; reported, not a pass criterion)
Two hypotheses, each with a test on the run-1 decoys:
- H-lex (query words leak into decoys): over all test queries of the panel, share of
  queries where the decoy top-1 episode contains at least one query token; and, per slot
  option of S2, the mean of (decoy top - real top) / real top.
- H-time (time stamps and flags leak through time-dependent slots): the same mean ratio
  split by S4 option and S6a option; and the same ratio recomputed on B and on the 10 worst
  chains with the decoys' time stamps and flags permuted among decoys (seed 7).
Commit the diagnosis results in docs/bench/decoy2.md before the variant run commit.

## Step 2: variants (all built the same way for every chain; seed 7)
- V0: run-1 decoys (reproduce run 1: B D2 test 0.690, panel D2 mean 0.209).
- VT: run-1 decoy tokens, but time stamps and important flags permuted among the decoys of
  the snapshot.
- VC: other-corpus decoys. Decoy i is a combo1 episode text (analysed by the same
  analyser), chosen by a seeded permutation of the 240 combo1 episodes, cycling the
  permutation when the store holds more than 240; time stamps and flags permuted among
  decoys as in VT.
- VQ: run-1 decoy tokens with every token of the current query removed from the pool
  before drawing and replaced by a uniform draw from the remaining pool (per query; time
  stamps as in VT). If a full panel pass with VQ exceeds 60 minutes, run VQ on B and on
  every 10th panel chain in table order and record that.
Decision rules as in run 1: D1 (no parameter: real top > decoy top) and D2 (a in
{0.05, 0.10}, chosen per chain on dev; tie 0.05).

## Choice
The variant is chosen once, by panel mean dev accuracy under D2 (tie: the earlier in the
order VT, VC, VQ). V0 is not a candidate. Report every variant anyway.

## Measures
For each variant and rule: B dev/test accuracy, answered fraction, noanswer accuracy, paired
CI vs fixed; panel mean/median test accuracy, collapse count (< 0.30), answered fraction,
per-slot breakdown; |dev - test|.

## Expected effects (pass criteria, chosen variant, D2 unless D1 is better on panel dev)
1. B: test accuracy >= 0.660.
2. Panel: mean test accuracy >= fixed mean - 0.02 (fixed mean 0.426).
3. Panel: collapse count <= fixed's 520, and mean > conformal mean 0.208 + 0.15.
4. B: |dev - test| <= 0.05.
Also report, as a separate label-free result, the same four numbers for D1.

## Layout
brain/calc/decoy2.py (variant builders, pure), bench/decoy2.py (python -m bench.decoy2),
docs/bench/decoy2.md, docs/bench/decoy2_criteria.md, tests/test_calc_decoy2.py. Not wired
into run.py, the CLI or the roles. Full pytest passes.
