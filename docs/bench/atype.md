# Answer-type hop rule: one fixed LLM-free rule after baseline B

Criteria: `docs/bench/atype_criteria.md` (committed first, unchanged). Data: `bench/data/combo2/`
unchanged. Code: `brain/calc/atype.py` (pure functions; analyser passed in, no IO, no clock; the
hop candidates are `brain/calc/hop.py`'s), `bench/atype.py` (run `python -m bench.atype`, about
35 s, deterministic: two runs give identical output), `tests/test_calc_atype.py`. Not wired into
run.py, the CLI or the roles. No parameter is tuned; nothing is chosen on dev.

## Verdict

**The rule fails and is rejected** (drop rule: criterion 2 fails).

- B reproduces exactly: dev 0.710 (213/300), test 0.680 (204/300), multihop 0/17 on both splits.
- The gate is tight, as intended: it fires on 6 dev and 7 test queries (6 non-multihop on each
  split). But it opens on only 1 multihop query (test q572, correct), so multihop goes 0/17 -> 1/17
  on test (R@3 0.000 -> 0.059, MRR 0.000 -> 0.059) and stays 0/17 on dev.
- Its few off-target fires are mostly harmful: exact loses 4 on dev (85 -> 81) and 1 on test
  (82 -> 81); distractor loses 1 on dev (21 -> 20) and 2 on test (21 -> 19).
- Overall test 0.673 [0.623, 0.727] against B 0.680 [0.630, 0.733]; paired difference
  B+atype - B -0.007, 95% [-0.020, +0.007] on test; dev -0.017 [-0.033, -0.003].

| criterion (test) | value | verdict |
|---|---|---|
| 1. multihop >= 4/17 | 1/17 | FAIL |
| 2. fires on <= 10 non-multihop, no kind loses > 1 | 6 fires; distractor loses 2 | FAIL |
| 3. test > 0.680 and paired CI lower bound > 0 | 0.673; -0.020 | FAIL |
| 4. abs(dev - test) <= 0.05 | abs(0.693 - 0.673) = 0.020 | pass |

## Why (diagnostic, 34 multihop queries)

- The multihop questions rarely carry a typed interrogative. Only 6 of 34 get a type (place 4,
  time 2; dev 1, test 5). The other 28 ask with 뭐 / 무슨 / 어떻게 or as yes/no questions
  ("...받았지?", "...나왔어?"), which the criteria give no type, so the rule never fires on them.
- Of the 6 typed ones, t never holds the type, as hoped, but the gold holds it in only 1 (q572,
  "민지 남동생 직장이 어디야?"). In the other 5 the gold states the answer in a form the detectors
  do not see (a place without an NNP + 에/에서, a time without a number or weekday/relative-day
  word), so no typed candidate exists.
- The one fire is correct and B answers it: q572 becomes correct. No multihop query is lost only
  to B's abstention (rule fires with the gold as answer while B abstains: 0).
- The forced hop still points the right way (gold first among hop candidates in 22 of 34; B
  answers 11 of those), but only 5 of the 22 have a typed question. The answer type is not the
  signal that separates multihop queries: most of them ask "what".
- Off multihop, typed questions are common (dev 104, test 112 of 300 overall). Of the 12
  non-multihop fires (checked query by query), 8 were correct under B and are lost (exact dev 4,
  test 1; distractor dev 1, test 2). In each of the 8 the top already answers and the detector
  misses it: person answers written as common nouns (동기들, 대리님, 가족들, 막내), a place as NNP
  + noun without 에/에서 (전주 한옥마을에서), a quantity with a native numeral (두 시간), and a
  "when" question whose answer is the episode's own date rather than a word in its text. The
  other 4 (2 noanswer, 1 exact and 1 paraphrase that B already had wrong) do not change.

## Reading of the criteria

Nothing in the criteria was impossible as written; no deviation was needed. Choices where the text
leaves room:

1. Question type is read from the query's Kiwi tokens: a token whose form is one of the listed
   interrogatives. Kiwi splits 누가 / 누구랑 / 누구와 into 누구 + particle, so 누구 covers them
   (the unsplit forms are matched too). A query with several interrogatives takes the first by
   position. 얼마나 (a single MAG token) is not 얼마 and gives no type; 언제나 likewise.
2. "Korean numeral word": a token tagged NR whose form is spelled only with 일 이 삼 사 오 육 칠 팔
   구 십 백 천 만 (so compounds like 삼만 count; native numerals such as 다섯 do not, as they are
   not in the list). "Directly followed by a counter or unit noun" is the next token tagged NNB or
   NNG.
3. Time: an SN token whose next token's form is 일, 월, 시 or 년; or any token whose form is a
   weekday noun (월요일 ... 일요일) or one of 어제, 오늘, 그저께, 내일.
4. "Not in the query" for person and place: the form is not among the query's Kiwi token forms.
   Place requires the very next token to be JKB with form 에 or 에서.
5. Hop candidates are `hop.hop(..., force=True)`'s (force skips the coverage test only; E, the
   candidate set, the 1/deg hop score and the tie-break are hop.py's). The typed candidates keep
   that order; the rule answers with the first. t is the episode B answers with (hop.md reading 1).
6. A query "fires" when the rule moves the answer (typed question, t lacks the type, a typed
   candidate exists), counted whether or not B then abstains. Correctness, R@3/MRR (answer group
   moved first) and bootstrap settings are as in hop.md readings 6 and 8.
7. Diagnostic: "gold holds" is true when any gold episode holds the type. "Lost only because B
   abstains" counts multihop queries where the rule fires, its answer is the gold, and B's top
   score is below the threshold. "Gold 1st forced" is hop.py's first candidate (no gate, no type
   filter) being the gold, for comparison with hop.md.

## Printed output

Exact output of `python -m bench.atype` at this commit.

```
== baseline B: contrast/bm25/none/temporal_kr_week/additive/none/fixed (fixed threshold fitted on pooled dev: 0.4811940809708829)
  dev  0.710 (213/300)  R@3 0.800  MRR 0.771   multihop 0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  test 0.680 (204/300)  R@3 0.796  MRR 0.749   multihop 0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  recorded: dev 0.710 (213/300), test 0.680 (204/300), multihop 0/17 both -> reproduced

== question type per kind (quantity / time / person / place / none)
  kind               dev q/t/p/l/-       test q/t/p/l/-
  exact              9/17/ 6/ 8/45       12/22/ 8/ 4/39
  morph              3/ 0/ 0/ 0/19        1/ 2/ 0/ 0/19
  noanswer          10/ 9/ 1/ 4/21        7/11/ 1/ 5/21
  distractor         6/ 0/ 1/ 0/14        4/ 0/ 1/ 0/16
  recent             0/ 0/ 0/ 0/21        0/ 0/ 0/ 0/21
  duplicate          3/ 1/ 1/ 1/15        1/ 2/ 2/ 1/15
  temporal           0/ 0/ 0/ 0/17        0/ 0/ 0/ 0/17
  paraphrase         3/ 0/ 1/ 1/12        3/ 0/ 2/ 1/11
  update             8/ 0/ 2/ 2/ 5        7/ 0/ 1/ 2/ 7
  multihop           0/ 0/ 0/ 1/16        0/ 2/ 0/ 3/12
  combined           5/ 0/ 1/ 0/11        2/ 2/ 1/ 2/10
  all dev: quantity 47, time 27, person 13, place 17, none 196
  all test: quantity 37, time 41, person 16, place 18, none 188

== rule fires (typed question, t lacks the type, a hop candidate holds it), per kind
  kind              dev      test
  exact           4/ 85     2/ 85
  morph           0/ 22     0/ 22
  noanswer        0/ 45     2/ 45
  distractor      1/ 21     2/ 21
  recent          0/ 21     0/ 21
  duplicate       0/ 21     0/ 21
  temporal        0/ 17     0/ 17
  paraphrase      1/ 17     0/ 17
  update          0/ 17     0/ 17
  multihop        0/ 17     1/ 17
  combined        0/ 17     0/ 17
  all dev: 6; non-multihop dev: 6
  all test: 7; non-multihop test: 6

== per kind accuracy, B -> B+atype (combo2's correctness)
  exact       dev 1.000 (85) -> 0.953 (81)   test 0.965 (82) -> 0.953 (81)
  morph       dev 0.955 (21) -> 0.955 (21)   test 1.000 (22) -> 1.000 (22)
  noanswer    dev 0.889 (40) -> 0.889 (40)   test 0.822 (37) -> 0.822 (37)
  distractor  dev 1.000 (21) -> 0.952 (20)   test 1.000 (21) -> 0.905 (19)
  recent      dev 0.190 ( 4) -> 0.190 ( 4)   test 0.048 ( 1) -> 0.048 ( 1)
  duplicate   dev 1.000 (21) -> 1.000 (21)   test 0.952 (20) -> 0.952 (20)
  temporal    dev 0.882 (15) -> 0.882 (15)   test 0.824 (14) -> 0.824 (14)
  paraphrase  dev 0.000 ( 0) -> 0.000 ( 0)   test 0.000 ( 0) -> 0.000 ( 0)
  update      dev 0.176 ( 3) -> 0.176 ( 3)   test 0.235 ( 4) -> 0.235 ( 4)
  multihop    dev 0.000 ( 0) -> 0.000 ( 0)   test 0.000 ( 0) -> 0.059 ( 1)
  combined    dev 0.176 ( 3) -> 0.176 ( 3)   test 0.176 ( 3) -> 0.176 ( 3)

== multihop acc@1 / R@3 / MRR
  dev  B       0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  dev  B+atype 0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  test B       0.000 (  0/ 17)  R@3 0.000  MRR 0.000
  test B+atype 0.059 (  1/ 17)  R@3 0.059  MRR 0.059

== overall accuracy (95% bootstrap, 1000 resamples, seed 7)
  B       dev  0.710 (213/300)  R@3 0.800  MRR 0.771  95% [0.657, 0.763]
  B       test 0.680 (204/300)  R@3 0.796  MRR 0.749  95% [0.630, 0.733]
  B+atype dev  0.693 (208/300)  R@3 0.800  MRR 0.762  95% [0.640, 0.747]
  B+atype test 0.673 (202/300)  R@3 0.800  MRR 0.745  95% [0.623, 0.727]

== paired difference B+atype - B (2000 resamples, seed 7)
  dev  -0.017  95% [-0.033, -0.003]
  test -0.007  95% [-0.020, +0.007]

== criteria (test)
  1. multihop test 1/17 >= 4: FAIL
  2. fires on 6 non-multihop test queries (<= 10); largest non-multihop kind loss 2 (<= 1): FAIL
  3. test 0.673 > 0.680 and paired CI lower bound -0.020 > 0: FAIL
  4. |dev - test| = |0.693 - 0.673| = 0.020 <= 0.05: pass
  verdict: rejected (criterion 2, drop rule)

== diagnostic: multihop queries (gold first among the hop candidates: forced, no type filter; '-' = absent)
  query  split type     t holds gold holds #typed fires ans=gold B answers gold 1st forced correct  text
  q408   dev   -              -          -      0    no       no        no             yes      no  고등학교 은사님 무슨 소식 있으셨지?
  q413   dev   -              -          -      0    no       no        no             yes      no  사촌 누나 직장 이사 갔다며?
  q414   dev   -              -          -      0    no       no        no              no      no  사장님 아드님 진학 소식 들었어?
  q419   dev   -              -          -      0    no       no       yes              no      no  조카 유치원 담임이 연락한 내용 뭐였지?
  q424   dev   place         no         no      0    no       no       yes             yes      no  단골 미용실 디자이너 어디로 간다고 했지?
  q433   dev   -              -          -      0    no       no        no              no      no  아내 친구가 보내 준 과일 도착했나?
  q435   dev   -              -          -      0    no       no       yes             yes      no  아빠 동창분이 도와주신 게 뭐였더라?
  q442   dev   -              -          -      0    no       no        no              no      no  서연 씨가 수련하는 곳 무슨 소식 있었지?
  q448   dev   -              -          -      0    no       no       yes             yes      no  차 딜러가 챙겨 준 게 뭐였더라?
  q453   dev   -              -          -      0    no       no        no              no      no  동생 애인 취업 됐대?
  q456   dev   -              -          -      0    no       no       yes             yes      no  여자친구 오빠가 뭐 하자고 했지?
  q458   dev   -              -          -      0    no       no       yes             yes      no  1층 편의점 알바 그만둔다던 이유가 뭐였지?
  q461   dev   -              -          -      0    no       no       yes              no      no  회사 앞 약국 영업시간 바뀌었댔지?
  q462   dev   -              -          -      0    no       no        no             yes      no  아랫집 할머니가 손주 자랑하며 뭐 주셨지?
  q463   dev   -              -          -      0    no       no        no             yes      no  새 본부장님이 근무 방식 바꾼다던 거 뭐였지?
  q469   dev   -              -          -      0    no       no        no             yes      no  엄마 친구분 가게에서 산 거 뭐였지?
  q495   dev   -              -          -      0    no       no        no             yes      no  다은 씨 집에서 보낸 해산물 기억나?
  q510   test  time          no         no      0    no       no       yes             yes      no  담당 세무사가 마감 언제라 했지?
  q513   test  -              -          -      0    no       no        no             yes      no  지도교수님이 보내신 우편물 받았지?
  q527   test  -              -          -      0    no       no       yes             yes      no  남자친구 룸메이트 음악 하는 거 보러 가기로 했던가?
  q528   test  -              -          -      0    no       no        no             yes      no  우현이 형 가게에서 내가 뭐 샀더라?
  q530   test  -              -          -      0    no       no        no             yes      no  우리 팀 인턴 결과 나왔어?
  q532   test  -              -          -      0    no       no        no             yes      no  경비 아저씨가 마당 꾸민 거 기억나?
  q549   test  place         no         no      0    no       no        no              no      no  윗집 이웃들이 개업한 곳 어디라고 했지?
  q555   test  place         no         no      0    no       no       yes             yes      no  엄마 성당 신부님 어디 가신대?
  q560   test  -              -          -      0    no       no        no              no      no  옆집 할아버지 강아지 요즘 어떻게 지내?
  q561   test  -              -          -      0    no       no        no             yes      no  팀장님 자동차에 무슨 사고 났었지?
  q562   test  -              -          -      0    no       no       yes             yes      no  동아리 후배가 뛴 대회 결과 어땠지?
  q565   test  -              -          -      0    no       no       yes              no      no  앞집 이웃이 뭐 해냈다고 했지?
  q566   test  -              -          -      0    no       no        no              no      no  이모네 밥집 텔레비전에 나왔다던데?
  q572   test  place         no        yes      1   yes      yes       yes             yes     yes  민지 남동생 직장이 어디야?
  q578   test  time          no         no      0    no       no       yes             yes      no  피아노 원장님 연주회 언제 한다고 했지?
  q588   test  -              -          -      0    no       no        no              no      no  동생네 냥이 아팠다던데 무슨 일이야?
  q590   test  -              -          -      0    no       no        no              no      no  단골 커피집 주인 요즘 좋은 일 있었어?
  summary over 34: typed question 6; t holds the type 0; gold holds the type 1; rule fires 1; fires with the gold as answer 1; B answers 14; correct 1
  lost only to B's abstention (rule fires, answer is the gold, B abstains): 0
  forced hop (no gate) gold first 22: of these, typed question 5, B answers 11
```
