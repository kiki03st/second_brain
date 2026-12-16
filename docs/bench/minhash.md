# calc-minhash: MinHash and MinHashLSH against exact character 2-gram Jaccard

Criteria: `docs/bench/criteria.md` (calc-minhash). Run: `python bench/minhash.py`.

## What was measured

- Technique (`brain/calc/minhash.py`): datasketch 2.0.0 MinHash, 128 permutations, seed 1, over the
  character 2-gram shingles of `brain/calc/baseline.char_bigrams` (lowercased, whitespace removed);
  datasketch MinHashLSH at threshold 0.5 (it chose b = 25 bands of r = 5 rows) for candidate search,
  each candidate then checked with exact Jaccard.
- Baseline (`brain/calc/baseline.py`): exact Jaccard of the same 2-gram sets.
- Decision per pair: `identical` at 1.0, `separate` (similar but not identical, store separately)
  at >= 0.5, else `distinct`. Agreement = same decision from the estimate and from exact Jaccard.
- Small scale: all 1,770 pairs of the 60 shared episodes (`bench/data/episodes.json`, fixed in the
  first commit of calc-bm25, which this branch starts from). Times are the median of 20 runs and
  include building the 2-gram sets (both) and the signatures (MinHash).
- Large scale: 20,000 episodes from `bench/data/gen_large.py` (committed before any code: each a
  shared episode with 0-6 random word replacements, insertions, deletions or digit changes, seed
  20261216; sha256 of the texts printed by the script), 100 probe items (seed 7). Truth = every item
  with exact Jaccard >= 0.5 to the probe. One timed run per step.

## Output (exact)

```
small scale: 60 episodes, 1770 pairs, threshold 0.5, 128 permutations, seed 1

| measure | exact | minhash |
|---|---|---|
| pairs decided distinct | 1765 | 1765 |
| pairs decided separate | 5 | 5 |
| pairs decided identical | 0 | 0 |
| all-pairs time, median of 20 (ms) | 2.27 | 3.25 |
agreement on all pairs: 1770/1770 = 1.0000
agreement on pairs either method flags as not distinct: 5/5 = 1.0000

large scale: 20000 generated episodes (generated in 0.08 s), 100 probes, true pairs (exact J >= 0.5) = 10883, LSH candidates checked = 11780

| step | seconds |
|---|---|
| 2-gram sets for all items (shared by both) | 0.084 |
| brute force: exact Jaccard, 100 probes x 20000 | 2.713 |
| MinHash signatures for all items | 0.523 |
| LSH index build | 0.711 |
| LSH query + exact check of candidates, 100 probes | 0.038 |
speedup, query phase only (brute / LSH query): 72.2x
speedup, LSH including signatures and index (brute / all LSH steps): 2.13x
recall of true pairs: 9160/10883 = 0.8417

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | agreement with exact on all pairs >= 95% | 1.0000 (1770/1770) | met |
| 2 | small scale: exact within 2x of minhash or faster | exact 2.27 ms, minhash 3.25 ms (exact/minhash = 0.700) | met |
| 3a | large scale: LSH >= 10x faster, query phase | 72.2x | met |
| 3b | large scale: LSH >= 10x faster, including signatures and index | 2.13x | lower than expected |
| 3c | large scale: recall of true >= 0.5 pairs >= 0.9 | 0.8417 | lower than expected |
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | agreement with exact on all pairs >= 95% | 1.0000 (1770/1770) | met |
| 2 | small scale: exact within 2x of MinHash or faster | exact 2.3 ms vs MinHash 3.2 ms | met (exact is faster, as predicted) |
| 3 | large scale: LSH >= 10x faster than brute force | 72x for the queries alone; 2.1x counting signatures and index build | met for queries only; lower than expected end to end |
| 3 | large scale: recall of true >= 0.5 pairs >= 0.9 | 0.8417 (9160/10883) | lower than expected |

Criterion 3 asks for both speed and recall; recall falls short, so criterion 3 as a whole is
lower than expected.

## What limits these numbers

- Criterion 1 says little: among the 60 shared episodes only 5 pairs reach 0.5 (the near-duplicate
  pairs e51-e60) and the other 1,765 are far apart, so agreement is easy. On the 5 pairs that count,
  both methods agree 5/5.
- Recall by exact Jaccard band (measured with the same data and seeds, not printed by the
  benchmark): 0.50-0.60 found 2487, missed 1442 (0.633); 0.60-0.70 found 2611, missed 278 (0.904);
  0.70-0.80 1687 / 3 (0.998); >= 0.80 2375 / 0 (1.000). The misses sit just above the threshold,
  where LSH's S-curve with b = 25, r = 5 gives about 0.5-0.9 hit probability. The generator puts
  36% of the true pairs in the 0.5-0.6 band; with fewer borderline pairs recall would be higher
  (inferred). A lower LSH threshold would raise recall at more candidates; not tried, the criteria
  fix 0.5.
- Speed: the 72x query speedup needs signatures (0.53 s) and the LSH index (0.76 s) built first; for
  one batch of 100 probes that costs more than the queries save, so end to end LSH is only about 2x faster.
  The index pays off when it is built once and queried many times (inferred). Timings are single
  runs on a shared machine; two earlier runs gave 65.4x / 2.01x and 62.8x / 1.99x.
- The generated set comes from 60 bases, so each probe has on average 109 true near-duplicates;
  real episode stores would have far fewer (inferred), which changes the candidate counts.
