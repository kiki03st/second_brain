# Free technique experiments (fifth round): expected effects and pass criteria (fixed before implementation)

Goal (the human's words): "추천 8개 실험" (the eight techniques recommended after the search beyond
retrieval: conformal alarms, recalibration, prioritized replay, formal concept analysis, structure-mapping
analogy, quality-diversity search, causal Bayesian networks, incremental computation).
Each technique gets its own branch, a pure implementation, a benchmark with a fixed dataset, and a
verdict: did it reach the expected effect below, or come in lower?

## Rules for every branch

1. Branch from the base named for your branch. Name: `claude/calc-ex-<name>`.
2. First commit on the branch: this file, copied to `docs/bench/ex_criteria.md`, plus the benchmark
   dataset(s) under `bench/data/` (and their generator scripts). Nothing else. This proves the criteria
   and data came before the code. Do not edit them afterwards. If a dataset item turns out to be
   mislabelled, leave it, and report it in the result file.
3. Datasets are written by hand or by a deterministic generator script (seed stored in the file),
   committed in the same first commit, in Korean where an item is text, and MUST include the cases
   where the technique is expected to fail or not help (listed per branch). Never tune a dataset to the
   implementation.
4. Implementation: pure functions in `brain/calc/ex_<name>.py` (no file IO, no global state, no clock,
   deterministic: any randomness takes an explicit seed). Standard library plus only the packages named
   for that branch. `numpy` is installed and allowed on every branch. Do not wire anything into
   `brain/run.py`, the CLI or the role files: this is an experiment, kept off the existing path, so every
   existing test and command output stays byte-identical. Existing files do not change.
5. Baseline: each branch also implements the baseline named for it, and the benchmark runs both on the
   same data.
6. Benchmark: `bench/ex_<name>.py`, runnable as `python bench/ex_<name>.py` from the repo root, prints a
   table of numbers and the verdict per criterion (met / lower than expected / not measurable). Its exact
   output is saved to `docs/bench/ex_<name>.md` together with: what was measured, the dataset size, the
   numbers, the verdict per criterion and why, and anything that limits what the number means. Numbers
   are measured; anything else is labelled inferred. Timing numbers state the machine-dependent nature
   and use the median of repeated runs.
7. Tests: `tests/test_calc_ex_<name>.py` checks the functions' behaviour on small cases. The whole suite
   (`python -m pytest -q`) must pass.
8. Commit messages in English, imperative, ending with the two trailer lines the session uses:
   ```
   Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   Claude-Session: https://claude.ai/code/session_01PZqDBnHHb8HjQ8guH2xEkf
   ```
   No model names anywhere else. Push with `git push -u origin claude/calc-ex-<name>`.
9. Report back: branch name, head commit, the benchmark's printed table, each criterion's verdict with
   its number, and anything that went wrong. Do not soften a lower-than-expected result.

## Scope

All methods are LLM-free and need no downloaded model. huggingface.co is blocked; PyPI is allowed.
Extra packages, only on the branch that names them: `pgmpy` (ex-causal), `concepts` (ex-fca, cross-check
only). Never install torch or any deep-learning framework; if a named package needs one, implement the
needed part yourself and say so.

## Branch ex-conformal (base: origin/claude/calc-nx-bocpd) — conformal alarm thresholds for monitoring

Question: does a calibrated p-value threshold fix the alarm rule that made BOCPD miss jumps, and does it
cut the two-window test's false alarms while keeping its detections?
Data: the base's bench/data/streams.json is the test set (unchanged). New calibration set:
bench/data/calib_streams.json from a generator with a different seed: 40 Bernoulli streams of 1000 steps
with NO change, base rates drawn the same way as the base generator ([0.05, 0.5]).
Score functions (computed per step, pure):
(s1) the two-window statistic |rate(last 30) - rate(previous 100)| (the base's baseline statistic).
(s2) BOCPD's P(run length < 10) from the base implementation (hazard 1/200, same constants).
Conformal p-value at step t: (1 + #{calibration scores >= score_t}) / (1 + n_cal), where the calibration
scores are all of the same score function's values over the calibration streams (after each score's own
warm-up). Alarm when p <= alpha = 0.0005, then refractory 20 steps. Scoring exactly as the base
(detection window 50 steps after a true change; other alarms false; repeat alarms counted apart).
Baselines: the base's fixed-threshold two-window rule and BOCPD rule, as measured on the base.
Criteria:
1. conformal s1: detection rate for jumps >= 0.3 >= 0.9.
2. conformal s1: false alarms per 1000 steps (all test streams) <= 0.5.
3. conformal s1: false alarms per 1000 steps within the 20 no-change test streams <= 1.0 (validity:
   nominal per-step rate is 0.5 per 1000).
4. conformal s2: detection rate for jumps >= 0.3 >= 0.9 (BOCPD with a calibrated rule instead of > 0.5).
Report also criteria 2-3 for s2, and both methods' mean delay.
Predicted weakness: the scores within a stream are autocorrelated and base rates differ between
streams, so exchangeability fails; false alarms may concentrate in high-base-rate streams (report false
alarms by base-rate tercile). Criteria 1 and 2 may not both hold.

## Branch ex-recal (base: origin/claude/calc-nx-fsrs2) — recalibrating FSRS predictions

Question: can a post-hoc map from FSRS's predicted retrievability to observed pass rate remove the
over-confidence measured on nx-fsrs2 (calibration error 0.1797)?
Data: the base's bench/data/review_sim2.json, unchanged; no new data. Use the base's FSRS due-first
scheduler (a2) and its simulation exactly.
Split: reviews in runs 0..99 fit the map; reviews in runs 100..199 evaluate it.
Methods (pure, no sklearn): (i) isotonic regression by pool-adjacent-violators; (ii) histogram binning,
10 equal-width bins on predicted R, empty bins keep the raw prediction; (iii) Platt scaling: observed ~
sigmoid(a * logit(R) + b), fit by Newton's method.
Baseline: raw FSRS predictions.
Metrics on runs 100..199: the base's calibration error (0.1-wide bins, review-count-weighted mean
|mean predicted - observed pass rate|) and the Brier score.
Criteria:
1. isotonic calibration error <= 0.1.
2. isotonic Brier score <= raw Brier - 0.01.
3. closed loop: rerun the simulation with raw FSRS for runs 0..99, fit isotonic on those reviews, then
   for runs 100..199 the due-first rule uses the recalibrated R (threshold 0.9 unchanged, map frozen).
   Mean true recall over runs 100..199 >= the base's a2 value (0.4299) - 0.01.
Report (ii) and (iii) against criteria 1-2 as well.
Note: nx-fsrs2's round-robin sanity check failed; that check guarded recall comparisons between
schedulers, not calibration. Criterion 3 compares FSRS with itself on the same data.
Predicted weakness: drift. Early reviews come at short intervals; a map fitted on runs 0..99 may not
hold later, so criterion 1 may fail even if in-sample calibration is near 0. Report in-sample error too.

## Branch ex-replay (base: origin/claude/brain-roles) — prioritized replay (Mattar & Daw 2018)

Question: does choosing which memory to replay by gain x need learn faster than uniform or TD-error
prioritised replay, for the same number of replay updates?
Data: bench/data/replay_maze.json, deterministic: Sutton's 6x9 Dyna maze (start (2,0), goal (0,8),
walls at the standard cells; write them into the file), deterministic moves (4 actions, bumping a
wall keeps the state), reward 1 at the goal, else 0. Phase A: 50 episodes. Phase B: the goal moves to
(5,8) for 30 more episodes (agents keep what they learned). 10 seeds listed in the file.
Agent: tabular Q-learning, alpha 1.0, gamma 0.9, softmax policy with inverse temperature 5, a learned
deterministic model (last seen outcome of each state-action). After each real step, exactly 5 replay
updates (one-step backups from the model).
Methods:
(a) Mattar-Daw: replay the experience with the largest gain x need. Gain: the increase in expected
    value at the state from the policy change the backup would cause (as in the paper, one-step
    backups only; design simplification: no n-step sequences). Need: the successor representation row
    of the current state, (I - gamma T)^-1, with T from the learned model under the current policy.
(b) prioritized sweeping (Moore & Atkeson 1993): priority |TD error| with predecessor propagation,
    threshold 1e-4.
(c) uniform replay (Dyna-Q): 5 random remembered state-actions.
(d) no replay (baseline floor).
Measure: steps per episode; cumulative steps over phase A and over phase B; mean over the 10 seeds.
Criteria:
1. (a) cumulative steps in phase A <= 0.8 x (c).
2. (a) cumulative steps in phase A <= (b).
3. (a) cumulative steps in phase B <= 0.8 x (c).
Report wall time per replay decision for (a) and (b) (median of repeated runs).
Predicted weakness: in a deterministic world |TD error| already tracks gain, so (b) may match or beat
(a) (criterion 2); (a) costs a matrix inverse per decision.

## Branch ex-fca (base: origin/claude/brain-roles) — formal concept analysis for memory categories

Question: can categories of memories be found from shared attributes alone, with no judgment of
meaning, including memories that belong to two categories at once?
Data: bench/data/fca_items.json from a deterministic generator: 80 memory items, each a set of Korean
attribute tokens of the form "kind:value" (kinds 장소, 사람, 활동, 감정, 시간대; e.g. "장소:회사").
8 hidden categories, each defined by a set of 2-3 attributes that all its members carry; 5-10 members
each; at least 12 items belong to two categories; every item also carries 1-3 random filler
attributes. A second file, fca_items_noisy.json: the same items with each defining attribute dropped
independently with probability 0.1 (seeded). Ground truth: each category's defining attributes and
member ids.
Method (pure Python): all formal concepts of the item x attribute context (Next Closure or In-Close).
Report as categories the concepts with extent size >= 3 and intent size >= 2, maximal by intent among
those with the same extent. Also implement adding items one at a time (incremental update, e.g.
AddIntent) and check it against the batch result. `concepts` (PyPI) may be used only to cross-check.
Baseline: average-linkage agglomerative clustering on Jaccard distance, cut at distance 0.5 (each item
in exactly one cluster); clusters of size >= 3 are its categories.
Measure: a true category is recovered if some reported category's extent has Jaccard >= 0.8 with its
member set. Recall = recovered / 8. Size = number of reported categories.
Criteria:
1. clean data: FCA recall >= 0.9 and >= baseline recall + 0.2.
2. clean data: number of reported categories <= 3 x 8 = 24.
3. incremental and batch concept sets are identical (exact set equality), clean and noisy.
4. noisy data: FCA recall >= 0.7.
Predicted weakness: filler attributes create many small concepts (criterion 2); dropout splits a
category's extent (criterion 4).

## Branch ex-analogy (base: origin/claude/brain-roles) — structure-mapping analogy

Question: can relational structure find analogies that surface similarity misses?
Data: bench/data/analogy.json, written by hand in Korean. Each case is a set of facts in predicate form,
e.g. ["끌어당기다", "태양", "행성"], with higher-order facts allowed, e.g. ["원인", fact_id, fact_id], and
unary attributes, e.g. ["뜨겁다", "태양"]. Contents:
- R: 10 base/target pairs with the same relation names but different entity names (e.g. 태양계/원자,
  물 흐름/열 흐름, plus everyday cases such as 회사 지시 체계/군대 지휘 체계), each with a hand-written
  gold entity correspondence.
- Y: 4 pairs whose relations are synonyms with different names (e.g. "일으키다" vs "원인이다");
  gold correspondences included (predicted failure).
- Retrieval: 10 probes; for each, a pool of 6 candidate bases: one structurally analogous (different
  entity names), two surface-similar (share entity names and attributes but different relations), three
  unrelated. Gold = the analogous one.
Method (pure Python): Structure-Mapping Engine (Falkenhainer, Forbus & Gentner 1989): local match
hypotheses between facts with identical predicates; structural consistency (one-to-one entity mapping,
parallel connectivity: argument matches follow from fact matches); systematicity score with trickle-down
from higher-order facts; greedy merge of consistent kernels into the best global mapping.
Retrieval uses the structural evaluation score of the best mapping.
Baseline: surface matching. Entity correspondence by shared unary attributes and character-bigram
Jaccard of names (Hungarian or greedy one-to-one); retrieval by count of shared entity names and
attributes.
Measure: correspondence accuracy = fraction of gold entity pairs reproduced; retrieval top-1 accuracy.
Criteria:
1. R pairs: SME correspondence accuracy >= 0.8 and >= baseline + 0.3.
2. retrieval: SME top-1 >= 0.7 and >= baseline + 0.3.
3. Y pairs: report only (predicted to be low because SME requires identical relation names).
Predicted weakness: identicality (case Y); small facts sets where several mappings tie.

## Branch ex-qd (base: origin/claude/brain-roles) — quality-diversity search for decision alternatives

Question: given a fixed number of evaluations, does MAP-Elites produce a better set of different good
options than random search or restarted hill climbing, and what does it cost in the single best option?
Data: bench/data/nk.json from a deterministic generator: an NK landscape with N = 20 binary choices,
K = 3 (each choice's contribution depends on itself and the next 3, cyclic), contribution tables drawn
uniformly in [0, 1] with the stored seed; fitness = mean contribution, in [0, 1]. 10 run seeds.
Behaviour descriptor (the "kind" of option): (number of 1s in the first 10 choices, number of 1s in the
last 10 choices), an 11 x 11 grid.
Budget: 20000 fitness evaluations per method per seed.
Method (pure Python): MAP-Elites: 500 random initial solutions, then repeatedly pick a uniform random
elite and flip each bit with probability 1/20 (at least one flip); keep the best per cell.
Baselines: (b1) random search: 20000 uniform random solutions; (b2) hill climbing with restarts: from a
random start, accept a random single-bit flip if fitness does not drop, restart after 200 rejected
flips in a row. Each baseline's archive is filled from every solution it evaluated, with the same cells.
Measure per seed, then mean: coverage (filled cells / 121), QD-score (sum of elite fitness over filled
cells), max fitness.
Criteria:
1. MAP-Elites QD-score >= 1.2 x random search's.
2. MAP-Elites QD-score >= 1.2 x hill climbing's.
3. MAP-Elites max fitness >= hill climbing's max - 0.02.
Predicted weakness: random search cannot reach corner cells (few 1s or many), so coverage favours
MAP-Elites by construction; hill climbing may find a higher single best (criterion 3).

## Branch ex-causal (base: origin/claude/brain-roles) — causal Bayesian networks for decisions

Question: does adjusting with a causal graph predict the effect of an intervention better than
conditional probabilities, and does it refuse when the effect cannot be identified?
Data: bench/data/causal.json from a deterministic generator: four structural causal models over binary
variables with Korean names, each with its true DAG, CPTs, the treatment and outcome, and n = 5000
observational samples (seed stored). The true effect ATE = P(Y=1|do(X=1)) - P(Y=1|do(X=0)) is computed
exactly from the CPTs and stored.
- A (observed confounding): 스트레스 -> 수면, 스트레스 -> 실수, 수면 -> 피로 -> 실수, 카페인 -> 수면;
  X = 수면, Y = 실수. The confounder must change the naive estimate by >= 0.08 (generator checks and
  re-draws CPTs from the next seed if not; record this in the file).
- B (hidden confounder, not identifiable): latent U -> 수면, U -> 실수, 수면 -> 실수, U not in the data.
- C (front door): latent U -> 수면, U -> 실수, 수면 -> 피로 -> 실수, 피로 observed.
- D (no confounding, control): 수면 -> 피로 -> 실수, 카페인 -> 피로.
Method: `pgmpy` (PyPI) if it installs without torch; otherwise numpy. With the true DAG (latents
marked): find a back-door adjustment set; else a front-door set; else report "not identifiable" with no
number (design: this is not the complete ID algorithm). Estimate by the adjustment formula from the
samples. Also learn the DAG of case A from the samples with the PC algorithm (chi-square tests,
significance 0.01) and repeat the estimate on the learned graph.
Baseline: naive P(Y=1|X=1) - P(Y=1|X=0) from the samples.
Criteria:
1. A, true DAG: |estimate - ATE| <= 0.03 and <= half the baseline's error.
2. C: |estimate - ATE| <= 0.04.
3. B: the method reports not identifiable (pass/fail).
4. D: both method and baseline within 0.03 (control).
5. A, PC-learned DAG: |estimate - ATE| <= 0.05.
Predicted weakness: PC may leave edges unoriented or wrong at n = 5000 (criterion 5); report the
learned edges against the true ones.

## Branch ex-incr (base: origin/claude/brain-roles) — incremental computation over the structure graph

Question: when one connection of the structure changes, can dependency-tracked recomputation update a
graph computation much faster than recomputing everything, and with identical results?
Data: the model's own structure, loaded with `brain.load.load()` (722 regions, 854 connections at the
base; directed connections one way, undirected both ways). New file bench/data/incr_changes.json from a
deterministic generator: 200 single changes applied in sequence (100 removals of an existing
connection, 100 additions of a new connection between existing regions, interleaved, seeded), plus 20
"hub" changes that each add or remove a connection at one of the 5 regions with the highest degree.
Computation: for every region, the set of regions reachable within 3 hops.
Method (pure Python): an incremental engine with dependency tracking in the style of Adapton: each
region's k-hop reach set is a memoised node that records which neighbours' (k-1)-hop sets it read; a
change marks dependents dirty and only dirty nodes are recomputed (re-use unchanged results).
Baseline: full recomputation of every region's 3-hop set after each change.
Measure: equality of results after each change; time per change (median over 5 repeated runs of the
whole sequence); peak memory reported (tracemalloc) for both.
Criteria:
1. results identical to full recomputation after all 220 changes (220/220).
2. median time per change over the 200 ordinary changes <= full recomputation / 5.
3. hub changes: median time per change <= 1.5 x full recomputation (bounded overhead).
Predicted weakness: hubs make one change reach much of the graph, so the engine's bookkeeping can cost
more than recomputing (criterion 3); memory grows with stored dependencies.
