# Decoy memories for the answer/abstain decision

Criteria: `docs/bench/decoy_criteria.md` (fixed before any code, first commit on the branch, not
edited since). Data and evaluation: the second combination run unchanged (`bench/data/combo2/`,
`bench.combo2.Bench2`, its pooled dev fit for the fixed threshold, its bootstrap of 1000 resamples
with seed 7). Code: `brain/calc/decoy.py` (decoy store, D1, D2; pure), `bench/decoy.py`
(benchmark), `tests/test_calc_decoy.py`. Not wired into `run.py`, the CLI or the roles.

Run: `python -m bench.decoy` (11.6 minutes on this machine: 676 s in all, of which the decoy
chain for B 216 s, mostly building decoy stores, and the whole 1700-chain panel 434 s). Every
number below is copied from that run's output, printed in full at the end.

## Verdict

The idea does not hold beyond B. On B the decoy decision matches the labelled threshold: D2
(a = 0.10, chosen on dev) scores dev 0.707, test 0.690 against the fixed threshold's 0.710 / 0.680
(paired test D2 - fixed +0.010, 95% [+0.000, +0.020]). Over the panel of all 1700 chains with a
fixed threshold it collapses as conformal did: mean test 0.209 (conformal 0.208, fixed 0.426),
1635 chains under 0.30 (conformal 1645, fixed 520), answered fraction 0.111 (fixed 0.847).
D1 (no parameter) does better on the panel (mean 0.301, 979 collapses) but still far below fixed,
and worse than fixed on B (test 0.650).

| criterion | reading | verdict |
|---|---|---|
| 1. B decoy test >= 0.660 | D2 test 0.690 | pass |
| 2. panel decoy mean >= fixed mean - 0.02 | 0.209 vs 0.426 - 0.02 = 0.406 | FAIL |
| 3. decoy collapse <= fixed collapse, decoy mean > conformal mean + 0.15 | 1635 vs 520; 0.209 vs 0.208 + 0.15 = 0.358 | FAIL |
| 4. B decoy \|dev - test\| <= 0.05 | \|0.707 - 0.690\| = 0.017 | pass |

## Key readings

- **B reproduction** (fixed, pooled dev fit): contrast/bm25/none/temporal_kr_week/additive/none/fixed
  dev 0.710 (213/300), test 0.680 (204/300): reproduced exactly before anything else.
- **D1 vs D2 on B dev**: D1 0.647, D2 0.707 (a = 0.05 gives 0.193, a = 0.10 gives 0.707; a = 0.10
  chosen) -> D2. Thresholds: fixed (labelled) 0.4812; D2 a = 0.05 0.5653, a = 0.10 0.4737.
- **B under D2**: dev 0.707, test 0.690, test 95% [0.637, 0.740]; answered dev 0.687 / test
  0.700 (fixed 0.683 / 0.680); no-answer accuracy dev 0.867 (39/45), test 0.822 (37/45) (fixed
  0.889 / 0.822). Per tier test T1 0.990, T2 0.790, T3 0.290 (fixed 0.970, 0.780, 0.290).
- **B under D1**: dev 0.647, test 0.650 [0.593, 0.707]; answers more (test 0.797) and gets
  no-answer queries wrong (test 25/45); paired test D1 - fixed -0.030 [-0.070, +0.010].
- **Per kind on B (D2 | fixed, test)**: the only differences are T1 exact 0.988 | 0.965, T2
  duplicate 1.000 | 0.952 and, on dev, T3 noanswer 0.600 | 0.667; all other kinds are equal.
- **Panel** (1700 of 1700, one pass 434 s, under the 60-minute limit, so no thinning; the fixed
  accuracy recomputed here equals the tsv for all 1700): mean / median test accuracy fixed
  0.426 / 0.417, conformal 0.208 / 0.200, D1 0.301 / 0.267, D2 0.209 / 0.197; collapse (< 0.30)
  fixed 520, conformal 1645, D1 979, D2 1635. D2 picks a = 0.10 on 1280 chains, 0.05 on 420.
  Per chain against fixed: D2 better 60, worse 1635, equal 5; D1 better 10, worse 1680, equal 10.
- **Per slot** (D2 - fixed, mean test): largest losses with S6a rerank -0.325, recency -0.287,
  none -0.259 and S5 additive -0.259; smallest with S6a memscore -0.090, actr -0.121 and S5 rrf60
  -0.152 (where fixed itself is low: 0.296, 0.295, 0.332). S1 barely matters (-0.216 to -0.218).
  The ten worst chains are bigram + temporal arm + additive + recency chains whose fixed threshold
  scores 0.667-0.693 and which, under D2, answer 6-11% of test queries instead of 99-100%.

Reading (not tested further): the decoys are built from the visible store's own tokens, so a
query's words are in the decoy store too, and on most chains the decoy top is as high as the real
top; with bigram scoring the decoy texts (content morphemes only, no particles) also score higher
per character. The decoy distribution therefore sits above most real tops and both rules abstain
too often. B works because BM25 + additive (mem0's logistic) keeps real tops of answerable
queries above shuffled-token tops.

## Design choices and deviations

- **Snapshot and seed.** One decoy store per distinct `now` (101 snapshots), each from a fresh
  `numpy.random.default_rng(7)` permutation of the pooled tokens, so a snapshot does not depend
  on the order in which snapshots are built (the criteria say "seed fixed: 7; one permutation per
  store snapshot").
- **Tokens and texts.** The pooled tokens are the store's analysed tokens (`bm25.tokenize`: content
  morphemes plus identifiers). A decoy's store tokens are its drawn tokens (so its token count is
  exactly the real episode's; BM25, PPR and the router features read these); its text is the
  tokens joined by spaces, which the text-reading slots (2-gram Jaccard, S1 rules, entity arm)
  analyse with the same analyser.
- **Importance flag carried** (deviation: the criteria name only the time stamp). Decoy i carries
  real episode i's `important` flag as well as its run, so the S6a re-scorers that read importance
  treat decoys and real episodes alike.
- **Ids.** Decoy ids are `decoy:` + the real id (same ingest order).
- **D2 quantile.** The lower empirical quantile (smallest value with at least 1 - a of the dev decoy
  tops at or below it); answer iff the real top is strictly above it. A query without a real
  candidate never answers under either rule.
- **D2 on the panel.** a is chosen per chain on that chain's dev accuracy (the rule as defined);
  the D1/D2 choice is made once, on B. Both rules are reported for the panel.
- **Conformal** test accuracy comes from `docs/bench/combo2_all.tsv` (column
  `pooled_all_test_acc` of the same chain with S6b conformal), as the criteria say.
- Determinism: a second run (panel thinned to every 100th chain) printed the same B section
  line for line.

## Printed output

Exact output of `python -m bench.decoy` at this commit (timings depend on the machine).

```
data: 480 episodes, 600 queries; decoy seed 7; D2 a in (0.05, 0.1)

== B reproduction with the fixed decision (pooled dev fit): contrast/bm25/none/temporal_kr_week/additive/none/fixed
  dev 0.710 (213/300)  R@3 0.800  MRR 0.771   test 0.680 (204/300)  R@3 0.796  MRR 0.749   expected dev 0.710, test 0.680 (204/300): reproduced

== B: decoy decisions (decoy chain scored in 215.5 s)
  fixed threshold (labelled, pooled dev fit) 0.4812; D2 thresholds: a=0.05 0.5653, a=0.10 0.4737; D2 chooses a=0.10 on dev
  fixed    dev 0.710   test 0.680
  d1       dev 0.647   test 0.650
  d2@0.05  dev 0.193   test 0.197
  d2@0.10  dev 0.707   test 0.690
  choice on B dev accuracy (tie: D1): D1 0.647 vs D2 (a=0.10) 0.707 -> D2

== B in full: fixed vs D1 vs D2 (chosen: D2)
  fixed:
   T1  dev 1.000 (100/100)  R@3 1.000  MRR 1.000   test 0.970 ( 97/100)  R@3 1.000  MRR 1.000
   T2  dev 0.820 ( 82/100)  R@3 0.882  MRR 0.872   test 0.780 ( 78/100)  R@3 0.859  MRR 0.860
   T3  dev 0.310 ( 31/100)  R@3 0.518  MRR 0.442   test 0.290 ( 29/100)  R@3 0.529  MRR 0.387
   all dev 0.710 (213/300)  R@3 0.800  MRR 0.771   test 0.680 (204/300)  R@3 0.796  MRR 0.749
   dev: answered 0.683, noanswer acc 0.889 (40/45); test: answered 0.680, noanswer acc 0.822 (37/45)
   test 95% bootstrap [0.630, 0.733]; |dev - test| 0.030
  d1:
   T1  dev 0.930 ( 93/100)  R@3 1.000  MRR 1.000   test 0.930 ( 93/100)  R@3 1.000  MRR 1.000
   T2  dev 0.760 ( 76/100)  R@3 0.882  MRR 0.872   test 0.730 ( 73/100)  R@3 0.859  MRR 0.860
   T3  dev 0.250 ( 25/100)  R@3 0.518  MRR 0.442   test 0.290 ( 29/100)  R@3 0.529  MRR 0.387
   all dev 0.647 (194/300)  R@3 0.800  MRR 0.771   test 0.650 (195/300)  R@3 0.796  MRR 0.749
   dev: answered 0.830, noanswer acc 0.444 (20/45); test: answered 0.797, noanswer acc 0.556 (25/45)
   test 95% bootstrap [0.593, 0.707]; |dev - test| 0.003
  d2:
   T1  dev 1.000 (100/100)  R@3 1.000  MRR 1.000   test 0.990 ( 99/100)  R@3 1.000  MRR 1.000
   T2  dev 0.820 ( 82/100)  R@3 0.882  MRR 0.872   test 0.790 ( 79/100)  R@3 0.859  MRR 0.860
   T3  dev 0.300 ( 30/100)  R@3 0.518  MRR 0.442   test 0.290 ( 29/100)  R@3 0.529  MRR 0.387
   all dev 0.707 (212/300)  R@3 0.800  MRR 0.771   test 0.690 (207/300)  R@3 0.796  MRR 0.749
   dev: answered 0.687, noanswer acc 0.867 (39/45); test: answered 0.700, noanswer acc 0.822 (37/45)
   test 95% bootstrap [0.637, 0.740]; |dev - test| 0.017
  paired test d1 - fixed: -0.030 95% [-0.070, +0.010]
  paired test d2 - fixed: +0.010 95% [+0.000, +0.020]
  per kind (D2 | fixed), acc@1:
   T1 exact       dev 1.000 (85/85) | 1.000   test 0.988 (84/85) | 0.965
   T1 noanswer    dev 1.000 (15/15) | 1.000   test 1.000 (15/15) | 1.000
   T2 distractor  dev 1.000 (21/21) | 1.000   test 1.000 (21/21) | 1.000
   T2 duplicate   dev 1.000 (21/21) | 1.000   test 1.000 (21/21) | 0.952
   T2 morph       dev 0.955 (21/22) | 0.955   test 1.000 (22/22) | 1.000
   T2 noanswer    dev 1.000 (15/15) | 1.000   test 0.933 (14/15) | 0.933
   T2 recent      dev 0.190 ( 4/21) | 0.190   test 0.048 ( 1/21) | 0.048
   T3 combined    dev 0.176 ( 3/17) | 0.176   test 0.176 ( 3/17) | 0.176
   T3 multihop    dev 0.000 ( 0/17) | 0.000   test 0.000 ( 0/17) | 0.000
   T3 noanswer    dev 0.600 ( 9/15) | 0.667   test 0.533 ( 8/15) | 0.533
   T3 paraphrase  dev 0.000 ( 0/17) | 0.000   test 0.000 ( 0/17) | 0.000
   T3 temporal    dev 0.882 (15/17) | 0.882   test 0.824 (14/17) | 0.824
   T3 update      dev 0.176 ( 3/17) | 0.176   test 0.235 ( 4/17) | 0.235

== panel: 1700 of 1700 combinations with S6b fixed in docs/bench/combo2_all.tsv (all)
  panel pass: 434.3 s (within the 3600 s limit)
  fixed test acc recomputed vs the tsv: 1700 equal, 0 differ
  test acc@1 over the panel:   mean    median  min     max     collapse (< 0.30)
   fixed      0.426   0.417   0.150   0.693   520
   conformal  0.208   0.200   0.137   0.677   1645
   d1         0.301   0.267   0.123   0.650   979
   d2         0.209   0.197   0.130   0.690   1635
   d1 dev mean 0.317; mean |dev - test| 0.022; mean answered fraction test 0.458 (fixed 0.847)
   d2 dev mean 0.214; mean |dev - test| 0.011; mean answered fraction test 0.111 (fixed 0.847)
   D2 a chosen per chain on dev: a=0.05 420, a=0.10 1280
   d1 vs fixed per chain (test): better 10, worse 1680, equal 10
   d2 vs fixed per chain (test): better 60, worse 1635, equal 5

  per-slot breakdown, chosen rule D2: mean test (decoy - fixed) per option, worst first
   s6a rerank           n=340  decoy 0.206  fixed 0.531  diff -0.325
   s6a recency          n=340  decoy 0.200  fixed 0.488  diff -0.287
   s6a none             n=340  decoy 0.260  fixed 0.519  diff -0.259
   s5  additive         n=550  decoy 0.244  fixed 0.503  diff -0.259
   s3  none             n=500  decoy 0.213  fixed 0.470  diff -0.256
   s5  None             n=50   decoy 0.277  fixed 0.524  diff -0.247
   s5  rrf1             n=550  decoy 0.198  fixed 0.434  diff -0.236
   s4  temporal_kr_week n=450  decoy 0.210  fixed 0.437  diff -0.227
   s2  bigram           n=850  decoy 0.199  fixed 0.423  diff -0.223
   s4  temporal_kr      n=450  decoy 0.212  fixed 0.434  diff -0.222
   s1  contrast         n=340  decoy 0.211  fixed 0.428  diff -0.218
   s1  minhash          n=340  decoy 0.209  fixed 0.426  diff -0.217
   s1  jaccard          n=340  decoy 0.209  fixed 0.425  diff -0.216
   s1  hash             n=340  decoy 0.209  fixed 0.425  diff -0.216
   s1  none             n=340  decoy 0.209  fixed 0.425  diff -0.216
   s3  ppr              n=600  decoy 0.209  fixed 0.423  diff -0.214
   s4  temporal         n=450  decoy 0.202  fixed 0.413  diff -0.211
   s2  bm25             n=850  decoy 0.219  fixed 0.429  diff -0.210
   s4  none             n=350  decoy 0.213  fixed 0.416  diff -0.203
   s3  entity           n=600  decoy 0.207  fixed 0.392  diff -0.185
   s5  rrf60            n=550  decoy 0.180  fixed 0.332  diff -0.152
   s6a actr             n=340  decoy 0.174  fixed 0.295  diff -0.121
   s6a memscore         n=340  decoy 0.206  fixed 0.296  diff -0.090
  ten chains where D2 loses most to fixed (test):
   contrast/bigram/none/temporal_kr_week/additive/recency/fixed fixed 0.677  d2 0.190  conformal 0.230  answered 0.067 vs 0.990
   hash/bigram/none/temporal_kr_week/additive/recency/fixed fixed 0.677  d2 0.190  conformal 0.230  answered 0.067 vs 0.990
   jaccard/bigram/none/temporal_kr_week/additive/recency/fixed fixed 0.677  d2 0.190  conformal 0.230  answered 0.067 vs 0.990
   minhash/bigram/none/temporal_kr_week/additive/recency/fixed fixed 0.677  d2 0.190  conformal 0.230  answered 0.067 vs 0.990
   none/bigram/none/temporal_kr_week/additive/recency/fixed fixed 0.677  d2 0.190  conformal 0.230  answered 0.067 vs 0.990
   contrast/bigram/ppr/temporal_kr_week/additive/recency/fixed fixed 0.693  d2 0.220  conformal 0.233  answered 0.103 vs 1.000
   jaccard/bigram/ppr/temporal_kr_week/additive/recency/fixed fixed 0.693  d2 0.220  conformal 0.230  answered 0.103 vs 1.000
   contrast/bigram/ppr/temporal_kr/additive/recency/fixed fixed 0.690  d2 0.217  conformal 0.233  answered 0.107 vs 1.000
   jaccard/bigram/ppr/temporal_kr/additive/recency/fixed fixed 0.690  d2 0.217  conformal 0.230  answered 0.107 vs 1.000
   contrast/bigram/none/temporal_kr/additive/recency/fixed fixed 0.667  d2 0.197  conformal 0.237  answered 0.060 vs 0.990

== pre-registered criteria (chosen rule D2)
  1. B decoy test 0.690 >= 0.660: pass
  2. panel decoy mean 0.209 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel decoy collapse 1635 <= fixed collapse 520 and decoy mean 0.209 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B decoy |dev - test| = |0.707 - 0.690| = 0.017 <= 0.05: pass

total 675.9 s
```
