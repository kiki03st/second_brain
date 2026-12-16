# Re-judging failed criteria with a refit decision parameter

Criteria: [rejudge_criteria.md](rejudge_criteria.md) (fixed before any code, first commit of this
branch). Base: `claude/calc-combo2` at 2b9d1ed. Benchmark: `python -m bench.rejudge`.

## Sources read

Every `claude/calc-*` branch except combo, combo2 and hop (atype and decoy did not appear). For each
branch its own criteria file and results file(s) under `docs/bench/` were read with
`git fetch origin <branch>` and `git show FETCH_HEAD:docs/bench/<name>.md`. Branches and heads:
actr 9bbfd23, bm25 c118cda, conflict 75c7e33, ddm 798a88d, ex-analogy 2870e3d, ex-causal dfcfe25,
ex-conformal 1add7e9, ex-fca 5ac66d5, ex-incr 2be91ad, ex-qd 1391869, ex-recal 7cfd5f5,
ex-replay 82671ea, hs-entity 9baa287, hs-fusion 3e3f970, hs-observation a2155b9, hs-rerank 9ec7661,
hs-resolve 4c4bf10, hs-temporal 30845e7, memory-score 5419344, minhash 1fbea42, nx-bandit 2b7b214,
nx-bocpd ca6ffc2, nx-cardinality 05c0592, nx-contrast 1893e7e, nx-fsrs 8b38000, nx-fsrs2 6a0f3d1,
nx-hopfield dfb0e58, nx-tinylfu 54a796b, om-bitemporal 4319f13, om-dedup cde7ec8, om-heat 1a8915a,
om-hybrid 44e857e, om-recency ed14d44, om-resurface 4551c76, om-scheduler 9b5728a, ppr b1cbeff,
rdflib 59aa40f, td b2367f9.

Branches whose criteria were all met (no row below): ppr, td, rdflib, hs-observation, hs-rerank,
nx-cardinality, nx-tinylfu, ex-analogy, ex-fca, ex-incr, ex-qd, ex-replay. Criteria that are
"met" by the letter but flagged as narrow in their reports (bm25 4, hs-rerank 2, om-recency 1-2,
om-resurface 2) are met and are not listed.

## Reading of "decision parameter" (fixed before any rerun)

D is used for a scalar constant fixed a priori that turns a technique's score or state into a
decision: a threshold, cutoff, top-k / keep-k, alarm or merge or promotion bound, significance
level or conformal alpha, or the cost constant of a decision rule. Constants inside the score or
model itself (weights of a combined score, decay rates and half-lives, inverse temperature,
forgetting rate or window of a learner, fusion constant of a rank formula, model parameters fitted
elsewhere) are read as part of the technique: refitting them changes the technique, not the
decision. Failures caused by a rule's structure, the evidence measure or tokenisation are I. The
borderline cases read as I under this rule are marked "borderline" so they can be revisited.

## Classification of every failed criterion

| branch | criterion | class | parameter (where set) / reason |
|---|---|---|---|
| actr | 2. reactivation on cues >= 0.9, none erased | D | retrieval threshold tau = 0 (`brain/calc/actr.py` TAU) |
| bm25 | 1. morph R@1 >= base + 0.15 | I | ceiling: baseline already 1.000 on morph |
| ddm | 3. options: accumulated >= 0.70 and >= first-run argmax + 0.1 | D | decision bound theta = 0.3 (`bench/data/options.json` "theta") |
| conflict | 3. EVC: Spearman rho(stakes, raise) > 0.5 | D | EVC cost per step c = 0.01 (`bench/data/conflict_cases.json` evc.c) |
| memory-score | 1. score_cases top-1 >= relevance-only + 0.2 | I | min-max normalisation of each part (form); weights 1 are the technique (borderline) |
| memory-score | 2. shared MRR >= relevance-only - 0.05 | I | same as 1 (borderline) |
| minhash | 3 (recall part). recall of true >= 0.5 pairs >= 0.9 | D | LSH index threshold 0.5 (`bench/minhash.py` THRESHOLD passed to `build_lsh`); the 0.5 that defines a true pair is the criterion and stays |
| minhash | 3 (speed part). >= 10x faster end to end | I | signature and index build cost, not a parameter |
| hs-entity | 2. multihop R@3 >= 0.6 | D | seed cutoff n_seeds = 3 (`brain/calc/hs_entity.py` entity_rank) |
| hs-fusion | 1. multihop R@3 >= 0.6 | I | rank-fusion form; RRF k is a score constant (om-hybrid measured k = 1 equal to k = 60) |
| hs-fusion | 2. non-multihop MRR >= BM25 - 0.02 | I | equal-weight rank tie decided by id; any k ties |
| hs-resolve | 1. F1 >= baseline F1 + 0.3 | D | 3-gram pre-filter 0.3 (`brain/calc/hs_resolve.py` PREFILTER) |
| hs-resolve | 2. precision >= 0.9 | D | merge threshold 0.6 (`brain/calc/hs_resolve.py` THRESHOLD) |
| hs-temporal | 1. parsing accuracy >= 0.9 | I | phrasings outside the rule set |
| nx-bandit | 3. S: regret <= 2.0 x stationary TS | I | gamma 0.99 / window 300 are the learner's memory (borderline) |
| nx-bocpd | 1. detection rate (jumps >= 0.3) >= 0.9 | D | alarm cutoff k in P(r < k) > 0.5, k = 10 (`brain/calc/nx_bocpd.py` SHORT) |
| nx-contrast | 1. near-but-different false merge rate <= 0.1 | D | merge threshold 0.8 (`brain/calc/nx_contrast.py` MERGE) |
| nx-fsrs | 1. FSRS >= round-robin + 0.05 | U | capacity-bound data (recall < 0.01 for all; nx-fsrs2 calls it a design error) |
| nx-fsrs | 2. FSRS >= uniform + 0.05 | U | same |
| nx-fsrs | 3. MemoryBank >= round-robin + 0.05 | U | same |
| nx-fsrs | 4. FSRS calibration <= 0.1 | I | default FSRS model parameters (model, not decision) |
| nx-fsrs2 | 1. better FSRS policy >= round-robin + 0.05 | U | not measurable: sanity criterion 4 failed |
| nx-fsrs2 | 2. better MemoryBank policy >= round-robin + 0.05 | U | not measurable: sanity criterion 4 failed |
| nx-fsrs2 | 3. FSRS (a2) calibration <= 0.1 | I | default FSRS model parameters |
| nx-fsrs2 | 4. sanity: round-robin recall in [0.2, 0.9] | U | data design (baseline property) |
| nx-hopfield | 2. noisy cues >= baseline - 0.02 | I | beta = 8 is the network's inverse temperature (borderline) |
| om-bitemporal | 1. single-valued as-of >= 0.95 | I | candidate set holds only live edges (rule structure) |
| om-bitemporal | 2. single-valued >= append-only | I | same |
| om-dedup | 2. near-but-different false merge rate <= 0.1 | D | token Jaccard merge threshold 0.75 (`brain/calc/om_dedup.py` MERGE_THRESHOLD) |
| om-dedup | 3. paraphrase recall >= 0.5 | D | same threshold |
| om-heat | 2. drift hit rate >= LRU - 0.05 | I | LFU eviction keeps old counts (rule structure) |
| om-heat | 3. promoted in phase top-20 >= 0.8 | D | promotion threshold H >= 5 (`brain/calc/om_heat.py` THRESHOLD) |
| om-hybrid | (a) 1. multihop R@3 >= 0.6 | I | rank fusion form; k = 1 and k = 60 measured equal |
| om-hybrid | (a) 2. non-multihop MRR >= BM25 - 0.02 | I | top-2 swap always ties under equal-weight ranks |
| om-recency | 3. importance cases top-1 >= 0.5 | I | score constants (w 1.5, half-life 50); report: weight large enough, data ages decide (borderline) |
| om-resurface | 1. p0-1 wait <= 0.5 x baseline gap | I | capacity: waits set by the queue, not by T(p) |
| om-scheduler | 2. state accuracy >= ACT-R - 0.05 | D | keep-unretrieved cutoff 3 (`brain/calc/om_scheduler.py` KEEP_UNRETRIEVED) |
| ex-causal | 5. A, PC-learned DAG error <= 0.05 | D | PC significance level 0.01 (`brain/calc/ex_causal.py` learn_pc) |
| ex-conformal | 1. s1 detection (>= 0.3) >= 0.9 | D | conformal alpha 0.0005 (`brain/calc/ex_conformal.py` ALPHA) |
| ex-conformal | 2. s1 false alarms per 1000 <= 0.5 | D | same alpha |
| ex-conformal | 4. s2 detection (>= 0.3) >= 0.9 | D | same alpha, s2 score |
| ex-recal | 1. isotonic calibration error <= 0.1 | I | drift between fit and test windows; isotonic has no parameter |
| ex-recal | 3. closed loop recall >= a2 - 0.01 | D | due threshold 0.9 on the recalibrated scale (`brain/calc/nx_fsrs2.py` DUE_THRESHOLD) |

Counts: D 18, I 19, U 6 (43 failed criteria over 26 branches).

## Rerun plan for the D items (fixed before any rerun)

Split: the items named per row are listed in id order (or dataset order where there is no id),
shuffled with `random.Random(7)`, and cut into a fit half (first n // 2) and a judge half (rest).
Where the criterion is computed per category the split is made within each category. No original
bench has a dev/test split for these items (ex-recal's runs 0..99 / 100..199 split is for its map,
and the due threshold acts only after run 100, so items are split there).

Fit: each grid has at most 9 values and holds the original. The fit objective is named per row.
"Subject to" means only grid values that keep the named constraint on the fit half are eligible;
if none is, the value with the best constraint statistic is taken. Ties go to the value closest to
the original, then to the smaller. Judging: the original criterion with its original pass bar, on
the judge half only, for the original value and for the refit value.

| item | split unit | grid | fit objective on the fit half |
|---|---|---|---|
| actr 2 | 14 sequences | tau -1.0, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1.0 | accuracy over probe items and cue probes pooled |
| ddm 3 | 24 items | theta 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 2.0 | accumulated accuracy |
| conflict 3 | 24 cases | c 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5 | Spearman rho(stakes, raise); undefined counts as worst |
| minhash 3 recall | 100 probes | LSH threshold 0.3, 0.35, ..., 0.7 | recall, subject to mean LSH candidates per probe <= N / 10 (deterministic stand-in for the 10x query speed) |
| hs-entity 2 | queries, per category | n_seeds 1, 2, 3, 4, 5, 6, 7, 8, 10 | multihop R@3, subject to criteria 1 and 3 on the fit half |
| hs-resolve 1 | 122 mentions (pairs within a half) | pre-filter 0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5 | pairwise F1 |
| hs-resolve 2 | same | threshold 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8 | pairwise F1 |
| nx-bocpd 1 | 100 streams | k 5, 10, 15, 20, 25, 30, 40, 50, 60 | detection rate, subject to false alarms per 1000 <= 0.5 |
| nx-contrast 1 | dupes2 pairs, per category | merge 0.7, 0.75, 0.8, 0.85, 0.9, 0.92, 0.95, 0.97, 1.0 | pair accuracy (exact and paraphrase should merge, near and unrelated should not) |
| om-dedup 2, 3 | dupes pairs, per category | threshold 0.5, 0.55, ..., 0.9 | pair accuracy, as above (one fit, judged on both) |
| om-heat 3 | topics (events and requests by topic) | H 3, 4, 5, 6, 7, 8, 10, 12, 15 | share of promotion events in the phase top-20, subject to criterion 1 on the fit topics |
| om-scheduler 2 | 14 sequences | keep 0, 1, 2, 3, 4, 5, 6, 8, 10 | pooled accuracy as for actr; the ACT-R comparison's tau refit the same way on the actr grid |
| ex-causal 5 | case A's 5000 samples | significance 0.001, 0.005, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3 | absolute error of the PC-graph estimate |
| ex-conformal 1, 2 | 100 test streams | alpha 0.0001, 0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05 | s1 detection rate, subject to criteria 2 and 3 on the fit half |
| ex-conformal 4 | same | same | s2 detection rate, subject to the s2 readings of criteria 2 and 3 |
| ex-recal 3 | 100 items | threshold 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95 | mean true recall over runs 100..199; the a2 baseline's threshold refit the same way |

## Results

Run: `python -m bench.rejudge` (about 40 s; two runs gave byte-identical output). Every number
below is from its output, which is reproduced in full at the end.

| item | parameter | original | refit | criterion | original on judge half | refit on judge half | verdict |
|---|---|---|---|---|---|---|---|
| actr-2 | tau | 0.0 | -0.25 | reactivation (5 cues) | 0.800 erased 0 fail | 1.000 erased 0 pass | masked |
| ddm-3 | decision bound theta | 0.3 | 0.3 | accumulated accuracy (12 items) | 0.667 (first-run 0.417) fail | 0.667 (first-run 0.417) fail | intrinsic |
| conflict-3 | EVC cost per step c | 0.01 | 0.1 | rho (12 cases) | 0.309 fail | 0.357 fail | intrinsic |
| hs-entity-2 | seed cutoff n_seeds | 3 | 1 | multihop R@3 (5 queries) | 0.600 pass | 0.800 pass | not failed on the judge half |
| om-scheduler-2 | keep-unretrieved cutoff | 3 | 3 | scheduler - ACT-R state accuracy | 0.706 - 0.706 = +0.000 pass | 0.706 - 0.706 = +0.000 pass | not failed on the judge half |
| nx-bocpd-1 | alarm cutoff k in P(r < k) > 0.5 | 10 | 5 | detection rate (36 jumps) | 0.417 (15/36) fail | 0.139 (5/36) fail | intrinsic |
| ex-conformal-1-2 | conformal alpha for s1 | 0.0005 | 0.0001 | s1 detection rate (36 jumps) | 0.861 (31/36) fail | 0.833 (30/36) fail | intrinsic |
| ex-conformal-1-2 | conformal alpha for s1 | 0.0005 | 0.0001 | s1 false alarms per 1000 (all) | 0.620 fail | 0.420 pass | masked |
| ex-conformal-4 | conformal alpha for s2 | 0.0005 | 0.001 | s2 detection rate (36 jumps) | 0.306 (11/36) fail | 0.389 (14/36) fail | intrinsic |
| hs-resolve-1 | 3-gram pre-filter | 0.3 | 0.3 | F1 (baseline 0.3279, bar 0.6279) | 0.2105 fail | 0.2105 fail | intrinsic |
| hs-resolve-2 | merge threshold | 0.6 | 0.4 | precision (7 / 18 predicted pairs) | 0.8571 fail | 0.7222 fail | intrinsic |
| nx-contrast-1 | soft-score merge threshold | 0.8 | 0.8 | near false merge rate (24 pairs) | 0.125 fail | 0.125 fail | intrinsic |
| om-dedup-2-3 | token Jaccard merge threshold | 0.75 | 0.9 | near false merge rate (24 pairs) | 0.417 fail | 0.208 fail | intrinsic |
| om-dedup-2-3 | token Jaccard merge threshold | 0.75 | 0.9 | paraphrase recall (17 pairs) | 0.353 fail | 0.353 fail | intrinsic |
| om-heat-3 | promotion threshold H | 5.0 | 15.0 | event share | 0.849 (310/365) pass | 0.921 (93/101) pass | not failed on the judge half |
| ex-causal-5 | PC significance level | 0.01 | 0.01 | abs(estimate - ATE) | 0.1375 (estimate -0.0289) fail | 0.1375 (estimate -0.0289) fail | intrinsic |
| ex-recal-3 | due threshold from run 100 on, recalibrated scale | 0.9 | 0.6 | loop recall vs a2 - 0.01 | 0.3000 vs 0.4378 fail | 0.4405 vs 0.4378 pass | masked |
| minhash-3r | LSH index threshold | 0.5 | 0.3 | recall (5083 true pairs) | 0.8540 (4341/5083) fail | 0.9982 (5074/5083) pass | masked |

Counts. Failed criteria: D 18, I 19, U 6. Among the 18 D items: masked 4 (actr 2, ex-conformal 2,
ex-recal 3, minhash 3 recall part), intrinsic 11, inconclusive 0, and 3 that the original
parameter already passes on the judge half (hs-entity 2, om-scheduler 2, om-heat 3), which the
criteria's three verdicts do not name. The expected effect (at least 1 masked) holds.

## Reading the results

- actr 2, masked. tau -0.25 (fit pooled accuracy 0.9167 against 0.8750 at 0) lifts judge-half
  reactivation from 0.800 to 1.000 (5 cues), and criterion 1 still holds on the judge half at the
  refit value (+0.176 over the baseline, bar +0.15). Five cues: one cue is 0.2.
- ex-recal 3, masked. With the due threshold 0.6 on the recalibrated scale from run 100 on, the
  closed loop's judge-half recall is 0.4405 against the a2 baseline's 0.4378 - 0.01 (a2's own
  threshold refit stayed at 0.9). On the whole item set the loop then reaches 0.4208 against
  0.4299 - 0.01 = 0.4199 (side number). The original report named this cause; the refit confirms
  that the 0.9 threshold, not the isotonic map, sank the loop.
- minhash 3 (recall part), masked. LSH threshold 0.3 gives judge-half recall 0.9982 against 0.8540
  at 0.5, at 252 mean candidates per probe against 116 (brute force compares 19999). Criterion 3
  as a whole also has the end-to-end speed part, classed I and not re-judged, so criterion 3 as
  written still does not pass on this evidence.
- ex-conformal 2, masked, but not with criterion 1. No alpha on the grid met both false-alarm
  bounds on the fit half, so the fallback took the lowest false-alarm value (0.0001): judge-half
  false alarms 0.420 per 1000 (pass) while s1 detection is 0.833 (fail). On the fit half no alpha
  gives detection >= 0.9 and false alarms <= 0.5 together (0.005 detects 0.913 at 2.10 per 1000),
  so criteria 1 and 2 cannot both be met by refitting alpha, as the original report predicted.
- Intrinsic. ddm 3: theta changes nothing from 0.2 up (fit accuracy 0.4167 flat); judge half 0.667
  at 0.3. conflict 3: the best cost (0.1) gives rho 0.357 on the judge half.
  nx-bocpd 1: every k that detects more also alarms more; only k = 5 kept false alarms <= 0.5 on
  the fit half, and it detects 0.139. ex-conformal 4: alpha 0.001 detects 0.389. hs-resolve 1, 2:
  no pre-filter or threshold reaches F1 0.628 or precision 0.9 (refit threshold 0.4 gives
  precision 0.722). nx-contrast 1: the fit kept 0.8, near false merges 0.125. om-dedup 2, 3: the fit
  chose 0.9, near false merges 0.417 -> 0.208, paraphrase recall 0.353 both ways (the 6 supersedes
  at Jaccard 1.0 and the synonym pairs are out of any threshold's reach). ex-causal 5: every
  significance level from 0.001 to 0.3 learns the same graph on both halves (error 0.1280 fit,
  0.1375 judge).
- Not failed on the judge half. hs-entity 2 (original 0.600 on 5 queries, exactly the bar; refit
  n_seeds 1 gives 0.800), om-scheduler 2 (0.706 vs ACT-R 0.706 at both values), om-heat 3 (0.849 at
  H 5, 0.921 at H 15). These criteria failed on the whole set by small margins; on these halves the
  original value passes, so the split says nothing about masking for them.
- What masked means here: only that the criterion as judged depended on a constant chosen without
  data. Nothing is wired in; no technique's logic was changed.

## Deviations and readings

- Verdicts: the criteria name masked, intrinsic and inconclusive. A D item whose original value
  already passes on the judge half (3 items) is reported as "not failed on the judge half".
- Fit objectives and constraints: the criteria say "fit by the bench's own metric". Where the
  failed statistic alone would push the parameter to a degenerate end (all items active, every
  alarm, every merge), the objective is the bench's pooled metric or the statistic under the
  bench's other bounds. Each choice was written into the plan table above and committed before
  any rerun (commit 081f388).
- Timings are not measured (the bench is deterministic). minhash's speed part is classed I; the
  fit uses a candidate-count bound (<= N / 10 per probe) as the deterministic stand-in for "10x
  faster queries". hs-entity's cost criterion 4 is not used as a constraint.
- hs-resolve keeps PREFILTER and THRESHOLD as module constants read inside `same_entity`; the
  harness applies the same rule with the module's own `trigram_jaccard` and `score`, and checks it
  equals `same_entity` at the original constants on 870 ordered pairs.
- nx-bocpd: P(r < k) for all k comes from one pass of the module's own `_step`; checked equal to
  `bocpd_short_mass` and `bocpd_alarms` at k = 10.
- ex-recal: only the threshold from run 100 on is refit (the map is fitted on runs 0..99 at 0.9
  and frozen, as the criterion fixes); a harness subclass sets the threshold attribute per run and
  leaves `pick` as the module's. The a2 baseline's threshold is refit the same way. Per-item
  recall is rebuilt from the review log with the module's `true_recall` / `true_update` and checked
  against the simulation's own per-run mean. At 0.9 the loop and a2 reproduce the original 0.2955
  and 0.4299.
- Splits: ids sorted, shuffled with `random.Random(7)`, first n // 2 fit. Stratified by category
  or label for hs-entity, nx-contrast and om-dedup. Units: sequences (actr, om-scheduler), topics
  (om-heat; requests and promotion events follow their topic), sample rows (ex-causal), mentions
  with pairs inside each half (hs-resolve), streams (nx-bocpd, ex-conformal; calibration streams
  are not evaluation items and are kept whole), items (ex-recal).
- Files were brought with `git checkout FETCH_HEAD -- <paths>` after `git fetch origin <branch>`
  (the criteria write `origin/<branch>`; same commits). Each branch's module, bench, data and its
  own tests came in unchanged. `brain/calc/__init__.py` differs from the base only in its
  docstring and was not brought in. No brought-in file collided with a different existing file,
  so no file needed a second name.
- I items marked "borderline" (memory-score weights, nx-bandit gamma/window, nx-hopfield beta,
  om-recency constants) are constants inside the score or model under the reading above. Their
  reports suggest some of them matter (nx-hopfield names beta = 8 as too low; nx-bandit tried one
  gamma); they were not rerun.

## Bench output (exact)

```
## actr-2 (calc-actr, criterion 2: reactivation on cues >= 0.9, none erased)
parameter: tau (brain/calc/actr.py TAU), original 0.0; grid [-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0]
split: 14 sequences; fit ['S04', 'S12', 'S14', 'S08', 'S10', 'S05', 'S13']; judge ['S09', 'S02', 'S01', 'S11', 'S07', 'S03', 'S06']
fit pooled accuracy by value: -1.0=0.7917, -0.75=0.7917, -0.5=0.8750, -0.25=0.9167, 0.0=0.8750, 0.25=0.7083, 0.5=0.6250, 0.75=0.3750, 1.0=0.3333
side (criterion 1 on the judge half, not re-judged): ACT-R - baseline accuracy original +0.176, refit +0.176 (bar +0.15)
refit value: -0.25
judge half | reactivation (5 cues) | original 0.800 erased 0 -> fail | refit 1.000 erased 0 -> pass | verdict masked

## ddm-3 (calc-ddm, criterion 3: accumulated >= 0.70 and >= first-run argmax + 0.1)
parameter: decision bound theta (bench/data/options.json), original 0.3; grid [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 2.0]
split: 24 items; fit ['o06', 'o19', 'o23', 'o16', 'o08', 'o15', 'o24', 'o22', 'o07', 'o20', 'o14', 'o17']; judge ['o09', 'o01', 'o10', 'o12', 'o04', 'o18', 'o03', 'o02', 'o21', 'o13', 'o05', 'o11']
fit accumulated accuracy by value: 0.05=0.2500, 0.1=0.3333, 0.2=0.4167, 0.3=0.4167, 0.4=0.4167, 0.5=0.4167, 0.75=0.4167, 1.0=0.4167, 2.0=0.4167
refit value: 0.3
judge half | accumulated accuracy (12 items) | original 0.667 (first-run 0.417) -> fail | refit 0.667 (first-run 0.417) -> fail | verdict intrinsic

## conflict-3 (calc-conflict, criterion 3: Spearman rho(stakes, EVC raise) > 0.5)
parameter: EVC cost per step c (bench/data/conflict_cases.json evc.c), original 0.01; grid [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5]
split: 24 cases; fit ['c06', 'c19', 'c23', 'c16', 'c08', 'c15', 'c24', 'c22', 'c07', 'c20', 'c14', 'c17']; judge ['c09', 'c01', 'c10', 'c12', 'c04', 'c18', 'c03', 'c02', 'c21', 'c13', 'c05', 'c11']
fit rho by value: 0.001=-0.0561, 0.002=-0.0432, 0.005=-0.0073, 0.01=-0.0073, 0.02=0.1466, 0.05=0.2080, 0.1=0.5008, 0.2=0.4398, 0.5=0.4398
judge-half raises at refit: [0.05, 0.8, 0.0, 0.0, 0.0, 0.0, 0.1, 0.0, 0.15, 0.0, 0.0, 0.0]
refit value: 0.1
judge half | rho (12 cases) | original 0.309 -> fail | refit 0.357 -> fail | verdict intrinsic

## hs-entity-2 (calc-hs-entity, criterion 2: multihop R@3 >= 0.700 - 0.1)
parameter: seed cutoff n_seeds (brain/calc/hs_entity.py entity_rank), original 3; grid [1, 2, 3, 4, 5, 6, 7, 8, 10]
split: 50 queries split within each category; judge multihop ['q31', 'q33', 'q36', 'q37', 'q40']
fit multihop R@3 ((x) = criteria 1/3 not kept) by value: 1=1.0000, 2=0.6000, 3=0.2000, 4=0.2000, 5=0.2000, 6=0.2000, 7=0.2000, 8=0.2000, 10=0.2000
side (criterion 3 at refit on the judge half): worst non-multihop MRR - BM25 +0.0000 (distractor)
refit value: 1
judge half | multihop R@3 (5 queries) | original 0.600 -> pass | refit 0.800 -> pass | verdict not failed on the judge half

## om-scheduler-2 (calc-om-scheduler, criterion 2: state accuracy >= ACT-R - 0.05)
parameter: keep-unretrieved cutoff (brain/calc/om_scheduler.py KEEP_UNRETRIEVED), original 3; grid [0, 1, 2, 3, 4, 5, 6, 8, 10]
split: 14 sequences; fit ['S04', 'S12', 'S14', 'S08', 'S10', 'S05', 'S13']; judge ['S09', 'S02', 'S01', 'S11', 'S07', 'S03', 'S06']
fit pooled accuracy (scheduler) by value: 0=0.2500, 1=0.5417, 2=0.7500, 3=0.7917, 4=0.7500, 5=0.7500, 6=0.7500, 8=0.7500, 10=0.7500
fit pooled accuracy (ACT-R comparison, tau) by value: -1.0=0.7917, -0.75=0.7917, -0.5=0.8750, -0.25=0.9167, 0.0=0.8750, 0.25=0.7083, 0.5=0.6250, 0.75=0.3750, 1.0=0.3333
ACT-R comparison tau refit: -0.25
side (criteria 1, 3 on the judge half): baseline accuracy 0.529; reactivation original 1.000, refit 1.000
refit value: 3
judge half | scheduler - ACT-R state accuracy | original 0.706 - 0.706 = +0.000 -> pass | refit 0.706 - 0.706 = +0.000 -> pass | verdict not failed on the judge half

## nx-bocpd-1 (calc-nx-bocpd, criterion 1: detection rate, jumps >= 0.3, >= 0.9)
parameter: alarm cutoff k in P(r < k) > 0.5 (brain/calc/nx_bocpd.py SHORT), original 10; grid [5, 10, 15, 20, 25, 30, 40, 50, 60]
split: 100 streams; fit 50 ids [0, 1, 2, 3, 10, 13, 14, 16, 20, 21, 22, 24, 25, 26, 29, 31, 32, 33, 34, 38, 42, 44, 47, 48, 49, 51, 56, 57, 59, 60, 61, 63, 65, 66, 69, 73, 76, 78, 79, 81, 82, 84, 86, 87, 88, 91, 93, 94, 98, 99]; judge 50 (12 no-change)
fit detection rate ((x) = false alarms per 1000 > 0.5) by value: 5=0.0435, 10=0.4130(x), 15=0.7174(x), 20=0.7391(x), 25=0.7826(x), 30=0.8696(x), 40=0.9130(x), 50=0.9348(x), 60=0.9565(x)
fit false alarms per 1000: 5=0.200, 10=0.560, 15=1.040, 20=1.500, 25=1.820, 30=2.140, 40=2.740, 50=3.540, 60=4.540
side (criterion 2 on the judge half): false alarms per 1000 original 0.440, refit 0.140 (bar 0.5)
refit value: 5
judge half | detection rate (36 jumps) | original 0.417 (15/36) -> fail | refit 0.139 (5/36) -> fail | verdict intrinsic

## ex-conformal-1-2 (calc-ex-conformal, criterion 1: s1 detection >= 0.9; 2: s1 false alarms per 1000 <= 0.5)
parameter: conformal alpha for s1 (brain/calc/ex_conformal.py ALPHA), original 0.0005; grid [0.0001, 0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05]
split: 100 test streams (same split as nx-bocpd); calibration streams unchanged (40)
fit s1 detection rate ((x) = false-alarm bounds 2/3 not kept) by value: 0.0001=0.6957(x), 0.0002=0.7174(x), 0.0005=0.7826(x), 0.001=0.7826(x), 0.002=0.8478(x), 0.005=0.9130(x), 0.01=0.9130(x), 0.02=0.9783(x), 0.05=0.9783(x)
fit s1 false alarms per 1000 (all / no-change): 0.0001=0.58/0.00, 0.0002=0.66/0.12, 0.0005=0.92/0.12, 0.001=1.02/0.50, 0.002=1.36/0.50, 0.005=2.10/1.00, 0.01=2.78/2.38, 0.02=4.22/4.00, 0.05=8.08/8.25
side (judge half): s1 false alarms per 1000 all original 0.620, refit 0.420; no-change original 0.167, refit 0.083
refit value: 0.0001
judge half | s1 detection rate (36 jumps) | original 0.861 (31/36) -> fail | refit 0.833 (30/36) -> fail | verdict intrinsic
judge half | s1 false alarms per 1000 (all) | original 0.620 -> fail | refit 0.420 -> pass | verdict masked

## ex-conformal-4 (calc-ex-conformal, criterion 4: s2 detection >= 0.9)
parameter: conformal alpha for s2 (brain/calc/ex_conformal.py ALPHA), original 0.0005; grid [0.0001, 0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05]
split: 100 test streams (same split as nx-bocpd); calibration streams unchanged (40)
fit s2 detection rate ((x) = false-alarm bounds 2/3 not kept) by value: 0.0001=0.0435, 0.0002=0.0652, 0.0005=0.2826, 0.001=0.4130, 0.002=0.5870(x), 0.005=0.7174(x), 0.01=0.8261(x), 0.02=0.8696(x), 0.05=0.9130(x)
fit s2 false alarms per 1000 (all / no-change): 0.0001=0.02/0.00, 0.0002=0.08/0.12, 0.0005=0.24/0.25, 0.001=0.50/0.25, 0.002=1.18/1.00, 0.005=2.90/2.88, 0.01=4.92/5.50, 0.02=8.78/9.75, 0.05=15.80/16.62
side (judge half): s2 false alarms per 1000 all original 0.240, refit 0.420; no-change original 0.417, refit 0.667
refit value: 0.001
judge half | s2 detection rate (36 jumps) | original 0.306 (11/36) -> fail | refit 0.389 (14/36) -> fail | verdict intrinsic

## hs-resolve-1 (calc-hs-resolve, criterion 1: F1 >= baseline F1 + 0.3)
parameter: 3-gram pre-filter (brain/calc/hs_resolve.py PREFILTER), original 0.3; grid [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5]
split: 122 mentions, pairs within each half; judge 61 mentions
fit pairwise F1 by value: 0.0=0.1875, 0.05=0.1935, 0.1=0.1935, 0.15=0.1935, 0.2=0.1935, 0.25=0.1935, 0.3=0.1935, 0.4=0.1935, 0.5=0.1639
side (judge half): original P/R/F1 0.857/0.120/0.211; refit 0.857/0.120/0.211; baseline 0.909/0.200/0.328
refit value: 0.3
judge half | F1 (baseline 0.3279, bar 0.6279) | original 0.2105 -> fail | refit 0.2105 -> fail | verdict intrinsic

## hs-resolve-2 (calc-hs-resolve, criterion 2: precision >= 0.9)
parameter: merge threshold (brain/calc/hs_resolve.py THRESHOLD), original 0.6; grid [0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8]
split: same split as hs-resolve-1
fit pairwise F1 by value: 0.4=0.3944, 0.45=0.3478, 0.5=0.3284, 0.55=0.2500, 0.6=0.1935, 0.65=0.1935, 0.7=0.1333, 0.75=0.0690, 0.8=0.0690
side (judge half): original P/R/F1 0.857/0.120/0.211; refit 0.722/0.260/0.382; baseline 0.909/0.200/0.328
refit value: 0.4
judge half | precision (7 / 18 predicted pairs) | original 0.8571 -> fail | refit 0.7222 -> fail | verdict intrinsic

## nx-contrast-1 (calc-nx-contrast, criterion 1: near false merge rate <= 0.1)
parameter: soft-score merge threshold (brain/calc/nx_contrast.py MERGE), original 0.8; grid [0.7, 0.75, 0.8, 0.85, 0.9, 0.92, 0.95, 0.97, 1.0]
split: 150 dupes2 pairs split within each label; judge 75 pairs
fit pair accuracy by value: 0.7=0.7867, 0.75=0.8000, 0.8=0.8267, 0.85=0.8267, 0.9=0.8267, 0.92=0.7867, 0.95=0.8133, 0.97=0.8133, 1.0=0.8133
fit-half check of criteria 2/3 (information, not a constraint in the plan): 0.7=kept, 0.75=kept, 0.8=kept, 0.85=kept, 0.9=kept, 0.92=not kept, 0.95=not kept, 0.97=not kept, 1.0=not kept
side (judge half): paraphrase recall original 0.600, refit 0.600 (bar 0.6); synonym recall original 0.300, refit 0.300, baseline 0.000 (bar baseline + 0.3)
refit value: 0.8
judge half | near false merge rate (24 pairs) | original 0.125 -> fail | refit 0.125 -> fail | verdict intrinsic

## om-dedup-2-3 (calc-om-dedup, criterion 2: near false merge rate <= 0.1; 3: paraphrase recall >= 0.5)
parameter: token Jaccard merge threshold (brain/calc/om_dedup.py MERGE_THRESHOLD), original 0.75; grid [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9]
split: 138 pairs split within each label; judge 69 pairs
fit pair accuracy by value: 0.5=0.5942, 0.55=0.6377, 0.6=0.6377, 0.65=0.7246, 0.7=0.7536, 0.75=0.8116, 0.8=0.8116, 0.85=0.7971, 0.9=0.8551
side (judge half): exact merged original 1.000, refit 1.000; unrelated merged original 0.000, refit 0.000
refit value: 0.9
judge half | near false merge rate (24 pairs) | original 0.417 -> fail | refit 0.208 -> fail | verdict intrinsic
judge half | paraphrase recall (17 pairs) | original 0.353 -> fail | refit 0.353 -> fail | verdict intrinsic

## om-heat-3 (calc-om-heat, criterion 3: promoted segments in phase top-20 >= 0.8 (events))
parameter: promotion threshold H (brain/calc/om_heat.py THRESHOLD), original 5.0; grid [3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0, 12.0, 15.0]
split: 198 requested topics; promotion events and requests split by topic (99 fit, 99 judge)
fit event share ((x) = criterion 1 not kept) by value: 3.0=0.7438, 4.0=0.7582, 5.0=0.7295, 6.0=0.7361, 7.0=0.7500, 8.0=0.7712, 10.0=0.7712, 12.0=0.7812, 15.0=0.8333
fit events (in top-20 / all): 3.0=418/562, 4.0=276/364, 5.0=205/281, 6.0=159/216, 7.0=138/184, 8.0=118/153, 10.0=91/118, 12.0=75/96, 15.0=60/72
side (criterion 1 on judge topics at refit): stationary hit 0.654 vs LRU 0.599 + 0.05
refit value: 15.0
judge half | event share | original 0.849 (310/365) -> pass | refit 0.921 (93/101) -> pass | verdict not failed on the judge half

## ex-causal-5 (calc-ex-causal, criterion 5: A, PC-learned DAG |estimate - ATE| <= 0.05)
parameter: PC significance level (bench/ex_causal.py, brain/calc/ex_causal.py learn_pc), original 0.01; grid [0.001, 0.005, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3]
split: case A's 5000 samples by row index; fit 2500, judge 2500; true ATE 0.108599
fit -|error| by value: 0.001=-0.1280, 0.005=-0.1280, 0.01=-0.1280, 0.02=-0.1280, 0.05=-0.1280, 0.1=-0.1280, 0.15=-0.1280, 0.2=-0.1280, 0.3=-0.1280
judge-half learned DAG at refit: [('수면', '피로'), ('카페인', '수면')]
judge-half learned DAG at original: [('수면', '피로'), ('카페인', '수면')]
refit value: 0.01
judge half | abs(estimate - ATE) | original 0.1375 (estimate -0.0289) -> fail | refit 0.1375 (estimate -0.0289) -> fail | verdict intrinsic

## ex-recal-3 (calc-ex-recal, criterion 3: closed-loop mean true recall 100..199 >= a2 - 0.01)
parameter: due threshold from run 100 on, recalibrated scale (brain/calc/nx_fsrs2.py DUE_THRESHOLD), original 0.9; grid [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95]
split: 100 items (recall averaged over the half's items); fit 50, judge 50; whole-set closed loop at 0.9 0.2955, a2 0.4299
fit recall (recalibrated loop) by value: 0.3=0.3436, 0.4=0.3546, 0.5=0.3548, 0.6=0.4011, 0.7=0.2911, 0.8=0.2911, 0.85=0.2911, 0.9=0.2911, 0.95=0.2911
fit recall (a2 baseline, threshold from run 100) by value: 0.3=0.2797, 0.4=0.2836, 0.5=0.3079, 0.6=0.3110, 0.7=0.3160, 0.8=0.3386, 0.85=0.3849, 0.9=0.4119, 0.95=0.3994
a2 baseline threshold refit: 0.9
side: whole-set recall at refit, loop 0.4208, a2 0.4299
refit value: 0.6
judge half | loop recall vs a2 - 0.01 | original 0.3000 vs 0.4378 -> fail | refit 0.4405 vs 0.4378 -> pass | verdict masked

## minhash-3r (calc-minhash, criterion 3 (recall part): recall of true >= 0.5 pairs >= 0.9)
parameter: LSH index threshold (bench/minhash.py THRESHOLD passed to build_lsh), original 0.5; grid [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7]
split: 100 probes over 20000 generated episodes; fit 50, judge 50; the true-pair bar 0.5 is not refit
fit recall ((x) = mean candidates per probe > 2000) by value: 0.3=0.9991, 0.35=0.9757, 0.4=0.9757, 0.45=0.8309, 0.5=0.8309, 0.55=0.7047, 0.6=0.5757, 0.65=0.4528, 0.7=0.3738
fit mean LSH candidates per probe: 0.3=279, 0.35=178, 0.4=178, 0.45=120, 0.5=120, 0.55=90, 0.6=70, 0.65=55, 0.7=44
side (judge half): mean candidates per probe original 116, refit 252 (brute force compares 19999); the speed part of criterion 3 is class I and is not re-judged
refit value: 0.3
judge half | recall (5083 true pairs) | original 0.8540 (4341/5083) -> fail | refit 0.9982 (5074/5083) -> pass | verdict masked

## Summary
| item | parameter | original | refit | criterion | original on judge half | refit on judge half | verdict |
|---|---|---|---|---|---|---|---|
| actr-2 | tau | 0.0 | -0.25 | reactivation (5 cues) | 0.800 erased 0 fail | 1.000 erased 0 pass | masked |
| ddm-3 | decision bound theta | 0.3 | 0.3 | accumulated accuracy (12 items) | 0.667 (first-run 0.417) fail | 0.667 (first-run 0.417) fail | intrinsic |
| conflict-3 | EVC cost per step c | 0.01 | 0.1 | rho (12 cases) | 0.309 fail | 0.357 fail | intrinsic |
| hs-entity-2 | seed cutoff n_seeds | 3 | 1 | multihop R@3 (5 queries) | 0.600 pass | 0.800 pass | not failed on the judge half |
| om-scheduler-2 | keep-unretrieved cutoff | 3 | 3 | scheduler - ACT-R state accuracy | 0.706 - 0.706 = +0.000 pass | 0.706 - 0.706 = +0.000 pass | not failed on the judge half |
| nx-bocpd-1 | alarm cutoff k in P(r < k) > 0.5 | 10 | 5 | detection rate (36 jumps) | 0.417 (15/36) fail | 0.139 (5/36) fail | intrinsic |
| ex-conformal-1-2 | conformal alpha for s1 | 0.0005 | 0.0001 | s1 detection rate (36 jumps) | 0.861 (31/36) fail | 0.833 (30/36) fail | intrinsic |
| ex-conformal-1-2 | conformal alpha for s1 | 0.0005 | 0.0001 | s1 false alarms per 1000 (all) | 0.620 fail | 0.420 pass | masked |
| ex-conformal-4 | conformal alpha for s2 | 0.0005 | 0.001 | s2 detection rate (36 jumps) | 0.306 (11/36) fail | 0.389 (14/36) fail | intrinsic |
| hs-resolve-1 | 3-gram pre-filter | 0.3 | 0.3 | F1 (baseline 0.3279, bar 0.6279) | 0.2105 fail | 0.2105 fail | intrinsic |
| hs-resolve-2 | merge threshold | 0.6 | 0.4 | precision (7 / 18 predicted pairs) | 0.8571 fail | 0.7222 fail | intrinsic |
| nx-contrast-1 | soft-score merge threshold | 0.8 | 0.8 | near false merge rate (24 pairs) | 0.125 fail | 0.125 fail | intrinsic |
| om-dedup-2-3 | token Jaccard merge threshold | 0.75 | 0.9 | near false merge rate (24 pairs) | 0.417 fail | 0.208 fail | intrinsic |
| om-dedup-2-3 | token Jaccard merge threshold | 0.75 | 0.9 | paraphrase recall (17 pairs) | 0.353 fail | 0.353 fail | intrinsic |
| om-heat-3 | promotion threshold H | 5.0 | 15.0 | event share | 0.849 (310/365) pass | 0.921 (93/101) pass | not failed on the judge half |
| ex-causal-5 | PC significance level | 0.01 | 0.01 | abs(estimate - ATE) | 0.1375 (estimate -0.0289) fail | 0.1375 (estimate -0.0289) fail | intrinsic |
| ex-recal-3 | due threshold from run 100 on, recalibrated scale | 0.9 | 0.6 | loop recall vs a2 - 0.01 | 0.3000 vs 0.4378 fail | 0.4405 vs 0.4378 pass | masked |
| minhash-3r | LSH index threshold | 0.5 | 0.3 | recall (5083 true pairs) | 0.8540 (4341/5083) fail | 0.9982 (5074/5083) pass | masked |

verdict counts: intrinsic 11, masked 4, not failed on the judge half 3
```
