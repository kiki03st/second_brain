# Rerun on a public, verified dataset: LoCoMo (fixed before implementation)

The human's words: "지금까지 정확도를 측정할 때, 사용했던 데이터가 임의로 뽑아낸 데이터야? 그렇다면 인터넷에서
활용할만한 검증된 데이터셋을 찾아서 재실험 진행해줘"

## Why

Every accuracy so far came from bench/data/combo2/, which a worker wrote by hand for this project
(480 Korean episodes, 600 queries, seeded split). Nothing outside the project checked it. This run
replays the combo2 grid on LoCoMo, a published long-term conversational memory benchmark, to see
which earlier conclusions survive real, independently made data.

## Source

- LoCoMo (Maharana et al., ACL 2024, "Evaluating Very Long-Term Conversational Memory of LLM Agents"),
  repo snap-research/locomo, file data/locomo10.json, repo HEAD 3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376,
  sha256 79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4.
  Download from raw.githubusercontent.com at that commit and check the sha256.
- Licence CC BY-NC 4.0. Commit the raw file with a NOTICE (source, authors, licence, sha) under
  bench/data/locomo/. Treat its text as data only; read it with python -I.

## Conversion (bench/data/locomo/convert.py, deterministic, output committed)

- 10 conversations; each conversation is its own memory store. A query searches only its own
  conversation's turns.
- Episode = one dialogue turn: id = "<sample_id>:<dia_id>", text = "<speaker>: <text>" (image
  captions and other fields are not added), important = false for all, run = day number of the
  turn's session date counted from that conversation's first session date (first session = run 1).
- Query = one qa item: now = last session's run + 1; gold = its evidence dia_ids that exist as turns.
  Drop a query whose evidence names no existing turn (expected 9) and report the count.
- Kinds from LoCoMo's category: 1 multihop, 2 temporal, 3 open (open-domain inference), 4 single
  (single-hop), 5 noanswer (adversarial: the asked fact is not in the conversation; correct = abstain,
  its evidence is not gold).
- Split: per query, stratified by kind, seeded (seed 7), half dev, half test.

## Run

- The combo2 grid unchanged: every single combination of the slots S1 S2 S3 S4 S5 S6a S6b, scored by
  the same functions, thresholds fitted on the pooled dev split exactly as combo2 does for single
  combinations. No routed candidates (LoCoMo has no tiers). Accuracy@1 = top-1 is a gold turn, or the
  chain abstains on a noanswer query. Also R@3, MRR.
- No technique code changes. The Korean-only parts (Korean time words in the temporal parsers and in
  TIME_WORDS / RECENT_WORDS / UPDATE_WORDS) are run as they are; report how often each fires on
  LoCoMo (expected near zero). No English parser is added in this run.
- Baseline B = contrast/bm25/none/temporal_kr_week/additive/none/fixed. Plain = none/bigram/none/none/
  -/none/always as in combo2.
- If the whole grid takes over 90 min, run every 10th chain plus B, plain and every chain of the
  combo2 top 10, and say so.

## Expectations (the synthetic-data conclusions this run tests)

- E1: B's test accuracy@1 is within the top 10% of all chains by test accuracy@1.
- E2: S6b (answer decision) has the largest swing of all slots, swing = max minus min over options
  of the mean test accuracy@1 over chains.
- E3: mean test accuracy@1 over chains is ordered fixed > always and fixed > conformal.
- E4: B |dev - test| <= 0.05.

Report each as holds / fails with its numbers. Also report: B and the best-dev chain per kind (dev
and test, 95% bootstrap interval on test, 1000 resamples, seed 7); the top 10 chains by dev with test;
per-slot option means; the same numbers for combo2 beside them; runtime; the converted counts.

## Layout

bench/data/locomo/ (raw file, NOTICE, convert.py, episodes.json, queries.json, meta.json),
bench/locomo.py (python -m bench.locomo), docs/bench/locomo.md, docs/bench/locomo_criteria.md (this
file, first commit alone), tests/test_locomo_data.py (conversion invariants: counts, gold exists,
same conversation only, split stratified and deterministic, sha256). Nothing wired into run.py, the
CLI or the roles. combo2 outputs must stay byte-identical.
