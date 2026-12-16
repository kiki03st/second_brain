# calc-om-bitemporal: graphiti bi-temporal edges with rule-based invalidation

## What was measured

`brain/calc/om_bitemporal.py` stores each fact as an edge (subject, relation, object) with
valid_at, invalid_at, created_at, expired_at. On adding edge E, the candidates C are the live
(expired_at is None) edges with the same subject and relation and a different object; this fixed
rule replaces graphiti's LLM contradiction check. If some c in C starts later than E, E gets
invalid_at = the smallest such start and expired_at = now. Every c in C that starts earlier than E
and overlaps it in valid time gets invalid_at = E.valid_at and expired_at = now. Exact duplicates
(subject, relation, object, valid_at) are not added. "As of t" returns objects with
valid_at <= t < invalid_at (invalid_at None = open). Time unit: runs (design); now = arrival index.

Baselines on the same stream: (1) overwrite store, one object per key, last arrival wins, no
history, so it answers the same object for every t; (2) append-only store answering as-of t with
the object(s) of the latest valid_at <= t for the key (all objects on a tie).

Data: `bench/data/edges.json`, written by `bench/data/gen_edges.py` (seed 20261216) in the first
commit (22f937b), before any implementation. 302 arriving edges (288 distinct facts, 14 exact
duplicates arriving again, 71 arriving late by 5-60 runs), 48 (subject, relation) keys (38
single-valued, 10 multi-valued: 사용 언어, 참여 프로젝트, 보유 자격증), 144 as-of queries (114 on
single-valued keys, 30 on multi-valued keys, 27 of all queries expect the empty set). Expected
sets come from the generator's true timeline. Accuracy = exact match of the returned object set.

## Output of `python bench/om_bitemporal.py`

```
dataset: 302 arriving edges (14 exact duplicates, 71 late), 48 keys (38 single-valued, 10 multi-valued), 144 as-of queries
bitemporal store: 288 edges kept (14 duplicates dropped), 240 expired

| query group | n | bitemporal | overwrite | append-only |
|---|---|---|---|---|
| single | 114 | 0.939 | 0.193 | 1.000 |
| single, key with late arrival | 99 | 0.929 | 0.202 | 1.000 |
| single, key all in order | 15 | 1.000 | 0.133 | 1.000 |
| multi | 30 | 0.333 | 0.000 | 0.333 |

bitemporal misses:
  [single] 권민재 / 사용 노트북 @ 163: expected ['그램'], got ['그램', '맥북 에어']
  [single] 권민재 / 사용 노트북 @ 132: expected ['맥북 에어'], got ['갤럭시북', '맥북 에어', '맥북 프로']
  [single] 신예린 / 담당 고객사 @ 24: expected ['누리텔레콤'], got ['누리텔레콤', '새벽물류']
  [single] 윤재원 / 소속 팀 @ 113: expected ['검색팀'], got ['검색팀', '추천팀']
  [single] 정하늘 / 직책 @ 35: expected ['수석'], got ['수석', '주임']
  [single] 조수아 / 소속 팀 @ 127: expected ['보안팀'], got ['보안팀', '플랫폼팀']
  [single] 한지민 / 직책 @ 105: expected ['팀장'], got ['수석', '팀장']
  [multi] 권민재 / 보유 자격증 @ 178: expected ['CKA', 'SQLD', '정보보안기사', '정보처리기사'], got ['SQLD']
  [multi] 권민재 / 보유 자격증 @ 180: expected ['CKA', 'SQLD', '정보보안기사', '정보처리기사'], got ['SQLD']
  [multi] 권민재 / 보유 자격증 @ 105: expected ['CKA', '정보보안기사', '정보처리기사'], got ['CKA']
  [multi] 김민수 / 보유 자격증 @ 204: expected ['AWS 자격증', 'CKA', 'SQLD', '리눅스마스터', '정보보안기사', '정보처리기사'], got ['AWS 자격증']
  [multi] 김민수 / 보유 자격증 @ 133: expected ['CKA', '정보보안기사', '정보처리기사'], got ['정보처리기사']
  [multi] 오세훈 / 사용 언어 @ 204: expected ['C++', '자바', '코틀린', '타입스크립트'], got ['C++']
  [multi] 오세훈 / 사용 언어 @ 117: expected ['C++', '자바', '코틀린', '타입스크립트'], got ['C++']
  [multi] 오세훈 / 사용 언어 @ 58: expected ['코틀린', '타입스크립트'], got ['코틀린']
  [multi] 윤재원 / 참여 프로젝트 @ 202: expected ['결제 이전', '데이터 이관', '로그 통합', '보안 점검', '앱 리뉴얼', '추천 고도화'], got ['데이터 이관']
  [multi] 윤재원 / 참여 프로젝트 @ 97: expected ['결제 이전', '로그 통합', '보안 점검', '앱 리뉴얼', '추천 고도화'], got ['추천 고도화']
  [multi] 임태현 / 참여 프로젝트 @ 197: expected ['결제 이전', '데이터 이관', '로그 통합', '보안 점검', '추천 고도화'], got ['보안 점검']
  [multi] 임태현 / 참여 프로젝트 @ 142: expected ['결제 이전', '로그 통합', '추천 고도화'], got ['로그 통합']
  [multi] 임태현 / 참여 프로젝트 @ 146: expected ['결제 이전', '로그 통합', '추천 고도화'], got ['로그 통합']
  [multi] 장서윤 / 사용 언어 @ 75: expected ['C++', '자바', '타입스크립트'], got ['타입스크립트']
  [multi] 장서윤 / 사용 언어 @ 104: expected ['C++', '자바', '타입스크립트', '파이썬'], got ['파이썬']
  [multi] 장서윤 / 사용 언어 @ 197: expected ['C++', '자바', '타입스크립트', '파이썬'], got ['파이썬']
  [multi] 조수아 / 보유 자격증 @ 203: expected ['AWS 자격증', 'CKA', 'SQLD', '리눅스마스터', '정보보안기사'], got ['CKA']
  [multi] 최유진 / 보유 자격증 @ 190: expected ['AWS 자격증', 'CKA', 'SQLD', '리눅스마스터', '정보보안기사'], got ['CKA']
  [multi] 최유진 / 보유 자격증 @ 168: expected ['AWS 자격증', 'SQLD', '리눅스마스터', '정보보안기사'], got ['AWS 자격증', '정보보안기사']
  [multi] 최유진 / 참여 프로젝트 @ 99: expected ['검색 개편', '로그 통합'], got ['검색 개편']

| criterion | target | measured | verdict |
|---|---|---|---|
| 1. single-valued as-of accuracy | >= 0.95 and >= overwrite + 0.4 (0.593) | 0.939 (overwrite 0.193) | lower than expected |
| 2. single-valued vs append-only | >= 1.000 | 0.939 | lower than expected |
| 3. predicted weakness, multi-valued | < 0.7 | 0.333 | met (weakness confirmed) |
```

## Verdict per criterion

1. Single-valued as-of accuracy 0.939 (107/114). Target >= 0.95 and >= overwrite + 0.4 (0.593).
   The margin over overwrite (+0.746) is met; the absolute bar of 0.95 is not.
   **Lower than expected.**
2. Single-valued accuracy vs append-only: 0.939 vs 1.000. The invalidation loses 7 queries that
   the plain append-only store answers correctly. **Lower than expected.**
3. Predicted weakness on multi-valued keys: 0.333 (10/30) < 0.7. Every later object closes the
   earlier ones, so only the newest object survives (correct only while one object or the first
   same-start pair is true). **Met (weakness confirmed).** The append-only baseline scores the
   same 0.333 here, for the same reason (it also returns one start's objects).

## Why the single-valued misses happen (from tracing the store; measured on the data above)

All 7 misses are on keys with a late arrival (keys all in order: 15/15 correct) and all are of
one shape: two objects returned where one is true. Cause: the candidate set contains only live
edges. Once an edge has been closed it is expired and is never revisited, so a late edge that
belongs inside its valid interval cannot shorten it. Traced example, 권민재 / 사용 노트북: 갤럭시북@89
was closed at 153 by 그램@153 (expired at arrival 223); 맥북 프로@121 then arrived late (arrival 230)
and saw only 그램 as live, so 갤럭시북 kept [89, 153) and overlaps 맥북 프로 [121, 153). Likewise
맥북 에어@132 (arrival 268) saw only 맥북 프로@177, so it got [132, 177) and overlaps 그램
[153, 177). The append-only store has no such state: it always takes the latest start <= t, which
is exactly right for single-valued keys whose facts only carry a start.

## Limits

- The edges carry only valid_at; no source states an end (graphiti can extract invalid_at from
  text). With start-only single-valued facts, "latest start wins" is the truth by construction, so
  append-only is an upper bound here and criterion 2 can at best tie. Inferred: invalidation would
  have something to win only with explicit ends or retractions, which this dataset does not have.
- The contradiction rule (different object = contradiction) replaces an LLM judgement. graphiti's
  LLM would likely not call two languages contradictory (inferred, not measured), so criterion 3
  measures this rule, not graphiti as shipped.
- "Live" is read as expired_at is None, per the criteria text. A variant that also revisits expired
  edges was not built or measured (it would be a change of the technique, not a constant).
- Late fraction (0.25), delays (5-60 runs) and segment counts are generator constants chosen before
  implementation; the miss rate depends on how many late edges fall inside already-closed intervals.
- 302 edges is just above the 300 minimum; 14 of them are duplicates (288 distinct facts).
