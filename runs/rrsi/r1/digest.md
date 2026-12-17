# r1 analyst digest (incumbent r0/A, evolve)

Failures: combo2 95/300, LoCoMo 703/987 [measured].

## Buckets (from eval.log, R@3 taken over answerable queries; totals reconcile)

| | gold not in top 3 | gold in top 3, still wrong | noanswer answered |
|---|---|---|---|
| LoCoMo | 369 | 185 | 149 |
| combo2 | 51 | 28 | 16 |

From MRR: of the 185, ~150 are rank 2–3 and ~35 abstain on a correct top 1 [inferred].

## Failure modes, ranked

**1. Saturated score with an absolute threshold (decision, fusion). About 200 failures: 149 + ~35 LoCoMo, 16 combo2.**
- The logistic saturates. 6 of 17 failing LoCoMo traces have top 1 >0.9 [measured].
- Example: the noanswer query "Tim's teammates… Aug 15th" is answered by John's turn at 0.995 [measured].

**2. Question and chit-chat turns outrank answers (rescoring, lexical). Most of the ~150 LoCoMo rank-2–3 failures.**
- The top 1 is a question in 6 of 17 traces [measured]. Example: "What type are they?" beats "I don't like dark beer".
- The answer looks to be #2 in about 7 of 17 [inferred].
- Short turns win: "Great job organizing the event." (0.942) [inferred].

**3. No second hop (graph). Multihop fails 17/17 on combo2 and 111/140 on LoCoMo.**
- The top 1 is the bridge fact, answered at 0.993 [measured].

**4. English dates ignored (temporal). LoCoMo temporal fails 98/160.**
- 4 of 17 failing queries carry dates [measured].
- They become lexical noise: "15th" yields 15, th and 15th [measured, probe].

**5. Vocabulary gap (tokenizer, new_arm). Paraphrase fails 17/17, combined 16/17.**
- "도어 코드" ranks guitar "F 코드" first [measured].
- Kiwi's morpheme_similarity is already in the analyser and links these pairs: 애인~여자친구 0.70, 통화~전화 0.66, 도어~도어락 0.86 [measured, probe].

**6. Ties not broken by recency (rescoring). recent 15 and update 11, about combo2's 28 rank-2–3 failures.**
- Both update traces tie exactly at the top (gap 0), and the id tie-break picks the oldest. The versions are separate groups [measured].

**7. Wrong speaker (rescoring). 4 of 17 LoCoMo traces.**
- "How did Melanie feel" returns Caroline's turn; "John organize" returns Tim's [measured].

**8. A temporal-only hit is capped at 0.5 (fusion, decision).**
- "이번 주 어머니랑 통화" → "엄마랑 전화했다" scores 0.500, below the 0.594 threshold, so it abstains [measured].

## Since round 0

- LoCoMo has 40 fewer failures (743→703); combo2 has 8 more (87→95) [measured].
- H_0's per-kind numbers are unavailable, so the combo2 loss is unattributed. Mode 8 fits it [inferred].
- Still kept as tokens: feel, see, come, give, make, th [measured, probe].
- Rejected B gained LoCoMo noanswer (124 vs 74) but lost single, multihop and temporal (−81 in total) [measured]. A higher bar alone loses.

## Fix hypotheses

1. Decide on margin (top 1 vs top 2), IDF-weighted query coverage and raw BM25, not on the saturated logistic (decision). Targets modes 1 and 8.
2. Demote turns that are only questions (end in "?", no statement) (rescoring). Targets mode 2.
3. Lower BM25_B, or add an IDF coverage term (config, lexical). Targets mode 2.
4. Among near-ties with the same matched terms, prefer the newest (rescoring). Targets mode 6.
5. Soft-match query terms that have no hit to terms with Kiwi similarity ≥0.65, down-weighted (new_arm). Targets mode 5.
6. When the top hit is definitional (X는 Y다 / X is Y), re-query with Y and merge (graph). Targets mode 3.
7. Parse English dates into windows and drop date tokens from the lexical query (temporal). Targets mode 4.
8. Boost turns by the speaker the query names (rescoring). Targets mode 7.
