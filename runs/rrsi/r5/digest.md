# r5 analyst digest (incumbent r4/A, S 0.6154)

25 failing traces (4 combo2, 21 LoCoMo); probes on trace texts, 1 CPU. S = mean accuracy: combo2 query +0.0017, LoCoMo +0.0005 [measured].

**Key fact [measured]:** LoCoMo fits threshold -inf, gate 0.3, attribution 0.25. So its decision is coverage only, and an other-author top (coverage ≤ 0.25) always abstains.

## LoCoMo failure modes (21)
- **A. Other-author veto, 6 [measured]** (#4 #6 #8 #15 #18 #20). The named author's turn is rank 2 in all 6. Component: rescoring + decision.
- **B. Coverage below 0.3, top by the right author, 3 [measured]** (#7 #21 #23). Frame/calendar terms (type, octob, 2023). Component: decision.
- **C. Handoff reply wrong at top-1, 3 [measured]** (#19 #22 #24). Reply has 0–1 own query terms; #19 (no-answer) passes the gate on the question's inherited coverage. Component: graph.
- **D. Short or echo turn wins, 5** (#5 #9 #13 #14 #17). Component: lexical/config; this is r4B's area.
- **E. List or aggregate question, 3** (#11 #12 #16). Out of reach [inferred].
- **F. Plausible sibling of the gold, 1** (#10) [inferred].

## combo2 failure modes (63)
- **Paraphrase and combined, 33 [measured].** A vocabulary gap [inferred].
- **Multihop, 8.** In #2 the hop ranks 굴 first, but the chain scores 0.373, under the 0.812 threshold, so it abstains [measured]. This is r4's mode 8, still open.
- **Noanswer 10, recent 5, update 4, temporal 3.** Unsampled.

## Fixes [sizes inferred]
1. **Attribution fallback [rescoring].**
   - When the query names authors, put the best named-author group first if it scores at least ρ·top. Fit ρ from {1, 0.75, 0.5}; 1 is the old rule.
   - A name followed by "'s <noun>" is a possessor, not a named author (#6).
   - Trace simulation at ATTR_WEIGHT 0.5 [measured]: 4/6 mode-A traces get a named-author top, 3 of them plausible, and no passing trace changes.
   - Predicted: +15 to +35 LoCoMo (+0.008 to +0.018 S); combo2 is unaffected.
2. **Chain stratum [decision].**
   - Second-hop rankings get their own threshold.
   - Needs a floor below MIN_STRATUM=20 (combo2 has 17 multihop).
   - Predicted: +2 to +6 combo2 (+0.003 to +0.010 S); LoCoMo unchanged, since the hop is Hangul-NNP-only.

Runners-up:
- **C:** stop the reply inheriting the question's coverage. Sign unclear.
- **B:** port r3B-E3 (calendar terms out of coverage), never ported: ~+5 LoCoMo.

## Accepted machinery
History shows 5 accepted rounds (t0–t4), not 4.

| Round | Component | Trace evidence |
|---|---|---|
| t0 | English stop list | Active. Keep. |
| t0 | Porter | Helps on adopt and setback (#6, #21) [measured]. Keep. |
| t1 | Recency cue | Fires on "the recent visit" (#17), an event, not a current state [measured fire; harm inferred]. Drop the English adjective "recent". |
| t1 | Stratum threshold | combo2 only (0.593 vs 0.812) [measured]. |
| t1 | Coverage gate | LoCoMo's whole decision; dead on combo2 [measured]. |
| t2 | Question discount | Fires in #8 #19 #24. Keep. |
| t2 | ATTR_WEIGHT plus factor | Too weak to reorder, harsh at the decision (mode A). Replace with fix 1. |
| t3 | Graph hop | Ranks right in #2, then discarded; dead on English. Keep, plus fix 2. |
| t3 | Relaxed recency cohort | Same as the t1 recency cue. |
| t4 | Header as metadata | Active everywhere. Keep. |
| t4 | Handoff | Top-1 in 3/21 failures and 0/5 passes [measured]. Ablate coverage inheritance before pruning it. |

Unlisted rows (fusion empty arm, Korean stop morphemes): no trace evidence, keep.
