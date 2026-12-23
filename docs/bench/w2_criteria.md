# Stage 2: combinations: criteria (fixed before any combination is measured)

Data, measure, baseline and verdicts are those of `docs/bench/w1_criteria.md`. Code:
`bench/w_factorial.py`.

## What is combined

Every combination of the following is measured, 2871 in all.

| factor | levels |
|---|---|
| lexical score | BM25, length (k1 0.4, b 0.3), tf_floor (BM25+), near_learned (tf strict) |
| parts, each on or off | word_pairs (0.20, 0.10), bigrams (0.3), centroid (0.05), neighbours (0.1, 0.1), model1 (all pairs, 0.2), calendar |
| refusal | thresholds, gate, gate with one more group of signs (spread, tail, rem, agree, speaker, clash, near, sentence), gate_all |
| learned rankings, in place of lexical score and parts | rank_linear, rank_trees, both also with calendar, rank_trees also with bigrams and calendar |

- The settings are the ones that were best on all folds in stage 1. They are not tuned again.
- A part with stage 1 weight w enters with odds w / (1 - w) against the lexical score. Several parts
  then never use up the lexical score. A part that is empty for a question is left out for that
  question, as the harness leaves an empty arm out of its mean.
- 4 x 2^6 x 11 = 2816 combinations, and 5 x 11 = 55 with a learned ranking.

**This widens the plan of stage 1.** Stage 1 said that passes and candidates go on (five techniques).
The factorial also holds techniques that gained on the mean and broke the floor: word_pairs, model1,
length, tf_floor, the gates and the learned rankers. Reason: stage 1 showed that rankers lose their
gain by answering no-answer questions, and that gates win exactly there. Whether one repairs the
other is the question of this stage. The choice was made after seeing stage 1. The nested choice below
pays for the larger number of combinations.

## How it is judged

- Every combination is cross-fitted as in stage 1. For learned rankings the ranker is fitted
  without the question's fold too, and the refusal is fitted on questions their ranker had not seen.
- **The top 10 by M5 are shown, but their numbers flatter them.** They are the best of 2871 looks at
  the same questions.
- The number that counts is **nested**. For each of the five folds a combination is chosen on the other
  four, themselves judged with rankers and decisions fitted on the remaining three, and the chosen one is
  scored on the fold that had no say. Two rules of choice are reported:
  - *best*: the highest M5 among the combinations with no set below -0.005;
  - *simple*: the fewest techniques among those within 0.002 of *best*, with the same floor. A learned
    ranking counts as its 12 parts.
- Verdicts are those of stage 1, on the nested numbers.
- **The combination that goes on to stage 3** is *simple* when its nested difference is at least that of
  *best* minus 0.002, otherwise *best*, each chosen on all folds.
- The fresh sets of stage 2 (t2_kq, t2_kl, t2_talk) are read once, after these are committed: *best*,
  *simple*, the best combination without a learned ranking if *best* has one, and three single techniques:
  bigrams, calendar, neighbours. calendar and neighbours read dates and turns and could not be
  checked in stage 1.
- A pass is confirmed when its mean difference on the fresh sets is above 0.

## Expected effects

- **Per combination: the sum of the stage 1 differences of its techniques.** This is the size without
  overlap. The report says how many combinations reach it.
- Guesses, written down now:

| what | expected |
|---|---|
| nested *best* | +0.012 |
| nested *simple* | +0.010 |
| bigrams and word_pairs together, against the sum of both | -0.003 (both read letter order) |
| a gate on top of word_pairs, against the sum of both, on the news | above 0 (the gate takes back the wrong answers) |
| rank_trees with the best gate | +0.012 |
| combinations that reach the sum of their parts | under 10% |
