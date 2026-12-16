# Hop criteria (feed item 82, surviving form)

Fixed before any code. The first commit on the branch holds only this file (as
docs/bench/hop_criteria.md). Data is reused unchanged from claude/calc-combo2
(bench/data/combo2/*, commit 40b558f).

## Question
Can one fixed, LLM-free rule move the answer from the bridge episode to the gold
episode on multihop queries, without hurting the other query kinds?

## Baseline B
The best single combination of combo2:
contrast/bm25/none/temporal_kr_week/additive/none/fixed, with its fixed threshold fitted
on dev exactly as combo2 fits it. Recorded values: dev 0.710, test 0.680 (204/300),
multihop 0/17 dev and 0/17 test. The bench reruns B first and must reproduce these
numbers exactly. If it does not, stop and report.

## The rule (pure function, applied after B ranks and before nothing else)
Inputs: the query, B's ranked groups, the visible store at `now`, the Kiwi analyser.
1. Let t be B's top-1 episode. Let Q be the query's content morphemes (the same Kiwi
   tokens B's BM25 uses). Coverage r = sum of IDF(m) over m in Q that occur in t,
   divided by sum of IDF(m) over all m in Q. IDF is BM25's IDF over the visible store.
2. Entities of an episode: Kiwi morphemes tagged NNP or SL, plus NNG whose document
   frequency in the visible store is at most 3. Bridge entities E = entities of t that
   are not in Q and occur in 1 to 3 other visible episodes.
3. Fire when r < c and E is not empty. Candidates = visible episodes other than t that
   contain at least one entity of E.
4. Candidate score = sum over shared entities x (entities of the candidate that are also
   entities of t and not in Q) of 1/deg(x), deg(x) = number of visible episodes holding x.
   Ties: higher B score, then smaller episode id.
5. When it fires, the answer is the best candidate in place of t. The answer decision
   (answer or abstain) still uses B's original top score and B's fitted threshold, so
   abstention is unchanged by the rule.
Quoted strings are not a feature. No word lists written from the data.

Parameter c is fixed a priori at 0.5. Exactly one alternative, c = 0.35, may be checked
on dev. Choose by dev overall accuracy; a tie keeps 0.5. Nothing else is tuned.

## Measures (dev and test, separately)
- How often the rule fires, per query kind (all 11 kinds).
- Per kind accuracy, B vs B+hop, using combo2's correctness definition.
- Multihop acc@1, R@3 and MRR, B vs B+hop.
- Overall accuracy with bootstrap 95% CI (combo2's method), and a paired bootstrap 95%
  CI of the difference B+hop minus B (2000 resamples, fixed seed).
- Diagnostic (reported, not a pass criterion): for all 34 multihop queries, the bridge's
  BM25 rank, the gold's BM25 rank, and the gold's rank among candidates when the rule
  is forced to fire.

## Expected effects (pass criteria, on test)
1. Multihop: at least 8 of 17 correct (baseline 0).
2. Collateral: the rule fires on at most 10 non-multihop test queries, and no
   non-multihop kind loses more than 1 correct query.
3. Overall: test accuracy above 0.680, and the paired-difference CI lower bound > 0.
4. Overfitting: |dev overall - test overall| for B+hop at most 0.05.
Drop rule: if criterion 2 fails, the rule is rejected regardless of the others.

## Layout
brain/calc/hop.py (pure functions), bench/hop.py (run as python -m bench.hop),
docs/bench/hop.md (results, every number from the bench output), docs/bench/hop_criteria.md,
tests/test_calc_hop.py. Not wired into run.py, the CLI or the roles. Full pytest passes.
