# Three-stage technique search: criteria (fixed before any candidate is measured)

Goal: raise the accuracy of the memory search with free, LLM-free calculations. Stage 1 measures the
techniques found in the survey (`docs/bench/w1_survey.md`) one at a time. Stage 2 measures their
combinations. Stage 3 measures methods thought up for this project. This file fixes the data, the
measure and the rules for all three, and the techniques, settings and expected effects of stage 1.
Stages 2 and 3 get a criteria file of their own before they are measured. Nothing is wired into
run.py or roles.

## Baseline

The R1 final harness, commit b4fa5df (`docs/bench/rrsi_r1.md`), replayed as arrays by
`bench/w_frames.py`. The replay is exact: `tests/test_w_frames.py` compares it with `pipeline.search`.

## Data

Selection sets. Every choice is made on these and only on these.

| set | questions | what it is |
|---|---|---|
| combo2 | 300 | Korean personal notes, synthetic, dev half |
| locomo | 987 | English dialogue memory (LoCoMo), dev half |
| v_kq | 4614 | KorQuAD 1.0 train, 100 articles, all answerable |
| v_rt | 770 | Korean policy news (Ko-RealtimeQA 2026-06..08), a third without an answer |
| v_kl | 878 | KLUE-MRC train, 600 documents, a third unanswerable by design |

Fresh test sets. Each is read once, after that stage's choices are committed.

| stage | sets |
|---|---|
| 1 | t1_kq (KorQuAD, 60 articles), t1_kl (KLUE train, 1000 documents) |
| 2 | t2_kq, t2_kl, t2_talk (REALTALK, 5 chats of real people) |
| 3 | t3_kq, t3_kl, t3_talk (the other 5 chats) |

Sets seen by earlier experiments (combo2 test, LoCoMo test, Ko-RealtimeQA 2026-09..11) are reported and
never used to choose. Sources, licences, ranks and conversions: `bench/w_data.py`.

## Measure

- A question is right when the first memory returned is a gold memory, or when it has no answer and
  the search refuses.
- **M5** is the mean of the five sets' accuracies. Every set counts the same.
- Every number is out of sample. Each set is cut into five folds of whole conversations, articles or
  documents. A question is judged with thresholds, a refusal model or a learned ranker fitted without
  its fold.
- A technique with several settings uses one setting for all sets. For each outer fold the setting is
  chosen by the mean over the sets on the other four folds, themselves judged with decisions
  fitted on the remaining three. Ties go to the first setting listed. So the reported number is
  not the best of several looks.
- The baseline measured this way: combo2 0.7033, locomo 0.4853, v_kq 0.8992, v_rt 0.8494,
  v_kl 0.6538, M5 0.7182.

## Verdicts

| verdict | rule |
|---|---|
| pass | the 95% interval of the M5 difference lies above 0 (2000 resamples of whole groups within each set), and no set loses more than 0.005 |
| candidate | the M5 difference is at least +0.001 and no set loses more than 0.005 |
| fail | anything else |

- Passes and candidates go on to stage 2.
- 37 techniques are tested, so about one false pass is expected by chance. A pass counts as **confirmed**
  only if its mean difference on the fresh sets of a stage is above 0. Techniques that read
  speakers or sessions do nothing on t1_kq and t1_kl; they are checked on t2_talk in stage 2.
- The stage 1 fresh run holds the baseline, every pass, and the best candidates until there are five
  configurations, each at the setting that is best on all folds. Its result does not change what goes to
  stage 2.
- An expected effect is met when the measured M5 difference reaches it.

## Stage 1: techniques, settings, expected effects

Settings are in `bench/w_techniques.py` (35 techniques, 73 settings) and `bench/w_ltr.py` (2 learned
rankers). An arm is a share of the evidence a question could collect, between 0 and 1, and is mixed
in with a fixed weight, so weight 0 is the baseline. The expected effects are guesses made from the
published numbers and the loss table of the survey.

| name | settings | expected M5 difference | where it should show |
|---|---|---|---|
| length | k1:b = 1.2:0.2, 0.4:0.3, 0.1:0, 0:0 | +0.001 | LoCoMo +0.008, KorQuAD -0.005 |
| dfr | DPH, DFReeKLIM | -0.002 | LoCoMo +0.005, paragraphs down |
| dirichlet | mu = 2500, 500, 100 | -0.005 | LoCoMo up, paragraphs down |
| bmx | published constants | +0.002 | paragraphs |
| tf_floor | BM25+, TF-LDP | 0.000 | nowhere |
| feedback | shared nouns, RM3 | -0.010 | down everywhere |
| word_class | class times IDF, class only | 0.000 | LoCoMo +0.003 |
| near_plain | tf strict, tf loose, tf and df loose | -0.003 | combo2 up, no-answer questions down |
| near_synonym | the same three | +0.004 | combo2 paraphrase, +0.013 there |
| near_learned | tf strict, tf loose | +0.002 | paragraphs |
| session_own | weight 0.231, 0.375 | +0.002 | LoCoMo +0.009 |
| session_any | 0.1, 0.25, 0.5 | +0.001 | LoCoMo +0.005 |
| neighbours | both sides 0.1, both 0.2, previous 0.2 | +0.001 | LoCoMo +0.005 |
| word_pairs | 0.10 and 0.05, 0.20 and 0.10 | +0.002 | paragraphs |
| closeness | 0.05, 0.1, 0.2 | +0.001 | paragraphs |
| bigrams | 0.1, 0.2, 0.3 | +0.003 | the Korean sets |
| fact_prior | 0.05, 0.1, 0.2 | +0.001 | LoCoMo +0.005 |
| maxsim | 0.1, 0.2, 0.3 | 0.000 | combo2 up, no-answer questions down |
| centroid | 0.05, 0.1, 0.2 | 0.000 | nowhere |
| bridge | 0.15, 0.3, 0.45 on top | +0.002 | combo2, LoCoMo |
| model1 | 0.1, 0.2, 0.35 significant pairs, 0.2 all pairs | +0.004 | KLUE paraphrase, KorQuAD |
| hub_norm | 0.25, 0.5, 1.0 subtracted | 0.000 | LoCoMo up |
| listener | factor 0.75, 0.5 | +0.001 | LoCoMo +0.004 |
| calendar | on | +0.001 | LoCoMo temporal questions |
| gate | basic signs | +0.002 | KLUE, Ko-RealtimeQA |
| gate_spread | basic and margin, NQC, WIG | +0.002 | Ko-RealtimeQA |
| gate_tail | basic and tail p-values, robust z | +0.003 | Ko-RealtimeQA |
| gate_rem | basic and REM odds | +0.003 | Ko-RealtimeQA, combo2 |
| gate_agree | basic and sub-question agreement | +0.003 | Ko-RealtimeQA |
| gate_speaker | basic and speaker contrast | +0.004 | LoCoMo no-answer questions, +0.02 there |
| gate_clash | basic and number, name, negation clash | +0.003 | KLUE no-answer questions |
| gate_near | basic and near-word coverage | +0.003 | combo2 |
| gate_rarity | basic and rarest missing word | +0.003 | Ko-RealtimeQA |
| gate_sentence | basic and best sentence | +0.003 | KLUE, Ko-RealtimeQA |
| gate_all | all signs | +0.008 | all but KorQuAD |
| rank_linear | one weight vector for all sets | +0.005 | LoCoMo, KorQuAD |
| rank_trees | one model for all sets | +0.008 | KorQuAD, LoCoMo |

## Rules that hold for all stages

- The criteria of a stage are committed and pushed before its first accuracy is measured. A change
  after that is written down here as a deviation, with its reason and what had been seen by then.
- The fresh sets' questions are not read before their stage, and nothing is chosen on them after.
- Outside tables exclude every paragraph of every set used here (`bench/w_model1.py`).
- A final rerun from an empty row cache must give the same numbers.

## Deviations

1. **rank_linear was run twice.** The first run added right memories from outside the 30 best by BM25
   to the training pool. The pool is chosen by BM25, so every such pair taught that a low BM25 is
   good, and BM25 got a negative weight. That run gave M5 0.6886 (-0.0296,
   `runs/w1/stage1_linear_first.json`). The pool now holds the 30 best only, as in the published
   method, and the second run gave 0.7252 (+0.0070). All other stage 1 results had been seen by
   then. The verdict is fail both times, so no choice depended on it.
