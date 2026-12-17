# r3 analyst digest (incumbent r2/A, S 0.5769)

No dev re-run. The only probe was `git apply` of r2B's patch onto a copy of the harness. "Derived" means computed from eval.log.

## Failures

**combo2: 80/300** [measured]. Gate is 0, so only the threshold acts.
- paraphrase 17 and combined 16: vocabulary gap (new_arm/tokenizer). Combined trace: 어머니 통화 vs 엄마 전화 scores 0.500 (temporal only) < window threshold 0.594 [inferred].
- multihop 17: graph.
- recent 14, update 7: rescoring.
- noanswer 5, temporal 3, morph 1.

**LoCoMo: 572/987** [measured]. single 263, multihop 101, temporal 85, noanswer answered 85, open 38.
- R@3 is over the 764 answerable.
- 423 answerable queries have the right turn in the top 3, but only 277 are hits.
- 146 sit at rank 2–3 or abstain at rank 1 (decision/rescoring).
- 341 sit beyond rank 3 [derived].

**Trace patterns** [measured, out of 25 failing traces]:
- **Question then answer (2).** The top turn is another speaker's question to the named person ("What made you pick out the furniture?"). The answer is the named person's next turn.
- **Header-name free match (3).** The "Nate:" header is indexed, so content-free turns like "Nate: You bet!" rank high.
- **Unmatched date and typo tokens (3).** "2022", "November", "December 2023" and "torunament" have df=0, so they get the maximum idf and pull coverage down.
- **Entity swap answered (3).** The named author talks about the addressee ("thrilled for you"), or the top turn lacks the rarest query term ("whiteboard", "dance").
- **Weak attribution (1).** At 0.8, Joanna's turtles turn outranks Nate's.

## Combining r2B

**Textual** [measured]. 3 of 7 pipeline.py hunks reject (imports, build dict, `search` coverage block); the other files apply cleanly.

**Semantic** [inferred]:
- **Korean stop-morphemes: clean.** Hangul only; `asked_share` reads only query terms.
- **Proper-noun hop: clean.** It never fires on LoCoMo, because Kiwi tags English words SL, not NNP. combo2 has no author headers. In the merged block, take `other_author` from the bridge, not the hop.
- **Looser recency cohort: risky.** English cues ("recently", "recent") occur in LoCoMo queries. The newest cohort group jumps to the top score, overriding A's discounts. LoCoMo held at 319 on the r1 base [measured], but that base had no such discounts. Fix: restrict the cohort to groups that are neither by another author nor asked-only.

**Size** [derived]. If additive, S ≈ (0.790 + 0.4205)/2 = 0.605, a gain of +0.028, which is below δ 0.0424. To beat δ, LoCoMo needs ≥ 443 (+28 hits).

## LoCoMo fix hypotheses [all inferred]

1. **Temporal, which gets 0 windows.** Leave the arm alone (prune set).
   - With no window parsed, drop calendar tokens (years, months, ordinals) from the lexical terms and from coverage.
   - For when/언제 queries, add a small prior for turns holding relative time ("yesterday", "last week", "ago", 어제, 지난주).
2. **Multihop and question→answer (graph).** In attributed stores, pass a discounted share of a top question turn's score to the next turn by the addressed or named author. r2 found question turns on top in 301/764.
3. **Index and config (untried).**
   - Index the author header as metadata, and drop the named-author terms from the query; let attribution carry the speaker.
   - Grid-fit BM25_B (below 0.75, since short phatic turns win) and ATTR_WEIGHT.
4. **Noanswer and open (decision).**
   - Gate on whether the top turn holds the rarest stored query term.
   - Treat a named author's second-person sentences ("you/your") as evidence about the other person.
   - Open (44) is too small to target.
5. **Beyond rank 3 (341).** Vocabulary gaps: RM3-style feedback over the named author's top turns, plus fixes 2–3.
