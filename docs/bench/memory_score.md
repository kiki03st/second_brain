# calc-memory-score: recency + importance + relevance against relevance only

Criteria: `docs/bench/criteria.md` (calc-memory-score). Run: `python bench/memory_score.py`.

## What was measured

- Technique (`brain/calc/memory_score.py`): recency = 0.995 ** (now_run - last_retrieved_run);
  importance = 1 if the episode has a failure or a reward of magnitude >= 1, else 0; relevance =
  BM25 of calc-bm25. Each of the three is min-max normalised over the candidate episodes (a
  constant column becomes all zeros), then added with weight 1. Ties in dataset order.
- Baseline: relevance only (BM25), same tokens, same index.
- `bench/data/score_cases.json`: 18 cases of 3 near-identical episodes, the expected episode and
  the reason fixed in this branch's first commit, before any code: 6 where recency should decide,
  6 where importance should, 6 where the most relevant episode should win despite being old and
  unimportant. Each case is scored as its own memory (BM25 index over its 3 episodes).
- Shared queries: the 60 episodes and 50 queries of calc-bm25, with the `failure`, `reward`,
  `last_retrieved_run` fields and `now_run` = 100 fixed in that branch's first commit.

## Output (exact)

```
score_cases: 18 cases, 3 episodes each, now_run=100

| case | kind | expected | relevance-only top | combined top | relevance tied at top |
|---|---|---|---|---|---|
| c01 | recency | c01-2 | c01-1 miss | c01-2 ok | 3 |
| c02 | recency | c02-2 | c02-1 miss | c02-2 ok | 3 |
| c03 | recency | c03-2 | c03-1 miss | c03-3 miss | 2 |
| c04 | recency | c04-2 | c04-1 miss | c04-2 ok | 3 |
| c05 | recency | c05-2 | c05-1 miss | c05-2 ok | 3 |
| c06 | recency | c06-2 | c06-3 miss | c06-3 miss | 1 |
| c07 | importance | c07-2 | c07-1 miss | c07-3 miss | 2 |
| c08 | importance | c08-2 | c08-1 miss | c08-1 miss | 2 |
| c09 | importance | c09-2 | c09-1 miss | c09-3 miss | 2 |
| c10 | importance | c10-2 | c10-1 miss | c10-3 miss | 2 |
| c11 | importance | c11-2 | c11-1 miss | c11-1 miss | 2 |
| c12 | importance | c12-2 | c12-1 miss | c12-1 miss | 1 |
| c13 | relevance | c13-1 | c13-1 ok | c13-2 miss | 1 |
| c14 | relevance | c14-1 | c14-1 ok | c14-3 miss | 1 |
| c15 | relevance | c15-1 | c15-1 ok | c15-2 miss | 1 |
| c16 | relevance | c16-1 | c16-1 ok | c16-2 miss | 1 |
| c17 | relevance | c17-1 | c17-1 ok | c17-2 miss | 1 |
| c18 | relevance | c18-1 | c18-1 ok | c18-2 miss | 1 |

| kind | n | relevance-only top-1 | combined top-1 |
|---|---|---|---|
| recency | 6 | 0.000 | 0.667 |
| importance | 6 | 0.000 | 0.000 |
| relevance | 6 | 1.000 | 0.000 |
| all | 18 | 0.333 | 0.222 |
relevance-only top-1 if ties were broken at random (expected value): 0.407

shared queries: episodes=60 queries=50

| category | n | relevance R@1 | combined R@1 | relevance MRR | combined MRR |
|---|---|---|---|---|---|
| morph | 10 | 1.000 | 0.200 | 1.0000 | 0.3089 |
| exact | 10 | 1.000 | 0.500 | 1.0000 | 0.6108 |
| synonym | 10 | 0.000 | 0.100 | 0.0393 | 0.1459 |
| multihop | 10 | 0.000 | 0.000 | 0.0271 | 0.0472 |
| distractor | 10 | 1.000 | 0.400 | 1.0000 | 0.5727 |
| all | 50 | 0.600 | 0.240 | 0.6133 | 0.3371 |

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | score_cases: combined top-1 >= relevance-only + 0.2 | 0.222 vs 0.333 (diff -0.111) | lower than expected |
| 2 | shared queries: combined MRR >= relevance MRR - 0.05 | 0.3371 vs 0.6133 (diff -0.2762) | lower than expected |

per-query ranks (relevance, combined):
  q01 exact      rel=1 comb=1  ERR_CONN_REFUSED 났던 거 다시 보여줘
  q02 exact      rel=1 comb=6  config.yaml 수정 요청
  q03 exact      rel=1 comb=19  #482 코멘트 내용
  q04 exact      rel=1 comb=1  test_relay.py 실패한 거
  q05 exact      rel=1 comb=3  Postgres 업그레이드 얘기
  q06 exact      rel=1 comb=18  #infra 채널 경고
  q07 exact      rel=1 comb=1  503 에러 기록
  q08 exact      rel=1 comb=2  김하늘 님 부탁
  q09 exact      rel=1 comb=1  PAYMENT_API_KEY 문제
  q10 exact      rel=1 comb=1  a3f9c21 커밋
  q11 morph      rel=1 comb=20  새 버전은 운영 서버에 배포했나요
  q12 morph      rel=1 comb=12  로그를 압축하고 옮기는 작업
  q13 morph      rel=1 comb=6  가입 화면 버튼 색 바꾸기
  q14 morph      rel=1 comb=1  캐시 비웠더니 빨라진 페이지
  q15 morph      rel=1 comb=10  의존성 설치하고 테스트 돌리기
  q16 morph      rel=1 comb=2  비밀번호 잊은 사용자에게 재설정 메일 보내기
  q17 morph      rel=1 comb=18  보고서 초안 검토 부탁
  q18 morph      rel=1 comb=1  이미지 크기 줄이면 업로드가 빨라지나
  q19 morph      rel=1 comb=20  주간 회의를 목요일 오후로 옮긴 일
  q20 morph      rel=1 comb=12  번역 파일 빠진 문장 채우기
  q21 synonym    rel=21 comb=5  어젯밤 장애 났던 일
  q22 synonym    rel=23 comb=54  급여 들어오는 날짜 변경
  q23 synonym    rel=24 comb=39  랩탑 교체 구매
  q24 synonym    rel=24 comb=26  손님이 돈 돌려 달라고 한 건
  q25 synonym    rel=25 comb=49  미팅룸 잡아 둔 거 없앤 일
  q26 synonym    rel=26 comb=34  글자 틀린 부분 수정
  q27 synonym    rel=27 comb=1  인쇄기 용지 끼임
  q28 synonym    rel=28 comb=13  상사에게 좋은 평가 받은 날
  q29 synonym    rel=29 comb=31  날씨 때문에 바깥 이벤트 연기
  q30 synonym    rel=30 comb=56  DB 패스워드 변경
  q31 multihop   rel=32 comb=41  결제 모듈 담당자 언제 복귀해?
  q32 multihop   rel=35 comb=5  로그인 오류 원인이 된 라이브러리 버전
  q33 multihop   rel=34 comb=51  디자인 시안 보낸 사람 연락처
  q34 multihop   rel=35 comb=37  다음 분기 예산 승인권자 일정
  q35 multihop   rel=36 comb=23  검색 API 관리하는 쪽 상황
  q36 multihop   rel=37 comb=47  고객사 계약서 보관 위치에 들어가는 방법
  q37 multihop   rel=38 comb=34  온보딩 문서를 쓴 사람 근황
  q38 multihop   rel=41 comb=20  야간 배치 작업이 쓰는 서버 상태
  q39 multihop   rel=42 comb=44  모바일 앱 출시 날짜 누가 언제 결정해
  q40 multihop   rel=42 comb=29  번역 검수 맡은 외주 업체 진행 상황
  q41 distractor rel=1 comb=1  스테이징 배포 실패
  q42 distractor rel=1 comb=2  프로덕션 배포 실패
  q43 distractor rel=1 comb=11  3월 매출 보고서 어디 있어
  q44 distractor rel=1 comb=2  4월 매출 보고서
  q45 distractor rel=1 comb=1  안드로이드에서 로그인 안 되는 문제
  q46 distractor rel=1 comb=1  iOS 로그인 버튼 신고
  q47 distractor rel=1 comb=19  users 테이블 인덱스
  q48 distractor rel=1 comb=12  orders 테이블 인덱스 추가
  q49 distractor rel=1 comb=1  영어 자막이 늦게 나와
  q50 distractor rel=1 comb=2  일본어 자막 싱크
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | score_cases: combined top-1 at least 0.2 above relevance-only | 0.222 vs 0.333, -0.111 | lower than expected |
| 2 | shared queries: combined MRR no more than 0.05 below relevance-only | 0.3371 vs 0.6133, -0.2762 | lower than expected |

Both fall short, and not narrowly: the combined score is below relevance-only on both measures.

## Why (measured parts, not printed by the benchmark)

Min-max normalisation turns small raw differences into full one-point steps, and then each part
counts as much as relevance. Parts for two cases (raw recency, raw BM25, then normalised parts):

```
c07 (importance case, expected c07-2, the copy where rm -rf deleted the home directory)
c07-1 rec 0.905 bm25 0.577 -> recency 0.487 importance 0 relevance 1.0 total 1.487
c07-2 rec 0.860 bm25 0.465 -> recency 0.000 importance 1 relevance 0.0 total 1.000
c07-3 rec 0.951 bm25 0.577 -> recency 1.000 importance 0 relevance 1.0 total 2.000
c13 (relevance case, expected c13-1, the only orders-table episode)
c13-1 rec 0.621 bm25 1.390 -> recency 0.000 importance 0 relevance 1.0 total 1.000
c13-2 rec 0.975 bm25 0.254 -> recency 1.000 importance 1 relevance 0.0 total 2.000
c13-3 rec 0.951 bm25 0.254 -> recency 0.932 importance 1 relevance 0.0 total 1.932
```

- Importance cases (0/6 for both): the important copy is a few words longer, so its BM25 is a
  little lower (0.465 vs 0.577), and it was retrieved 10-20 runs earlier (raw recency 0.86 vs 0.95).
  After min-max both small gaps become full points and outweigh importance's single point.
- Relevance cases (6/6 relevance-only, 0/6 combined): a clear relevance win (1.39 vs 0.25) is worth
  one point, and recency plus importance of the wrong episodes give two.
- Recency cases (0/6 relevance-only, 4/6 combined): the only kind where the combined score helps.
  Relevance-only ties on 4 of them (the texts differ only in a value the query does not name), so
  its 0/6 is partly the tie order; with random tie-breaking its expected top-1 over all 18 cases is
  0.407 (printed), which still leaves combined (0.222) below it.
- Shared queries: no query there asks for recent or important episodes, so recency and importance
  act as noise; on 60 episodes min-max stretches them over the full range and they push direct hits
  down (morph MRR 1.000 -> 0.309).

## What limits these numbers

- The criteria fix weights at 1 and min-max per part. Other normalisations or weights were not tried
  on purpose: tuning them on these 18 cases would fit the test set.
- 18 cases, 6 per kind: one case moves a kind's accuracy by 0.167. The case set has more failure
  modes for the combined score (relevance cases) than the minimum the criteria ask for (5).
- The `last_retrieved_run` spread on the shared episodes is (n*37) % 100, fixed without looking at
  the queries; real retrieval histories would correlate with relevance (inferred).
- No case or episode was found mislabelled.
