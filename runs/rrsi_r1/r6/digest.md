# r6 analyst digest (incumbent r5A, fc3a6eb, S 0.5957)

Inputs: the 25 failing and 5 passing evolve traces, the per-kind counts in `incumbent_evolve.json`, the harness code, and the r5 digest. Probes ran on the trace texts and harness functions (`lexical_tokens`, `stated_terms`, `named_authors`, `actors`, `asks_for_current`, `parse_window`, `english.stem`) with `Kiwi()` on 1 CPU. The traces hold no gold, so every "gold-looking" turn is [inferred]. #n is failing trace n, P#n passing trace n.

The only harness change since r5 is `dialogue.actors` (git log on `brain/calc/harness`) [measured]. The six combo2 traces #1–#6 are word for word the r5 traces #1–#6, so the r5 findings on them still hold. They are summarised here, not re-derived. The 19 LoCoMo traces are mostly a new sample.

## Per-kind failures [measured]

| set | kind | failing / n | Δ vs r5 |
|---|---|---|---|
| combo2 | paraphrase | 17 / 17 | 0 |
| combo2 | multihop | 17 / 17 | 0 |
| combo2 | combined | 14 / 17 | 0 |
| combo2 | noanswer | 14 / 45 | 0 |
| combo2 | recent | 12 / 21 | 0 |
| combo2 | update | 6 / 17 | 0 |
| combo2 | temporal | 3 / 17 | 0 |
| combo2 | exact, morph, distractor, duplicate | 0 | 0 |
| LoCoMo | single | 216 / 420 | −1 |
| LoCoMo | multihop | 98 / 140 | −1 |
| LoCoMo | noanswer | 97 / 223 | 0 |
| LoCoMo | temporal | 76 / 160 | 0 |
| LoCoMo | open | 38 / 44 | 0 |

The fitted params are the same as in r5 [measured]:
- **combo2:** attribution 1.0, gate 0.0, threshold 0.795, `threshold_window` null (−inf).
- **LoCoMo:** attribution 0.25, gate 0.3, both thresholds null (−inf).

The r5A edit gained 2 LoCoMo queries; combo2 did not move.

Trace mix: 3 paraphrase, 2 multihop and 1 update trace on combo2; 19 on LoCoMo. Of the 19 LoCoMo traces, 13 answered wrong and 6 abstained [measured].
- In all 13 wrong answers the top is a turn by the named author, as `actors` now resolves it [measured: probe with `named_authors` and `actors` on the trace headers].
- The r5 class "two named authors disable attribution" is therefore gone from the sample. #11 and #12 now have a named-author top and still fail; see class 3.

## Failure classes

### 1. An other-author top always abstains on LoCoMo [decision, rescoring] — #19, #21, #23, #24
- **Arithmetic** [measured, code and params]: the effective coverage of an other-author top is coverage × 0.25 ≤ 0.25. That is below gate 0.3 at any coverage, so **every LoCoMo query whose top group is by an author the query does not name abstains**. The top score plays no part.
- **Trace evidence** [measured]: all 4 other-author-top traces abstained. The only other two abstentions (#7, #25) have named-author tops.
- In every one of the 4, a turn by the named author is in the top 3 [measured]:
  - **#19:** first is James, "Hey John! Awesome job organizing a gaming tournament… what other games were played" (0.518). It matches 5 query terms, including the vocative "John".
    - Third is John, "I played my favorite CS:GO game in an intense tournament" (0.244, gold-looking).
  - **#21:** first is Evan addressing "Sam" about health challenges (0.730).
    - Second is Sam, "I'm really getting into this healthier lifestyle…" (0.595).
  - **#23:** first is Calvin, "I hear the parks are amazing. Can't wait to visit" (0.758). Second is Dave's Tokyo turn (0.574, matches `visit` only).
    - Third is Dave, "hanging out with friends at parks… regular walks together in the park" (0.549, gold-looking, matches `park` only). See class 2 for why it misses `regularly`.
  - **#24:** first is Calvin echoing Dave, "Regular walks with friends… stay active" (0.681). It matches `activ` + `friend`; `activ` comes from "active", not "activities".
    - Second is Dave's park turn (0.400, gold-looking).
- **What the fit says** [measured]: the grid chose 0.25 over 1.0, 0.75 and 0.5. Abstaining on these queries beats answering them with the other-author top.
- **What the fit cannot try** [inferred]: answering them with the best named-author group. No grid point does this, because ATTR_WEIGHT = 0.8 leaves the other-author turn first and the decision then discards the whole ranking.
- **r5 overlap:** r5 class 5 named the ATTR_WEIGHT side of this. What is new here is that the gate arithmetic turns it into a hard abstain.

### 2. English adverbs in -ly miss their adjective [tokenizer] — #23
- Porter (1980) strips -ly only inside -ally/-ently/-ousli-type suffixes.
  - `regularly`→`regularli` and `regular`→`regular` [measured].
  - In #23 the gold-looking turn says "regular walks" and the query says "regularly visit". The turn matches `park` only, and the Tokyo turn outranks it on `visit` [measured].
- **Wider reach** [measured]: 4 of the 10 -ly words of length > 5 in all trace texts keep an `li` stem that never meets their base: deeply, fondly, regularly, smoothly. actually, definitely, lately, recently and totally conflate; family is a noun.
- **Comparatives and nominal forms** [measured]: `healthier`→`healthier` vs `healthy`→`healthi`, and `pursuits`→`pursuit` vs `pursue`→`pursu`. #25's `pursuit` and #21's `healthier` cannot meet the other form.
  - Porter2 does not fix these either [inferred]. Only the -ly rule has a published algorithm behind it.

### 3. Echo turn beats the answer turn, same author [new_arm / graph] — #12, #14, #15, #16, #22 (+ #11)
In each trace, the top restates the query's terms, and the answer, where visible, is a lower turn by the same author.
- **#16** [measured]:
  - First is the echo, "I have lots of great memories with him" (0.988, 4 terms).
  - Second is Andrew's question "Do you have any other special memories with Max…?" (0.547; `special`, `max` asked).
  - Third is Audrey's "Max and I would take long walks… explored new paths" (0.510, gold-looking). It looks like the reply to that question [inferred: turn ids are not in the trace].
- **#15** [measured]: John's "I've read that other popular fantasy series too! It's one of my favorites" (0.851) names no series.
- **#14** [measured]: "liked turtles since I was a boy" (0.683, matches `like`+`turtl`) beats "Turtles really bring me joy and peace" (0.642, `turtl`+`pet`). The top matches through the query's verb `like`.
- **#12** [measured]: Joanna's "What books do you enjoy? I'm always up for some new book recommendations." (0.811) is first.
  - `book` and `recommend` sit in a stated sentence, so Q_DISCOUNT does not apply.
  - The recommendation itself is not in the top 3.
- **#22** [measured]: three Evan turns match the same 4 terms (`low`, `impact`, `exercis`, `low-impact`) and score 0.988, 0.986 and 0.961.
  - The top ("beach sunsets… good for exercise") repeats `exercis` twice.
  - The gold-looking list "swimming, yoga, and walking" is 0.002 behind.
  - The hyphenated compound enters the query 3 times (`low`, `impact`, `low-impact`) [measured], but all three turns share it.
- **#11** [measured]: Gina's "Let's create some cool content and manage your social media accounts" is now first (0.772) and still fails. Gold is elsewhere, perhaps a fuller offer turn [inferred].
- **`handoff` cannot rescue these** [measured, code]:
  - A lifted reply gets at most HANDOFF × fused(question) × share ≤ 0.8, so any echo with fused score > 0.8 outranks it. That covers #16 (0.988).
  - The share is per term. In **#18**, John's question "How much do these cooking courses cost…?" shares `cook` with his stated sentence "your desire to cook". So `asked=[]`, share = 0, and no lift reaches James's reply [measured: `stated_terms` probe].

### 4. Noanswer answered on a substituted modifier [decision, lexical] — #20 (noanswer 97/223)
- **#20** [measured]: "Why did James sign up for a **ballet** class?" is answered with "two days ago I signed up for a **cooking** class" (0.830). It matches `sign` + `class`; `ballet` appears in none of the top 3.
- The same shape appears in the second-ranked turn, "signed up for a programming class" [measured].
- Coverage is (idf sign + idf class) / (… + idf ballet). It passed gate 0.3 because the query was answered [measured]. The idf values themselves are not visible [inferred].
- **Shape** [inferred]: the query's head noun matches, but its modifier is replaced by a different modifier in the memory. nx_contrast vetoes merges on this kind of contrast for dedup, but the decision never sees it.

### 5. combo2: vocabulary gap, no hop, version choice [lexical / new_arm, graph, rescoring] — #1–#6 (unchanged from r5)
These are r5 classes 1–3, re-checked against the same traces and unchanged code [measured]:
- **#1, #3, #6 (paraphrase 17, combined 14):**
  - #1 has no content match at all.
  - #3's 제천 청풍호 케이블카 is ranked first at 0.207 and abstains under threshold 0.795.
  - In #6, 휴대폰 액정 is third, behind 폰 케이스 (폰 ≠ 휴대폰) and the homograph 들.
- **#2, #4 (multihop 17/17):**
  - In #4 the bridge memory is first at 0.550 (엄마/친구). In #2 the bridge ties with two other 동생 memories at 0.366.
  - There is still no graph arm for unattributed stores.
- **#5 (update 6, recent 12):**
  - `asks_for_current("거래처 담당자 바뀐 사람 누구였지?")` is still False [measured].
  - The top matches 바뀌; the other two versions say 정하 and 변경, so the `rescore` cohort would be the top alone even with the cue on.

### 6. Aggregation, counting, yes/no: out of reach at acc@1 [inferred] — #8, #9, #10, #13, #17, #25
- The questions are "What does Melanie do to destress", "activities … with her family", "What do Melanie's family give her", "What mediums does Nate use", "Did John and James study together", and "What do Dave and Calvin agree on".
- Several tops are plausible single pieces of evidence [measured]:
  - #8: running "to destress".
  - #10: "they motivate me and give me love".
  - #13: matches `us`, `plai`, `game`. `medium` is unmatched and `use` stems to `us`, which is harmless because the pronoun "us" is a stop word.
- **#25** abstains with both authors named [measured]. The tops match `agre` only, and `pursuit` misses (class 2).

### 7. Misspelling [tokenizer] — #7 (unchanged from r5)
- "persue"→`persu` vs "pursue"→`pursu` [measured]. #7 abstains with a named top [measured].

## Fix hypotheses, ranked by reach [all inferred; try "off" first where fitted]

1. **Class 1 [rescoring / decision]: promote the named author's best group over an other-author top.**
   - In an attributed store where the query names authors, rank first the best group whose best member is by a named author, when such a group has a score > 0. Then decide on that group's own coverage.
   - Equivalently, drop ATTR_WEIGHT toward 0 only for the top slot.
   - Keep the attribution factor in the grid, so that the fit can still abstain when the promoted group's coverage is weak.
   - Reach: 4 of 19 LoCoMo traces are this pattern. #19, #21 and #24 have a gold-looking or plausible named turn at rank 2–3; #23 also needs fix 3.
   - Risk: LoCoMo noanswer, where these queries now abstain for free. The fit on noanswer 126/223 decides.
   - Passing traces P2–P5 all have named-author tops and are unaffected [measured].
2. **Class 3 [new_arm / graph]: continuation and reply evidence for echo turns.**
   - (a) Compute the handoff share per sentence, not per term. A question sentence's query terms count as asked even if the term also occurs in a stated sentence of the same turn. This fixes #18's share = 0.
   - (b) Let the handoff lift replace the question's own score (×1.0, not ×0.8) when the question turn is by another author than the named one.
   - (c) A same-author, next-turn continuation lift for a top that contains no term outside the query's terms plus stop words. This needs adjacency evidence first, because turn ids are not in the traces.
   - Reach: up to 6 traces (#12, #14, #15, #16, #18, #22), but the evidence for each is weaker than for fix 1.
3. **Class 2 [tokenizer]: Porter2's li-ending rule.**
   - Delete a final `li` (after step 1c) when the letter before it is one of c d e g h k m n r t and the word keeps a measure > 0. This is the published Snowball English Step 2 rule.
   - Results: regularly→regular, fondly→fond, smoothly→smooth. deeply stays, as in Porter2. family→famili is untouched because `i` precedes `li`.
   - Reach: #23 directly, plus 4 of 10 -ly words in the trace texts. It is cheap and closed-form.
   - The stem changes on both the index and the query side, so the BM25 df values shift slightly.
4. **Class 5 [rescoring]: recency cue and cohort (r5 fix 3, not yet tried).**
   - Add closed-class change/latest markers (바뀌, 변경, 새로, 마지막, 이번; changed, switched, latest) to the cues.
   - Match the cohort on nominal terms only (NNG/NNP/SL, Latin nouns), not predicates.
   - Reach: combo2 recent 12 + update 6 by kind; 1 trace (#5).
5. **Class 4 [decision]: modifier-substitution contrast for noanswer.**
   - When the top matches a query noun but misses the token right before it in the query (a df = 0 modifier, as in "ballet class" vs "cooking class"), scale coverage by a fitted factor (grid 1.0 first). The Korean analog is the NNG+NNG compound.
   - Reach: LoCoMo noanswer 97 by kind; 1 trace (#20).
   - Risk: paraphrase queries whose modifier is a synonym (#3 공중 곤돌라 vs 케이블카).
6. **Class 5 [graph]: a second hop for unattributed stores** (r5 fix 4). combo2 multihop is 17/17; traces #2, #4.
7. **Class 5 [new_arm / lexical]: soft match and head-final compound containment** (r5 fixes 5 and 6). combo2 paraphrase 17 + combined 14; traces #1, #3, #6. The r5 probe found raw CoNg similarity unusable without a hubness correction.
8. **Class 7 [tokenizer]: correct df = 0 Latin terms at edit distance 1** (r5 fix 8). #7 only.

## Prune / dead-code set

- **The temporal arm is inert on English** [measured]:
  - `parse_window` returns None on all 30 trace queries, including the English dates "31 October, 2022" (#19) and "October 2023" (P3).
  - LoCoMo temporal is 76/160 failing with no trace. An English date window would need session dates, which the harness does not see; it sees only `run` and `now` [inferred].
- **The top-score threshold is inert on LoCoMo** [measured]: both thresholds are −inf.
- **The attribution factor is a hard switch on LoCoMo** [measured]: any factor ≤ 0.25 with a gate ≥ 0.3 abstains every other-author top. The factors 0.5 and 0.75 lost the fit.
- **Coverage gate and attribution are inert on combo2** [measured]: gate 0.0 and factor 1.0.
- **`handoff` never lifts above 0.8 × the question** [measured, code]. In no trace does a lifted reply reach the top 3, as far as can be told without turn ids [inferred].
