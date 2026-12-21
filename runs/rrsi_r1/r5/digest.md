# r5 analyst digest (incumbent r4B, 21317b7, S 0.5947)

Inputs: the 25 failing and 5 passing evolve traces, the per-kind counts in `incumbent_evolve.json`, and the harness code. Probes ran on trace texts and harness functions with `Kiwi()`, which is the CoNg model the evaluator uses (1 CPU). No gold is in the traces, so every "gold-looking" turn is [inferred]. #n is failing trace n, P#n passing trace n.

## Per-kind failures [measured]

| set | kind | failing / n |
|---|---|---|
| combo2 | paraphrase | 17 / 17 |
| combo2 | multihop | 17 / 17 |
| combo2 | combined | 14 / 17 |
| combo2 | noanswer | 14 / 45 |
| combo2 | recent | 12 / 21 |
| combo2 | update | 6 / 17 |
| combo2 | temporal | 3 / 17 |
| combo2 | exact, morph, distractor, duplicate | 0 |
| LoCoMo | single | 217 / 420 |
| LoCoMo | multihop | 99 / 140 |
| LoCoMo | noanswer | 97 / 223 |
| LoCoMo | temporal | 76 / 160 |
| LoCoMo | open | 38 / 44 |

Fitted params [measured]:
- **combo2:** attribution 1.0, gate 0.0, plain threshold 0.795. `threshold_window` is null, which is ±inf turned to null (`bench/rrsi_eval.py:240`), so every windowed query is answered.
- **LoCoMo:** attribution 0.25, gate 0.3, and both thresholds null (−inf). On LoCoMo the decision is the coverage gate alone; the top score plays no part.

Trace mix: 3 paraphrase, 2 multihop and 1 update trace on combo2, and 19 on LoCoMo. There are no traces of combo2 recent, noanswer or combined failures, so causes for those kinds are [inferred].

## Failure classes

### 1. combo2 vocabulary gap [lexical / new_arm, decision] — #1, #3, #6 (paraphrase 17, combined 14)
- **#1** [measured]: no query content morpheme reaches any top-3 memory. 불 감지기 / 울리 match nothing; the tops share only 날 and 있. It abstains at 0.224.
- **#3** [measured]: the gold-looking memory "제천 청풍호에서 케이블카를 탔다" is ranked **first**, matched on 제천 alone. 곤돌라/케이블카 and 호수/청풍호 do not match. It abstains because 0.207 is below the threshold of 0.795 [decision].
- **#6** [measured]: the gold-looking memory "휴대폰 액정이 깨져서 … 수리비" is **third** at 0.194 and matches only 깨지.
  - First is "폰 케이스" (폰 ≠ 휴대폰 as a token).
  - Second is "꽃다발을 들고", through the homograph VV 들 (to carry vs. to cost).
- **CoNg similarity probe** [measured, on the 92 content morphemes of the combo2 trace texts]:
  - Raw `morpheme_similarity` is dominated by hubness. Rare morphemes score 0.83–0.90 against any rare morpheme: 감지기~숙 0.904, 곤돌라~꽃집 0.855, which beats 곤돌라~케이블카 at 0.844.
  - 애인~여자 is 0.684, below the unrelated 애인~조카 at 0.726.
  - A CSLS-style correction (2·sim − mean top-10 of each side) ranks these first: 곤돌라→케이블카, 폰→휴대폰, 사→구매, 바뀌→변경.
  - The same correction still gives junk: 감지기→숙, 동생→조카.
  - Form lookup raises an error for ambiguous forms (폰, 고치, 불, 얼마); lookup by `Token.id` works.
  - Cost is about 0.36 ms per pair, and `most_similar_morphemes` takes 0.8 ms per call.

### 2. combo2 chain queries: no hop [graph, tokenizer] — #2, #4 (multihop 17/17)
- The harness has no graph arm. `handoff` acts only in attributed stores [measured, code].
- **#4** [measured]: the bridge "엄마 친구 경숙 이모는 꽃집을 한다" is first at 0.550, matched on 엄마/친구. The answer memory would carry the bridge's new terms (꽃집, 경숙 이모) plus 사/구매, not the query's [inferred].
- **#2** [measured]: three 동생 memories tie at 0.366 on 동생 alone. The bridge "동생 여자친구 이름은 채원이다" is one of them. 애인 never matches 여자/친구.
- **Names split into syllables** [measured]: Kiwi splits the name 경숙 into 경 and 숙. Bridge keys made of single syllables are weak and collide with other text [inferred].

### 3. Version choice on update/recent [rescoring, dedup] — #5 (update 6, recent 12)
- **#5** [measured]: three versions of one slot stay in three groups. nx_contrast keeps each pair apart under an NNP veto (scores 0.40, 0.47, 0.40).
  - First is the version sharing the query's change verb 바뀌 (0.982).
  - The likely newest ("다시 … 정 주임으로 변경됐다", newest [inferred]) is third at 0.791.
- **Cue misses** [measured]: `asks_for_current` is False for "바뀐 사람 누구였지", "마지막으로 바뀐 담당자는?" and "이번에 새로 바뀐 비밀번호".
- **Cohort is too strict** [measured, code plus tokens]: even with the cue on, the `rescore` cohort must hold every query term the top matched, including the verb 바뀌. The other versions say 정하 and 변경, so the cohort is the top alone.
- The 12 recent failures have no trace [inferred: same cohort rule, or a cue word outside the list].

### 4. Two named authors disable attribution [rescoring, decision] — #11, #12, #22
- `named_authors` returns both names, so nothing is down-weighted and `other_author` is False [measured].
- In all three the second name follows to/with ("make to Jon", "given to Nate", "share with Sam"): it is the addressee, not the actor [measured].
- **#22** [measured]: all of the top 3 are by Sam, the addressee. The query asks what Evan shared.
- **#11** [measured]: first is Jon's turn (0.816) over Gina's "Let's create some cool content and manage your social media accounts" (0.772, gold-looking).

### 5. Other-author top, then the decision abstains [rescoring, decision] — #19, #21, #25 (+ #23 ranking)
- **Turns by another author beat the named author's even after ×0.8** [measured]. The pre-discount values are trace score / 0.8:
  - #19: James 0.616 vs John 0.432.
  - #21: Evan 0.760 vs Sam 0.599.
  - #25: Dave 0.403 vs Calvin 0.271.
- With the top by another author, attribution 0.25 pushes coverage under gate 0.3, and all three abstain [measured: decision=abstained].
- **ATTR_WEIGHT ≤ 0.6 would put a named-author turn first in all three** [measured arithmetic, assuming no unseen group sits in between].
- Vocatives [measured]:
  - #21's top is Evan addressing "Sam"; #23's first two are Dave addressing Calvin about Calvin's car.
  - #21's gold-looking Sam turn holds "chang" only in its question sentence, so Q_DISCOUNT also cuts it.
- **#19** [measured]: James's top matches through the question-frame word "type" ("different types of games").

### 6. Query echo: the answer sits in another turn [new_arm / graph, index] — #15, #16, #14, #12
- **#15** [measured]: the top restates the query ("I use my influence and resources to help causes I believe in", 0.982). The cause, youth sports, is second at 0.289.
- **#16** [measured]: the top holds every query term (0.991). The answer, "kayaking … bungee jumping", is third at 0.710.
- **#14** [measured]: "liked turtles since I was a boy" (0.683) beats "Turtles really bring me joy and peace" (0.642).
- Whether the answer turn is adjacent to the echo turn is unknown [inferred].
- **#16 captions** [measured]: the second turn's photo caption "[Shares a photo of … rock climbing class]" is indexed and repeats "rock climb" twice more, plus "class".

### 7. Calendar terms in queries without a window [temporal, lexical] — #18, #20
- 0 of the 19 LoCoMo trace queries parse a window [measured].
- **#20** (noanswer, answered) [measured]: the top "I plan to return on July 20" wins through `juli` alone, beside the author. The query's 9 and 2022 are not in it.
  - `undated_calendar` keeps `juli` in the coverage mass because its df > 0.
  - A month token matched apart from its day counts as evidence for a different date [inferred].

### 8. Misspelled query terms [tokenizer] — #7
- "persue" stems to `persu`; the store spelling "pursue" gives `pursu`, one substitution away [measured].
- A df = 0 term takes the largest idf and lowers coverage. #7 abstains [measured]; that coverage is the cause is [inferred], since the full store was not seen.

### 9. Aggregation and counting: out of reach at acc@1 [inferred] — #8, #9, #10, #13, #17, #23, #24
- These are "activities with her family", "mediums", "types of cars", "How many Ferraris", "How many days", and "book recommendations" (#12 overlaps here).
- The tops are often plausible single pieces of evidence: #8 running/destress, #10 "give me love", #23 "classic cars" at rank 3 [inferred].

## Fix hypotheses [all inferred; each with "off" tried first where fitted]

1. **Class 4 [rescoring]: author roles from closed-class syntax.**
   - A named author after a preposition (to/with/from/for/at/about) is an addressee, not a named author.
   - Names joined by "and" stay co-subjects.
   - Expected reach: 3 of 19 LoCoMo traces.
2. **Class 5 [config / rescoring]: refit ATTR_WEIGHT.**
   - Use a small grid of 0.8/0.6/0.4, or promote the best named-author group over an other-author top.
   - Optionally treat a top that addresses another author by name (a vocative in its body) as other_author.
   - Watch the passing traces: P2's correct top is a named-author turn that contains a vocative ("Hey Sam"), and P3's ranks 2–3 do too.
3. **Class 3 [rescoring]: make the recency cohort match nouns only.**
   - The cohort should match only the top's nominal and foreign terms (NNG/NNP/SL), not its predicates (VV/VA), which vary across versions.
   - Add change and latest markers to the cue set as closed-class words, from the same category as the existing adverbs: 바뀌, 변경, 새로, 마지막, 이번; changed, switched, latest.
   - Or fit a switch that prefers the newest cohort member whenever the cohort has more than one member.
4. **Class 2 [graph]: a second-hop arm for unattributed stores.**
   - Re-query with the top-k first-hop memories' terms that are absent from the query, keeping only those with idf ≥ the median. Fuse the result as an arm scaled by its top.
   - Give hop-carried rankings their own decision stratum, since their scores sit on a different scale.
   - Keep Kiwi NNP runs, such as 경+숙, as one bridge key.
5. **Class 1 [new_arm]: soft-match for unmatched query terms.**
   - Only for terms with df = 0 or no hit in the top group. Use CoNg similarity by `Token.id` against the visible vocabulary, with a hubness correction (CSLS, k = 10).
   - Apply a margin threshold and add the result as a down-weighted arm.
   - The probe shows raw similarity is unusable and the corrected one is still noisy. Precompute per store to bound C.
6. **Class 1 [lexical]: head-final compound containment.**
   - A query noun that equals the trailing syllables of a store noun (폰 in 휴대폰) gets partial credit.
   - Korean compounds are head-final, so the containing noun is a kind of the query noun.
7. **Class 7 [temporal / lexical]: whole-date matching.**
   - In a query without a window, a date expression (day, month, year) matches only as a whole. A lone month or number that is part of such a date leaves both the BM25 query and the coverage mass.
8. **Class 8 [tokenizer]: correct misspelled Latin-script terms.**
   - Map a Latin-script query term with df = 0 and length ≥ 5 to the unique visible-vocabulary term at edit distance 1. Do nothing when there is no single nearest term.
   - Risk: it raises coverage on noanswer queries, so fit it against LoCoMo noanswer (97/223 already failing).
9. **Class 6 [index]: down-weight photo captions.**
   - Exclude bracketed photo-caption lines from the BM25 index, or index them at half weight.
   - The same-author continuation lift (an extended `handoff` for statement → elaboration) is untested and needs adjacency evidence first.
10. **Class 5 [tokenizer]: drop question-frame words.**
    - Use a query-side closed list of question-frame nouns (type, kind, way, thing, part). "type" decides #19's top.

## Prune / dead-code set

- **The temporal arm is inert on English** [measured]: 0 of 19 LoCoMo trace queries parse a window, and `threshold_window` is null on LoCoMo.
- **The top-score threshold is inert on LoCoMo** [measured]: both thresholds are −inf, so only gate × attribution decides.
- **Coverage gate and attribution are inert on combo2** [measured]: gate 0.0 and factor 1.0.
- **The combo2 window stratum always answers** [measured]: `threshold_window` is −inf. temporal is 14/17; the 3 temporal failures have no trace.
