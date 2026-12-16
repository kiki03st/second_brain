# Free technique experiments (third round, FSRS second attempt): expected effects and pass criteria (fixed before implementation)

Goal (the human's words): "7개 브랜치 실험" (the seven candidates proposed after the third search: FSRS, MemoryBank, W-TinyLFU/ARC, ontology cardinality, Kiwi similarity with a contrast veto, Hopfield/HDC, change-point detection and non-stationary bandits).
Each technique gets its own branch, a pure implementation, a benchmark with a fixed dataset, and a
verdict: did it reach the expected effect below, or come in lower?

## Rules for every branch

1. Branch from `claude/brain-roles` (or from the branch named under "base"). Name: `claude/calc-nx-<name>`.
2. First commit on the branch: this file, copied to `docs/bench/nx2_criteria.md`, plus the benchmark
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





## Why a second attempt

Branch calc-nx-fsrs (head 8b38000) measured nothing useful: its hidden model forgot in 0.7-3 runs while
each item could be reviewed only about once every 60 runs, so every scheduler's mean recall over runs
100-199 was below 0.01 and all differences were under 0.006. That was a dataset design error made
when the criteria were written, not a property of the methods. This attempt changes only the hidden
model's scale and the item count, and adds a second, standard review policy. It is reported as a
separate result; the first attempt's verdicts stay as they were.

## Branch nx-fsrs2 (base: origin/claude/calc-nx-fsrs)

Reuse the base's code in brain/calc/nx_fsrs.py where it fits; add new code in brain/calc/nx_fsrs2.py,
bench/nx_fsrs2.py, tests/test_calc_nx_fsrs2.py, docs/bench/nx_fsrs2.md. Packages: fsrs (installed on
the base), standard library.
New data: bench/data/review_sim2.json from a new deterministic generator (new seed, stored), same form
as the base's except: 100 items (34 easy, 33 mid, 33 hard), initial S_true = 10 / 5 / 2.5 runs,
pass multipliers 2.5 / 2.0 / 1.5, fail multiplier 0.5 with floor 1.0; 200 runs; budget R = 5 per run;
items introduced at runs 0..19 (5 per run); one seeded random stream per item, identical for every
scheduler.
Schedulers (each sees only its own log):
(a1) FSRS lowest-R: review the R items with the lowest predicted retrievability (as on the base).
(a2) FSRS due-first: items with predicted R <= 0.9 are due; review up to R due items with the
     HIGHEST predicted R first (rescue the ones still likely recalled); if fewer than R are due,
     leave the rest of the budget unused (design: FSRS reviews only due items).
(b1) MemoryBank lowest-R and (b2) MemoryBank due-first, same two policies with its own R_pred and
     the same 0.9 threshold.
Baselines: uniform random R; round-robin (least recently reviewed first).
Measure: mean true recall over all items, averaged over runs 100..199; also reviews spent.
Criteria:
1. the better FSRS policy: mean true recall >= round-robin + 0.05.
2. the better MemoryBank policy: mean true recall >= round-robin + 0.05.
3. FSRS (a2) calibration over its reviews in runs 100..199, 0.1 bins, count-weighted mean
   |predicted - observed pass rate| <= 0.1.
4. sanity: round-robin's mean true recall is between 0.2 and 0.9 (otherwise the setting again cannot
   separate the methods; report "not measurable" for 1-2 if this fails).
Predicted: lowest-R spends budget on forgotten items (as on the base), so due-first should be the
better policy for both; FSRS default parameters are still not fitted to this generator (criterion 3 at
risk).
