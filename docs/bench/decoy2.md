# Decoy decision, second run: why it collapsed, and fixed decoy variants

Criteria: `docs/bench/decoy2_criteria.md` (fixed before any code, first commit on the branch, not
edited since). Data and evaluation: the second combination run unchanged (`bench/data/combo2/`,
`bench.combo2.Bench2`, pooled dev fit for the fixed threshold, 1000 bootstrap resamples with seed
7) and, as the other corpus, `bench/data/combo/combo.json`. Code: `brain/calc/decoy2.py` (variant
builders, pure), `bench/decoy2.py` (benchmark, reuses `bench/decoy.py`), `tests/test_calc_decoy2.py`.
Not wired into `run.py`, the CLI or the roles.

Run: `python -m bench.decoy2 --step 1` (diagnosis only) and `python -m bench.decoy2` (diagnosis,
then the variants; 24 minutes on this machine). Every number below is copied from those runs'
output.

## Verdict

No variant holds across chains. The diagnosis points at the decoys' lexical content (H-lex), not
their time stamps (H-time), and the variants agree: permuting stamps (VT) changes nothing, other-
corpus decoys (VC) help D1 a little, and taking the query's words out of the decoys (VQ) helps
most. VQ is chosen (panel mean dev under D2: VT 0.2130, VC 0.2118, VQ 0.3510) and judged under D1,
which beats D2 on its panel dev (0.3953 vs 0.3510). VQ D1 reaches panel mean test 0.379 with 562
collapses (run 1's D2: 0.209 / 1635; fixed 0.426 / 520), but loses B (test 0.603 vs fixed 0.680):
with no query word in the decoys, the decoys rarely compete, so the rule answers nearly everything
(B answered 0.960 on test, no-answer accuracy 5/45) and the failure moves from abstaining too
often to answering too often.

| criterion (VQ, D1) | reading | verdict |
|---|---|---|
| 1. B test >= 0.660 | 0.603 | FAIL |
| 2. panel mean >= fixed mean - 0.02 | 0.379 vs 0.426 - 0.02 = 0.406 | FAIL |
| 3. collapse <= fixed's, mean > conformal mean + 0.15 | 562 vs 520; 0.379 vs 0.208 + 0.15 = 0.358 | FAIL (second half passes) |
| 4. B \|dev - test\| <= 0.05 | \|0.620 - 0.603\| = 0.017 | pass |

Label-free result (D1 of the chosen variant): since the checks already use D1, the four numbers are
the same: B test 0.603, panel mean 0.379, collapse 562, B |dev - test| 0.017.
VQ under D2 fails the same three (B test 0.593, panel mean 0.341, 958 collapses; |dev - test|
0.037 passes), and so does every other variant and rule (all printed below); the only B passes are
V0 and VT under D2 (0.690), which collapse on the panel (0.209 / 0.208).

## Step 1: diagnosis (committed before the variant run)

`python -m bench.decoy2 --step 1`: 672 s. It first reproduces run 1: B with the fixed decision
(dev 0.710, test 0.680), V0 on B (D2 a = 0.10, dev 0.707, test 0.690; D1 dev 0.647, test 0.650)
and V0 over all 1700 panel chains (D2 mean test 0.209, 1635 collapses, answered 0.111; D1 mean
0.301, 979 collapses; fixed 0.426 / 520; conformal 0.208 / 1645; fixed recomputed equals the tsv
for all 1700). Run 1 is reproduced exactly.

### H-lex: query words leak into the decoys - supported

- Over all 510000 chain-queries (1700 chains x 300 test queries) the decoy top-1 episode holds at
  least one query token in **0.844** of them (430352; 0.857 of the 502000 with a decoy candidate).
  The decoy store is the visible store's own tokens reshuffled, so the query's words are spread
  over the decoys, and the decoy that wins is almost always one that holds a query word.
- Ratio (decoy top - real top) / real top, over the 456383 chain-queries where it is defined:
  median **+0.000**, decoy top >= real top in **0.529**, exactly equal in 0.114. Per S2 option:
  bigram median +0.000, share >= 0.523 (equal 0.128); bm25 median +0.000, share >= 0.534 (equal
  0.100). Both lexical scorers are hit alike: in half the chain-queries the reshuffled store scores
  as high as the real store.
- The means are not usable (all +1.334, additive +4.015, actr +10.369): a few real tops near 0 blow
  the ratio up. Medians and shares are the readings.

### H-time: time stamps and flags leak through time-dependent slots - not supported

- Per S4 option the ratio does not move with the temporal arm: median +0.000 for all four options;
  share decoy >= real none 0.510, temporal 0.534, temporal_kr 0.533, temporal_kr_week 0.533.
- Per S6a option (the time- and flag-reading re-scorers): share decoy >= real actr 0.393, memscore
  0.581, none 0.611, recency 0.513, rerank 0.490; medians -0.388, +0.019, +0.000, +0.000, -0.002.
  The re-scorers that read stamps (actr, recency) do not raise the decoys above the no-rescoring
  case.
- Permuting the decoys' stamps and flags among the decoys (VT) barely changes anything. On B the
  per-chain ratio goes from mean -0.380 / median -0.495 to -0.386 / -0.495 (D2 test 0.690 both).
  On the ten worst chains (bigram + temporal arm + additive + recency) the mean is +0.139 to
  +0.150 under V0 and +0.141 to +0.144 under VT, the median +0.028 to +0.029 under V0 and +0.000
  to +0.008 under VT, and D2 test goes from 0.190-0.220 to 0.197-0.227 (fixed 0.667-0.693).

### Further readings (beyond the criteria)

- Ties. The share of exact ties (decoy top = real top) is 0.460 without re-scoring (S6a none) and
  0.134 / 0.122 under rank fusion (rrf1 / rrf60), against 0.015-0.021 under the re-scorers.
  Untested reading: rank fusion scores only ranks, and without re-scoring the top score can sit at
  a ceiling value, so a decoy top reaches exactly the real top; D1 answers only on a strict win.
- Definition used: the decoy top-1 episode is the episode the chain would return from the top
  decoy group (its newest member, as the real answer is defined); query tokens are
  `bm25.tokenize` of the query, decoy tokens the decoy's store tokens.
- S5 split of the ratio (added to the criteria's S2/S4/S6a splits): share decoy >= real None
  0.454, additive 0.525, rrf1 0.530, rrf60 0.537.
- Reading: the collapse is lexical, not temporal. The decoys contain the query's words, so on most
  chains their top is at or above the real top. Stamp leakage is at most a second-order effect
  (VT moves the worst chains by under 0.01). VQ, which takes the query's words out of the decoys,
  addresses H-lex directly; VT addresses only H-time.

### Printed output (step 1)

Exact output of `python -m bench.decoy2 --step 1` at commit 73f5627 (timings depend on the machine;
later commits change only step 2's printing, and the full run below repeats these lines).

```
data: 480 episodes, 600 queries; decoy seed 7; D2 a in (0.05, 0.1)

== B with the fixed decision (pooled dev fit): contrast/bm25/none/temporal_kr_week/additive/none/fixed
  dev 0.710 (213/300)  R@3 0.800  MRR 0.771   test 0.680 (204/300)  R@3 0.796  MRR 0.749: reproduced

== V0 (run-1 decoys) on B
  V0 on B: D2 thresholds a=0.05 0.5653, a=0.10 0.4737; a chosen on dev 0.10; fixed threshold 0.4812
   fixed    dev 0.710 answered 0.683 noanswer 0.889 (40/45)  test 0.680 answered 0.680 noanswer 0.822 (37/45)  test 95% [0.630, 0.733]  |dev - test| 0.030
   d1       dev 0.647 answered 0.830 noanswer 0.444 (20/45)  test 0.650 answered 0.797 noanswer 0.556 (25/45)  test 95% [0.593, 0.707]  |dev - test| 0.003  paired - fixed -0.030 [-0.070, +0.010]
   d2       dev 0.707 answered 0.687 noanswer 0.867 (39/45)  test 0.690 answered 0.700 noanswer 0.822 (37/45)  test 95% [0.637, 0.740]  |dev - test| 0.017  paired - fixed +0.010 [+0.000, +0.020]
   d2@0.05  dev 0.193 answered 0.073 noanswer 0.956 (43/45)  test 0.197 answered 0.057 noanswer 1.000 (45/45)  test 95% [0.153, 0.243]  |dev - test| 0.003  paired - fixed -0.483 [-0.547, -0.420]
   d2@0.10  dev 0.707 answered 0.687 noanswer 0.867 (39/45)  test 0.690 answered 0.700 noanswer 0.822 (37/45)  test 95% [0.637, 0.740]  |dev - test| 0.017  paired - fixed +0.010 [+0.000, +0.020]
  V0 B D2 test 0.690 vs run 1 0.690: reproduced (194.9 s)

== V0 over the panel: 1700 of 1700 chains with S6b fixed (all)
  panel pass 392.7 s
  fixed test acc recomputed vs the tsv: 1700 equal, 0 differ
  V0 over 1700 chains: test acc@1   mean    median  min     max     collapse  dev mean  |dev-test|  answered
   fixed                          0.426   0.417   0.150   0.693    520      0.445     0.022       0.847
   conformal                      0.208   0.200   0.137   0.677   1645
   d1                             0.301   0.267   0.123   0.650    979      0.317     0.022       0.458
   d2                             0.209   0.197   0.130   0.690   1635      0.214     0.011       0.111
   D2 a chosen per chain on dev: a=0.05 420, a=0.10 1280
   d1 vs fixed per chain (test): better 10, worse 1680, equal 10
   d2 vs fixed per chain (test): better 60, worse 1635, equal 5
  V0 panel D2 mean 0.209 vs run 1 0.209: reproduced

== step 1: diagnosis on the V0 decoys (1700 chains x 300 test queries = 510000 chain-queries)
  H-lex: decoy top-1 episode holds >= 1 query token: 430352/510000 = 0.844 (no decoy candidate 8000; among those with a candidate 430352/502000 = 0.857)
  ratio (decoy top - real top) / real top over chain-queries with real top > 0 and both tops defined (456383 of 510000; 53617 undefined)
   slot option                  n      mean     median   share decoy >= real   share equal
   all  all                  456383    +1.334   +0.000   0.529                 0.114
   s2   bigram               230144    +0.944   +0.000   0.523                 0.128
   s2   bm25                 226239    +1.731   +0.000   0.534                 0.100
   s4   none                  94370    +1.691   +0.000   0.510                 0.075
   s4   temporal             119989    +1.269   +0.000   0.534                 0.122
   s4   temporal_kr          120870    +1.228   +0.000   0.533                 0.125
   s4   temporal_kr_week     121154    +1.227   +0.000   0.533                 0.126
   s5   None                  12645    -0.063   -0.022   0.454                 0.022
   s5   additive             147275    +4.015   +0.000   0.525                 0.095
   s5   rrf1                 146039    +0.182   +0.000   0.530                 0.134
   s5   rrf60                150424    -0.054   +0.000   0.537                 0.122
   s6a  actr                  57827   +10.369   -0.388   0.393                 0.015
   s6a  memscore              97506    +0.059   +0.019   0.581                 0.015
   s6a  none                 100350    -0.066   +0.000   0.611                 0.460
   s6a  recency              100350    +0.103   +0.000   0.513                 0.015
   s6a  rerank               100350    -0.003   -0.002   0.490                 0.021

  H-time: the ratio per chain (test queries) with the decoys' time stamps and flags as in run 1 (V0) and permuted among the decoys (VT, seed 7); D2 test accuracy alongside
   chain                                                V0 mean  V0 median  VT mean  VT median  n(V0/VT)  fixed   D2 V0   D2 VT
   contrast/bm25/none/temporal_kr_week/additive/none/fixed -0.380   -0.495     -0.386   -0.495    296/296   0.680   0.690   0.690
   contrast/bigram/none/temporal_kr_week/additive/recency/fixed +0.149   +0.028     +0.142   +0.000    294/294   0.677   0.190   0.197
   hash/bigram/none/temporal_kr_week/additive/recency/fixed +0.150   +0.028     +0.144   +0.000    294/294   0.677   0.190   0.197
   jaccard/bigram/none/temporal_kr_week/additive/recency/fixed +0.150   +0.028     +0.143   +0.000    294/294   0.677   0.190   0.197
   minhash/bigram/none/temporal_kr_week/additive/recency/fixed +0.149   +0.028     +0.142   +0.000    294/294   0.677   0.190   0.197
   none/bigram/none/temporal_kr_week/additive/recency/fixed +0.150   +0.028     +0.144   +0.000    294/294   0.677   0.190   0.197
   contrast/bigram/ppr/temporal_kr_week/additive/recency/fixed +0.141   +0.029     +0.141   +0.008    300/300   0.693   0.220   0.227
   jaccard/bigram/ppr/temporal_kr_week/additive/recency/fixed +0.142   +0.029     +0.142   +0.008    300/300   0.693   0.220   0.227
   contrast/bigram/ppr/temporal_kr/additive/recency/fixed +0.139   +0.028     +0.142   +0.008    300/300   0.690   0.217   0.227
   jaccard/bigram/ppr/temporal_kr/additive/recency/fixed +0.140   +0.028     +0.144   +0.008    300/300   0.690   0.217   0.227
   contrast/bigram/none/temporal_kr/additive/recency/fixed +0.149   +0.029     +0.142   +0.000    294/294   0.667   0.197   0.203
  (step 1 done at 672.2 s)

total 672.2 s
```

## Step 2: variants

`python -m bench.decoy2`: 1453 s (24 minutes; an earlier identical run 1436 s). It repeats step 1 first; its step-1 output is line for line
the same as the `--step 1` run's (timings aside). All variants are built for every chain the same
way (seed 7) and judged with D1 and D2 (a in {0.05, 0.10}, chosen per chain on dev, tie 0.05). The
panel is all 1700 chains with S6b fixed for every variant: VQ's full panel pass took 56.0 s (its per-query
decoy groups 408.7 s more, before B), within the 60-minute limit, so VQ was not thinned.

### B (contrast/bm25/none/temporal_kr_week/additive/none; fixed: dev 0.710, test 0.680)

| variant | rule | dev | test | answered test | no-answer test | test 95% | paired test - fixed |
|---|---|---|---|---|---|---|---|
| V0 | D1 | 0.647 | 0.650 | 0.797 | 25/45 | [0.593, 0.707] | -0.030 [-0.070, +0.010] |
| V0 | D2 (a 0.10) | 0.707 | 0.690 | 0.700 | 37/45 | [0.637, 0.740] | +0.010 [+0.000, +0.020] |
| VT | D1 | 0.660 | 0.653 | 0.807 | 25/45 | [0.597, 0.710] | -0.027 [-0.067, +0.013] |
| VT | D2 (a 0.10) | 0.707 | 0.690 | 0.700 | 37/45 | [0.637, 0.740] | +0.010 [+0.000, +0.020] |
| VC | D1 | 0.637 | 0.637 | 0.830 | 20/45 | [0.583, 0.693] | -0.043 [-0.083, -0.003] |
| VC | D2 (a 0.10) | 0.373 | 0.367 | 0.283 | 39/45 | [0.313, 0.423] | -0.313 [-0.367, -0.257] |
| VQ | D1 | 0.620 | 0.603 | 0.960 | 5/45 | [0.547, 0.660] | -0.077 [-0.123, -0.033] |
| VQ | D2 (a 0.10) | 0.630 | 0.593 | 0.987 | 1/45 | [0.540, 0.653] | -0.087 [-0.130, -0.047] |

D2 thresholds on B (a = 0.05 / 0.10): V0 0.5653 / 0.4737, VT 0.5712 / 0.4737, VC 0.5000 / 0.4999,
VQ 0.5000 / -inf (fixed, labelled: 0.4812).

### Panel (1700 chains; fixed mean 0.426, median 0.417, 520 collapses, answered 0.847; conformal 0.208 / 0.200 / 1645)

| variant | rule | mean test | median | collapse (< 0.30) | dev mean | mean \|dev - test\| | answered | vs fixed per chain (better / worse / equal) |
|---|---|---|---|---|---|---|---|---|
| V0 | D1 | 0.301 | 0.267 | 979 | 0.317 | 0.022 | 0.458 | 10 / 1680 / 10 |
| V0 | D2 | 0.209 | 0.197 | 1635 | 0.214 | 0.011 | 0.111 | 60 / 1635 / 5 |
| VT | D1 | 0.314 | 0.287 | 919 | 0.316 | 0.018 | 0.459 | 60 / 1620 / 20 |
| VT | D2 | 0.208 | 0.197 | 1635 | 0.213 | 0.010 | 0.103 | 55 / 1629 / 16 |
| VC | D1 | 0.328 | 0.303 | 793 | 0.321 | 0.022 | 0.516 | 119 / 1576 / 5 |
| VC | D2 | 0.206 | 0.197 | 1635 | 0.212 | 0.011 | 0.101 | 64 / 1618 / 18 |
| VQ | D1 | 0.379 | 0.373 | 562 | 0.395 | 0.023 | 0.845 | 273 / 1228 / 199 |
| VQ | D2 | 0.341 | 0.280 | 958 | 0.351 | 0.017 | 0.638 | 326 / 1054 / 320 |

D2's a per chain: V0 0.05 on 420, 0.10 on 1280; VT 546 / 1154; VC 429 / 1271; VQ 685 / 1015.
The per-slot breakdown for every variant and rule is in the printed output.

### Choice and readings

- **Choice.** Panel mean dev under D2: VT 0.2130, VC 0.2118, VQ 0.3510 -> VQ. Rule for the checks:
  D1, because VQ's D1 panel dev mean (0.3953) is above its D2's (0.3510).
- **VT = V0.** Permuting stamps and flags leaves D2 where it was (panel 0.208 vs 0.209, same 1635
  collapses, B identical) and lifts D1 slightly (0.314 vs 0.301). This confirms step 1: stamps are
  not why the decision collapses.
- **VC.** Other-corpus decoys share almost no words with the query; D1 improves (0.328, 793
  collapses) but D2 does not (1635 collapses), and D2 breaks B (test 0.367): both D2 thresholds sit
  at 0.5000 / 0.4999, above the labelled 0.4812, so B answers only 0.283 of test queries.
  Untested reading: with no lexical match, a VC decoy still gets the temporal arm's score, and the
  additive (logistic) fusion of a zero lexical score with it lands near 0.5 for many decoys.
- **VQ.** Taking the query's words out of the decoys removes the competition instead of
  calibrating it. On B D2's a = 0.10 threshold (the 0.90 lower quantile of the dev decoy tops) is
  -inf, so at least 90% of dev queries have no decoy candidate at all and D2 answers almost
  everything (0.987); D1 answers 0.960. No-answer
  accuracy falls to 5/45 (D1) and 1/45 (D2) against fixed's 37/45, and B drops below fixed. Over
  the panel VQ D1 answers about as often as fixed (0.845 vs 0.847) and its per-slot losses are the
  smallest of any variant's D1 on every option (-0.015 to -0.078; bm25 -0.015, bigram -0.078), but
  it is still below fixed on 1228 of 1700 chains.
- **Why none holds.** V0's decoys are too close to the real store (they contain the query's
  words, so the decoy top is at or above the real top on half the chain-queries); VQ's are too far
  (they contain none, so the decoy top is often absent or low). The fixed threshold sits between
  the two with labels; none of the label-free decoy stores tried here lands there across chains.

## Design choices and deviations

- **Builders reviewed, not changed.** The earlier commits' VT, VC and VQ builders match the
  criteria; the tests cover sizes, determinism, VT permuting stamps and flags only, VC holding no
  combo2 text and VQ decoys holding no query token. Added in this run: a pair-memoised contrast rule
  (`decoy2.memo_contrast`, tested equal to the plain rule) so VQ's 600 per-query stores can be
  grouped; without it the contrast grouping alone would take hours.
- **VQ drawing.** VQ uses V0's permutation of the snapshot's pooled tokens and replaces each drawn
  token that is a query token (`bm25.tokenize` of the query) by a uniform draw (same generator)
  from the pool without the query's tokens. Decoy lengths stay those of the real episodes; tokens
  that are not query tokens stay where V0 put them. If the whole pool were query tokens they would
  be dropped (never happens here).
- **VC cycling.** The store holds 480 episodes and combo1 240, so decoy i and decoy i + 240 carry
  the same text; the S1 rules that merge duplicates group them as they would real duplicates.
  VC's groups for a snapshot are the prefix of the groups over the full decoy store (a decoy's text
  does not depend on the snapshot and S1 parents look only at earlier positions).
- **Stamps.** VT, VC and VQ permute the visible real episodes' (time stamp, important) pairs among
  the decoys with `default_rng(7).permutation(n)` per snapshot; V0 keeps run 1's carried flags (run
  1's own deviation).
- **Diagnosis definitions.** Over the panel's test queries (300 per chain). Decoy top-1 episode:
  the newest member of the top decoy group, the episode the chain would return. Ratio undefined
  (and skipped) when the real top is <= 0 or either top is -inf: 53617 of 510000. The S5 split and
  the share of exact ties are added readings beyond the criteria.
- **Criteria numbers.** Fixed and conformal panel numbers are recomputed over the same chains as
  the variant (all 1700 for every variant, so 0.426 / 520 / 0.208 as in the criteria).
- **Determinism.** Two full runs (before and after a change that only adds printed lines for the
  chosen variant's other rule) printed the same numbers line for line apart from timings.

## Printed output (step 2)

Exact output of `python -m bench.decoy2` at this commit (timings depend on the machine).

```
data: 480 episodes, 600 queries; decoy seed 7; D2 a in (0.05, 0.1)

== B with the fixed decision (pooled dev fit): contrast/bm25/none/temporal_kr_week/additive/none/fixed
  dev 0.710 (213/300)  R@3 0.800  MRR 0.771   test 0.680 (204/300)  R@3 0.796  MRR 0.749: reproduced

== V0 (run-1 decoys) on B
  V0 on B: D2 thresholds a=0.05 0.5653, a=0.10 0.4737; a chosen on dev 0.10; fixed threshold 0.4812
   fixed    dev 0.710 answered 0.683 noanswer 0.889 (40/45)  test 0.680 answered 0.680 noanswer 0.822 (37/45)  test 95% [0.630, 0.733]  |dev - test| 0.030
   d1       dev 0.647 answered 0.830 noanswer 0.444 (20/45)  test 0.650 answered 0.797 noanswer 0.556 (25/45)  test 95% [0.593, 0.707]  |dev - test| 0.003  paired - fixed -0.030 [-0.070, +0.010]
   d2       dev 0.707 answered 0.687 noanswer 0.867 (39/45)  test 0.690 answered 0.700 noanswer 0.822 (37/45)  test 95% [0.637, 0.740]  |dev - test| 0.017  paired - fixed +0.010 [+0.000, +0.020]
   d2@0.05  dev 0.193 answered 0.073 noanswer 0.956 (43/45)  test 0.197 answered 0.057 noanswer 1.000 (45/45)  test 95% [0.153, 0.243]  |dev - test| 0.003  paired - fixed -0.483 [-0.547, -0.420]
   d2@0.10  dev 0.707 answered 0.687 noanswer 0.867 (39/45)  test 0.690 answered 0.700 noanswer 0.822 (37/45)  test 95% [0.637, 0.740]  |dev - test| 0.017  paired - fixed +0.010 [+0.000, +0.020]
  V0 B D2 test 0.690 vs run 1 0.690: reproduced (195.8 s)

== V0 over the panel: 1700 of 1700 chains with S6b fixed (all)
  panel pass 388.3 s
  fixed test acc recomputed vs the tsv: 1700 equal, 0 differ
  V0 over 1700 chains: test acc@1   mean    median  min     max     collapse  dev mean  |dev-test|  answered
   fixed                          0.426   0.417   0.150   0.693    520      0.445     0.022       0.847
   conformal                      0.208   0.200   0.137   0.677   1645
   d1                             0.301   0.267   0.123   0.650    979      0.317     0.022       0.458
   d2                             0.209   0.197   0.130   0.690   1635      0.214     0.011       0.111
   D2 a chosen per chain on dev: a=0.05 420, a=0.10 1280
   d1 vs fixed per chain (test): better 10, worse 1680, equal 10
   d2 vs fixed per chain (test): better 60, worse 1635, equal 5
  V0 panel D2 mean 0.209 vs run 1 0.209: reproduced

== step 1: diagnosis on the V0 decoys (1700 chains x 300 test queries = 510000 chain-queries)
  H-lex: decoy top-1 episode holds >= 1 query token: 430352/510000 = 0.844 (no decoy candidate 8000; among those with a candidate 430352/502000 = 0.857)
  ratio (decoy top - real top) / real top over chain-queries with real top > 0 and both tops defined (456383 of 510000; 53617 undefined)
   slot option                  n      mean     median   share decoy >= real   share equal
   all  all                  456383    +1.334   +0.000   0.529                 0.114
   s2   bigram               230144    +0.944   +0.000   0.523                 0.128
   s2   bm25                 226239    +1.731   +0.000   0.534                 0.100
   s4   none                  94370    +1.691   +0.000   0.510                 0.075
   s4   temporal             119989    +1.269   +0.000   0.534                 0.122
   s4   temporal_kr          120870    +1.228   +0.000   0.533                 0.125
   s4   temporal_kr_week     121154    +1.227   +0.000   0.533                 0.126
   s5   None                  12645    -0.063   -0.022   0.454                 0.022
   s5   additive             147275    +4.015   +0.000   0.525                 0.095
   s5   rrf1                 146039    +0.182   +0.000   0.530                 0.134
   s5   rrf60                150424    -0.054   +0.000   0.537                 0.122
   s6a  actr                  57827   +10.369   -0.388   0.393                 0.015
   s6a  memscore              97506    +0.059   +0.019   0.581                 0.015
   s6a  none                 100350    -0.066   +0.000   0.611                 0.460
   s6a  recency              100350    +0.103   +0.000   0.513                 0.015
   s6a  rerank               100350    -0.003   -0.002   0.490                 0.021

  H-time: the ratio per chain (test queries) with the decoys' time stamps and flags as in run 1 (V0) and permuted among the decoys (VT, seed 7); D2 test accuracy alongside
   chain                                                V0 mean  V0 median  VT mean  VT median  n(V0/VT)  fixed   D2 V0   D2 VT
   contrast/bm25/none/temporal_kr_week/additive/none/fixed -0.380   -0.495     -0.386   -0.495    296/296   0.680   0.690   0.690
   contrast/bigram/none/temporal_kr_week/additive/recency/fixed +0.149   +0.028     +0.142   +0.000    294/294   0.677   0.190   0.197
   hash/bigram/none/temporal_kr_week/additive/recency/fixed +0.150   +0.028     +0.144   +0.000    294/294   0.677   0.190   0.197
   jaccard/bigram/none/temporal_kr_week/additive/recency/fixed +0.150   +0.028     +0.143   +0.000    294/294   0.677   0.190   0.197
   minhash/bigram/none/temporal_kr_week/additive/recency/fixed +0.149   +0.028     +0.142   +0.000    294/294   0.677   0.190   0.197
   none/bigram/none/temporal_kr_week/additive/recency/fixed +0.150   +0.028     +0.144   +0.000    294/294   0.677   0.190   0.197
   contrast/bigram/ppr/temporal_kr_week/additive/recency/fixed +0.141   +0.029     +0.141   +0.008    300/300   0.693   0.220   0.227
   jaccard/bigram/ppr/temporal_kr_week/additive/recency/fixed +0.142   +0.029     +0.142   +0.008    300/300   0.693   0.220   0.227
   contrast/bigram/ppr/temporal_kr/additive/recency/fixed +0.139   +0.028     +0.142   +0.008    300/300   0.690   0.217   0.227
   jaccard/bigram/ppr/temporal_kr/additive/recency/fixed +0.140   +0.028     +0.144   +0.008    300/300   0.690   0.217   0.227
   contrast/bigram/none/temporal_kr/additive/recency/fixed +0.149   +0.029     +0.142   +0.000    294/294   0.667   0.197   0.203
  (step 1 done at 670.1 s)

== VT on B
  VT on B: D2 thresholds a=0.05 0.5712, a=0.10 0.4737; a chosen on dev 0.10; fixed threshold 0.4812
   fixed    dev 0.710 answered 0.683 noanswer 0.889 (40/45)  test 0.680 answered 0.680 noanswer 0.822 (37/45)  test 95% [0.630, 0.733]  |dev - test| 0.030
   d1       dev 0.660 answered 0.830 noanswer 0.489 (22/45)  test 0.653 answered 0.807 noanswer 0.556 (25/45)  test 95% [0.597, 0.710]  |dev - test| 0.007  paired - fixed -0.027 [-0.067, +0.013]
   d2       dev 0.707 answered 0.687 noanswer 0.867 (39/45)  test 0.690 answered 0.700 noanswer 0.822 (37/45)  test 95% [0.637, 0.740]  |dev - test| 0.017  paired - fixed +0.010 [+0.000, +0.020]
   d2@0.05  dev 0.197 answered 0.070 noanswer 0.978 (44/45)  test 0.197 answered 0.057 noanswer 1.000 (45/45)  test 95% [0.153, 0.243]  |dev - test| 0.000  paired - fixed -0.483 [-0.547, -0.420]
   d2@0.10  dev 0.707 answered 0.687 noanswer 0.867 (39/45)  test 0.690 answered 0.700 noanswer 0.822 (37/45)  test 95% [0.637, 0.740]  |dev - test| 0.017  paired - fixed +0.010 [+0.000, +0.020]
  (0.1 s)

== VT over the panel: 1700 chains
  panel pass 138.0 s
  VT over 1700 chains: test acc@1   mean    median  min     max     collapse  dev mean  |dev-test|  answered
   fixed                          0.426   0.417   0.150   0.693    520      0.445     0.022       0.847
   conformal                      0.208   0.200   0.137   0.677   1645
   d1                             0.314   0.287   0.130   0.657    919      0.316     0.018       0.459
   d2                             0.208   0.197   0.130   0.690   1635      0.213     0.010       0.103
   D2 a chosen per chain on dev: a=0.05 546, a=0.10 1154
   d1 vs fixed per chain (test): better 60, worse 1620, equal 20
   d2 vs fixed per chain (test): better 55, worse 1629, equal 16

== VC on B
  VC on B: D2 thresholds a=0.05 0.5000, a=0.10 0.4999; a chosen on dev 0.10; fixed threshold 0.4812
   fixed    dev 0.710 answered 0.683 noanswer 0.889 (40/45)  test 0.680 answered 0.680 noanswer 0.822 (37/45)  test 95% [0.630, 0.733]  |dev - test| 0.030
   d1       dev 0.637 answered 0.870 noanswer 0.311 (14/45)  test 0.637 answered 0.830 noanswer 0.444 (20/45)  test 95% [0.583, 0.693]  |dev - test| 0.000  paired - fixed -0.043 [-0.083, -0.003]
   d2       dev 0.373 answered 0.277 noanswer 0.911 (41/45)  test 0.367 answered 0.283 noanswer 0.867 (39/45)  test 95% [0.313, 0.423]  |dev - test| 0.007  paired - fixed -0.313 [-0.367, -0.257]
   d2@0.05  dev 0.187 answered 0.083 noanswer 0.911 (41/45)  test 0.197 answered 0.077 noanswer 0.956 (43/45)  test 95% [0.153, 0.243]  |dev - test| 0.010  paired - fixed -0.483 [-0.547, -0.423]
   d2@0.10  dev 0.373 answered 0.277 noanswer 0.911 (41/45)  test 0.367 answered 0.283 noanswer 0.867 (39/45)  test 95% [0.313, 0.423]  |dev - test| 0.007  paired - fixed -0.313 [-0.367, -0.257]
  (20.7 s)

== VC over the panel: 1700 chains
  panel pass 158.0 s
  VC over 1700 chains: test acc@1   mean    median  min     max     collapse  dev mean  |dev-test|  answered
   fixed                          0.426   0.417   0.150   0.693    520      0.445     0.022       0.847
   conformal                      0.208   0.200   0.137   0.677   1645
   d1                             0.328   0.303   0.127   0.637    793      0.321     0.022       0.516
   d2                             0.206   0.197   0.130   0.687   1635      0.212     0.011       0.101
   D2 a chosen per chain on dev: a=0.05 429, a=0.10 1271
   d1 vs fixed per chain (test): better 119, worse 1576, equal 5
   d2 vs fixed per chain (test): better 64, worse 1618, equal 18

== VQ on B
  VQ per-query decoy groups built in 408.7 s
  VQ on B: D2 thresholds a=0.05 0.5000, a=0.10 -inf; a chosen on dev 0.10; fixed threshold 0.4812
   fixed    dev 0.710 answered 0.683 noanswer 0.889 (40/45)  test 0.680 answered 0.680 noanswer 0.822 (37/45)  test 95% [0.630, 0.733]  |dev - test| 0.030
   d1       dev 0.620 answered 0.970 noanswer 0.089 (4/45)  test 0.603 answered 0.960 noanswer 0.111 (5/45)  test 95% [0.547, 0.660]  |dev - test| 0.017  paired - fixed -0.077 [-0.123, -0.033]
   d2       dev 0.630 answered 0.987 noanswer 0.089 (4/45)  test 0.593 answered 0.987 noanswer 0.022 (1/45)  test 95% [0.540, 0.653]  |dev - test| 0.037  paired - fixed -0.087 [-0.130, -0.047]
   d2@0.05  dev 0.187 answered 0.083 noanswer 0.911 (41/45)  test 0.197 answered 0.077 noanswer 0.956 (43/45)  test 95% [0.153, 0.243]  |dev - test| 0.010  paired - fixed -0.483 [-0.547, -0.423]
   d2@0.10  dev 0.630 answered 0.987 noanswer 0.089 (4/45)  test 0.593 answered 0.987 noanswer 0.022 (1/45)  test 95% [0.540, 0.653]  |dev - test| 0.037  paired - fixed -0.087 [-0.130, -0.047]
  (409.5 s)

== VQ over the panel: 1700 chains
  panel pass 56.0 s (within the 3600 s limit)
  VQ over 1700 chains: test acc@1   mean    median  min     max     collapse  dev mean  |dev-test|  answered
   fixed                          0.426   0.417   0.150   0.693    520      0.445     0.022       0.847
   conformal                      0.208   0.200   0.137   0.677   1645
   d1                             0.379   0.373   0.083   0.650    562      0.395     0.023       0.845
   d2                             0.341   0.280   0.100   0.663    958      0.351     0.017       0.638
   D2 a chosen per chain on dev: a=0.05 685, a=0.10 1015
   d1 vs fixed per chain (test): better 273, worse 1228, equal 199
   d2 vs fixed per chain (test): better 326, worse 1054, equal 320

== summary per variant and rule (B: the B chain; panel: the variant's chains)
   variant rule   B dev   B test  |gap|   panel n  mean    median  collapse  dev mean  |gap|   answered
   V0      fixed  0.710   0.680   0.030      1700  0.426   0.417    520      0.445     0.022   0.847
   V0      d1     0.647   0.650   0.003      1700  0.301   0.267    979      0.317     0.022   0.458
   V0      d2     0.707   0.690   0.017      1700  0.209   0.197   1635      0.214     0.011   0.111
   V0      conf                              1700  0.208   0.200   1645
   VT      fixed  0.710   0.680   0.030      1700  0.426   0.417    520      0.445     0.022   0.847
   VT      d1     0.660   0.653   0.007      1700  0.314   0.287    919      0.316     0.018   0.459
   VT      d2     0.707   0.690   0.017      1700  0.208   0.197   1635      0.213     0.010   0.103
   VT      conf                              1700  0.208   0.200   1645
   VC      fixed  0.710   0.680   0.030      1700  0.426   0.417    520      0.445     0.022   0.847
   VC      d1     0.637   0.637   0.000      1700  0.328   0.303    793      0.321     0.022   0.516
   VC      d2     0.373   0.367   0.007      1700  0.206   0.197   1635      0.212     0.011   0.101
   VC      conf                              1700  0.208   0.200   1645
   VQ      fixed  0.710   0.680   0.030      1700  0.426   0.417    520      0.445     0.022   0.847
   VQ      d1     0.620   0.603   0.017      1700  0.379   0.373    562      0.395     0.023   0.845
   VQ      d2     0.630   0.593   0.037      1700  0.341   0.280    958      0.351     0.017   0.638
   VQ      conf                              1700  0.208   0.200   1645

  per-slot breakdown: mean test (decoy - fixed) per option, each variant over its chains
   slot option                V0 d1    V0 d2    VT d1    VT d2    VC d1    VC d2    VQ d1    VQ d2    fixed (all chains)
   s1   none                 -0.125   -0.216   -0.111   -0.217   -0.104   -0.224   -0.046   -0.085    0.425 (n=340)
   s1   hash                 -0.125   -0.216   -0.111   -0.217   -0.096   -0.218   -0.046   -0.085    0.425 (n=340)
   s1   jaccard              -0.125   -0.216   -0.112   -0.218   -0.095   -0.218   -0.047   -0.085    0.425 (n=340)
   s1   contrast             -0.124   -0.218   -0.112   -0.219   -0.095   -0.220   -0.047   -0.085    0.428 (n=340)
   s1   minhash              -0.125   -0.217   -0.112   -0.219   -0.097   -0.219   -0.047   -0.085    0.426 (n=340)
   s2   bigram               -0.120   -0.223   -0.107   -0.226   -0.102   -0.227   -0.078   -0.158    0.423 (n=850)
   s2   bm25                 -0.129   -0.210   -0.116   -0.210   -0.093   -0.213   -0.015   -0.012    0.429 (n=850)
   s3   none                 -0.171   -0.256   -0.158   -0.254   -0.132   -0.258   -0.052   -0.106    0.470 (n=500)
   s3   ppr                  -0.105   -0.214   -0.086   -0.216   -0.093   -0.216   -0.054   -0.074    0.423 (n=600)
   s3   entity               -0.106   -0.185   -0.099   -0.190   -0.072   -0.192   -0.035   -0.078    0.392 (n=600)
   s4   none                 -0.111   -0.203   -0.098   -0.205   -0.085   -0.206   -0.044   -0.076    0.416 (n=350)
   s4   temporal             -0.123   -0.211   -0.111   -0.212   -0.095   -0.214   -0.045   -0.080    0.413 (n=450)
   s4   temporal_kr          -0.130   -0.222   -0.116   -0.223   -0.102   -0.225   -0.047   -0.090    0.434 (n=450)
   s4   temporal_kr_week     -0.132   -0.227   -0.118   -0.228   -0.105   -0.231   -0.049   -0.092    0.437 (n=450)
   s5   None                 -0.155   -0.247   -0.139   -0.244   -0.115   -0.243   -0.046   -0.092    0.524 (n=50)
   s5   rrf60                -0.094   -0.152   -0.079   -0.152   -0.067   -0.151   -0.029   -0.051    0.332 (n=550)
   s5   rrf1                 -0.119   -0.236   -0.114   -0.238   -0.102   -0.242   -0.044   -0.084    0.434 (n=550)
   s5   additive             -0.159   -0.259   -0.139   -0.261   -0.122   -0.264   -0.067   -0.119    0.503 (n=550)
   s6a  none                 -0.170   -0.259   -0.166   -0.259   -0.192   -0.264   -0.078   -0.115    0.519 (n=340)
   s6a  memscore             -0.068   -0.090   -0.056   -0.085   -0.032   -0.091   -0.029   -0.018    0.296 (n=340)
   s6a  rerank               -0.160   -0.325   -0.134   -0.324   -0.109   -0.328   -0.050   -0.130    0.531 (n=340)
   s6a  recency              -0.156   -0.287   -0.149   -0.284   -0.106   -0.286   -0.047   -0.121    0.488 (n=340)
   s6a  actr                 -0.071   -0.121   -0.053   -0.137   -0.049   -0.130   -0.029   -0.040    0.295 (n=340)

== choice by panel mean dev accuracy under D2 (tie: VT, VC, VQ; V0 not a candidate): VT 0.2130, VC 0.2118, VQ 0.3510 -> VQ
  rule for the checks: D2 unless D1 is better on panel dev: D1 0.3953 vs D2 0.3510 -> D1

== pre-registered criteria
  VQ D1 (chosen)
  1. B test 0.603 >= 0.660: FAIL
  2. panel mean 0.379 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 562 <= fixed collapse 520 and mean 0.379 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.620 - 0.603| = 0.017 <= 0.05: pass

== label-free result: the same four numbers for D1
  VQ D1
  1. B test 0.603 >= 0.660: FAIL
  2. panel mean 0.379 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 562 <= fixed collapse 520 and mean 0.379 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.620 - 0.603| = 0.017 <= 0.05: pass

  V0 D1 (reported, not judged)
  1. B test 0.650 >= 0.660: FAIL
  2. panel mean 0.301 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 979 <= fixed collapse 520 and mean 0.301 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.647 - 0.650| = 0.003 <= 0.05: pass

  V0 D2 (reported, not judged)
  1. B test 0.690 >= 0.660: pass
  2. panel mean 0.209 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 1635 <= fixed collapse 520 and mean 0.209 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.707 - 0.690| = 0.017 <= 0.05: pass

  VT D1 (reported, not judged)
  1. B test 0.653 >= 0.660: FAIL
  2. panel mean 0.314 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 919 <= fixed collapse 520 and mean 0.314 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.660 - 0.653| = 0.007 <= 0.05: pass

  VT D2 (reported, not judged)
  1. B test 0.690 >= 0.660: pass
  2. panel mean 0.208 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 1635 <= fixed collapse 520 and mean 0.208 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.707 - 0.690| = 0.017 <= 0.05: pass

  VC D1 (reported, not judged)
  1. B test 0.637 >= 0.660: FAIL
  2. panel mean 0.328 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 793 <= fixed collapse 520 and mean 0.328 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.637 - 0.637| = 0.000 <= 0.05: pass

  VC D2 (reported, not judged)
  1. B test 0.367 >= 0.660: FAIL
  2. panel mean 0.206 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 1635 <= fixed collapse 520 and mean 0.206 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.373 - 0.367| = 0.007 <= 0.05: pass

  VQ D2 (reported, not judged)
  1. B test 0.593 >= 0.660: FAIL
  2. panel mean 0.341 >= fixed mean 0.426 - 0.02 = 0.406: FAIL
  3. panel collapse 958 <= fixed collapse 520 and mean 0.341 > conformal mean 0.208 + 0.15 = 0.358: FAIL
  4. B |dev - test| = |0.630 - 0.593| = 0.037 <= 0.05: pass

total 1452.8 s
```
