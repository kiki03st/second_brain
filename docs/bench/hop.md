# Bridge hop rule: one fixed LLM-free rule after baseline B

Criteria: `docs/bench/hop_criteria.md` (committed first, unchanged). Data: `bench/data/combo2/`
unchanged. Code: `brain/calc/hop.py` (pure functions; analyser passed in, no IO, no clock),
`bench/hop.py` (run `python -m bench.hop`, about 40 s, deterministic: two runs give identical
output), `tests/test_calc_hop.py`. Not wired into run.py, the CLI or the roles.

## Verdict

**The rule fails and is rejected** (drop rule: criterion 2 fails).

- B reproduces exactly: dev 0.710 (213/300), test 0.680 (204/300), multihop 0/17 on both splits.
- c: dev 0.690 (207/300) at c = 0.35 against 0.687 (206/300) at c = 0.5, so c = 0.35.
- Multihop stays at 0/17 on dev and on test. R@3 rises from 0.000 to 0.118 (dev) and 0.059 (test);
  MRR the same.
- The rule fires on 55 non-multihop test queries (noanswer 25, paraphrase 10, combined 10,
  temporal 6, recent 3, duplicate 1) and only 3 multihop test queries. Temporal loses 5 correct
  test queries (14 -> 9) and combined 2 (3 -> 1).
- Overall test 0.657 [0.607, 0.713] against B 0.680 [0.630, 0.733]; paired difference B+hop - B
  -0.023, 95% [-0.043, -0.007] on test (dev -0.020 [-0.037, -0.007]): the rule is reliably worse.

| criterion (test) | value | verdict |
|---|---|---|
| 1. multihop >= 8/17 | 0/17 | FAIL |
| 2. fires on <= 10 non-multihop, no kind loses > 1 | 55 fires; temporal loses 5 | FAIL |
| 3. test > 0.680 and paired CI lower bound > 0 | 0.657; -0.043 | FAIL |
| 4. abs(dev - test) <= 0.05 | abs(0.690 - 0.657) = 0.033 | pass |

## Why (diagnostic, 34 multihop queries)

- The hop itself points the right way: B's top is the bridge in 27 of 34 (the bridge is also plain
  BM25's rank 1 in those 27). With the rule forced to fire (coverage test skipped), the gold is
  among the candidates in 23 and first in 22.
- The coverage gate rarely opens on multihop: the bridge shares the query's own words, so of the
  27 queries whose top is the bridge, 23 have r >= 0.35. The rule fires on 8 of the 34. In 5 of
  the 8 (q433, q442, q453, q566, q590) B's top is not the bridge and the gold is not among the
  candidates; in the other 3 (q463, q495, q561) the hop moves the answer to the gold.
- Abstention blocks the rest: the rule keeps B's answer decision, and B abstains on 20 of the 34
  multihop queries (its top score is below the fitted threshold). Every multihop query where the
  rule fired with the gold first (q463, q495, q561) is one where B abstains, so the moved answer
  never counts. The forced hop has the gold first and B answering in 11 of 34; those 11 all have
  r >= 0.57, above both allowed c.
- Off multihop the gate is too loose: low coverage is what noanswer, paraphrase and combined
  queries look like too, and they hold rare nouns that make E non-empty. On temporal queries the
  correct top shares few of the query's words (the calendar words carry the match, likely through
  the calendar arm; not checked query by query), so the rule moves correct answers away (dev
  15 -> 12, test 14 -> 9).

Low coverage and B answering pull in opposite directions: of the 11 multihop queries with
r < 0.35 (either split), B answers none. With abstention kept as B's, as the criteria require, no c
in the allowed pair can make this rule pay on multihop.

## Reading of the criteria (no deviation was needed)

Nothing in the criteria was impossible as written. Choices where the text leaves room:

1. B's top-1 episode t is the episode B answers with: the newest visible member of B's top group
   (combo's group representative).
2. Q is the query's distinct `bm25.tokenize` tokens (the tokens B's BM25 uses). IDF is
   `bm25.idf` over a BM25 index of the visible store's tokens.
3. NNG document frequency is the form's document frequency in that index (visible store). SL
   entities are lowercased, as BM25 lowercases them, so "not in Q" compares like with like.
4. deg(x) counts visible episodes whose entity set holds x; "occurs in 1 to 3 other visible
   episodes" is deg(x) - 1 in [1, 3]. A candidate "contains" an entity of E when its entity set
   holds it.
5. "B score" in the tie-break is B's fused score of the candidate episode.
6. Correctness is combo2's: a returned answer is correct when its S1 group holds a gold id; an
   abstention is correct on a no-answer query. For R@3 / MRR the B+hop ranking is B's group
   ranking with the answered episode's group moved first.
7. A query "fires" when B has a candidate, r < c and E is non-empty, counted whether or not B then
   abstains (the rule runs before the decision).
8. Overall intervals use combo2's `interval` (1000 resamples, seed 7; dev and test each resampled
   at their own size). The paired difference uses combo2's `resamples` with 2000 resamples, seed 7.
9. Diagnostic ranks are plain BM25 (B's S2) over the visible store, 1-based; the gold rank is the
   best-ranked gold id. The bridge id is the only hidden label the bench reads, for the
   diagnostic's bridge rank; it never reaches the rule. Gold rank among candidates "when forced"
   uses `hop(..., force=True)`, which skips the r < c test only.

## Printed output

Exact output of `python -m bench.hop` at this commit.

```
== baseline B: contrast/bm25/none/temporal_kr_week/additive/none/fixed (fixed threshold fitted on pooled dev: 0.4811940809708829)
  dev  0.710 (213/300)  R@3 0.800  MRR 0.771   multihop 0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  test 0.680 (204/300)  R@3 0.796  MRR 0.749   multihop 0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  recorded: dev 0.710 (213/300), test 0.680 (204/300), multihop 0/17 both -> reproduced

== choice of c (dev overall accuracy; a tie keeps 0.5)
  c=0.5: dev 0.687 (206/300)
  c=0.35: dev 0.690 (207/300)
  chosen c = 0.35

== rule fires (queries with a B candidate where r < c and E is not empty), per kind
  kind              dev      test
  exact           0/ 85     0/ 85
  morph           0/ 22     0/ 22
  noanswer       19/ 45    25/ 45
  distractor      0/ 21     0/ 21
  recent          2/ 21     3/ 21
  duplicate       0/ 21     1/ 21
  temporal        3/ 17     6/ 17
  paraphrase     13/ 17    10/ 17
  update          1/ 17     0/ 17
  multihop        5/ 17     3/ 17
  combined       12/ 17    10/ 17
  all dev: 55; non-multihop dev: 50
  all test: 58; non-multihop test: 55

== per kind accuracy, B -> B+hop (combo2's correctness)
  exact       dev 1.000 (85) -> 1.000 (85)   test 0.965 (82) -> 0.965 (82)
  morph       dev 0.955 (21) -> 0.955 (21)   test 1.000 (22) -> 1.000 (22)
  noanswer    dev 0.889 (40) -> 0.889 (40)   test 0.822 (37) -> 0.822 (37)
  distractor  dev 1.000 (21) -> 1.000 (21)   test 1.000 (21) -> 1.000 (21)
  recent      dev 0.190 ( 4) -> 0.190 ( 4)   test 0.048 ( 1) -> 0.048 ( 1)
  duplicate   dev 1.000 (21) -> 1.000 (21)   test 0.952 (20) -> 0.952 (20)
  temporal    dev 0.882 (15) -> 0.706 (12)   test 0.824 (14) -> 0.529 ( 9)
  paraphrase  dev 0.000 ( 0) -> 0.000 ( 0)   test 0.000 ( 0) -> 0.000 ( 0)
  update      dev 0.176 ( 3) -> 0.176 ( 3)   test 0.235 ( 4) -> 0.235 ( 4)
  multihop    dev 0.000 ( 0) -> 0.000 ( 0)   test 0.000 ( 0) -> 0.000 ( 0)
  combined    dev 0.176 ( 3) -> 0.000 ( 0)   test 0.176 ( 3) -> 0.059 ( 1)

== multihop acc@1 / R@3 / MRR
  dev  B     0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  dev  B+hop 0.000 (  0/ 17)  R@3 0.118  MRR 0.118
  test B     0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  test B+hop 0.000 (  0/ 17)  R@3 0.059  MRR 0.059

== overall accuracy (95% bootstrap, 1000 resamples, seed 7)
  B     dev  0.710 (213/300)  R@3 0.800  MRR 0.771  95% [0.657, 0.763]
  B     test 0.680 (204/300)  R@3 0.796  MRR 0.749  95% [0.630, 0.733]
  B+hop dev  0.690 (207/300)  R@3 0.808  MRR 0.762  95% [0.637, 0.743]
  B+hop test 0.657 (197/300)  R@3 0.796  MRR 0.734  95% [0.607, 0.713]

== paired difference B+hop - B (2000 resamples, seed 7)
  dev  -0.020  95% [-0.037, -0.007]
  test -0.023  95% [-0.043, -0.007]

== criteria (test)
  1. multihop test 0/17 >= 8: FAIL
  2. fires on 55 non-multihop test queries (<= 10); largest non-multihop kind loss 5 (<= 1): FAIL
  3. test 0.657 > 0.680 and paired CI lower bound -0.043 > 0: FAIL
  4. |dev - test| = |0.690 - 0.657| = 0.033 <= 0.05: pass
  verdict: rejected (criterion 2, drop rule)

== diagnostic: multihop queries (bridge from the hidden label; ranks 1-based over the visible store by plain BM25; '-' = absent)
  query  split     r fire bridge  gold B top=bridge B answers |E| #cand  gold among cands (forced)
  q408   dev    0.47   no      1   221          yes        no   3     3                          1
  q413   dev    0.40   no      1   183          yes        no   3     2                          1
  q414   dev    0.21   no      1    43          yes        no   0     0                          -
  q419   dev    0.57   no      1   441          yes       yes   0     0                          -
  q424   dev    0.85   no      1   220          yes       yes   2     1                          1
  q433   dev    0.00  yes      5   243           no        no   2     3                          -
  q435   dev    0.59   no      1   387          yes       yes   1     1                          1
  q442   dev    0.18  yes      2    16           no        no   3     2                          -
  q448   dev    0.57   no      1   196          yes       yes   2     2                          1
  q453   dev    0.23  yes      2    44           no        no   1     1                          -
  q456   dev    1.00   no      1   102          yes       yes   1     1                          1
  q458   dev    0.57   no      1    86          yes       yes   2     3                          1
  q461   dev    0.53   no      1   351          yes       yes   2     2                          2
  q462   dev    0.40   no      1   229          yes        no   1     1                          1
  q463   dev    0.27  yes      1   209          yes        no   1     1                          1
  q469   dev    0.48   no      1   243          yes        no   2     3                          1
  q495   dev    0.21  yes      1   100          yes        no   2     3                          1
  q510   test   0.62   no      1   274          yes       yes   1     1                          1
  q513   test   0.51   no      1   147          yes        no   1     1                          1
  q527   test   0.59   no      1   367          yes       yes   1     1                          1
  q528   test   0.56   no      1   326          yes        no   3     2                          1
  q530   test   0.49   no      1   147          yes        no   1     1                          1
  q532   test   0.36   no      1    17          yes        no   1     1                          1
  q549   test   0.23   no      3   457           no        no   0     0                          -
  q555   test   0.83   no      1   231          yes       yes   1     1                          1
  q560   test   0.39   no      1   417          yes        no   0     0                          -
  q561   test   0.25  yes      1   188          yes        no   1     1                          1
  q562   test   0.59   no      1   329          yes       yes   2     1                          1
  q565   test   0.63   no      1   386          yes       yes   0     0                          -
  q566   test   0.22  yes      2   212           no        no   1     2                          -
  q572   test   0.62   no      1   288          yes       yes   1     1                          1
  q578   test   0.61   no      1   374          yes       yes   1     1                          1
  q588   test   0.23   no      7   409           no        no   0     0                          -
  q590   test   0.12  yes      3   409           no        no   3     2                          -
  summary over 34: bridge BM25 rank 1 in 27; B's top is the bridge in 27; rule fires (c=0.35) in 8; E empty in 6; forced, gold among candidates in 23, first in 22; B answers (top score >= threshold) in 14; forced gold first and B answers in 11
```
