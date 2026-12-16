# nx-contrast: Kiwi soft-match similarity with a contrast veto

Criteria: `docs/bench/nx_criteria.md`, branch nx-contrast. Data: `bench/data/dupes2.json` (new,
held out, fixed in the first commit before any code); the base's `bench/data/dupes.json` is also
reported but is not held out (a probe was run on it before this branch). Code:
`brain/calc/nx_contrast.py`. Run: `python bench/nx_contrast.py`.

## What was measured

150 hand-written Korean sentence pairs in `dupes2.json`: 30 exact (case or whitespace only),
40 paraphrases (20 word order / particles / endings, 20 with at least one synonym), 48
near-but-different (12 differ in a number or date, 12 in a named thing, 10 by negation on one side,
14 in a common noun or verb), 32 unrelated (most share one word).

Method: tokens = Kiwi morphemes with tags NNG, NNP, NNB, VV, VA, SL, SN, MAG (lower-cased, in order),
plus 안, 못, 않, 없 as their own tokens. Two tokens match at 1.0 when equal, otherwise at Kiwi's CoNg
`morpheme_similarity` when it is >= 0.7; the lookup is by form, and when Kiwi raises for an ambiguous
or unknown form there is no soft match. Soft score = mean of the two directions' average best match.
Merge when soft score >= 0.8 and no contrast veto. Veto: after greedy one-to-one alignment, an aligned
pair of different tokens that are both SN, both NNP or both SL; or a negation word on one side only.
Greedy alignment (design detail the criteria leave open): pairs sorted by match score, then same tag
first, then position, so leftover zero-score tokens are also paired (needed for 30/60 to be seen).
"Negation on one side only" is read as: one side has any of 안/못/않/없 and the other has none.

Baseline: the base's rule, Kiwi token Jaccard >= 0.75 (`om_dedup.decide`; duplicate, supersede or
merge all count as merged). "soft only" = the soft score without the veto (ablation, no criterion).

## Output of `python bench/nx_contrast.py`

```
dupes2.json (held out): pairs=150 exact=30 paraphrase=40 near=48 unrelated=32

| group | n | method merge | soft only merge | baseline merge | vetoed | mean soft score |
|---|---|---|---|---|---|---|
| exact | 30 | 1.000 | 1.000 | 1.000 | 0 | 1.000 |
| paraphrase | 40 | 0.625 | 0.625 | 0.475 | 1 | 0.828 |
| near | 48 | 0.167 | 0.500 | 0.208 | 30 | 0.798 |
| unrelated | 32 | 0.031 | 0.031 | 0.000 | 0 | 0.308 |
| near/common | 14 | 0.357 | 0.357 | 0.000 | 0 | 0.776 |
| near/named | 12 | 0.000 | 0.167 | 0.000 | 11 | 0.766 |
| near/negation | 10 | 0.200 | 0.900 | 0.900 | 8 | 0.875 |
| near/number | 12 | 0.083 | 0.667 | 0.083 | 11 | 0.792 |
| paraphrase/form | 20 | 0.950 | 0.950 | 0.950 | 1 | 0.982 |
| paraphrase/synonym | 20 | 0.300 | 0.300 | 0.000 | 0 | 0.674 |

| criterion | expected | measured | verdict |
|---|---|---|---|
| 1. near-but-different false merge rate | <= 0.1 | 0.167 | lower than expected |
| 2. paraphrase recall | >= 0.6 | 0.625 | met |
| 3. synonym-paraphrase recall | >= baseline + 0.3 = 0.300 | 0.300 (baseline 0.000) | met |

extra (no criterion): exact recall 1.000; unrelated false merge 0.031; baseline near false merge 0.208; baseline paraphrase recall 0.475

near pairs merged by the method (id, sub, soft score, note):
  nn07 number 1.000 #210/#211
  ng02 negation 1.000 -지 못하다
  ng08 negation 1.000 -지 못하다
  nc02 common 0.942 성공/실패
  nc05 common 0.964 읽기/쓰기
  nc09 common 0.947 신규/기존
  nc11 common 0.925 입력/출력
  nc14 common 0.844 이메일/문자

near pairs saved by the veto (score >= 0.8) (id, veto, note):
  nn01 number 0.800 30초/60초
  nn02 number 0.833 14일/21일
  nn04 number 0.800 250ms/450ms
  nn06 number 0.800 10시/11시
  nn10 number 0.800 3회/5회
  nn11 number 0.800 7일/90일
  nn12 number 0.833 2일/9일
  nm01 NNP 0.966 지민/태호
  nm11 NNP 0.978 예린/준서
  ng01 negation 0.875 -지 않다
  ng03 negation 0.875 안
  ng05 negation 0.875 -지 않다
  ng06 negation 0.833 못
  ng07 negation 0.875 -지 않다
  ng09 negation 0.875 -지 않다
  ng10 negation 0.875 안

paraphrases kept apart by the method (id, sub, soft score, veto, note):
  pf08 form 0.717 NNP word order, particle
  ps01 synonym 0.750 None 시작/개시
  ps02 synonym 0.597 None 오류/에러, 고치다/수정하다
  ps03 synonym 0.667 None 삭제하다/지우다
  ps04 synonym 0.500 None 미팅/회의, 미루다/연기하다
  ps05 synonym 0.750 None 개선되다/나아지다
  ps06 synonym 0.417 None 신규/새, 출시/릴리스
  ps07 synonym 0.500 None 미리/사전에, 보내다/전달하다
  ps09 synonym 0.500 None 이전/마이그레이션, 마치다/끝내다
  ps14 synonym 0.500 None 새/신규, 채용하다/뽑다
  ps16 synonym 0.620 None 사용량/이용량, 늘다/증가하다
  ps17 synonym 0.507 None 정책/규칙
  ps18 synonym 0.667 None 보내다/발송하다
  ps19 synonym 0.331 None 회의실/회의 공간, 부족하다/모자라다
  ps20 synonym 0.667 None 멈추다/다운되다

other pairs merged wrongly or kept apart (id, label, soft score, veto):
  u16 unrelated 0.943 None 깨지다

dupes.json (base set, not held out): pairs=138

| group | n | method merge | soft only merge | baseline merge | vetoed | mean soft score |
|---|---|---|---|---|---|---|
| exact | 22 | 1.000 | 1.000 | 1.000 | 0 | 1.000 |
| paraphrase | 34 | 0.559 | 0.588 | 0.471 | 1 | 0.785 |
| near | 48 | 0.438 | 0.688 | 0.333 | 16 | 0.854 |
| unrelated | 34 | 0.000 | 0.000 | 0.000 | 2 | 0.292 |
```

## Verdict per criterion (on dupes2.json, measured)

| criterion | expected | measured | verdict |
|---|---|---|---|
| 1. near-but-different false merge rate | <= 0.1 | 0.167 (8 of 48) | lower than expected |
| 2. paraphrase recall | >= 0.6 | 0.625 (25 of 40) | met |
| 3. synonym-paraphrase recall | >= baseline + 0.3 | 0.300 vs baseline 0.000 (6 of 20) | met, exactly at the bar |

## What limits these numbers

- Criterion 1 fails as predicted for common-noun/verb contrasts: 5 of 14 merged (성공/실패 0.83,
  읽기/쓰기 0.89 in CoNg similarity, 신규/기존, 입력/출력, 이메일/문자). No veto covers them. The veto
  itself works: it brought near false merges from 0.500 (soft only) to 0.167.
- Three further near merges come from tokenisation, not from the technique's idea (measured by
  tokenising those sentences): `#210을` is tagged W_HASHTAG by Kiwi and dropped, so #210/#211 scores
  1.0 with no number left to veto; `-지 못했다` yields the auxiliary 못하 (not the form 못), so both
  `-지 못하다` pairs (ng02, ng08) are not seen as negated. Without these three the rate would be 5/48 = 0.104, still
  above 0.1 (inferred arithmetic, not a run).
- Synonym recall is capped by the form lookup: of 441 distinct token forms in dupes2.json, 101 are
  ambiguous and 71 unknown to Kiwi's model (measured with a probe against 회의). Most verbs (26 of 50
  VV forms) and all SN/SL forms are ambiguous or unknown, so verb synonyms (고치다/수정하다,
  지우다/삭제하다, 보내다/발송하다) never soft-match. Criterion 3 passes at exactly 0.300 because the
  baseline merges no synonym pair at all; one fewer merge would fail it.
- Soft matching also causes false merges outside the near set: 1 of 32 unrelated pairs (u16
  빌드가/유리컵이 깨졌다: 빌드/유리컵 similarity 0.89) is merged; the baseline merges none.
- One form paraphrase (pf08) is vetoed because Kiwi tokenises 지훈이 as one NNP in one sentence and
  지훈 in the other.
- The constants 0.7 and 0.8 are design and were not tuned; the base set was probed before the branch,
  so its numbers are not held out. On it the method merges 0.438 of near pairs (base rule 0.333) and
  0.559 of paraphrases (base rule 0.471).
- 150 pairs: one pair moves a rate by 0.021 (near) or 0.025 (paraphrase) or 0.05 (synonym).
