# hs-fusion: reciprocal rank fusion of BM25 and PPR

Criteria: `docs/bench/hs_criteria.md` (branch hs-fusion). Run: `python bench/hs_fusion.py`.

## What was measured

- Technique (`brain/calc/hs_fusion.py`): reciprocal rank fusion, score(d) = sum over arms of
  1/(60 + rank_arm(d)), ranks from 1, equal weights. Arms: BM25 (`brain/calc/bm25.py`) and
  Personalized PageRank (`brain/calc/ppr.py`), both unchanged from calc-ppr, on the same Kiwi tokens.
  An arm's list holds the episodes with a positive score in that arm, by score, ties by episode id;
  an episode with score 0 is not in that arm and gets nothing from it. Fused ties by episode id;
  episodes in neither arm come last, by id.
- Token-budget trim: keep fused results in rank order while the running total of Kiwi tokens
  (every morpheme of the episode text, punctuation included) stays <= 200; stop at the first one
  that would exceed it. Reported, no criterion.
- Baselines: BM25 alone and PPR alone, ranked exactly as in calc-bm25 / calc-ppr (all 60 episodes
  by score, ties in dataset order), so their rows reproduce `docs/bench/ppr.md`.
- Data: the shared `bench/data/episodes.json` (60) and `queries.json` (50, 10 per category) from the
  base. No new data; the first commit on this branch is only the criteria file.
- Cost: one query end to end (Kiwi tokenisation, BM25 scores, PPR, both arm rankings, RRF) on the
  prebuilt index and graph, 20 runs per query, median per query; median over queries reported.

## Output (exact)

```
episodes=60 queries=50 arms=bm25,ppr k=60

| category | n | bm25 R@1 | ppr R@1 | fusion R@1 | bm25 R@3 | ppr R@3 | fusion R@3 | bm25 MRR | ppr MRR | fusion MRR |
|---|---|---|---|---|---|---|---|---|---|---|
| morph | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 | 1.0000 |
| exact | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 | 1.0000 |
| synonym | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.0393 | 0.0347 | 0.0347 |
| multihop | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.700 | 0.500 | 0.0271 | 0.3917 | 0.3250 |
| distractor | 10 | 1.000 | 0.900 | 0.900 | 1.000 | 1.000 | 1.000 | 1.0000 | 0.9500 | 0.9500 |
| non-multihop | 40 | 0.750 | 0.725 | 0.725 | 0.750 | 0.750 | 0.750 | 0.7598 | 0.7462 | 0.7462 |
| all | 50 | 0.600 | 0.580 | 0.580 | 0.600 | 0.740 | 0.700 | 0.6133 | 0.6753 | 0.6619 |

cost per query (median of 20 runs each): median over queries 9.25 ms, slowest query 9.90 ms

token budget 200 (Kiwi tokens per episode: median 11.0, min 5, max 19): results kept per query median 16.0, min 15, max 17; queries whose first target is inside the kept results 40/50

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | multihop: fusion R@3 >= 0.6 | 0.500 (bm25 0.000, ppr 0.700) | lower than expected |
| 2 | each non-multihop category: fusion MRR >= bm25 MRR - 0.02 | morph +0.0000, exact +0.0000, synonym -0.0046, distractor -0.0500; worst distractor -0.0500 | lower than expected |
| 3 | cost: median per query < 50 ms (both arms) | 9.25 ms median, 9.90 ms slowest | met |
| - | expected weak spot: multihop fusion R@1 stays 0 | 0.000 | as predicted |

per-query ranks (bm25, ppr, fusion; kept under budget):
  q01 exact      bm25=1 ppr=1 fusion=1 kept=16  ERR_CONN_REFUSED 났던 거 다시 보여줘
  q02 exact      bm25=1 ppr=1 fusion=1 kept=17  config.yaml 수정 요청
  q03 exact      bm25=1 ppr=1 fusion=1 kept=15  #482 코멘트 내용
  q04 exact      bm25=1 ppr=1 fusion=1 kept=17  test_relay.py 실패한 거
  q05 exact      bm25=1 ppr=1 fusion=1 kept=16  Postgres 업그레이드 얘기
  q06 exact      bm25=1 ppr=1 fusion=1 kept=17  #infra 채널 경고
  q07 exact      bm25=1 ppr=1 fusion=1 kept=15  503 에러 기록
  q08 exact      bm25=1 ppr=1 fusion=1 kept=16  김하늘 님 부탁
  q09 exact      bm25=1 ppr=1 fusion=1 kept=17  PAYMENT_API_KEY 문제
  q10 exact      bm25=1 ppr=1 fusion=1 kept=16  a3f9c21 커밋
  q11 morph      bm25=1 ppr=1 fusion=1 kept=16  새 버전은 운영 서버에 배포했나요
  q12 morph      bm25=1 ppr=1 fusion=1 kept=17  로그를 압축하고 옮기는 작업
  q13 morph      bm25=1 ppr=1 fusion=1 kept=16  가입 화면 버튼 색 바꾸기
  q14 morph      bm25=1 ppr=1 fusion=1 kept=16  캐시 비웠더니 빨라진 페이지
  q15 morph      bm25=1 ppr=1 fusion=1 kept=15  의존성 설치하고 테스트 돌리기
  q16 morph      bm25=1 ppr=1 fusion=1 kept=17  비밀번호 잊은 사용자에게 재설정 메일 보내기
  q17 morph      bm25=1 ppr=1 fusion=1 kept=16  보고서 초안 검토 부탁
  q18 morph      bm25=1 ppr=1 fusion=1 kept=16  이미지 크기 줄이면 업로드가 빨라지나
  q19 morph      bm25=1 ppr=1 fusion=1 kept=16  주간 회의를 목요일 오후로 옮긴 일
  q20 morph      bm25=1 ppr=1 fusion=1 kept=17  번역 파일 빠진 문장 채우기
  q21 synonym    bm25=21 ppr=21 fusion=21 kept=15  어젯밤 장애 났던 일
  q22 synonym    bm25=23 ppr=51 fusion=51 kept=16  급여 들어오는 날짜 변경
  q23 synonym    bm25=24 ppr=52 fusion=52 kept=16  랩탑 교체 구매
  q24 synonym    bm25=24 ppr=24 fusion=24 kept=15  손님이 돈 돌려 달라고 한 건
  q25 synonym    bm25=25 ppr=25 fusion=25 kept=15  미팅룸 잡아 둔 거 없앤 일
  q26 synonym    bm25=26 ppr=26 fusion=26 kept=15  글자 틀린 부분 수정
  q27 synonym    bm25=27 ppr=27 fusion=27 kept=15  인쇄기 용지 끼임
  q28 synonym    bm25=28 ppr=28 fusion=28 kept=15  상사에게 좋은 평가 받은 날
  q29 synonym    bm25=29 ppr=29 fusion=29 kept=15  날씨 때문에 바깥 이벤트 연기
  q30 synonym    bm25=30 ppr=30 fusion=30 kept=15  DB 패스워드 변경
  q31 multihop   bm25=32 ppr=2 fusion=2 kept=17  결제 모듈 담당자 언제 복귀해?
  q32 multihop   bm25=35 ppr=2 fusion=6 kept=16  로그인 오류 원인이 된 라이브러리 버전
  q33 multihop   bm25=34 ppr=4 fusion=4 kept=17  디자인 시안 보낸 사람 연락처
  q34 multihop   bm25=35 ppr=2 fusion=2 kept=17  다음 분기 예산 승인권자 일정
  q35 multihop   bm25=36 ppr=3 fusion=3 kept=17  검색 API 관리하는 쪽 상황
  q36 multihop   bm25=37 ppr=2 fusion=2 kept=16  고객사 계약서 보관 위치에 들어가는 방법
  q37 multihop   bm25=38 ppr=3 fusion=3 kept=15  온보딩 문서를 쓴 사람 근황
  q38 multihop   bm25=41 ppr=2 fusion=6 kept=17  야간 배치 작업이 쓰는 서버 상태
  q39 multihop   bm25=42 ppr=4 fusion=4 kept=16  모바일 앱 출시 날짜 누가 언제 결정해
  q40 multihop   bm25=42 ppr=4 fusion=4 kept=17  번역 검수 맡은 외주 업체 진행 상황
  q41 distractor bm25=1 ppr=1 fusion=1 kept=16  스테이징 배포 실패
  q42 distractor bm25=1 ppr=1 fusion=1 kept=16  프로덕션 배포 실패
  q43 distractor bm25=1 ppr=2 fusion=2 kept=16  3월 매출 보고서 어디 있어
  q44 distractor bm25=1 ppr=1 fusion=1 kept=17  4월 매출 보고서
  q45 distractor bm25=1 ppr=1 fusion=1 kept=17  안드로이드에서 로그인 안 되는 문제
  q46 distractor bm25=1 ppr=1 fusion=1 kept=16  iOS 로그인 버튼 신고
  q47 distractor bm25=1 ppr=1 fusion=1 kept=15  users 테이블 인덱스
  q48 distractor bm25=1 ppr=1 fusion=1 kept=15  orders 테이블 인덱스 추가
  q49 distractor bm25=1 ppr=1 fusion=1 kept=17  영어 자막이 늦게 나와
  q50 distractor bm25=1 ppr=1 fusion=1 kept=17  일본어 자막 싱크
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | multihop fusion R@3 >= 0.6 | 0.500 (PPR alone 0.700, BM25 0.000) | lower than expected |
| 2 | each non-multihop category: fusion MRR >= BM25 MRR - 0.02 | distractor -0.0500, synonym -0.0046, morph and exact 0 | lower than expected (distractor) |
| 3 | median cost per query < 50 ms | 9.25 ms (slowest query 9.90 ms) | met |
| - | stated weak spot: multihop R@1 stays 0 | 0.000 | as predicted |

Token budget (no criterion): 15 to 17 results (median 16) fit 200 Kiwi tokens, since episodes are
5 to 19 tokens long; the first target is inside the kept results for 40 of 50 queries (the 10
misses are the synonym queries, whose targets rank 21 or lower in every list).

## Why it came in lower (measured from the per-query arm lists)

- Multihop: a multihop target shares no word with the query, so BM25 scores it 0 and it is not in
  the BM25 arm at all. It collects only PPR's term, about 1/62. Every episode that BM25 matches on
  any word is in both arms and collects about 1/61 + 1/6x, roughly twice as much, so it passes the
  target. In q32 and q38 PPR had the target at 2, but four episodes BM25 matched weakly (e11, e05,
  e55, e56 / e51, e11, e21, e52) moved ahead of it and it fell to 6. Fusion therefore keeps PPR's
  multihop gain only where BM25 matches at most one or two episodes: R@3 0.700 -> 0.500, MRR
  0.3917 -> 0.3250. Fusion never put a multihop target first (R@1 0), as stated in advance.
- Distractor: fusion is not between the arms here; it equals PPR's loss. In q43 the target e53 is
  1st in BM25 and 2nd in PPR, the distractor e17 2nd and 1st, so both fuse to exactly
  1/61 + 1/62 and the tie goes to the lower id, e17. With two equal-weight arms a disagreement on
  the top two is always a tie, and the id rule decides it.
- Synonym: -0.0046 comes from the arm-membership rule, not from better or worse matching. In q22
  and q23 the target scores 0 in both arms; BM25 alone ranked it 23/24 only because zero-score
  episodes keep dataset order, while fusion puts every episode PPR reached (positive score) ahead of
  it, so it lands at 51/52. Same numbers as PPR alone.

## Limits

- 10 queries per category; one query moves a category's R@3 by 0.1 and the distractor MRR by 0.05.
  The distractor and multihop verdicts each rest on two to three queries.
- Both arms use the same tokens, so they are not independent: BM25's matches are exactly the
  episodes PPR reaches in one step. RRF's usual benefit comes from arms that fail differently; here
  the second arm adds only the two-step reach, and RRF dilutes it. (Inferred from the construction,
  not measured with a third arm.)
- The tie-by-id rule is in the criteria; a different tie rule would flip q43 and change the
  distractor verdict. Not tried, since the rule is fixed.
- Timing is one machine, single process, Kiwi loaded once; PPR's power iteration is about 9 ms of
  the 9.25 ms (calc-ppr measured 9.19 ms for PPR alone).
