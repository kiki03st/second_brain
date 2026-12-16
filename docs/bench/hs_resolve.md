# hs-resolve: hindsight-style entity resolution score

Criteria fixed in advance: `docs/bench/hs_criteria.md` (branch hs-resolve).
Code: `brain/calc/hs_resolve.py`. Benchmark: `python bench/hs_resolve.py`.
Data: `bench/data/mentions.json`, committed before the code.

## What was measured

Every unordered pair of the 122 hand-written mentions (30 entities, 7381 pairs, 198 true
pairs, 88 of them cross-script Hangul/Latin) is decided "same entity" or not by:

- resolve: pre-filter character 3-gram Jaccard (lower-cased) >= 0.3, then
  `0.5 * SequenceMatcher ratio + 0.3 * weighted Jaccard of co-mentions (1/sqrt(degree))
  + 0.2 * max(0, 1 - run_gap/7)`, merge if `round(score, 6) >= 0.6`;
- baseline: lower-cased texts with spaces removed are equal.

Pairwise precision, recall and F1 against the true entity ids; recall on cross-script pairs.

Design choices not fixed by the criteria (made before running, not tuned):
- a text shorter than 3 characters is its own single 3-gram (so "LA" = "LA", "TH" != "TH2");
- the 3-gram pre-filter uses the lower-cased text as is (spaces kept);
- degree of a co-mentioned entity = number of mentions in the dataset that list it;
- co-mentions are given as true entity ids (they stand for neighbours already resolved);
- the decision is pairwise, mention against mention; no clustering or transitive closure.

## Output (exact)

```
mentions 122, entities 30, pairs 7381, true pairs 198, cross-script true pairs 88

method       tp   fp   fn precision  recall     F1 xs-recall
baseline     31    2  167    0.9394  0.1566 0.2684    0.0000
resolve      24    4  174    0.8571  0.1212 0.2124    0.0000

false merges (4):
  'lateral nucleus' [lateral_amygdala] ~ 'basolateral nucleus' [basolateral_nucleus]  score 0.6635  3gram 0.765
  'lateral amygdala' [lateral_amygdala] ~ 'basolateral amygdala' [basolateral_nucleus]  score 0.9444  3gram 0.778
  '외측핵' [lateral_amygdala] ~ '기저외측핵' [basolateral_nucleus]  score 0.6398  3gram 0.333
  'thalamus' [thalamus] ~ 'hypothalamus' [hypothalamus]  score 0.6193  3gram 0.600
missed true pairs: 174 (145 stopped by the 3-gram pre-filter, 29 below the score threshold)

criteria
1. F1 >= baseline F1 + 0.3: 0.2124 vs 0.5684 -> lower than expected
2. precision >= 0.9: 0.8571 -> lower than expected
3. predicted weakness, cross-script recall < 0.5: 0.0000 -> met (weakness confirmed)
```

## Verdict per criterion

| # | criterion | measured | verdict |
|---|-----------|----------|---------|
| 1 | F1 >= baseline F1 + 0.3 | 0.2124 vs needed 0.5684 (baseline 0.2684) | lower than expected |
| 2 | precision >= 0.9 | 0.8571 | lower than expected |
| 3 | predicted weakness: cross-script recall < 0.5 | 0.0000 | met (weakness confirmed) |

The score does worse than the exact-normalised baseline on this data: F1 0.2124 vs 0.2684,
precision 0.8571 vs 0.9394, recall 0.1212 vs 0.1566.

## Why
Measured: per-pair scores from the same functions. The pairs that differ from the baseline
were listed by a one-off script, not by the benchmark; the false merges and the pre-filter
count are in the output above.

- A perfect name match alone scores 0.5, below the 0.6 threshold. It needs runs within
  about 3 of each other or shared co-mentions. Pairs the baseline gets and the score misses:
  "Python"/"python" (runs 3 and 30, 0.5957), "Seoul"/"SEOUL" (16 and 37, 0.5),
  "hypothalamus"/"Hypothalamus" (2 and 26, 0.5), "BM25"/"BM 25", "postgresql"/"Postgre SQL".
- The 3-gram pre-filter keeps spaces, so spacing variants fail it even when the score would pass:
  "RDFLib"/"rdf lib" (score 0.7615), "github"/"Git Hub" (0.8758), "bm25"/"BM 25" (0.7444).
- 145 of the 174 missed true pairs are stopped by the pre-filter: every cross-script pair
  (88) and abbreviations ("Amg"/"amygdala", "BLA"/"basolateral nucleus").
- The 4 false merges are all similar-named brain regions that share neighbours and runs:
  lateral vs basolateral nucleus (three surface forms, including the Korean 외측핵/기저외측핵)
  and thalamus/hypothalamus. Name similarity plus shared context is exactly what these
  distinct neighbouring regions have.
- What the score gets that the baseline does not: "locus coeruleus"/"locus ceruleus",
  "caudate nucleus"/"caudate", "lateral hypothalamic area"/"lateral hypothalamus" (exactly
  0.6), "postgresql"/"PostgreSQL 15"; and it correctly rejects the two baseline false merges
  "LA" (nucleus) / "LA" (city) and "Kiwi" (tokenizer) / "kiwi" (fruit).

## Limits

- One hand-written dataset of 122 mentions, written by the same agent that wrote the code;
  the mix of variant types (many cross-script and abbreviation pairs) sets the absolute recall.
  Different proportions would move every number; the direction of the findings above is
  per-pair and does not depend on the mix.
- Hindsight resolves a mention against stored entities (with their accumulated
  co-occurrences and last-seen time), not mention against mention, and its candidates come
  from its own retrieval; this pairwise setting is the criteria's simplification.
- The time term counts the gap in runs, as the criteria fix it; the run spacing in the data is a
  design choice and decides how often the 0.2 time term is available.
