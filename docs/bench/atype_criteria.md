# Answer-type hop criteria (idea 5)

Fixed before any code. The first commit on the branch holds only this file (as
docs/bench/atype_criteria.md). Data is reused unchanged from claude/calc-combo2
(bench/data/combo2/*). Branch base: claude/calc-hop (reuse brain/calc/hop.py).

## Question
The hop experiment showed that a forced hop from B's top-1 puts the gold first in 22 of
34 multihop queries, but its coverage gate opened on the wrong queries. Can a gate that
asks "does the top-1 contain the kind of answer the question asks for?" open on multihop
queries and stay shut on the others?

## Baseline B
Same as hop: contrast/bm25/none/temporal_kr_week/additive/none/fixed, fixed threshold
fitted on pooled dev as combo2 does. Must reproduce dev 0.710 (213/300), test 0.680
(204/300), multihop 0/17 on both splits, or stop and report.

## The rule (pure function, after B ranks)
1. Question type, from Korean interrogatives only (general grammar, not read off the data):
   - quantity: 얼마, 몇
   - time: 언제, 며칠
   - person: 누구, 누가, 누구랑, 누구와
   - place: 어디
   Any other question has no type and the rule never fires on it.
2. An episode holds the type when, by its Kiwi tags:
   - quantity: a token tagged SN (a number), or a Korean numeral word (일, 이, 삼, ... 십, 백, 천, 만)
     directly followed by a counter or a unit noun (NNB or NNG).
   - time: a token tagged SN directly followed by 일, 월, 시 or 년, or a weekday noun
     (월요일 ... 일요일), or a relative day word (어제, 오늘, 그저께, 내일).
   - person: a token tagged NNP that is not in the query.
   - place: a token tagged NNP that is not in the query, followed by a locative particle
     (JKB 에 / 에서).
   Write each detector once, from these definitions, before looking at test queries.
3. Fire when the question has a type, t (the episode B answers with) does not hold it, and
   at least one hop candidate holds it. Hop candidates and their scores are exactly
   hop.py's (bridge entities E of t, candidates sharing E, sum of 1/deg), restricted to
   candidates that hold the type. No coverage gate.
4. When it fires, answer with the best such candidate. The answer/abstain decision still
   uses B's original top score and B's threshold.
No parameter is tuned. Nothing is chosen on dev.

## Measures (dev and test separately)
Firing count per kind (all 11 kinds); how many questions get each type per kind;
per-kind accuracy B vs B+atype; multihop acc@1 / R@3 / MRR; overall accuracy with
combo2's bootstrap CI; paired bootstrap CI of B+atype - B (2000 resamples, seed 7).
Diagnostic: for the 34 multihop queries, the question type, whether t holds it, whether
the gold holds it, whether the rule fires, and whether B answers (top >= threshold).
Report separately how many multihop queries are lost only because B abstains.

## Expected effects (pass criteria, on test)
1. Multihop: at least 4 of 17 correct (baseline 0).
2. Collateral: fires on at most 10 non-multihop test queries, and no non-multihop kind
   loses more than 1 correct query.
3. Overall: test accuracy above 0.680, and the paired-difference CI lower bound > 0.
4. Overfitting: |dev overall - test overall| for B+atype at most 0.05.
Drop rule: if criterion 2 fails, the rule is rejected regardless of the others.

## Layout
brain/calc/atype.py, bench/atype.py (python -m bench.atype), docs/bench/atype.md,
docs/bench/atype_criteria.md, tests/test_calc_atype.py. Not wired into run.py, the CLI or
the roles. Full pytest passes.
