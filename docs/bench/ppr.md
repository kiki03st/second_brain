# calc-ppr: Personalized PageRank over a concept graph against BM25

Criteria: `docs/bench/criteria.md` (calc-ppr). Run: `python bench/ppr.py`.

## What was measured

- Technique (`brain/calc/ppr.py`): an undirected bipartite graph, one node per content morpheme
  (the same Kiwi tokens as calc-bm25, `brain/calc/bm25.tokenize`) and one per episode, an edge where
  the morpheme appears in the episode (once, however often). Personalized PageRank by hand: restart
  uniformly over the query's morphemes that are in the graph, damping 0.85, power iteration until
  the L1 change is below 1e-8. Episodes ranked by their score, ties in dataset order.
- Baseline: the BM25 of calc-bm25 on the same tokens.
- Data: the shared `bench/data/episodes.json` (60) and `queries.json` (50, 10 per category), fixed
  in the first commit of calc-bm25. No new data on this branch.
- Cost: one query end to end (Kiwi tokenisation of the query, PPR, ranking) on the prebuilt graph,
  20 runs per query, median per query; the table gives the median over queries and the slowest.

## Output (exact)

```
episodes=60 queries=50 graph: 267 term nodes, 60 episode nodes, 352 edges, built in 0.11 ms

| category | n | bm25 R@1 | ppr R@1 | bm25 R@3 | ppr R@3 | bm25 MRR | ppr MRR |
|---|---|---|---|---|---|---|---|
| morph | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 |
| exact | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 |
| synonym | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.0393 | 0.0347 |
| multihop | 10 | 0.000 | 0.000 | 0.000 | 0.700 | 0.0271 | 0.3917 |
| distractor | 10 | 1.000 | 0.900 | 1.000 | 1.000 | 1.0000 | 0.9500 |
| non-multihop | 40 | 0.750 | 0.725 | 0.750 | 0.750 | 0.7598 | 0.7462 |
| all | 50 | 0.600 | 0.580 | 0.600 | 0.740 | 0.6133 | 0.6753 |

cost per query (median of 20 runs each): median over queries 9.19 ms, slowest query 10.02 ms; power iterations median 118.0, max 118

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | multihop: ppr R@3 >= bm25 R@3 + 0.2 | 0.700 vs 0.000 (diff +0.700) | met |
| 2 | other categories: ppr MRR >= bm25 MRR - 0.1 | pooled 0.7462 vs 0.7598 (diff -0.0137); worst single category distractor -0.0500 | met |
| 3 | cost: one query < 50 ms (median of 20 runs) | 9.19 ms median, 10.02 ms slowest | met |

per-query ranks (bm25, ppr):
  q01 exact      bm25=1 ppr=1  ERR_CONN_REFUSED 났던 거 다시 보여줘
  q02 exact      bm25=1 ppr=1  config.yaml 수정 요청
  q03 exact      bm25=1 ppr=1  #482 코멘트 내용
  q04 exact      bm25=1 ppr=1  test_relay.py 실패한 거
  q05 exact      bm25=1 ppr=1  Postgres 업그레이드 얘기
  q06 exact      bm25=1 ppr=1  #infra 채널 경고
  q07 exact      bm25=1 ppr=1  503 에러 기록
  q08 exact      bm25=1 ppr=1  김하늘 님 부탁
  q09 exact      bm25=1 ppr=1  PAYMENT_API_KEY 문제
  q10 exact      bm25=1 ppr=1  a3f9c21 커밋
  q11 morph      bm25=1 ppr=1  새 버전은 운영 서버에 배포했나요
  q12 morph      bm25=1 ppr=1  로그를 압축하고 옮기는 작업
  q13 morph      bm25=1 ppr=1  가입 화면 버튼 색 바꾸기
  q14 morph      bm25=1 ppr=1  캐시 비웠더니 빨라진 페이지
  q15 morph      bm25=1 ppr=1  의존성 설치하고 테스트 돌리기
  q16 morph      bm25=1 ppr=1  비밀번호 잊은 사용자에게 재설정 메일 보내기
  q17 morph      bm25=1 ppr=1  보고서 초안 검토 부탁
  q18 morph      bm25=1 ppr=1  이미지 크기 줄이면 업로드가 빨라지나
  q19 morph      bm25=1 ppr=1  주간 회의를 목요일 오후로 옮긴 일
  q20 morph      bm25=1 ppr=1  번역 파일 빠진 문장 채우기
  q21 synonym    bm25=21 ppr=21  어젯밤 장애 났던 일
  q22 synonym    bm25=23 ppr=51  급여 들어오는 날짜 변경
  q23 synonym    bm25=24 ppr=52  랩탑 교체 구매
  q24 synonym    bm25=24 ppr=24  손님이 돈 돌려 달라고 한 건
  q25 synonym    bm25=25 ppr=25  미팅룸 잡아 둔 거 없앤 일
  q26 synonym    bm25=26 ppr=26  글자 틀린 부분 수정
  q27 synonym    bm25=27 ppr=27  인쇄기 용지 끼임
  q28 synonym    bm25=28 ppr=28  상사에게 좋은 평가 받은 날
  q29 synonym    bm25=29 ppr=29  날씨 때문에 바깥 이벤트 연기
  q30 synonym    bm25=30 ppr=30  DB 패스워드 변경
  q31 multihop   bm25=32 ppr=2  결제 모듈 담당자 언제 복귀해?
  q32 multihop   bm25=35 ppr=2  로그인 오류 원인이 된 라이브러리 버전
  q33 multihop   bm25=34 ppr=4  디자인 시안 보낸 사람 연락처
  q34 multihop   bm25=35 ppr=2  다음 분기 예산 승인권자 일정
  q35 multihop   bm25=36 ppr=3  검색 API 관리하는 쪽 상황
  q36 multihop   bm25=37 ppr=2  고객사 계약서 보관 위치에 들어가는 방법
  q37 multihop   bm25=38 ppr=3  온보딩 문서를 쓴 사람 근황
  q38 multihop   bm25=41 ppr=2  야간 배치 작업이 쓰는 서버 상태
  q39 multihop   bm25=42 ppr=4  모바일 앱 출시 날짜 누가 언제 결정해
  q40 multihop   bm25=42 ppr=4  번역 검수 맡은 외주 업체 진행 상황
  q41 distractor bm25=1 ppr=1  스테이징 배포 실패
  q42 distractor bm25=1 ppr=1  프로덕션 배포 실패
  q43 distractor bm25=1 ppr=2  3월 매출 보고서 어디 있어
  q44 distractor bm25=1 ppr=1  4월 매출 보고서
  q45 distractor bm25=1 ppr=1  안드로이드에서 로그인 안 되는 문제
  q46 distractor bm25=1 ppr=1  iOS 로그인 버튼 신고
  q47 distractor bm25=1 ppr=1  users 테이블 인덱스
  q48 distractor bm25=1 ppr=1  orders 테이블 인덱스 추가
  q49 distractor bm25=1 ppr=1  영어 자막이 늦게 나와
  q50 distractor bm25=1 ppr=1  일본어 자막 싱크
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | multihop: PPR Recall@3 at least 0.2 above BM25 | 0.700 vs 0.000, +0.700 | met |
| 2 | other categories: PPR MRR no more than 0.1 below BM25 | pooled 0.7462 vs 0.7598 (-0.0137); worst category distractor -0.050 | met |
| 3 | cost: one query under 50 ms (median of 20 runs) | 9.2 ms median, 10.0 ms slowest query | met |

## What limits these numbers

- Multihop Recall@1 stays 0.000 for PPR: on all 10 queries the intermediate episode ranks first
  and the target 2nd to 4th. PPR brings the target into the top 3 on 7 of 10; it does not tell that
  the target, not the intermediate, is what the query is after.
- The multihop items are built the easy way for a graph: each target is linked to its intermediate
  by a rare word (a name, `batch-02`, `jwt-lite`) that few other episodes share. With common bridge
  words, or many episodes per bridge, the walk spreads thinner (inferred, not measured).
- PPR costs a little on direct lookup: distractor q43 (`3월 매출 보고서`) dropped from 1st to 2nd,
  because the walk also credits its near-duplicate (4월) through every shared word. synonym MRR moved
  only in the tail ranks (misses for both).
- Cost: of the ~9 ms, PPR itself is ~8.6 ms and query tokenisation ~0.1 ms (measured once on q31,
  not part of the printed output). The 1e-8 tolerance takes 118 iterations on this bipartite graph.
  Graph size here is 327 nodes; cost grows with edges times iterations, so 60 episodes says little
  about thousands (inferred).
- 10 queries per category: one query moves Recall by 0.1.
