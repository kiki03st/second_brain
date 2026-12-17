# r6 analyst digest (incumbent r5/A, S 0.6250)

Sources: 25 failing traces, token probes on trace texts, single-run evolve probes at 1 CPU (trees in `scratchpad/probe/`). Deltas are against 237 combo2 / 454 LoCoMo.

## LoCoMo failure modes (21, primary class)
- **Short turn beats a higher-coverage turn, 4** (#6 #11 #12 #13) [measured]. In #6 and #11, rank 2 or 3 holds a strict superset of the top's query terms. #11: the top has 6 tokens {homeless, shelter}; rank 2 has 21 {plan, homeless, shelter}. Cause: BM25 length normalisation. Component: lexical.
- **Question turn at top-1, 3** (#5 #9 #14) [measured]. In #9 and #14 the top's terms are asked, but the 0.5 discount cap leaves it first. Component: rescoring.
- **English vocabulary gap, 4** (#7 friend/buddy; #10 favorite/fave; #18 decision→`decis`, decided→`decid`; #20 bicycle/bike) [measured]. Component: tokenizer.
- **Calendar coverage, 3** (#18 #21 #23). B's area.
- **Adversarial no-answer answered, 3** (#15 #16 #19). One term uncovered [inferred]. Component: decision.
- **Aggregate or open, 4** (#4 #17 #22 #24). Out of reach [inferred].
- **Gate, right author, 1** (#8).

## combo2 failure modes (4)
- Korean paraphrase, 3 (#0 #1 #3). Per-kind: paraphrase fails 17/17, combined 16/17.
- Chain at 0.373, 1 (#2). B's area.

## Fix 1: coverage factor [rescoring]
- **Change.** Multiply each *lexically matched* episode's score by cov^0.5, its own IDF coverage. This is Lucene's classic coord factor. Temporal-only matches are exempt.
- **Measured**, applied to all episodes:

| Variant | combo2 | LoCoMo | ΔS |
|---|---|---|---|
| cov^0.5 | -1 | +11 | +0.0039 |
| cov^1 | -4 | +14 | — |
| re-rank only | -2 | +6 | — |

- **R@3** goes from 0.626 to 0.640 [measured].
- **Lexical-only exemption.** Together with fix 2 it moves combo2 from -1 to +2 [measured].
- **Predicted, alone:** +10 to +15 LoCoMo, 0 to +2 combo2 [inferred]. γ was picked on evolve from 3 values.

## Fix 2: a fully-asked turn is not evidence [rescoring]
- **Change.** Q_DISCOUNT goes from 0.5 to 1.0. Handoff still lifts the reply, because it reads `fused`.
- **Alone** [measured]: combo2 0, LoCoMo +7, ΔS +0.0035.
- **Both fixes** [measured]: 239 / 475, S 0.6390.
- **Plus the English-recency drop below** [measured]: 239 / 479, **S 0.6410 (+0.016)**. The gains add up.

## Redundant or net-negative machinery (ablations, measured)

| Machinery | Ablation result | Verdict |
|---|---|---|
| **dedup** (never tried) | Accuracy identical (237/454). C goes from **577 to 3 ms/query**. `duplicate` stays 21/21. All LoCoMo trace groups are size 1. | About 99.5% of C buys nothing. Use identity roots. |
| English recency cue | Removing it: LoCoMo +3, combo2 0. | Net-negative; drop it. Keep the Korean cues: removing all recency costs combo2 -11. |
| ATTR_WEIGHT | At 1.0, acc@1 is unchanged; LoCoMo R@3 goes from 0.626 to 0.611. | The decision factor does the acc@1 work. |
| Hop, temporal arm | Removing them costs combo2 -8 and -16; LoCoMo 0. | Dead on English; keep. |
| Handoff, question discount, irregular verbs | Removing them costs LoCoMo -25, -36 and -15. | Keep. |
| Stratum thresholds | Unused on LoCoMo (threshold -inf). | — |
| Coverage gate and attribution factor | Unused on combo2 (gate 0, factor 1; eval.log). | — |

## Interaction with B
Fix 1 rescales scores, so B's chain threshold must be refitted on top of it [inferred].
