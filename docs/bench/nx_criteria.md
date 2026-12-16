# Free technique experiments (third round): expected effects and pass criteria (fixed before implementation)

Goal (the human's words): "7개 브랜치 실험" (the seven candidates proposed after the third search: FSRS, MemoryBank, W-TinyLFU/ARC, ontology cardinality, Kiwi similarity with a contrast veto, Hopfield/HDC, change-point detection and non-stationary bandits).
Each technique gets its own branch, a pure implementation, a benchmark with a fixed dataset, and a
verdict: did it reach the expected effect below, or come in lower?

## Rules for every branch

1. Branch from `claude/brain-roles` (or from the branch named under "base"). Name: `claude/calc-nx-<name>`.
2. First commit on the branch: this file, copied to `docs/bench/nx_criteria.md`, plus the benchmark
   dataset(s) under `bench/data/`. Nothing else. This proves the criteria and data came before the
   code. Do not edit them afterwards. If a dataset item turns out to be mislabelled, leave it, and
   report it in the result file.
3. Datasets are written by hand (or by a deterministic generator script committed in the same first
   commit), in Korean where the item is text, and MUST include the cases where the technique is
   expected to fail or not help (listed per branch). Never tune a dataset to the implementation.
4. Implementation: pure functions in `brain/calc/nx_<name>.py` (no file IO, no global state, no clock,
   deterministic: any randomness takes an explicit seed). Standard library plus only the packages
   named for that branch (`kiwipiepy`, `rdflib`, `datasketch` are installed). Do not wire anything into
   `brain/run.py`, the CLI or the role files: this is an experiment, kept off the existing path, so
   every existing test and command output stays byte-identical.
5. Baseline: each branch also implements the baseline named for it, in the same module or
   `brain/calc/baseline.py`, and the benchmark runs both on the same data.
6. Benchmark: `bench/nx_<name>.py`, runnable as `python bench/nx_<name>.py` from the repo root, prints a
   table of numbers and the verdict per criterion. Its exact output is saved to
   `docs/bench/nx_<name>.md` together with: what was measured, the dataset size, the numbers, the
   verdict per criterion (met / lower than expected / not measurable, and why), and anything that
   limits what the number means. Numbers are measured; anything else is labelled inferred.
7. Tests: `tests/test_calc_nx_<name>.py` checks the functions' behaviour on small cases. The whole suite
   (`python -m pytest -q`) must pass.
8. Commit messages in English, imperative, ending with the two trailer lines the session uses:
   ```
   Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   Claude-Session: https://claude.ai/code/session_01PZqDBnHHb8HjQ8guH2xEkf
   ```
   No model names anywhere else. Push with `git push -u origin claude/calc-nx-<name>`.
9. Report back: branch name, head commit, the benchmark's printed table, each criterion's verdict
   with its number, and anything that went wrong. Do not soften a lower-than-expected result.




## Scope

All methods are LLM-free and need no downloaded model. Packages allowed beyond the earlier ones, only on
the branch that names them: `fsrs` (6.3.4, from PyPI), `pyshacl` (from PyPI), `numpy` (installed).
Kiwi's built-in CoNg model (kiwipiepy 0.26, `Kiwi().morpheme_similarity`) is allowed on nx-contrast.
Where a constant is in days and this model counts runs, 1 run = 1 day (design).

## Branch nx-fsrs (base: origin/claude/brain-roles) — FSRS and MemoryBank as review schedulers

Question: does a per-memory forgetting model choose better what to rehearse than fixed rules?
New data: bench/data/review_sim.json from a deterministic generator (seed in the file) describing a
hidden "true" memory model that is NOT FSRS and NOT MemoryBank, so neither method is tested on its own
assumptions: 300 items, item difficulty d in {easy, mid, hard}; true recall p = exp(-t / S_true);
initial S_true = 3 / 1.5 / 0.7 runs for easy/mid/hard; a successful review multiplies S_true by
2.5 / 2.0 / 1.5, a failed one by 0.5 (floor 0.3); review outcome ~ Bernoulli(p) with a seeded stream.
200 runs, review budget R = 5 items per run, items all introduced (reviewed once) at run 0..59 (5 per
run). Store the generator, its parameters and the seed; outcomes are drawn during the simulation from
the seed, identically for every scheduler (one random stream per item).
Schedulers (each sees only its own review log: times and pass/fail, never S_true or d):
(a) FSRS via the `fsrs` package, default parameters, desired_retention 0.9: each run review the R items
    with the lowest predicted retrievability (rating Good on pass, Again on fail).
(b) MemoryBank: R_pred = exp(-t/S), S starts at 1, S += 1 on each pass, t resets on review; on fail S
    stays (the paper defines no fail rule; design). Review the R lowest R_pred.
Baselines: uniform random R items; round-robin (least recently reviewed first).
Measure: mean true recall p over all introduced items, averaged over runs 100..199.
Criteria:
1. FSRS mean true recall >= round-robin + 0.05.
2. FSRS mean true recall >= uniform + 0.05.
3. MemoryBank mean true recall >= round-robin + 0.05.
4. FSRS calibration: over all reviews in runs 100..199, binned by predicted R in 0.1 bins, the
   review-count-weighted mean |predicted - observed pass rate| <= 0.1.
Predicted weakness: default FSRS parameters are fitted to human Anki data, not this generator, so
criterion 4 may fail; with 300 items and 5 reviews per run, every scheduler is capacity-bound.

## Branch nx-tinylfu (base: origin/claude/calc-om-heat) — W-TinyLFU and ARC

Data: the base's bench/data/access.json (stationary, drift, burst phases), capacity 20 segments;
no new data.
(a) W-TinyLFU: window LRU of 1 entry (1% of 20 rounds down to 1; design minimum), main SLRU of 19
    (protected 80% = 15, probation 4); admission: a candidate evicted from the window replaces the
    main victim (probation LRU tail) only if its estimated frequency is higher. Frequency sketch:
    count-min, 4 rows x 64 counters, 4-bit saturating counters, seeded hashes; aging: halve all
    counters every 10 x capacity = 200 accesses.
(b) ARC (Megiddo & Modha) with c = 20, ghost lists B1, B2 of the standard sizes.
Baselines: LRU and the base's MemoryOS numbers (re-run).
Criteria, each method separately:
1. stationary hit rate >= LRU + 0.03.
2. drift hit rate >= LRU - 0.02.
3. burst hit rate >= LRU - 0.02.
Predicted: ARC stays close to LRU on Zipf (criterion 1 may fail); W-TinyLFU's tiny window may hurt
the burst phase.

## Branch nx-cardinality (base: origin/claude/calc-om-bitemporal) — ontology cardinality

Technique: declare per relation whether it is single-valued, as SHACL shapes (sh:maxCount 1) in
bench/data/schema.ttl; apply the base's invalidation rule only to relations with maxCount 1; for other
relations add edges without invalidating. Build the schema from the relation names in the base's
bench/data/edges.json according to their meaning (written by hand in the first commit with a one-line
reason per relation; do not read the query answers to decide). Also export each as-of snapshot of the
store to RDF and validate it with pySHACL against the schema.
Data: the base's edges.json and queries; plus the schema file.
Baselines: the base's rule (no schema) and its append-only store, re-run.
Criteria:
1. multi-valued as-of accuracy >= 0.9 (base: 0.333).
2. single-valued as-of accuracy not lower than the base's 0.939.
3. pySHACL reports a violation for every as-of snapshot in which the store returns two objects for a
   single-valued key (the base's 7 misses), and none for snapshots that are correct.
Predicted: criterion 2 stays at 0.939 because the late-arrival overlap is a different flaw; criterion 3
turns that flaw into a detected one.

## Branch nx-contrast (base: origin/claude/calc-om-dedup) — Kiwi similarity with a contrast veto

Technique: tokens = Kiwi tokens with tags NNG, NNP, NNB, VV, VA, SL, SN, MAG, plus negation words
(안, 못, 않, 없) kept as their own tokens. Soft match: two tokens match if equal, or if
morpheme_similarity >= 0.7 (lookup by form; if the form is ambiguous or unknown, no soft match).
soft score = mean of the two directions' average best-match score (a token's best match is 1.0 for
equal, the similarity if >= 0.7, else 0). Merge if soft score >= 0.8.
Contrast veto (keep apart even if the score passes): after greedy one-to-one alignment, any aligned
pair of different tokens where (i) both are numbers (SN) or (ii) both are NNP or both SL, or (iii) a
negation word is on one side only.
These constants (0.7, 0.8) are design; note that a quick probe on the base's dupes.json was run
before this branch (it found soft matching alone raised paraphrase recall to about 0.6-0.77 but near
false merges to about 0.7-0.9), so the base data is not held out.
New data (first commit): bench/data/dupes2.json, a NEW hand-written held-out Korean set written before
any code: >= 25 exact, >= 35 paraphrase (at least 15 using synonyms), >= 45 near-but-different (at
least 10 differing only in a number or date, at least 10 only in a named thing, at least 8 only by
negation, at least 10 only in a common noun or verb such as 스테이징/프로덕션, 성공/실패), >= 30
unrelated. Criteria are judged on dupes2.json; also report the base's dupes.json.
Baseline: the base's token Jaccard >= 0.75 rule.
Criteria (on dupes2.json):
1. near-but-different false merge rate <= 0.1.
2. paraphrase recall >= 0.6.
3. synonym-paraphrase recall >= baseline + 0.3.
Predicted weakness: contrasts between common nouns or verbs (스테이징/프로덕션, 성공/실패) are not
vetoed, and their similarity is high, so criterion 1 is at risk.

## Branch nx-hopfield (base: origin/claude/brain-roles) — modern Hopfield and HDC on traces

Traces: (kind, region, context, run_bucket), field values from small vocabularies (kind 6, region 40
taken from brain/data region ids, context 30, run_bucket 20). New data: bench/data/traces.json from a
deterministic generator: 200 stored traces; queries: 200 partial cues (one field missing), 200 noisy
cues (one field missing and one other field replaced by a wrong value), 50 ambiguous cues (matching two
stored traces equally). Expected answer = the stored trace (for ambiguous: either of the two).
(a) Modern Hopfield: one-hot concatenated field codes, rows L2-normalised; X = stored patterns; cue
    vector (missing field all zero, normalised); update xi <- X^T softmax(beta X xi), 3 iterations;
    answer = stored pattern with the highest dot product with the final xi. beta = 8; also report
    beta = 1.
(b) HDC: random bipolar vectors D = 10000 (seeded) per field name and per value; trace = bundle (sign of
    sum) of bind(field, value); memory item set = list of trace vectors; recall = trace vector with the
    highest cosine to the cue's bundle. Also the single-vector store: superpose N traces into one
    vector M, each trace keyed by a random trace id vector (bind(id, trace)); unbind with the id and
    clean up against the value codebook; report accuracy of recovering the region field for N in
    {10, 25, 50, 100, 200}.
Baseline: count matching fields, highest count wins, ties by lowest trace index.
Criteria:
1. partial cues: Hopfield (beta 8) and HDC accuracy each >= 0.95 and >= baseline - 0.02.
2. noisy cues: Hopfield (beta 8) accuracy >= baseline - 0.02 (it should not be worse than counting).
3. single-vector HDC store: region recovery >= 0.9 at N = 50.
4. ambiguous cues, beta 1: report the share of final states whose top-2 dot products differ by < 0.05
   (a blend); predicted >= 0.5 (weakness confirmed), no pass/fail.
Stated in advance: on symbolic data these methods can at best tie the counting baseline; the
interesting numbers are robustness (2) and capacity (3).

## Branch nx-bocpd (base: origin/claude/brain-roles) — change-point detection for monitoring

Data: bench/data/streams.json, deterministic generator: 100 Bernoulli streams (e.g. run failure flags)
of 1000 steps; each has 0-3 change points at random positions (>= 100 apart) with rate jumps of
magnitude drawn from {0.1, 0.2, 0.3, 0.5}; base rates in [0.05, 0.5]; 20 streams with no change.
(a) BOCPD (Adams & MacKay 2007) with Beta(1,1)-Bernoulli predictive, constant hazard 1/200, run-length
    truncated at 500; alarm when P(run length < 10) > 0.5, then a refractory period of 20 steps.
Baseline: two-window test: compare the failure rate of the last 30 steps with the previous 100; alarm
when |diff| >= 0.2, refractory 20.
A detection is an alarm within 50 steps after a true change; other alarms are false.
Criteria:
1. detection rate for jumps >= 0.3: >= 0.9.
2. false alarms per 1000 steps (all streams) <= 0.5.
3. mean delay for detected jumps >= 0.3 <= baseline's mean delay.
Predicted weakness: jumps of 0.1 mostly missed by both.

## Branch nx-bandit (base: origin/claude/brain-roles) — non-stationary Thompson sampling for decisions

Data: bench/data/bandits.json, deterministic generator: K = 5 Bernoulli arms, T = 5000 steps, 20 seeds
per scenario; scenarios: (S) stationary means; (A) abrupt: means re-drawn every 1000 steps; (D) drift:
means follow slow sinusoids with different phases.
Methods: (a) discounted TS (Beta posteriors, counts multiplied by gamma = 0.99 each step);
(b) sliding-window TS (window 300). Baselines: stationary TS (Beta(1,1)), epsilon-greedy 0.1 with
sample averages, and greedy on an exponential recency-weighted average with alpha = 0.1 (the
constant-step-size rule the calc-td branch uses for values).
Measure: mean dynamic regret (sum over steps of best mean - chosen mean), averaged over seeds.
Criteria:
1. scenario A: discounted TS regret <= 0.7 x stationary TS regret; same for sliding-window TS.
2. scenario D: each non-stationary TS regret <= epsilon-greedy's.
3. scenario S: each non-stationary TS regret <= 2.0 x stationary TS regret (the cost of forgetting).
Predicted weakness: in S, forgetting keeps exploring, so criterion 3 is the risk.
