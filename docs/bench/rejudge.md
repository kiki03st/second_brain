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
