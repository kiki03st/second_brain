# r0 analyst digest (H_0, evolve)

Failures: combo2 87/317, LoCoMo 743/987 [measured]. Gold not read.

## Failure modes, ranked by failures explained

**1. English matched on function words (tokenizer, lexical). Up to ~740 LoCoMo failures.**
- 45% of query tokens are stopwords and 11% are speaker names. Dropping stopwords changes the top-1 for 377 of 987 queries [measured].
- No stemming: 16% of content tokens are out of vocabulary, and 340 of those share a 4-letter prefix with an in-vocabulary token (jog/jogging) [measured].
- Example: "What did Caroline research?" puts "Caroline: Cool! What did it look like?" first [measured].

**2. One absolute-score threshold (decision, fusion). About 150 LoCoMo noanswer failures, up to 17 combo2 paraphrase failures.**
- With no time window the fused score is capped at 0.5, because the temporal arm is empty but still averaged in.
- Thresholds from the traces: LoCoMo (0.287, 0.357], combo2 (0.18, 0.48] [measured].
- Mean LoCoMo top-1 score is 0.386 for noanswer and 0.395 for single, so the score does not separate them [measured].
- Paraphrase median top-1 is 0.117, so even plausible top-1 hits abstain [measured]. Examples: 초대장→청첩장, 곤돌라→케이블카, 급여 조정→연봉 협상 [inferred correct].

**3. Temporal arm is Korean-only and additive (temporal). About 114 LoCoMo temporal failures, 4–5 combo2 noanswer failures.**
- 0 of 987 LoCoMo queries get a window [measured]. 161 contain English dates ("10 August, 2022"), which are ignored [measured].
- Inside a window, rank 1 adds 0.5 even with no lexical overlap. Example: "지난주 헬스장 PT 트레이너" is answered by "삼겹살 회식" (0.536). All 4 combo2 noanswer queries with a window are answered at 0.54–0.59 [measured].

**4. No recency preference (rescoring). About 31–38 combo2 failures (recent 17, update 14).**
- For 13 of 21 recent queries the top-1 is not the newest near-tied candidate (≥0.7×top) [measured].
- Example: "산악회 회비 바뀌었지" ties runs 11 and 33, and the id tie-break picks the old one [measured].
- Cue words (최근/마지막/요즘) are used only as lexical terms. "마지막" pulls in "마지막 근무" [measured].

**5. Missing second hop (graph, new_arm). 17 combo2 failures plus part of 122 LoCoMo multihop failures.**
- For 13 of 17 combo2 multihop queries the top-1 is the bridge fact ("딜러는 오준석 과장이다"), and for 16 of 17 it is in the top 4 [measured]. The answer is the episode naming Y [inferred].

**6. Korean filler and number noise (tokenizer).**
- "때" puts "마트에서 계산할 때" in the top 3 of 34 of 300 combo2 queries [measured].
- "4월" yields the token "4", which matches "주 4일제", the top-1 for 3 queries [measured].

**7. Speaker attribution ignored (rescoring, decision).**
- When a query names one speaker, the top-1 is the other speaker's turn 51% of the time for noanswer and 38% for single [measured]. Noanswer queries often swap the speaker [inferred].

## Fix hypotheses (no code)

1. For Latin-script text: a closed stopword list, light stemming, and the logistic curve fed content tokens only (tokenizer).
2. Decide on relative evidence (top-1 vs top-2 margin, query coverage, arm agreement), and do not average empty arms (decision, fusion).
3. Make the temporal arm gate or tie-break lexical relevance instead of adding to it. Parse English absolute and relative dates (temporal).
4. On recency or update cues, or near-duplicate ties, prefer the newest (rescoring).
5. When the top hit is definitional, re-query with its entity and merge the results (graph, new_arm).
6. Add a filler-noun and cue-word stop set, and keep numbers together with their units (tokenizer).
7. Boost the named speaker's turns, and lower confidence when the best match is another speaker's (rescoring, decision).
