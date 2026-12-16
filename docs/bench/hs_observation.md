# hs-observation: rule-based consolidation of facts into observations

Criteria: `docs/bench/hs_criteria.md`, branch hs-observation (fixed in the first commit, before code).
Code: `brain/calc/hs_observation.py`. Benchmark: `python bench/hs_observation.py`. Tests:
`tests/test_calc_hs_observation.py`.

## What was measured

- Data: `bench/data/facts.json`, written by `bench/data/gen_facts.py` (seed 20261216): 305 facts
  over 50 keys (subject, attribute), Korean strings. Ten scripted patterns, five keys each: stable,
  long stable, one change, late change, two changes, revert (A -> B -> A), ends after a change,
  ends unchanged, many changes, change then ends. Expected effects: 50 create, 180 repeats,
  60 changes, 15 ends. Runs are distinct within a key. A seeded shuffled-arrival order of the
  same 305 facts.
- Text dedup: the 60 episodes of `bench/data/episodes.json` (copied unchanged from
  origin/claude/calc-bm25), all 1770 pairs; positives are the five near-duplicate pairs e51-e60
  (`bench/data/dedup_pairs.json`).
- Criterion 1: effect of each fact fed in true run order, against the generator's label.
- Criterion 2: current value per key after feeding the shuffled arrival, against the generator's
  final value; baseline = value of the raw fact whose text best matches "subject attribute" by
  character 2-gram Jaccard, ties to the first arrival.
- Criterion 3: number of observations / number of raw facts stored by the baseline.
- Criterion 4: pairs with character 2-gram Jaccard >= 0.6, precision and recall.

## Output of `python bench/hs_observation.py`

```
facts 305, keys 50, episodes 60 (1770 pairs)

| measure | value |
|---|---|
| effect accuracy, run order | 1.0000 (305/305) |
|   create | 50/50 |
|   repeats | 180/180 |
|   changes | 60/60 |
|   ends | 15/15 |
| effect labels on shuffled arrival equal to run-order labels (no criterion) | 0.5016 |
| current value, shuffled arrival: observations | 1.0000 (50/50) |
| current value, shuffled arrival: baseline (2-gram best fact) | 0.5600 (28/50) |
| current value, run-order arrival: baseline (no criterion) | 0.4000 (20/50) |
| ended flag, shuffled arrival (no criterion) | 50/50 |
| whole observation equal to expected (no criterion) | 50/50 |
| observations equal for run-order and shuffled arrival | True |
| stored items: observations / raw facts | 50/305 = 0.1639 |
| text dedup predicted pairs | 5 |
| text dedup precision | 1.0000 |
| text dedup recall | 1.0000 |
|   Jaccard e51-e52 | 0.6364 |
|   Jaccard e53-e54 | 0.8750 |
|   Jaccard e55-e56 | 0.6800 |
|   Jaccard e57-e58 | 0.7917 |
|   Jaccard e59-e60 | 0.8000 |

| criterion | number | verdict |
|---|---|---|
| 1. effect accuracy >= 0.95, run order | 1.0000 | met |
| 2. current value >= baseline + 0.3 and >= 0.95, shuffled | 1.0000 vs 0.5600 | met |
| 3. observations <= 30% of raw facts | 0.1639 | met |
| 4. dedup precision >= 0.9 and recall >= 0.8 | P 1.0000 R 1.0000 | met |
```

## Verdicts (measured)

1. Effect accuracy in run order: 1.0000 (305/305) -> met.
2. Current value on shuffled arrival: 1.0000 vs baseline 0.5600 (+0.44) -> met.
3. Observations / raw facts: 50/305 = 0.1639 -> met.
4. Text dedup: precision 1.0000, recall 1.0000 (5 predicted, 5 true, 1770 pairs) -> met.

## What limits these numbers

- Criteria 1-3 are close to true by construction, as stated in advance: the generator scripts
  the same four effects the rule implements, runs are distinct within a key, and the data has no
  noise (no misspelled subjects, no conflicting facts in the same run, no value given in other
  words). They show the rule is implemented correctly and is order-independent (the observations
  from run-order and shuffled arrival are identical), not that it handles real records.
- The effect label of a fact depends on arrival order: on the shuffled arrival only 0.5016 of
  the labels equal the run-order labels (no criterion). Only the final state is order-independent.
  A fact with an earlier run arriving late is labelled "changes" but does not change the value.
- The baseline's 0.56 depends on the data mix: 15 of the 50 keys never change value, so any fact
  answers them; on run-order arrival the same baseline scores 0.40.
- Criterion 4 met, but the labels it is measured against are doubtful (inferred): every
  "near-duplicate" pair states a different fact (staging vs production server, March vs April
  report, Android vs iOS, users vs orders table, English vs Japanese subtitles). Merging them as
  "repeats" would lose the detail that distinguishes them; hindsight's LLM verdict exists to
  reject exactly such pairs, and a 2-gram threshold cannot. Margins are thin for one pair:
  e51-e52 is 0.6364 against the 0.6 threshold. The dataset has no paraphrased true duplicates,
  so recall on real rewordings is not measured. Per the rules the labels were left as written.
- No timing criterion; none measured.
