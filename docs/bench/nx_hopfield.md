# nx-hopfield result: modern Hopfield and HDC recall of traces

Criteria: `docs/bench/nx_criteria.md` (branch nx-hopfield), fixed in the first commit with the data.
Code: `brain/calc/nx_hopfield.py` (standard library only). Benchmark: `python bench/nx_hopfield.py`.

## What was measured

- Data: `bench/data/traces.json` from `bench/data/gen_traces.py` (seed 20261216). Traces are
  (kind, region, context, run_bucket) with vocabularies of 6 Korean words, 40 region ids sampled from
  `brain/data/regions`, 30 Korean words and 20 buckets. 200 stored traces (150 random, 50 "twins"
  that differ from one of the 150 in exactly one field). Cues: 200 partial (one field missing;
  cues whose three fields also match another trace were skipped, as they belong to the ambiguous
  set), 200 noisy (one field missing, one other replaced by a wrong value; not filtered, labelled
  unique / tied / lost from field counts), 50 ambiguous (the three shared fields of a twin pair).
- Accuracy: the answer must be the source trace (ambiguous: either trace of the pair).
- Hopfield: 96-dim one-hot code, rows L2-normalised, 3 updates xi <- X^T softmax(beta X xi), answer
  = argmax dot with the final state (ties to the lowest index). beta 8 and beta 1.
- HDC: D = 10000 bipolar vectors (codebook seed 1), trace = sign of the sum of bind(field, value)
  (a zero sum takes the sign of a fixed seeded tie-break vector: design), recall = highest cosine.
  Single-vector store: M = sum of bind(id_n, trace_n) over the first N traces, kept as integers
  (not thresholded: design), trace ids from seed 2; region recovered by unbinding id and field and
  taking the region value with the highest dot product.
- Baseline: count matching fields, highest count wins, ties to the lowest index.

## Output (exact)

```
Dataset: 200 stored traces; cues: 200 partial, 200 noisy, 50 ambiguous. HDC D = 10000.

Accuracy (answer is the source trace; ambiguous: either trace of the pair)

| method | partial | noisy | ambiguous |
|---|---|---|---|
| baseline (count) | 1.000 | 0.445 | 0.980 |
| Hopfield beta 8 | 0.985 | 0.065 | 1.000 |
| Hopfield beta 1 | 0.000 | 0.000 | 0.020 |
| HDC item memory | 1.000 | 0.445 | 1.000 |

Noisy cues by difficulty label (correct / count)

| method | unique | tied | lost |
|---|---|---|---|
| baseline (count) | 43/43 | 46/152 | 0/5 |
| Hopfield beta 8 | 1/43 | 12/152 | 0/5 |
| Hopfield beta 1 | 0/43 | 0/152 | 0/5 |
| HDC item memory | 43/43 | 46/152 | 0/5 |

Single-vector HDC store: region recovered after unbinding trace id and field

| N | 10 | 25 | 50 | 100 | 200 |
|---|---|---|---|---|---|
| accuracy | 1.000 | 1.000 | 1.000 | 0.900 | 0.745 |

Supplementary (not a criterion): Hopfield beta 8 accuracy after 1, 2, 3 update steps, and the
mean softmax weight on the source trace at the first step

| set | 1 step | 2 steps | 3 steps | mean first-step weight on source |
|---|---|---|---|---|
| partial | 1.000 | 1.000 | 0.985 | 0.588 |
| noisy | 0.410 | 0.290 | 0.065 | 0.130 |

Ambiguous cues: share of final Hopfield states whose top-2 dot products differ by < 0.05

| beta 1 | 1.000 |
| beta 8 | 0.980 |

Verdicts

1. partial cues: Hopfield beta 8 0.985, HDC 1.000; need each >= 0.95 and >= baseline 1.000 - 0.02 = 0.980: met
2. noisy cues: Hopfield beta 8 0.065; need >= baseline 0.445 - 0.02 = 0.425: lower than expected
3. single-vector HDC store at N = 50: 1.000; need >= 0.9: met
4. ambiguous cues, beta 1: blend share 1.000; predicted >= 0.5, report only: prediction held (weakness confirmed)
```

## Verdicts

1. Partial cues: met. Hopfield beta 8 0.985 (3 misses out of 200), HDC 1.000, baseline 1.000.
2. Noisy cues: lower than expected, by far. Hopfield beta 8 0.065 against the baseline's 0.445
   (needed >= 0.425). Even on the 43 noisy cues whose answer is unique by field count it gets 1.
   HDC item memory, not part of this criterion, ties the baseline exactly (0.445).
3. Single-vector HDC store at N = 50: met, 1.000 (0.900 at N = 100, 0.745 at N = 200).
4. Ambiguous cues at beta 1: blend share 1.000, so the predicted weakness (>= 0.5) is confirmed. At
   beta 8 the share is still 0.980, because a twin pair is matched exactly equally by its cue.

## Why criterion 2 fails (measured mechanism, cause inferred)

With two correct fields out of four, the source trace's dot product with the cue is only one field
above the many traces that share one frequent value (kind has 6 values, so about 33 traces share
any kind). At beta 8 the first step puts a mean softmax weight of 0.130 on the source (0.588 for
partial cues), so the state moves towards the centroid of the traces sharing the frequent values,
and each further step moves it further: accuracy on noisy cues is 0.410, 0.290 and 0.065 after 1,
2 and 3 steps (supplementary table). This is the metastable-state behaviour of modern Hopfield
networks when beta is small relative to the pattern separation; beta 8 is too low for this code
(a one-field difference is 0.289 in dot product, 2.3 in beta-scaled logits). Inferred, not tested:
a larger beta would approach the counting baseline, since the first step is a softmax over the
same field counts. beta was not changed, per the criteria.

## Limits

- On symbolic data both methods can at best tie counting, as stated in advance; HDC item memory
  ties it on every cue set here, because with D = 10000 the cosine ranks traces in the same order
  as the field count.
- Noisy cues are hard by construction: only 43 of 200 have a unique best trace by field count, 152
  are tied with other traces (any method that is right there is right by its tie-break), and 5 are
  "lost" (another trace matches more fields). The noisy accuracy ceiling for a count-based method is
  therefore well below 1.
- Dataset defect, left as is: ambiguous cue 42 (kind 성공, context 회고, run_bucket 5) matches three
  stored traces (24, 49, 192), not two; the generator did not check for a third. Its answer lists
  only 49 and 192, so the baseline's choice of 24 (lowest index) counts as a miss: this is the
  baseline's 0.980 on ambiguous cues.
- Hopfield's 3 partial misses come from the iteration drift above, not from ties.
- One dataset, one seed per codebook; the HDC store numbers would vary somewhat with other seeds.
