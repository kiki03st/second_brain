# r4 analyst digest (incumbent r3/A, S 0.6052)

Probes ran on trace texts only (1 CPU). "Traces" means the 25 failing traces. Excluded as r3B's: #4, #19 and the "2022" in #17.

Per_kind failures [measured]: combo2 paraphrase 17, combined 16, multihop 8, noanswer 10, recent 5, update 4, temporal 3; LoCoMo single 264, multihop 101, temporal 85, noanswer 84, open 38.

## Failures not covered by r3B

1. **Short turns win [lexical/config], 5 traces** (#5, #8, #12, #13, #21) [measured].
   - A long turn holding the rare term ranks below a short one without it.
   - "Nate: Take care!" scores 0.893 for "taking care of turtles".
   - Cause: BM25_B 0.75 with logistic saturation [inferred].
2. **English tokens lost [tokenizer], 2 traces** [measured].
   - The stop list drops content words: "won" (#12), "may" (month, #27 passing), "it" ("IT job", #17).
   - Irregular forms don't match: went/go (#5), won/win, seen/see.
3. **Question-frame words [tokenizer/decision], 6 traces** (#7, #13, #15, #16, #17, #22) [measured].
   - They are rare in turns, so they get high idf and push coverage under gate 0.3. #7 and #22 abstain [inferred].
4. **Entity swap answered [decision], 3 traces** (#10, #16, #20), plus 1 contradicting predicate (#23, quit vs started) [measured].
   - The named author's top turn is about the addressee ("Jon: Congrats, Gina! … fashion internship", coverage 1).
   - Or the missing term ("four", "mom") sits in the other author's same-topic turn.
5. **Possessive inverts attribution [rescoring], 1 trace** (#6) [measured]. In "Melanie's friend adopt…" the actor is Caroline; the 0.25 coverage factor makes it abstain.
6. **Recency misfires on English [rescoring], 1 trace** (#15) [measured]. The cue "current" fires; the top two tie at 0.292, the promotion signature.
7. **Out of reach, 5 traces** [inferred]: "both X and Y" aggregation (#9, #11), and a plausible top that is likely a sibling of the gold (#14, #18, #24).
8. **combo2 multihop, 1 of 1 trace** (#2) [measured]. The hop ranks 굴 (oysters) first, but its score of 0.373 is below the plain threshold of 0.812 [decision].
9. **combo2 paraphrase/combined, 33** [measured]. The top-3 match only generic words (처음, 기계, 코드). A vocabulary gap, not lexically fixable [inferred].

## Fix hypotheses [all inferred]

- **1, config (untried).** Lower BM25_B to 0.3–0.5.
- **2, tokenizer.**
  - Remove the homographs won/may/it/will/can from the stop list.
  - Add a closed table of irregular English verb lemmas, applied before Porter.
- **3, tokenizer.** Drop a closed list of English question-frame words, query side only: type, kind, describe, process, feel, think, happen, situation, mention, consider, theme, way, thing, part.
- **4, decision.** Two features for attributed stores, each fitted with off tried first:
  - Swap feature: the best non-named-author turn's coverage minus the top's.
  - A top turn opening with another author's name (vocative) counts as other_author.
- **5, rescoring.** Skip attribution for a name in "<Name>'s <noun>", detected by form, not a kinship list.
- **6, rescoring.** In attributed stores, cohort members must share the top's non-author terms. Or drop the cue: dialogues hold turns, not versions.
- **8, decision.** Give chain rankings their own stratum, or gate them on the bridge's coverage.

## Prune set

- **The temporal arm is dead on English** [measured].
  - Every rule needs Hangul. 0 of 21 trace queries yield a window, and LoCoMo threshold_window equals the threshold (the pooled fallback).
  - Keep it for combo2 (14/17).
- **The graph hop is dead on English** (NNP only) [measured].
- **The coverage gate is dead on combo2** (gate 0.0) [measured].
- **The recency cohort in attributed stores is likely net-negative** [inferred]. Probe with the cue off.
