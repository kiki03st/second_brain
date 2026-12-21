# r7 analyst digest (incumbent r6B, 3142566, S 0.5974)

Inputs: the 25 failing and 5 passing evolve traces, the per-kind counts in `incumbent_evolve.json`, the harness code, and the r6 digest. Probes ran on the trace texts and harness functions (`lexical_tokens`, `stated_terms`, `dialogue.header/body`, `asks_for_current`, `version_exempt`, `parse_window`, `dedup_roots`, `nx_contrast.tokens`, `english.normalise`) with `Kiwi(num_workers=1)`. The traces hold no gold and no turn ids, so every "gold-looking" turn is [inferred]. #n is failing trace n, P#n passing trace n. "match" below is the set of query terms (after stemming) that a turn's body holds [measured].

**For proposers:** an evolve run now takes about 12 s. Check every edit, and every grid value you are unsure about, with a real run rather than reasoning alone.

Since r6, r6B changed only two things [measured, git log]:
- dedup is exact but lazy;
- Korean recency: change words (바뀌, 바꾸, 변경, 새로) now cue recency, and Korean cue words and predicates are left out of the version match.

All 30 traces are a new sample except combo2 #1–#4, which are the same queries as r6 #1–#4 with the same tops [measured]. They are summarised in class 8, not re-derived.

## Per-kind failures [measured]

| set | kind | failing / n | Δ vs r6 |
|---|---|---|---|
| combo2 | paraphrase | 17 / 17 | 0 |
| combo2 | multihop | 17 / 17 | 0 |
| combo2 | combined | 14 / 17 | 0 |
| combo2 | noanswer | 14 / 45 | 0 |
| combo2 | recent | 12 / 21 | 0 |
| combo2 | update | 5 / 17 | −1 |
| combo2 | temporal | 3 / 17 | 0 |
| combo2 | exact, morph, distractor, duplicate | 0 | 0 |
| LoCoMo | single | 216 / 420 | 0 |
| LoCoMo | multihop | 98 / 140 | 0 |
| LoCoMo | noanswer | 97 / 223 | 0 |
| LoCoMo | temporal | 76 / 160 | 0 |
| LoCoMo | open | 38 / 44 | 0 |

The fitted params are unchanged from r6 [measured]:
- **combo2:** attribution 1.0, gate 0.0, threshold 0.795, `threshold_window` null.
- **LoCoMo:** attribution 0.25, gate 0.3, both thresholds null.

r6B gained one combo2 update query; LoCoMo did not move [measured].

Trace mix [measured]: 6 combo2 traces and 19 LoCoMo traces.
- **combo2:** 2 paraphrase, 2 multihop, 1 combined, 1 update. 4 abstained, 2 answered wrong.
- **LoCoMo:** 17 answered wrong and 2 abstained (#14, #19).
- **Top authors:** 18 of the 19 LoCoMo tops are by the named author; #19 is the exception.
- **Noanswer:** all 3 failing LoCoMo noanswer traces (#11, #20, #22) were answered, each through a different mechanism (class 1).

## Failure classes

### 1. Noanswer answered because coverage counts evidence the top does not state [decision] — #11, #20, #22 (noanswer 97/223)
- **How coverage is computed** [measured, code]: `search` gives the top group the coverage of its best-covering member over *all* of that member's tokens. Two extra sources feed into it:
  - when the member was lifted by `handoff`, it also gets the lifting question's tokens (`via`);
  - asked-only terms count in full. `Q_DISCOUNT` lowers the ranking score but not the coverage.
- **#20** [measured]: "Where does John get his ideas from?" The top is John's own question turn, "…How did you come up with this idea? In general, where do you get ideas?" (0.344).
  - Match is `get` + `idea`, and `stated_terms` shows both are asked only (asked share 1). The discount halved the score, but no stated turn beat it.
  - Coverage is (idf get + idf idea) / (same), which is 1.0, because `john` has been removed as a named-author term. So the query is answered.
- **#11** [measured]: "What is Jon's favorite style of painting?" The top is Jon, "I love running my own studio… dancers…" (0.483), whose match is **empty**.
  - Every top is a single-member group (group_size 1) with no window, so a score above 0 with an empty match can come only from a `handoff` lift [measured, code].
  - Its coverage is therefore the lifting question's tokens. Rank 3 (Jon, "contemporary is my top pick… What's your fave?") also has an empty match.
- **#22** [measured]: "What type of car did Sam get after his old Prius broke down?" The top is Sam, "Breaking old habits isn't easy…" (0.808), which matches `old` + `break`.
  - The rarest query term `priu` occurs in rank 2, Evan's "My old prius broke down…", which matches `get old priu break` and is by another author.
  - The question pins Evan's fact on Sam [inferred: an adversarial swap]. The top's coverage without `priu` still passed gate 0.3 [measured: it answered]. The exact idf values are not visible.
- **Shape** [inferred]: the decision's coverage overstates how much of the query the top states. The ranking already knows this: it discounts asked terms and marks lifted replies, but the gate does not use that knowledge.

### 2. `handoff` lifts a reply that matches nothing above turns that state the query [graph] — #7, #11 (+ #14, #24 rank 3)
- **Correction to r6:** the r6 digest said no lifted reply reaches the top 3. In this sample one does [measured]:
  - #7 rank 1 (empty match, 0.315);
  - #11 ranks 1 and 3;
  - #24 rank 3 ("We're doing the shoot in Miami…", empty match, 0.340). This one looks like the answer to "Where was Calvin located…" [inferred], so the lift is sometimes right.
- **#7** [measured]: "Where has Melanie camped?" The lifted reply ("It's a chance to be present… campfires…", 0.315) beats two Melanie turns that say `camp` ("our camping trip last year…", 0.299; "camping trips with my fam", 0.259).
  - `campfires` stems to `campfir`, not `camp` [measured].
- **#14** [measured]: rank 1 is "Nate: You too!", whose body has 0 lexical tokens, at 0.704845. Rank 2 is "Nate: Take care!" at exactly the same score.
  - Both are groups of 2. The score is either a lift, or the group's best member is a different turn from the newest member shown [inferred; dedup on these tokens is checked in class 5].
- **Arithmetic** [measured, code]: a reply's lift is `HANDOFF × fused(question) × share`. It replaces the reply's own score whenever it is larger, even when the reply states none of the query terms.

### 3. Version cohort too strict: a common topic word only the top states [rescoring] — #6 (update 5/17, recent 12/21)
- **#6** [measured]: "회사 출근 시간 지금 몇 시야?" has `asks_for_current` True, and `version_exempt` = {지금, 이}.
  - The top, "회사 출근 시간이 아홉 시로 정해졌다", matches {회사, 출근, 시간}.
  - The two other versions ("출근 시간이 다시 여덟 시 반으로 당겨졌다" and "유연근무로 출근 시간이 열 시로 바뀌었다") match {출근, 시간} only.
  - So `need` = {회사, 출근, 시간}, the cohort is the top alone, and recency never acts.
- r6B's exemption removed the predicates and cue words, but not a topic noun that only one version spells out [measured].
- The newest version is probably "다시 … 당겨졌다" (다시 means "again") [inferred: run order is not in the trace].

### 4. The numeral of a parsed date is also a lexical term [lexical / temporal] — #5 (combined 14/17, temporal 3/17)
- **#5** [measured]: "4월에 이 교정하러 들렀을 때 무슨 처치 받았지?" Kiwi gives `4/SN 월/NNB`, and `lexical_tokens` keeps `4`.
  - `parse_window` returns (31, 60), so the window is already taken from "4월".
  - The top, "문태식 님이 주 4일제 시범 도입을 공지했다" (0.633), matches only `4` (from 4일제, "four-day week").
  - The gold-looking "치과 교정 점검에서 철사를 더 굵은 걸로 바꿨다" is second (0.329, matches `교정`).
- `undated_calendar` drops calendar numbers from coverage only when there is **no** window. With a window, the numeral is still a BM25 term and a coverage term [measured, code].

### 5. Short phatic or echo turns win on the query's generic words [lexical / rescoring] — #14 (+ #13, #16, #25)
- **#14** [measured]: "How does Nate describe the process of taking care of turtles?"
  - Ranks 1–3 are farewells: "You too!" (0 tokens), "Take care!" (2 tokens, both query terms), and "See you then! Take care!" (one new token, `see`). `turtl` is in none of them, and the query abstained.
  - With `BM25_B` = 0.5, a 2-token turn holding two mid-idf terms beats a long turn holding the rare one.
- **Dedup check** [measured]: `nx_contrast.tokens` keeps English function words (`you`, `too`, `see`, `then`), but `dedup_roots` does not merge "Take care!" with "You too!". So the groups of 2 are not explained by those two turns merging.
- **Generic verbs as evidence** [measured]: low-content query verbs make up part of the match of these tops:
  - #9: `go`;
  - #14: `take`;
  - #16: `go`, from "it's going great";
  - #20 and #22: `get`;
  - #25: `like`, the preposition in "looks like it's on fire".
- **#16** [measured]: the gold-looking "The hike took us two hours…" is rank 2 at 0.570370, 0.0002 behind rank 1 (0.570569), whose match is `trail hike go`.
  - Dropping English light verbs would not clearly help here, because the gold turn matches through `take` ("took") [inferred].
  - The query asks "how long", and only the gold turn holds a duration.
- **The r6 echo class continues** [measured]:
  - **#13:** all of ranks 1–3 match {video, game, plai} and name no game.
  - **#15:** rank 1 is "huge fan of Lord of the Rings" (`lord ring`, 0.953), above the gold-looking "My favorite character is Aragorn…" (`aragorn`, 0.289).

### 6. One entity spelled as several query terms outweighs a single rarer term [lexical] — #15 (+ #8)
- **#15** [measured, arithmetic]: there is no window and the query has 4 terms (`like aragorn lord ring`), so mem0's logistic uses m = 7, s = 0.6. Inverting it:
  - 0.953 is raw BM25 ≈ 12.0 (from `lord` + `ring`);
  - 0.289 is raw ≈ 5.5 (from `aragorn` alone).
- Each word of the title is about as rare as `aragorn` [inferred from the raw scores]. So the multi-word name "Lord of the Rings" counts twice, while the question is about Aragorn.
- **#8** [measured]: the quoted title "nothing is impossible" reduces to `imposs`, because `nothing` is a stop word. It matches none of the top 3, and `read` + `book` decide the order.

### 7. Other-author top still abstains [decision, rescoring] — #19 (r6 class 1, still open)
- **#19** [measured]: rank 1 is James, "Hey John! Awesome job organizing a gaming tournament…" (0.330). It matches `john` as text, because the vocative is in the body. The query abstained.
- The r6 arithmetic is unchanged: coverage × 0.25 is below gate 0.3 at any coverage [measured, params].
- Only 1 of 19 LoCoMo traces has this shape now, against 4 of 19 in r6 [measured]. Its reach is smaller than r6 estimated, but the fix is still untried.

### 8. combo2 vocabulary gap and missing hop (unchanged from r6) [lexical / new_arm, graph] — #1–#4
These are re-checked against the same traces and unchanged code [measured]:
- **#1 (paraphrase):** the only matches are `있` and `날`.
- **#3 (paraphrase):** 청풍호 케이블카 is rank 1 at 0.207 and abstains under threshold 0.795.
- **#2 (multihop):** the bridge memory (동생 여자친구 이름은 채원) ties at 0.366 with two other 동생 memories.
- **#4 (multihop):** the bridge memory (엄마 친구 경숙 이모는 꽃집) is rank 1 at 0.550, and there is still no second hop.

### 9. Out of reach at acc@1 [inferred] — #9, #12, #17, #18, #21, #23, #24, plus #7 and #13 in part
- **Counting:** #9 ("how many times… beach").
- **Lists or aggregation:** #7 (camp places), #13 (named games).
- **Dates needing session time:** #12, #21, #24.
- **Answer in the next turn:** #18. The top is "I tried one last week…" and the game's name is presumably in a later turn.
- **Vocabulary gap:** #23 (`car incid` vs probably "accident").
- **#17** [measured]: the gold-looking "another country… Nuuk" is rank 2 (0.900, `addit countri`) behind "I haven't visited many countries…" (0.965, `countri visit`). This one is within reach only by luck.
- **Clipped forms** [measured]: `fam` ≠ `famili` (#7 and #10; #10's gold-looking rank 3, "My fam's been awesome… love and support", matches `support` only), and `fave` ≠ `favorit` (#11).
  - A prefix rule would conflate car/care and cam/camera, and a clipping list would be English-specific. **Not recommended.**

## Fix hypotheses, ranked by reach [all inferred unless marked; keep the old behaviour as the first grid value so the fit can refuse]

1. **Class 1 [decision]: stated-evidence coverage, with a fitted factor.**
   - For the gate, weight a term's share of the coverage mass by a factor f when the top member only asks it, or holds it only through the lifting question (`via`).
   - Put f in a grid (1.0 first, then 0.5, 0.0) beside `ATTRIBUTION_GRID`. Calibration cost grows 3× and stays trivial.
   - Optionally add a second fitted factor for "the query's highest-idf term is absent from the top but present in a memory by another author" (#22).
   - Reach: LoCoMo noanswer 97, plus every LoCoMo query whose gate value changes. Traces #11, #20 and #22 [measured: all three answered].
   - Risk: answerable queries whose answer is a lifted reply (the reason `via` was added in r4A). The fit decides that.
2. **Class 2 [graph]: a lift must not beat stated evidence by the same named author.**
   - Cap a reply's lifted score below the best score of a turn by the named author that states at least one query term itself. Or tie HANDOFF to the reply holding at least one query term.
   - Also try HANDOFF values {0.5, 0.65} directly. A run costs 12 s.
   - Reach: LoCoMo single, multihop and open (about 350 failing by kind). Traces #7 and #11 directly. #24 rank 3 is a case where the lift may be right, so check that it is not lost.
3. **Class 3 [rescoring]: relax the version cohort to an idf share.**
   - Let a group join the cohort when its matched non-exempt terms cover at least θ of the idf mass of the top's matched terms (try θ = 0.6). The current rule requires all of them.
   - #6 then puts all three 출근 시간 versions in the cohort [measured: they share 출근 and 시간].
   - Reach: combo2 recent 12 + update 5 = 17 by kind; 1 trace (#6). This acts only on queries with a cue, and English cue queries are rare in LoCoMo [inferred].
4. **Class 4 [lexical/temporal]: tokens the window parser consumed are not lexical evidence.**
   - When `parse_window` returns a window, drop the SN numeral (and the year) that is directly followed by a calendar unit (월/일/년/주) from the BM25 query tokens and from the coverage terms.
   - This is the windowed mirror of `undated_calendar`, and is language-general in shape (number + calendar unit).
   - Reach: combo2 combined 14 + temporal 3 = 17 by kind; 1 trace (#5).
   - Risk: a memory that states the date ("4월 3일 치과") loses that match. The temporal arm already covers it.
5. **Class 7 [rescoring/decision]: promote the named author's best group over an other-author top** (r6 fix 1, untried). Reach: 1 of 19 traces here (#19), 4 of 19 in r6. The risk on noanswer is as r6 stated.
6. **Class 5 [rescoring]: a novelty floor for echo turns.**
   - Scale a memory with no lexical token outside the query terms (e.g. "Take care!") by a factor, grid 1.0 first. This is language-general: it uses the token set only.
   - Reach: #14 directly [measured: novel tokens 0 and 0]. It does not affect #13, #15 or #16, whose tops have new tokens.
7. **Class 6 [lexical]: one concept per co-occurring term run.**
   - When two query terms are adjacent in the query and their postings almost coincide (Jaccard ≥ 0.9 on the visible store), count the pair as one term at its max idf.
   - This works on any script (Korean NNG+NNG too).
   - Reach: #15, possibly #8. Unknown beyond that, because df values are not in the traces.
8. **Class 8:** the combo2 second hop and soft match remain open (r6 fixes 6 and 7; paraphrase 17, multihop 17).

## Prune / dead-code set
- **The temporal arm is inert on English** [measured]: `parse_window` returns None on every LoCoMo trace query here, including "September 2022" (#18), "31 October, 2022" (#19), "September 2023" (#21) and "October 2023" (#24).
- **The top-score threshold is inert on LoCoMo** [measured]: both thresholds are null (−inf).
- **The coverage gate and attribution are inert on combo2** [measured]: gate 0.0 and factor 1.0.
- **`handoff` is live** [measured]: it is the only path to a nonzero score with an empty match, and it does so in #7, #11 and #24. r6's "never lifts into the top 3" no longer holds.
