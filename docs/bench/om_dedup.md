# om-dedup: exact hash + Kiwi token Jaccard (agent-memory manage, mem0)

Criteria: `docs/bench/om_criteria.md`, branch om-dedup. Data: `bench/data/dupes.json` (fixed in the
first commit, before the code). Code: `brain/calc/om_dedup.py`. Run: `python bench/om_dedup.py`.

## What was measured

138 hand-written Korean sentence pairs: 22 exact duplicates (differ only in case or whitespace),
34 true paraphrases (16 word-order/particle/ending changes, 18 with synonyms, restructuring or a
converse verb),
48 near-but-different pairs (one detail changes the fact; 11 of them long sentences), 34 unrelated
pairs (most share one word). For each pair the method returns duplicate (same normalized text,
md5 as in mem0), supersede (token Jaccard >= 0.75 and one Kiwi token set contains the other),
merge (token Jaccard >= 0.75 otherwise) or keep. Tokens: Kiwi forms with tags NNG, NNP, VV, VA,
SL, SN, lower-cased, as a set. Baseline: character 2-gram Jaccard >= 0.6 (calc-hs-observation rule)
merges, otherwise keep. "False merge" = merge or supersede on a near pair.

## Output of `python bench/om_dedup.py`

```
pairs=138 exact=22 paraphrase=34 near=48 unrelated=34

| label | n | duplicate | supersede | merge | keep | any merge | base merge | mean token J | mean 2-gram J |
|---|---|---|---|---|---|---|---|---|---|
| exact | 22 | 22 | 0 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 |
| paraphrase | 34 | 0 | 16 | 0 | 18 | 0.471 | 0.324 | 0.647 | 0.414 |
| near | 48 | 0 | 6 | 10 | 32 | 0.333 | 0.667 | 0.702 | 0.670 |
| unrelated | 34 | 0 | 0 | 0 | 34 | 0.000 | 0.000 | 0.135 | 0.089 |

| criterion | expected | measured | verdict |
|---|---|---|---|
| 1. exact duplicates precision / recall | 1.0 / 1.0 | 1.000 / 1.000 | met |
| 2. near-but-different false merge rate | <= 0.1 | 0.333 | lower than expected |
| 3. paraphrase recall (merge or supersede) | >= 0.5 | 0.471 | lower than expected |
| 4. baseline false merge rate on near | >= 0.3 | 0.667 | met |

extra (no criterion): unrelated false merge rate 0.000; baseline paraphrase recall 0.324

near pairs merged by the method (id, action, token J, note):
  n05 supersede 1.000 negation
  n06 supersede 1.000 subject and recipient swapped
  n21 merge 0.857 long sentence, 사용자/주문
  n22 merge 0.857 long sentence, 스테이징/프로덕션
  n23 merge 0.875 long sentence, 3월/4월
  n24 merge 0.867 long sentence, 성공/실패
  n25 supersede 1.000 long sentence, roles swapped
  n26 merge 0.867 long sentence, 안드로이드/아이폰
  n27 merge 0.846 long sentence, 화요일/수요일
  n28 merge 0.833 long sentence, 30분/60분
  n29 merge 0.857 long sentence, VPN/메일
  n30 merge 0.765 long sentence, 300ms 늘다/80ms 줄다
  n33 supersede 1.000 negation
  n36 supersede 1.000 #482/#483
  n43 merge 0.857 long sentence, 백엔드/프론트엔드
  n45 supersede 1.000 fixed/not fixed

near pairs merged by the baseline (id, 2-gram J, note):
  n02 0.833 3월/4월
  n04 0.688 사용자/주문
  n06 0.846 subject and recipient swapped
  n07 0.789 4GB/8GB
  n08 0.765 목요일/금요일
  n09 0.750 결제/검색
  n10 0.800 15/16
  n11 0.818 지수/민수
  n12 0.625 95%/59%
  n15 0.750 줄다/늘다
  n17 0.765 3시/4시
  n18 0.714 엄마/아빠
  n20 0.714 서울/부산
  n21 0.844 long sentence, 사용자/주문
  n22 0.804 long sentence, 스테이징/프로덕션
  n23 0.951 long sentence, 3월/4월
  n24 0.860 long sentence, 성공/실패
  n25 0.944 long sentence, roles swapped
  n26 0.756 long sentence, 안드로이드/아이폰
  n27 0.889 long sentence, 화요일/수요일
  n28 0.895 long sentence, 30분/60분
  n29 0.825 long sentence, VPN/메일
  n30 0.725 long sentence, 300ms 늘다/80ms 줄다
  n31 0.727 성공/실패
  n34 0.727 운영/개발
  n35 0.733 10억/12억
  n36 0.647 #482/#483
  n37 0.750 점심/저녁
  n39 0.600 이번/다음
  n43 0.918 long sentence, 백엔드/프론트엔드
  n47 0.941 20/200
  n48 0.684 늘리다/줄이다

paraphrases kept apart by the method (id, token J, note):
  p03 0.571 word order, particle
  p16 0.667 word order, synonym 사다/구입하다
  p17 0.000 full synonyms, no shared content word
  p18 0.333 synonym verb
  p19 0.000 full synonyms
  p20 0.200 synonyms
  p21 0.333 synonym 롤백/되돌리다, restructured
  p23 0.400 synonyms 크게/많이, 늘다/증가하다
  p24 0.500 synonym verb
  p25 0.000 restructured, synonyms
  p26 0.000 full synonyms and abbreviation
  p27 0.400 synonyms
  p28 0.429 restructured, added obvious detail
  p29 0.429 synonyms 에러/오류, 보내다/전송하다
  p30 0.667 restructured
  p31 0.429 synonyms, restructured
  p33 0.429 synonyms
  p34 0.667 word order, ending

unrelated pairs merged by either (id, action, base):
```

## Verdicts

1. Exact duplicates precision 1.000, recall 1.000: **met**. Expected by construction: the rule is
   string equality after normalization, and no other pair normalizes equal.
2. Near-but-different false merge rate 0.333 (16/48), expected <= 0.1: **lower than expected**.
   Two causes, both predicted or close to it:
   - long sentences with one changed token: all 11 long pairs were merged (10 merge at token J
     0.77-0.88, n25 supersede at 1.0). With 7 or more content tokens per side, one swapped token
     still leaves J >= 0.75;
   - changes the token set cannot see (6 supersedes at J 1.000): negation (n05, n33, n45: 않-/못 are
     auxiliaries, not VV), swapped subject and recipient (n06, n25: particles are dropped), and
     n36, where Kiwi tags `#482를`/`#483을` as W_HASHTAG, a tag outside the set, so the number
     that differs is dropped.
   Short pairs with a one-noun change were all kept: on the 37 short near pairs the rate is 5/37
   (0.135), still above 0.1.
3. Paraphrase recall 0.471 (16/34), expected >= 0.5: **lower than expected**, by one pair.
   Word-order/particle/ending pairs: 14/16 recalled. Synonym/restructured pairs: 2/18 recalled
   (J 0.0-0.67; p17, p19, p25, p26 share no token at all), as predicted. The two word-order
   failures come from Kiwi segmenting the same word differently in the two sentences: p03
   (`타임`+`아웃` vs `타임아웃`) and p34 (`위키에` kept as one token in one sentence). All 16
   recalled paraphrases came out as supersede, none as merge.
4. Baseline false merge rate on near 0.667 (32/48), expected >= 0.3: **met**. The earlier
   calc-hs-observation problem is confirmed. The method halves it (0.333) but does not reach 0.1.

Extra, no criterion: no unrelated pair was merged by either rule (0/34). Baseline paraphrase recall
0.324, below the method's 0.471.

## Limits

- One hand-written dataset of 138 pairs by one writer; the share of long sentences among the near
  pairs (11/48) sets criterion 2's number directly. Rates are measured on this data only.
- Paraphrase recall depends directly on the 16/18 split between word-order and synonym pairs
  (14/16 vs 2/18 recalled).
- Supersede fires on equal token sets, so "supersede" here does not mean one sentence adds
  information to the other; it covers both containment and equality, as the criterion defines it.
- No pair was found mislabelled. n30's b sentence had a typo fixed (`줄어나` -> `줄어들어`) before the
  first commit; nothing was changed after it.
