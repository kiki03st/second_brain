# hs-temporal: hindsight's temporal arm fused with BM25

Criteria: `docs/bench/hs_criteria.md` (branch hs-temporal), fixed in the first commit together with
`bench/data/timeline.json`, before any code. Command: `python bench/hs_temporal.py`.

## What was measured

- Window parsing accuracy on 30 hand-written expressions (22 with a window, 8 that must give none).
  18 of the 22 follow the minimum rule set; 4 (`7번째 실행`, `실행 20-25`, `최근 다섯 번`,
  `마지막 실행`) are natural phrasings outside it, chosen when the data was written.
- Retrieval over 50 Korean episodes (46 with a run in 1-40, 4 with none; now_run = 41), 36 queries:
  temporal 13 (the last two use `그저께` / `얼마 전`, outside the rules), causal 10 (one with the
  caused_by link deliberately missing, one with no parsable window, one two-step chain), plain 13.
- Three rankings per query: BM25 alone (Kiwi + BM25 from `brain/calc/bm25.py`, positive scores
  only); BM25 fused by RRF (k = 60) with the arm restricted to its entry points (proximity only);
  BM25 fused with the full arm (proximity + spreading). R@1, R@3, MRR on the first correct target.
- Cost per query: measured, not a criterion.

## Output

```
episodes=50 (no run: 4) queries=36 parse items=30 now_run=41

window parsing: 26/30 = 0.867
  miss: '7번째 실행' expected=(7, 7) got=None
  miss: '실행 20-25' expected=(20, 25) got=(20, 20)
  miss: '최근 다섯 번' expected=(36, 40) got=None
  miss: '마지막 실행' expected=(40, 40) got=None

| category | n | bm25 R@1 | prox R@1 | fused R@1 | bm25 R@3 | prox R@3 | fused R@3 | bm25 MRR | prox MRR | fused MRR |
|---|---|---|---|---|---|---|---|---|---|---|
| temporal | 13 | 0.077 | 0.769 | 0.846 | 0.538 | 0.923 | 0.923 | 0.3585 | 0.8526 | 0.8910 |
| causal | 10 | 0.000 | 0.000 | 0.100 | 0.000 | 0.000 | 0.700 | 0.1082 | 0.0773 | 0.3641 |
| plain | 13 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.0000 | 1.0000 | 1.0000 |
| all | 36 | 0.389 | 0.639 | 0.694 | 0.556 | 0.694 | 0.889 | 0.5206 | 0.6904 | 0.7840 |

cost per query (bm25 + parse + arm + fusion), median: 0.22 ms (no criterion; varies by machine)

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | window parsing accuracy >= 0.9 | 0.867 | lower than expected |
| 2 | temporal: fused R@3 >= bm25 R@3 + 0.3 | 0.923 vs 0.538 (diff +0.385) | met |
| 3 | causal: fused R@3 >= bm25 R@3 + 0.2 and >= prox-only R@3 + 0.1 | 0.700 vs bm25 0.000 (diff +0.700), vs prox 0.000 (diff +0.700) | met |
| 4 | plain: fused MRR >= bm25 MRR - 0.02 | 1.0000 vs 1.0000 (diff +0.0000) | met |

per-query first-target ranks (bm25, prox, fused) and fused top 3:
  tq01 temporal window=12-12  bm25=9 prox=2 fused=1 top3=t02,t42,t01 target=t02  실행 12에서 배포한 거
  tq02 temporal window=26-26  bm25=5 prox=1 fused=1 top3=t08,t43,t06 target=t08  실행 26 통합 테스트 실패 내용
  tq03 temporal window=16-16  bm25=3 prox=1 fused=1 top3=t12,t44,t11 target=t12  실행 16 로그인 오류
  tq04 temporal window=29-31  bm25=2 prox=1 fused=1 top3=t17,t15,t16 target=t17  실행 29~31 사이 데이터베이스 마이그레이션
  tq05 temporal window=10-12  bm25=2 prox=1 fused=1 top3=t20,t22,t02 target=t20  10번째부터 12번째 실행 사이의 코드 리뷰
  tq06 temporal window=36-40  bm25=4 prox=1 fused=1 top3=t14,t44,t13 target=t14  최근 5번 로그인 오류
  tq07 temporal window=40-40  bm25=3 prox=1 fused=1 top3=t10,t43,t09 target=t10  직전 실행의 통합 테스트 실패
  tq08 temporal window=1-5    bm25=10 prox=1 fused=1 top3=t01,t42,t23 target=t01  처음 5번 실행 중 배포
  tq09 temporal window=1-3    bm25=2 prox=1 fused=1 top3=t11,t44,t13 target=t11  처음 3번 중에 로그인 오류
  tq10 temporal window=30-35  bm25=1 prox=1 fused=1 top3=t22,t39,t09 target=t22  실행 30~35 코드 리뷰
  tq11 temporal window=7-7    bm25=4 prox=1 fused=1 top3=t15,t16,t17 target=t15  실행 7 데이터베이스 마이그레이션
  tq12 temporal window=none   bm25=3 prox=3 fused=3 top3=t06,t09,t10 target=t10  그저께 통합 테스트 실패
  tq13 temporal window=none   bm25=4 prox=4 fused=4 top3=t13,t11,t12 target=t14  얼마 전 로그인 오류
  tq14 causal   window=20-20  bm25=7 prox=10 fused=3 top3=t24,t45,t23 target=t23  실행 20에 결제 API 장애가 난 원인
  tq15 causal   window=15-15  bm25=26 prox=30 fused=3 top3=t26,t16,t25 target=t25  실행 15 디스크 경고가 왜 떴는지
  tq16 causal   window=25-25  bm25=28 prox=32 fused=3 top3=t28,t16,t27 target=t27  실행 25의 HTTPS 접속 불가는 무엇 때문
  tq17 causal   window=18-18  bm25=4 prox=6 fused=2 top3=t30,t29,t16 target=t29  실행 18 검색 서버 CPU 경보의 원인
  tq18 causal   window=24-24  bm25=4 prox=6 fused=2 top3=t32,t31,t16 target=t31  실행 24에 환율 조회 실패한 이유
  tq19 causal   window=28-28  bm25=35 prox=39 fused=4 top3=t35,t33,t09 target=t34  실행 28 파이프라인 중단 원인
  tq20 causal   window=31-31  bm25=38 prox=41 fused=45 top3=t37,t45,t09 target=t36  실행 31에 장애 알림이 안 온 원인
  tq21 causal   window=34-34  bm25=4 prox=6 fused=1 top3=t38,t39,t09 target=t38  실행 34 메일 지연의 원인
  tq22 causal   window=33-33  bm25=41 prox=45 fused=3 top3=t41,t09,t40 target=t40  실행 33 메인 페이지가 느려진 이유
  tq23 causal   window=none   bm25=28 prox=28 fused=28 top3=t28,t01,t02 target=t27  얼마 전 HTTPS 접속 불가의 원인
  tq24 plain    window=none   bm25=1 prox=1 fused=1 top3=t23,t29,t38 target=t23  커넥션 풀 크기 줄인 거
  tq25 plain    window=none   bm25=1 prox=1 fused=1 top3=t27,t28,t01 target=t27  인증서 자동 갱신 끈 기록
  tq26 plain    window=none   bm25=1 prox=1 fused=1 top3=t29,t30,t01 target=t29  검색 인덱서 배치 주기
  tq27 plain    window=none   bm25=1 prox=1 fused=1 top3=t31,t32,t24 target=t31  환율 API 키 교체
  tq28 plain    window=none   bm25=1 prox=1 fused=1 top3=t33,t04,t34 target=t33  빌드 서버 운영체제 업그레이드
  tq29 plain    window=none   bm25=1 prox=1 fused=1 top3=t36,t25,t01 target=t36  웹훅 주소 변경
  tq30 plain    window=none   bm25=1 prox=1 fused=1 top3=t38,t39,t01 target=t38  메일 큐 워커 수
  tq31 plain    window=none   bm25=1 prox=1 fused=1 top3=t49,t01,t02 target=t49  신규 입사자 계정
  tq32 plain    window=none   bm25=1 prox=1 fused=1 top3=t48,t01,t02 target=t48  모니터링 대시보드 패널
  tq33 plain    window=none   bm25=1 prox=1 fused=1 top3=t49,t01,t02 target=t49  처음 입사한 사람 계정 발급
  tq34 plain    window=none   bm25=1 prox=1 fused=1 top3=t46,t01,t02 target=t46  최근 보안 업데이트한 패키지
  tq35 plain    window=none   bm25=1 prox=1 fused=1 top3=t16,t09,t17 target=t16  마이그레이션 실행하면서 인덱스 다시 만든 거
  tq36 plain    window=none   bm25=1 prox=1 fused=1 top3=t45,t37,t24 target=t45  장애 대응 체크리스트
```

## Verdicts

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | parsing accuracy >= 0.9 | 0.867 (26/30) | lower than expected: all 4 misses are the out-of-rule phrasings; `실행 20-25` is worse than a miss, it parses as run 20 alone. The 8 no-window items, including the traps `실행 권한`, `최근 변경된`, `처음 설치할`, `3번 실행해도`, were all correct. |
| 2 | temporal fused R@3 >= BM25 + 0.3 | 0.923 vs 0.538 (+0.385) | met. The one miss is `얼마 전` (no window); `그저께` was rescued only because BM25 already had the target at 3. |
| 3 | causal fused R@3 >= BM25 + 0.2 and >= prox-only + 0.1 | 0.700 vs 0.000 / 0.000 | met. But fused R@1 is 0.100: the arm puts the cause first (1.4 vs 1.0), BM25 puts the in-window effect first, and RRF lands the cause at 2-4. The three misses are the stated failures (missing link, no window) and the chain (the root cause t33 outranks the direct cause t34, 1.96 vs 1.4, so t34 falls to 4). |
| 4 | plain fused MRR >= BM25 - 0.02 | 1.0000 vs 1.0000 | met, but close to true by construction: with no window the arm returns nothing and the fused order equals BM25. It only tests that the parser does not fire on `처음`/`최근`/`실행` without a number, which it did not. |

## What limits these numbers

- Small set: 13 / 10 / 13 queries; one query moves temporal R@3 by 0.077 and causal R@3 by 0.1.
- The temporal queries were written so that the window decides (5-5 same-topic episodes at
  different runs, texts that never mention the run). That is the category's definition, so the
  +0.385 shows the mechanism works when time is the only signal, not how often that happens.
- Episodes with no run get proximity 0.5 and become entry points for every narrow window: the
  run-less t42-t45 sit at fused rank 2 in 7 of the 11 windowed temporal queries (inferred from the
  printed top 3) and t45 at 2 in tq14. This is hindsight's rule; here it does not cost a target its
  top-3 place, but it fills slot 2 with an undated note.
- Causal links are followed from an effect to its cause only (design reading of `caused_by`); the
  data has no effect-to-cause queries, so the reverse direction is untested.
- Scores are not capped at 1: the causal boost makes a cause outrank the event it explains, and a
  cause's cause outrank it again (tq19).
- Cost: median about 0.2 ms per query on this machine for 50 episodes (measured; scaling to large
  stores is not measured: link building is O(n^2) over timed episodes).
