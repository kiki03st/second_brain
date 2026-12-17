# Decoy decision, second run: why it collapsed, and fixed decoy variants

Criteria: `docs/bench/decoy2_criteria.md` (fixed before any code, first commit on the branch, not
edited since). Data and evaluation: the second combination run unchanged (`bench/data/combo2/`,
`bench.combo2.Bench2`, pooled dev fit for the fixed threshold, 1000 bootstrap resamples with seed
7) and, as the other corpus, `bench/data/combo/combo.json`. Code: `brain/calc/decoy2.py` (variant
builders, pure), `bench/decoy2.py` (benchmark, reuses `bench/decoy.py`), `tests/test_calc_decoy2.py`.
Not wired into `run.py`, the CLI or the roles.

Run: `python -m bench.decoy2 --step 1` (diagnosis only) and `python -m bench.decoy2` (diagnosis,
then the variants). Every number below is copied from those runs' output.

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

Exact output of `python -m bench.decoy2 --step 1` at this commit (timings depend on the machine).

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
