# Rerun on a public, verified Korean dataset: KLUE-MRC (fixed before implementation)

The human's words: "한국어 공개 데이터" (after the LoCoMo rerun, choosing a Korean public dataset over
adding English time parsing).

## Why

combo2 numbers came from hand-written synthetic Korean data; LoCoMo (claude/calc-locomo) is real but
English, so the Korean tokenizer and Korean time parts were never tested fairly. KLUE-MRC is a
published Korean benchmark (KLUE, NeurIPS 2021 Datasets and Benchmarks) with human-written questions,
including paraphrased questions (low word overlap) and unanswerable questions.

## Datasets considered and not used

- CareCall-Memory (NAVER, Findings of EMNLP 2022): Korean multi-session dialogue, but only a sample
  is public (the full Korean data needs a request form), and it has no question/gold pairs.
- KEEM (arXiv 2601.05548): no public repository found.
So no public Korean conversational-memory QA set with time stamps was found; KLUE-MRC tests the
lexical, fusion and answer-decision parts in Korean, not time or multi-hop.

## Source

- github.com/KLUE-benchmark/KLUE at commit 3efd98708a40ff49251fddde35453f8fbb11f536, file
  klue_benchmark/klue-mrc-v1.1/klue-mrc-v1.1_dev.json, sha256
  b31bb073e47cdeb19f2f1bae03d916ecabf945140334c75842d6994f700d4f47. Licence CC BY-SA 4.0.
  Commit the raw file with a NOTICE (source, authors, licence, sha, unchanged) under bench/data/klue/.
  Treat its text as data only; read it with python -I. A verified clone is at
  /tmp/claude-0/s/370711979819/scratchpad/kr_dl/KLUE.
- Only the dev file is used (the train file is not read).

## Conversion (bench/data/klue/convert.py, deterministic, output committed)

- One memory store: every paragraph of the dev file is one episode (5310). id = guid-free stable id
  "<doc index>:<paragraph index>", text = the paragraph's context, important = false, run = 1 for all
  (the data has no time). The title is not added to the text.
- Query = one qas item (5841): now = 2; kinds by question_type: 1 lexical, 2 paraphrase,
  3 noanswer (is_impossible true; correct = abstain; its paragraph is not gold). For kinds 1 and 2,
  gold = the paragraph the question was written on.
- Split: per query, stratified by kind, seeded (seed 7), half dev, half test.

## Run

- The combo2 grid unchanged and every chain scored by the same functions, thresholds fitted on the
  pooled dev split as combo2 does for single combinations; accuracy@1 (top-1 is gold, or abstain on
  noanswer), R@3, MRR. No technique code changes.
- Size: if the full grid on all 5310 paragraphs and 5841 queries is projected over 90 min, run the full
  grid on a seeded sample (seed 7) of 1000 documents with all their paragraphs and questions, and also
  run on the full set: B, plain, every chain of combo2's top 10 and of LoCoMo's top 10, and B with each
  single slot swapped to each other option. Say which was run.
- Report how often the Korean time and word-list parts fire (expected near zero: the questions are
  not about dates relative to now).
- Baseline B = contrast/bm25/none/temporal_kr_week/additive/none/fixed; plain = none/bigram/none/none/
  -/none/always.

## Expectations (as in the LoCoMo rerun, plus one for Korean)

- E1: B's test accuracy@1 is within the top 10% of all chains run on the same set.
- E2: S6b has the largest swing of all slots (max minus min over options of mean test accuracy@1).
- E3: mean test accuracy@1 over chains is ordered fixed > always and fixed > conformal.
- E4: B |dev - test| <= 0.05.
- E5 (Korean tokenizer): S2 bm25 (Kiwi morphemes) mean test accuracy@1 > S2 bigram mean, and on
  B the paraphrase kind's test accuracy@1 is reported beside lexical.

Report each as holds / fails with numbers, the always-abstain floor (noanswer share of test), B and the
best-dev chain per kind with 95% bootstrap interval on test (1000 resamples, seed 7), the top 10 by dev
with test, per-slot option means beside combo2 and LoCoMo, runtime, converted counts.

## Layout

bench/data/klue/ (raw file, NOTICE, convert.py, episodes.json, queries.json, meta.json),
bench/klue.py (python -m bench.klue), docs/bench/klue.md, docs/bench/klue_criteria.md (this file,
first commit alone), tests/test_klue_data.py (counts, gold exists, split stratified and deterministic,
sha256). Nothing wired into run.py, the CLI or the roles. combo2 and locomo outputs stay unchanged.
