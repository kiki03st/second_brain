# om-hybrid: graphiti RRF (k = 1) and mem0 additive fusion of BM25 and PPR

Criteria: `docs/bench/om_criteria.md` (branch om-hybrid). Run: `python bench/om_hybrid.py`.

Question: was the calc-hs-fusion failure (RRF k = 60) the fusion constant or the fusion idea?

## What was measured

- Arms: BM25 (`brain/calc/bm25.py`) and Personalized PageRank (`brain/calc/ppr.py`), unchanged from
  the base, on the same Kiwi tokens. An arm holds the episodes with a positive score in it, by score,
  ties by episode id; an episode with score 0 is absent from that arm and gets nothing from it.
- (a) graphiti RRF (`brain/calc/om_hybrid.rrf0_scores`): score = sum over arms of 1/(rank0 + 1),
  rank0 from 0 (k = 1).
- (b) mem0 additive (`brain/calc/om_hybrid.mem0_scores`): bm25_n = 1/(1+exp(-s*(raw-m))) with (m, s)
  from the number of query tokens (<=3 (5, 0.7), <=6 (7, 0.6), <=9 (9, 0.5), <=15 (10, 0.5), else
  (12, 0.5)); ppr_n = PPR score / the query's top PPR score; combined = (bm25_n + ppr_n)/2.
  "Number of query tokens" is the length of the token list `bm25.tokenize` returns for the query
  (content morphemes plus whole identifiers, duplicates kept); that is the list both arms search with.
- Fused lists: ties by episode id; episodes in neither arm score 0 and come last, by id.
- Baselines: BM25 and PPR alone, ranked exactly as in calc-ppr (all 60 by score, ties in dataset
  order), and RRF k = 60. The k = 60 numbers are the ones published in calc-hs-fusion's
  `docs/bench/hs_fusion.md`, copied into the benchmark; the benchmark also re-runs the k = 60 rule
  and prints whether its numbers match (they do, in every row).
- Data: the shared `bench/data/episodes.json` (60) and `queries.json` (50, 10 per category) from the
  base. No new data; the first commit on this branch is only the criteria file.

## Output (exact)

```
episodes=60 queries=50 arms=bm25,ppr  k60 = calc-hs-fusion rule re-run here

| category | n | bm25 R@1 | ppr R@1 | k60 R@1 | rrf1 R@1 | mem0 R@1 | bm25 R@3 | ppr R@3 | k60 R@3 | rrf1 R@3 | mem0 R@3 | bm25 MRR | ppr MRR | k60 MRR | rrf1 MRR | mem0 MRR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| morph | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| exact | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| synonym | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.0393 | 0.0347 | 0.0347 | 0.0347 | 0.0347 |
| multihop | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.700 | 0.500 | 0.500 | 0.700 | 0.0271 | 0.3917 | 0.3250 | 0.3317 | 0.3917 |
| distractor | 10 | 1.000 | 0.900 | 0.900 | 0.900 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 0.9500 | 0.9500 | 0.9500 | 1.0000 |
| non-multihop | 40 | 0.750 | 0.725 | 0.725 | 0.725 | 0.750 | 0.750 | 0.750 | 0.750 | 0.750 | 0.750 | 0.7598 | 0.7462 | 0.7462 | 0.7462 | 0.7587 |
| all | 50 | 0.600 | 0.580 | 0.580 | 0.580 | 0.600 | 0.600 | 0.740 | 0.700 | 0.700 | 0.740 | 0.6133 | 0.6753 | 0.6619 | 0.6633 | 0.6853 |

k60 re-run vs calc-hs-fusion's published numbers: identical in every row

mem0 BM25 curve per query length (tokens -> m; top raw BM25 median; top bm25_n median):
  2 tokens, 1 queries: m=5 top raw 7.92 top bm25_n 0.885
  3 tokens, 13 queries: m=5 top raw 3.96 top bm25_n 0.326
  4 tokens, 19 queries: m=7 top raw 9.38 top bm25_n 0.806
  5 tokens, 10 queries: m=7 top raw 12.39 top bm25_n 0.960
  6 tokens, 5 queries: m=7 top raw 9.97 top bm25_n 0.856
  7 tokens, 1 queries: m=9 top raw 17.43 top bm25_n 0.985
  8 tokens, 1 queries: m=9 top raw 20.13 top bm25_n 0.996
  queries whose top raw BM25 is below the curve centre m (top bm25_n < 0.5): 5/50

| # | method | criterion | measured | verdict |
|---|---|---|---|---|
| 1 | (a) graphiti RRF k=1 | multihop R@3 >= 0.6 | 0.500 (bm25 0.000, ppr 0.700, k60 0.500) | lower than expected |
| 2 | (a) graphiti RRF k=1 | each non-multihop category MRR >= bm25 MRR - 0.02 | morph +0.0000, exact +0.0000, synonym -0.0046, distractor -0.0500; worst distractor -0.0500 | lower than expected |
| 1 | (b) mem0 additive | multihop R@3 >= 0.6 | 0.700 (bm25 0.000, ppr 0.700, k60 0.500) | met |
| 2 | (b) mem0 additive | each non-multihop category MRR >= bm25 MRR - 0.02 | morph +0.0000, exact +0.0000, synonym -0.0046, distractor +0.0000; worst synonym -0.0046 | met |

per-query ranks (bm25, ppr, k60, rrf1, mem0; query tokens):
  q01 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=6  ERR_CONN_REFUSED 났던 거 다시 보여줘
  q02 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=5  config.yaml 수정 요청
  q03 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  #482 코멘트 내용
  q04 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  test_relay.py 실패한 거
  q05 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  Postgres 업그레이드 얘기
  q06 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  #infra 채널 경고
  q07 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  503 에러 기록
  q08 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=2  김하늘 님 부탁
  q09 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=5  PAYMENT_API_KEY 문제
  q10 exact      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=8  a3f9c21 커밋
  q11 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  새 버전은 운영 서버에 배포했나요
  q12 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  로그를 압축하고 옮기는 작업
  q13 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=5  가입 화면 버튼 색 바꾸기
  q14 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  캐시 비웠더니 빨라진 페이지
  q15 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  의존성 설치하고 테스트 돌리기
  q16 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=6  비밀번호 잊은 사용자에게 재설정 메일 보내기
  q17 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  보고서 초안 검토 부탁
  q18 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=5  이미지 크기 줄이면 업로드가 빨라지나
  q19 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=6  주간 회의를 목요일 오후로 옮긴 일
  q20 morph      bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=5  번역 파일 빠진 문장 채우기
  q21 synonym    bm25=21 ppr=21 k60=21 rrf1=21 mem0=21 t=3  어젯밤 장애 났던 일
  q22 synonym    bm25=23 ppr=51 k60=51 rrf1=51 mem0=51 t=4  급여 들어오는 날짜 변경
  q23 synonym    bm25=24 ppr=52 k60=52 rrf1=52 mem0=52 t=3  랩탑 교체 구매
  q24 synonym    bm25=24 ppr=24 k60=24 rrf1=24 mem0=24 t=3  손님이 돈 돌려 달라고 한 건
  q25 synonym    bm25=25 ppr=25 k60=25 rrf1=25 mem0=25 t=4  미팅룸 잡아 둔 거 없앤 일
  q26 synonym    bm25=26 ppr=26 k60=26 rrf1=26 mem0=26 t=4  글자 틀린 부분 수정
  q27 synonym    bm25=27 ppr=27 k60=27 rrf1=27 mem0=27 t=3  인쇄기 용지 끼임
  q28 synonym    bm25=28 ppr=28 k60=28 rrf1=28 mem0=28 t=4  상사에게 좋은 평가 받은 날
  q29 synonym    bm25=29 ppr=29 k60=29 rrf1=29 mem0=29 t=4  날씨 때문에 바깥 이벤트 연기
  q30 synonym    bm25=30 ppr=30 k60=30 rrf1=30 mem0=30 t=3  DB 패스워드 변경
  q31 multihop   bm25=32 ppr=2 k60=2 rrf1=2 mem0=2 t=4  결제 모듈 담당자 언제 복귀해?
  q32 multihop   bm25=35 ppr=2 k60=6 rrf1=5 mem0=2 t=5  로그인 오류 원인이 된 라이브러리 버전
  q33 multihop   bm25=34 ppr=4 k60=4 rrf1=4 mem0=4 t=5  디자인 시안 보낸 사람 연락처
  q34 multihop   bm25=35 ppr=2 k60=2 rrf1=2 mem0=2 t=5  다음 분기 예산 승인권자 일정
  q35 multihop   bm25=36 ppr=3 k60=3 rrf1=3 mem0=3 t=4  검색 API 관리하는 쪽 상황
  q36 multihop   bm25=37 ppr=2 k60=2 rrf1=2 mem0=2 t=6  고객사 계약서 보관 위치에 들어가는 방법
  q37 multihop   bm25=38 ppr=3 k60=3 rrf1=3 mem0=3 t=5  온보딩 문서를 쓴 사람 근황
  q38 multihop   bm25=41 ppr=2 k60=6 rrf1=5 mem0=2 t=6  야간 배치 작업이 쓰는 서버 상태
  q39 multihop   bm25=42 ppr=4 k60=4 rrf1=4 mem0=4 t=5  모바일 앱 출시 날짜 누가 언제 결정해
  q40 multihop   bm25=42 ppr=4 k60=4 rrf1=4 mem0=4 t=7  번역 검수 맡은 외주 업체 진행 상황
  q41 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  스테이징 배포 실패
  q42 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  프로덕션 배포 실패
  q43 distractor bm25=1 ppr=2 k60=2 rrf1=2 mem0=1 t=4  3월 매출 보고서 어디 있어
  q44 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  4월 매출 보고서
  q45 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  안드로이드에서 로그인 안 되는 문제
  q46 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  iOS 로그인 버튼 신고
  q47 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  users 테이블 인덱스
  q48 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  orders 테이블 인덱스 추가
  q49 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=4  영어 자막이 늦게 나와
  q50 distractor bm25=1 ppr=1 k60=1 rrf1=1 mem0=1 t=3  일본어 자막 싱크
```

## Verdicts

| # | method | criterion | measured | verdict |
|---|---|---|---|---|
| 1 | (a) graphiti RRF k = 1 | multihop R@3 >= 0.6 | 0.500 (k = 60 0.500, PPR 0.700, BM25 0.000) | lower than expected |
| 2 | (a) graphiti RRF k = 1 | each non-multihop category MRR >= BM25 MRR - 0.02 | distractor -0.0500, synonym -0.0046, morph and exact 0 | lower than expected (distractor) |
| 1 | (b) mem0 additive | multihop R@3 >= 0.6 | 0.700 (same as PPR alone) | met |
| 2 | (b) mem0 additive | each non-multihop category MRR >= BM25 MRR - 0.02 | synonym -0.0046, distractor 0, morph and exact 0 | met |

Answer to the question, on this data: the constant was not the problem. k = 1 gives the same
verdicts as k = 60 (multihop R@3 0.500 for both, MRR 0.3317 vs 0.3250; distractor -0.05 for both).
Rank fusion with equal arms is what lost; fusing scores (mem0) kept PPR's multihop result and BM25's
distractor result at the same time.

## Why (measured from the per-query lists, checked by hand on q32, q38, q43; not part of the output)

- (a) multihop, as predicted: the multihop target is absent from the BM25 arm, so it can collect at
  most PPR's share. In q32 it is PPR rank0 1 and gets 0.500; e11 (BM25 rank0 1, PPR rank0 5) gets
  0.667, e55 0.583 and e05 0.533, so the target falls from 2 to 5 (q38 has the same shape). k = 1
  only changes how many weak double matches pass it (k = 60: to 6; k = 1: to 5).
- (a) distractor, as predicted: q43, target e53 is BM25 rank0 0 / PPR rank0 1, distractor e17 is
  1 / 0; both fuse to exactly 1.5 and the id rule gives e17 the top. With two equal-weight rank
  arms a top-2 swap is always a tie, whatever k is.
- (b) multihop: the logistic curve pushes weak BM25 matches near 0. In q32 (5 tokens, m = 7) the
  weak matches have raw BM25 2.85 to 3.69, so bm25_n 0.08 to 0.12; they add little to their PPR
  share and the target (bm25_n 0, ppr_n 0.342, combined 0.171) stays 2nd. The margin is thin:
  e55 and e56 combine to 0.164, 0.007 below the target. q38: target 0.131 vs 0.084.
- (b) distractor: scores, not ranks, are fused, so a top-2 swap is no longer a tie. In q43 BM25
  separates e53 (raw 8.62, bm25_n 0.726) from e17 (6.47, 0.421) by 0.305, PPR separates them the
  other way by only 0.012 (0.988 vs 1.000); e53 wins 0.857 to 0.711.
- (b) the predicted squash for short queries: 13 queries have 3 tokens (m = 5) with a median top
  bm25_n of 0.326, and 5 of 50 queries have their top raw BM25 below m. It changed no rank here,
  because the curve is monotonic inside a query and in those queries PPR ranks the same episode
  first. It lowers BM25's weight against PPR on short queries; with a PPR top that disagrees with a
  weak BM25 top, PPR would win (inferred, not seen in this data).
- synonym -0.0046 for every fused method comes from the arm rule, not from matching: in q22 and q23
  the target scores 0 in both arms, BM25 alone listed it at 23/24 only through dataset order, and
  every fused list puts every PPR-reached episode ahead of it (51/52). Same as calc-hs-fusion.

## Limits

- 10 queries per category: one query moves R@3 by 0.1 and the distractor MRR by 0.05. mem0's two
  "met" verdicts rest on q32, q38 (multihop) and q43 (distractor), and q32's margin is 0.007 in
  combined score. A slightly stronger weak BM25 match (raw about 4 at m = 7) would pass the target.
- The (m, s) table is mem0's, tuned there for its own BM25 scale; on this corpus raw BM25 tops run
  from about 4 to 20. That the centres happen to sit between weak (2 to 4) and strong (8+) matches
  here is a property of this 60-episode corpus (inferred); a larger corpus raises idf and raw scores
  and would move every query up the curve.
- Multihop R@1 stays 0.000 for every method: no fusion puts the target above the intermediate
  episode, which matches the query directly in both arms.
- Both arms use the same tokens, so they are not independent (as noted in calc-hs-fusion).
- Cost was not a criterion on this branch and was not measured; both fusions add only a pass over
  60 scores to the two arms that calc-hs-fusion timed at about 9 ms per query (inferred).
