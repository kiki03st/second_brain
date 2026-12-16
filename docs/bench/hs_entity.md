# calc-hs-entity: entity link expansion (BM25 seeds) against BM25 and PPR

Criteria: `docs/bench/hs_criteria.md` (hs-entity), committed before the code. Run: `python bench/hs_entity.py`.

## What was measured

- Technique (`brain/calc/hs_entity.py`): entities per episode are Kiwi NNP and SL tokens, a number
  with the unit written right after it (SN followed with no gap by NNB/NNG or "%"), identifiers
  matched by `[A-Za-z_][A-Za-z0-9_.:/-]*\d*` of length >= 3, and NNG nouns that occur in <= 3
  episodes; all lowercased. Seeds are the BM25 top 3 (calc-bm25's `brain/calc/bm25.py`, unchanged).
  Each non-seed episode scores tanh(0.5 * distinct entities shared with any seed). Ranking = seeds in
  BM25 order, then expanded episodes by score (ties by id), then every other episode in BM25 order
  (so MRR is defined over a full ranking). Cap 200 episodes per entity (never reached with 60).
- Baselines: BM25 alone, run here on the same data. PPR is not run here: its numbers are read from
  `docs/bench/ppr.md` on origin/claude/calc-ppr (multihop R@3 0.700, median 9.18 ms as the criteria
  state it; that file prints 9.19 ms, which moves the half-cost bar from 4.59 to 4.60 ms only).
- Data: the shared `bench/data/episodes.json` (60) and `queries.json` (50, 10 per category) from
  calc-bm25. No new data; the first commit on this branch holds only the criteria file.
- Cost: one query end to end (Kiwi tokenisation of the query, BM25 scoring, seeding, expansion,
  ranking) on the prebuilt BM25 and entity indexes, 20 runs per query, median per query; the table
  gives the median over queries and the slowest. Same method as ppr.md, same machine kind but not
  the same run.

## Output (exact, from one run; the timings change by run)

```
episodes=60 queries=50 entities=220 (in >= 2 episodes: 43) entity-episode links=271 built in 16.4 ms

| category | n | bm25 R@1 | ent R@1 | bm25 R@3 | ent R@3 | bm25 MRR | ent MRR |
|---|---|---|---|---|---|---|---|
| morph | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 |
| exact | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 |
| synonym | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.0393 | 0.0388 |
| multihop | 10 | 0.000 | 0.000 | 0.000 | 0.400 | 0.0271 | 0.3233 |
| distractor | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 |
| non-multihop | 40 | 0.750 | 0.750 | 0.750 | 0.750 | 0.7598 | 0.7597 |
| all | 50 | 0.600 | 0.600 | 0.600 | 0.680 | 0.6133 | 0.6724 |

cost per query (Kiwi tokenisation + BM25 + expansion, median of 20 runs each): median over queries 0.108 ms, slowest query 0.421 ms

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | multihop: ent R@3 >= bm25 R@3 + 0.2 | 0.400 vs 0.000 (diff +0.400) | met |
| 2 | multihop: ent R@3 >= PPR 0.700 - 0.1 | 0.400 vs 0.600 | lower than expected |
| 3 | every non-multihop category: ent MRR >= bm25 MRR - 0.02 | worst synonym -0.0005; morph +0.0000, exact +0.0000, synonym -0.0005, distractor +0.0000 | met |
| 4 | median cost <= half of PPR's (4.59 ms) | 0.108 ms | met |

per-query ranks (bm25, entity) and seeds, number of expanded episodes:
  q01 exact      bm25=1 ent=1 seeds=e01 expanded=1  ERR_CONN_REFUSED 났던 거 다시 보여줘
  q02 exact      bm25=1 ent=1 seeds=e02,e24,e09 expanded=3  config.yaml 수정 요청
  q03 exact      bm25=1 ent=1 seeds=e03 expanded=0  #482 코멘트 내용
  q04 exact      bm25=1 ent=1 seeds=e04,e51,e52 expanded=1  test_relay.py 실패한 거
  q05 exact      bm25=1 ent=1 seeds=e05 expanded=2  Postgres 업그레이드 얘기
  q06 exact      bm25=1 ent=1 seeds=e06,e38 expanded=1  #infra 채널 경고
  q07 exact      bm25=1 ent=1 seeds=e07 expanded=0  503 에러 기록
  q08 exact      bm25=1 ent=1 seeds=e08 expanded=0  김하늘 님 부탁
  q09 exact      bm25=1 ent=1 seeds=e09,e45 expanded=2  PAYMENT_API_KEY 문제
  q10 exact      bm25=1 ent=1 seeds=e10,e53,e39 expanded=5  a3f9c21 커밋
  q11 morph      bm25=1 ent=1 seeds=e11,e51,e52 expanded=2  새 버전은 운영 서버에 배포했나요
  q12 morph      bm25=1 ent=1 seeds=e12,e48,e19 expanded=5  로그를 압축하고 옮기는 작업
  q13 morph      bm25=1 ent=1 seeds=e13,e55,e56 expanded=2  가입 화면 버튼 색 바꾸기
  q14 morph      bm25=1 ent=1 seeds=e14 expanded=0  캐시 비웠더니 빨라진 페이지
  q15 morph      bm25=1 ent=1 seeds=e15 expanded=0  의존성 설치하고 테스트 돌리기
  q16 morph      bm25=1 ent=1 seeds=e16,e24,e43 expanded=2  비밀번호 잊은 사용자에게 재설정 메일 보내기
  q17 morph      bm25=1 ent=1 seeds=e17,e08,e53 expanded=2  보고서 초안 검토 부탁
  q18 morph      bm25=1 ent=1 seeds=e18,e14 expanded=0  이미지 크기 줄이면 업로드가 빨라지나
  q19 morph      bm25=1 ent=1 seeds=e19,e12,e39 expanded=3  주간 회의를 목요일 오후로 옮긴 일
  q20 morph      bm25=1 ent=1 seeds=e20,e50,e32 expanded=2  번역 파일 빠진 문장 채우기
  q21 synonym    bm25=21 ent=21 seeds=- expanded=0  어젯밤 장애 났던 일
  q22 synonym    bm25=23 ent=26 seeds=e49 expanded=4  급여 들어오는 날짜 변경
  q23 synonym    bm25=24 ent=24 seeds=e30 expanded=1  랩탑 교체 구매
  q24 synonym    bm25=24 ent=24 seeds=e15 expanded=0  손님이 돈 돌려 달라고 한 건
  q25 synonym    bm25=25 ent=25 seeds=- expanded=0  미팅룸 잡아 둔 거 없앤 일
  q26 synonym    bm25=26 ent=26 seeds=- expanded=0  글자 틀린 부분 수정
  q27 synonym    bm25=27 ent=27 seeds=- expanded=0  인쇄기 용지 끼임
  q28 synonym    bm25=28 ent=28 seeds=- expanded=0  상사에게 좋은 평가 받은 날
  q29 synonym    bm25=29 ent=29 seeds=- expanded=0  날씨 때문에 바깥 이벤트 연기
  q30 synonym    bm25=30 ent=30 seeds=- expanded=0  DB 패스워드 변경
  q31 multihop   bm25=32 ent=2 seeds=e41 expanded=1  결제 모듈 담당자 언제 복귀해?
  q32 multihop   bm25=35 ent=4 seeds=e42,e11,e05 expanded=4  로그인 오류 원인이 된 라이브러리 버전
  q33 multihop   bm25=34 ent=5 seeds=e43,e24,e16 expanded=2  디자인 시안 보낸 사람 연락처
  q34 multihop   bm25=35 ent=2 seeds=e44 expanded=1  다음 분기 예산 승인권자 일정
  q35 multihop   bm25=36 ent=4 seeds=e45,e09 expanded=2  검색 API 관리하는 쪽 상황
  q36 multihop   bm25=37 ent=2 seeds=e46 expanded=1  고객사 계약서 보관 위치에 들어가는 방법
  q37 multihop   bm25=38 ent=3 seeds=e47,e26 expanded=1  온보딩 문서를 쓴 사람 근황
  q38 multihop   bm25=41 ent=4 seeds=e48,e11,e21 expanded=2  야간 배치 작업이 쓰는 서버 상태
  q39 multihop   bm25=42 ent=4 seeds=e49,e55,e56 expanded=4  모바일 앱 출시 날짜 누가 언제 결정해
  q40 multihop   bm25=42 ent=5 seeds=e50,e41,e20 expanded=2  번역 검수 맡은 외주 업체 진행 상황
  q41 distractor bm25=1 ent=1 seeds=e51,e52,e11 expanded=2  스테이징 배포 실패
  q42 distractor bm25=1 ent=1 seeds=e52,e51,e11 expanded=2  프로덕션 배포 실패
  q43 distractor bm25=1 ent=1 seeds=e53,e17,e54 expanded=1  3월 매출 보고서 어디 있어
  q44 distractor bm25=1 ent=1 seeds=e54,e53,e17 expanded=1  4월 매출 보고서
  q45 distractor bm25=1 ent=1 seeds=e55,e56,e42 expanded=3  안드로이드에서 로그인 안 되는 문제
  q46 distractor bm25=1 ent=1 seeds=e56,e55,e13 expanded=2  iOS 로그인 버튼 신고
  q47 distractor bm25=1 ent=1 seeds=e57,e58 expanded=0  users 테이블 인덱스
  q48 distractor bm25=1 ent=1 seeds=e58,e57 expanded=0  orders 테이블 인덱스 추가
  q49 distractor bm25=1 ent=1 seeds=e59,e60 expanded=0  영어 자막이 늦게 나와
  q50 distractor bm25=1 ent=1 seeds=e60,e59 expanded=0  일본어 자막 싱크
```

## Verdicts

| # | criterion | number | verdict |
|---|---|---|---|
| 1 | multihop R@3 >= BM25 R@3 + 0.2 | 0.400 vs 0.000 (+0.400) | met |
| 2 | multihop R@3 >= PPR 0.700 - 0.1 = 0.600 | 0.400 | lower than expected |
| 3 | every non-multihop category MRR >= BM25 MRR - 0.02 | worst synonym -0.0005; morph, exact, distractor 0.0000 | met |
| 4 | median cost <= half of PPR's (4.59 ms) | 0.107 ms (slowest 0.414 ms) | met |

## Why criterion 2 is lower (from the per-query ranks above)

- The link itself is always made: for each of the 10 multihop pairs the intermediate and the target
  share an entity (민수, jwt-lite, 지수, 박/이사, 플랫폼, 법무/드라이브, 태호, batch-02, 기획/회의,
  링크웍스), and the intermediate is BM25's rank 1 in all 10 queries. Every multihop target lands
  at rank 2 to 5 (R@5 = 1.0, read from the per-query ranks; not a criterion).
- What costs R@3 is the order rule: the seeds are the BM25 top 3 and stay at the top, so when BM25
  has 2 or 3 positive hits, the weak 2nd/3rd seeds (e.g. q32: e11 and e05 match only "버전") take
  ranks 2-3 and the target falls to 4. Targets reach rank 2 only in the 3 queries with a single
  positive seed (q31, q34, q36), and rank 3 in q37 (two seeds). In the other 6 they are at 4 or 5,
  sometimes also behind another expanded episode with more shared entities.
- PPR (0.700) has no such fixed seed block: its scores mix the target with the weak hits.
- The stated weak spot (a shared common noun in > 3 episodes is not linked) did not decide any
  multihop query here: "팀" (in > 3 episodes) is dropped, but each pair also shares a rarer entity.
  It did show the other way: "회의" is in exactly 3 episodes, so it stays an entity and links e39/e49.

## Limits

- 10 multihop queries: one query moves R@3 by 0.1. The data was written for PPR's criteria.
- Seeds are the top 3 with a BM25 score > 0 (a zero-score episode is not a hit); in 8 synonym queries
  BM25 finds nothing, so no seed and no expansion, and the ranking equals BM25's.
- PPR's numbers come from another branch's run; the cost comparison is across runs (inferred to be
  comparable: same method and data, not the same process).
- Ranking past the expanded episodes falls back to BM25 order; this choice only affects ranks below
  the expanded block (synonym MRR -0.0005 comes from q22, where 4 expanded episodes pushed the target
  from 23 to 26).
