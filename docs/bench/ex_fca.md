# ex-fca: formal concept analysis for memory categories

Criteria: `docs/bench/ex_criteria.md`, section "Branch ex-fca" (committed before the code).
Code: `brain/calc/ex_fca.py`. Benchmark: `python bench/ex_fca.py`. Tests: `tests/test_calc_ex_fca.py`.

## What was measured

- Data: `bench/data/fca_items.json` (80 items, 48 attribute tokens, 8 hidden categories of 6-10
  members, 14 items in two categories, 26 in none, 12 of those carrying one defining attribute of a
  category as a near miss) and `bench/data/fca_items_noisy.json` (same items, each defining-attribute
  token dropped with probability 0.1). Generator `bench/data/gen_fca_items.py`, seeds 20261216 and
  20261217 stored in the files.
- FCA: every formal concept by Next Closure (batch), and by adding items one at a time
  (incremental). Categories reported: extent >= 3, intent >= 2, largest intent per extent.
- Baseline: average-linkage agglomerative clustering on Jaccard distance, cut 0.5; clusters of
  size >= 3.
- Recall: a true category is recovered if a reported extent has Jaccard >= 0.8 with its members.

## Benchmark output (exact)

```
ex-fca: formal concept analysis vs average-linkage (Jaccard, cut 0.5)

| measure | clean | noisy |
|---|---|---|
| items / attributes | 80 / 48 | 80 / 48 |
| formal concepts (all) | 179 | 188 |
| FCA reported categories (extent>=3, intent>=2) | 19 | 24 |
|   of which match a true category (J>=0.8) | 8 | 9 |
| FCA recall (recovered / 8) | 1.000 | 1.000 |
| FCA best Jaccard per category c1..c8 | 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 | 0.88 1.00 1.00 0.89 1.00 1.00 0.89 0.89 |
| two-category items inside both recovered extents | 14 / 14 | 13 / 14 |
| baseline clusters (all / size>=3) | 59 / 2 | 62 / 1 |
| baseline recall (recovered / 8) | 0.000 | 0.000 |
| baseline best Jaccard per category c1..c8 | 0.00 0.30 0.00 0.00 0.00 0.00 0.33 0.00 | 0.00 0.30 0.00 0.00 0.00 0.00 0.00 0.00 |
| supplementary: baseline recall / size at cut 0.6 | 0.000 / 6 | 0.000 / 4 |
| supplementary: baseline recall / size at cut 0.7 | 0.250 / 10 | 0.125 / 10 |
| supplementary: baseline recall / size at cut 0.8 | 0.500 / 11 | 0.750 / 11 |
| incremental == batch (sorted order + 3 shuffled orders) | 4 / 4 | 4 / 4 |
| cross-check: batch == `concepts` package lattice | True | True |
| time batch Next Closure, median of 7 (ms) | 9.78 | 10.06 |
| time incremental, median of 7 (ms) | 1.31 | 1.34 |
| time baseline clustering, median of 3 (ms) | 11.9 | 11.4 |

Timings are wall-clock on this machine and vary between machines.

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | clean: FCA recall >= 0.9 and >= baseline + 0.2 | FCA 1.000, baseline 0.000 | met |
| 2 | clean: reported categories <= 24 | 19 | met |
| 3 | incremental == batch, clean and noisy | clean 4/4, noisy 4/4 | met |
| 4 | noisy: FCA recall >= 0.7 | 1.000 | met |

Reported FCA categories, clean (extent size: intent):
  3: 시간대:아침, 시간대:저녁
  9: 감정:설렘, 사람:연인, 활동:여행
  3: 사람:의사, 장소:공원
  8: 사람:동료, 장소:회사, 활동:회의
  10: 시간대:아침, 장소:헬스장, 활동:운동
  3: 시간대:아침, 장소:헬스장, 장소:회사, 활동:운동
  10: 감정:피곤, 시간대:밤, 장소:회사
  7: 감정:불안, 장소:도서관, 활동:공부
  3: 감정:피곤, 사람:의사, 시간대:밤, 장소:회사
  4: 사람:의사, 장소:회사
  3: 장소:학교, 장소:회사
  6: 사람:엄마, 장소:집, 활동:식사
  4: 장소:회사, 활동:요리
  9: 감정:평온, 장소:공원, 활동:산책
  3: 사람:의사, 시간대:아침, 장소:헬스장, 활동:운동
  9: 사람:친구, 장소:카페
  4: 감정:설렘, 시간대:저녁
  3: 감정:설렘, 사람:연인, 시간대:저녁, 활동:여행
  3: 감정:피곤, 시간대:밤, 장소:바다, 장소:회사
Reported FCA categories, noisy (extent size: intent):
  7: 감정:설렘, 사람:연인, 활동:여행
  8: 감정:설렘, 사람:연인
  3: 사람:의사, 장소:공원
  7: 장소:회사, 활동:회의
  10: 시간대:아침, 장소:헬스장, 활동:운동
  3: 시간대:아침, 장소:헬스장, 장소:회사, 활동:운동
  10: 감정:피곤, 시간대:밤, 장소:회사
  7: 감정:불안, 장소:도서관, 활동:공부
  3: 감정:피곤, 사람:의사, 시간대:밤, 장소:회사
  4: 사람:의사, 장소:회사
  3: 장소:학교, 장소:회사
  6: 사람:엄마, 활동:식사
  4: 사람:엄마, 장소:집, 활동:식사
  6: 사람:동료, 활동:회의
  5: 사람:동료, 장소:회사, 활동:회의
  3: 장소:회사, 활동:요리
  8: 감정:평온, 활동:산책
  8: 장소:공원, 활동:산책
  7: 감정:평온, 장소:공원, 활동:산책
  3: 사람:의사, 시간대:아침, 장소:헬스장, 활동:운동
  8: 사람:친구, 장소:카페
  3: 사람:연인, 시간대:저녁
  3: 감정:설렘, 시간대:저녁
  3: 감정:피곤, 시간대:밤, 장소:바다, 장소:회사
```

## Verdicts

1. Clean recall: **met**. FCA recovers 8/8 (every best Jaccard 1.00); baseline 0/8.
2. Reported categories <= 24: **met**, 19 (8 match a true category, 11 do not).
3. Incremental == batch: **met**, exact set equality in the sorted order and 3 shuffled orders, clean
   and noisy (179 and 188 concepts). The batch result also equals the lattice from the `concepts`
   package (cross-check only).
4. Noisy recall >= 0.7: **met**, 8/8 (best Jaccards 0.88-1.00).

## Design choices where the criteria left details open

- Incremental algorithm: not AddIntent itself but the equivalent intersection update (the intents
  of a context are the intersections of item intents plus the full attribute set; adding an item
  adds each old intent intersected with the item's attributes). Produces the same concept set; it
  does not build the lattice's cover edges.
- The attribute universe is fixed up front (all attributes carried in the file) for both batch and
  incremental, so the bottom concept (no items, all attributes) is the same in both.
- "Maximal by intent among those with the same extent" is automatic in a full concept set (each
  extent has one intent); the filter is still implemented.
- Baseline cut: merge while the closest average distance is <= 0.5 (scipy `fcluster` "distance"
  convention); ties broken by item order.
- Generator: fillers come only from attributes that define no category, so a filler can never make
  an item a hidden member; the generator asserts membership == carrying the full defining set.
  Category c1 and c2 share 장소:회사. The noise drops any defining-attribute token in any item
  (including near-miss tokens), not only the item's own categories.
- Extra measures (not criteria): two-category items found in both recovered extents (clean 14/14,
  noisy 13/14), and the baseline at cuts 0.6-0.8 (labelled supplementary).

## What limits these numbers

- The data is favourable to FCA by construction: every member carries its category's full defining
  set exactly, and fillers never overlap defining attributes. Real memory tags would be fuzzier.
- The realised dropout is lower than nominal: 12 of 207 defining tokens dropped (5.8%, not 10%).
  Recall 1.0 on noisy data also relies on the 0.8 Jaccard threshold: losing one member of 9 still
  counts, and the 2-of-3-attribute sub-concepts (e.g. 사람:엄마, 활동:식사) catch members that lost
  the third attribute. The predicted split did happen (c1, c3, c7, c8 each appear as two or three
  overlapping concepts on noisy data, size rising from 19 to 24, right at the limit).
- The baseline's 0/8 is mostly the fixed cut, not clustering as such (inferred): mean within-category
  Jaccard similarity is 0.30-0.39 (distance 0.61-0.70), so a 0.5 cut merges almost nothing (59
  clusters of 80 items). At cut 0.8 it reaches 0.50 (clean). Even then it cannot put an item in two
  categories.
- Precision is not a criterion: 11 of 19 clean reported categories are not true categories (filler
  co-occurrences such as 사람:의사 + 장소:회사, or a category plus one filler on a few items). FCA alone
  does not tell them apart from real ones except by size.
- One dataset, one seed; 80 items is small. Timings are wall-clock medians on this machine and are
  machine-dependent.
