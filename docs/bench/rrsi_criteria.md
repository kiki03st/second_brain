# RRSI-style regularized self-improvement of the retrieval harness (fixed before implementation)

The human's words: "rrsi를 적용시킬 부분은 없을까?" then "Google Research RRSI 프레임워크 말하는거야" then
"LLM이 필요한 부분 쪽은 지금 우리가 사용하는걸로 하면 상관없을 것 같아. Opus 5.5를 제안자, 분석가,
검열자로 둬보자".

## Why

Choosing the dev-best of 5100 chains overfit: B was 0.680 on the synthetic combo2 test and 0.241 on
LoCoMo; parts that helped on combo2 (Korean time parsing, dedup) did nothing on LoCoMo. RRSI (Google
Research, arXiv 2609.24972, github.com/google-research/rrsi, Apache 2.0) evolves a harness under
proposal-side and selection-side regularization to keep gains that transfer.

## Roles

- Policy = the harness itself: an LLM-free retrieval pipeline (pure functions). At run time no LLM is
  called; the LLM roles only design code edits offline.
- Proposer, analyst, critic = Opus 5.5 subagents of this session (no paid API). The orchestrator (the
  main session) runs the loop, evaluation and selection.

## Harness and edit space

- H_0 = baseline B (contrast/bm25/none/temporal_kr_week/additive/none/fixed) packaged as
  brain/calc/harness/ (a new package; existing technique modules stay unchanged so earlier benches
  stay byte-identical). H_0 must reproduce B on combo2 (dev 0.710 / test 0.680) and on LoCoMo
  (dev 0.247 / test 0.241).
- Edits may change anything inside brain/calc/harness/: tokenisation, lexical scoring, graph, time,
  fusion, re-scoring, answer decision, dedup, new arms or indices, configuration. Edits must stay pure,
  deterministic, LLM-free, free of charge, and use only packages already installed.
- Components K (for tags, tried set, novelty): tokenizer, lexical, graph, temporal, fusion, rescoring,
  decision, dedup, config; structural K_str = new_arm, index.

## Data splits

- Evolve set (the only data the loop scores and the analyst sees): combo2 dev (300) and LoCoMo dev
  (987). S = mean of the two accuracies@1 (equal weight).
- ID held-out: combo2 test and LoCoMo test. Measured for H_0 and every accepted incumbent, logged, never
  used in selection, never shown to proposer, analyst or critic.
- OOD: KLUE-MRC (bench/data/klue from claude/calc-klue, all queries). Measured only for H_0, the final
  incumbent and the dev-argmax comparison chain, at the end.
- Comparison: the unregularized choice = the combo2-grid chain with the best evolve S (argmax over the
  5100 chains on the same evolve set), measured on ID held-out and OOD.

## Loop (RRSI Algorithms 1 and 2, ported as pure functions with tests)

- T = 8 rounds, m = 2 candidates per round, each drafted by a proposer in its own worktree.
- Annealed edit budget b_t = ceil(b_min + (b_max - b_min) * 1/2 (1 + cos(pi t / T))), b_min 1, b_max 3.
- Proposer input: incumbent code, the analyst's digest, the full edit history (component, hypothesis,
  dS, dC, verdict), tried set, untried components, stall directive (sigma_t over w = 3 rounds),
  prune set (components with recent best gain <= 0, n_prune 3). Each edit is tagged (component,
  hypothesis).
- Analyst input: incumbent failures on the evolve set only (per kind counts and up to 25 failing and 5
  passing traces: query, top-3 texts, scores, decision).
- Critic: before evaluation, a denylist (harness code may not read gold, labels, kind, split, query ids,
  file paths of any dataset, or test/OOD data; no string literal copied from evolve data beyond common
  words) plus an Opus 5.5 review for suite-specific logic. Language-general rules (English or Korean
  time words, stop words) are allowed. Up to 2 repair rounds, then reject.
- Selection (Algorithm 2): dS = S' - S_t; dC = (C' - C_t) / C_t with C = mean wall seconds per evolve
  query (median of 3 timed runs); delta = 2 x sd of the bootstrap null difference of H_0's S (1000
  resamples per set, seed 7); floor S' >= S* - delta; if dS > delta then dC <= 0.15 + 20 dS else
  200 dS - 2 dC + 0.5 nu > 0; winner = argmax S' over admissible, else keep the incumbent.
- Every candidate, verdict and reason goes to an edit-history JSONL; accepted incumbents are commits.

## Expectations

- R1: final incumbent's ID held-out mean accuracy@1 > H_0's.
- R2: final incumbent's OOD (KLUE) accuracy@1 >= H_0's - 0.01 (no out-of-distribution loss).
- R3: final incumbent's OOD accuracy@1 >= the dev-argmax chain's.
- R4: the evolve-to-held-out drop (evolve S minus ID held-out mean) of the final incumbent <= that of
  the dev-argmax chain.

Report holds / fails with numbers, the edit history table, per-kind tables, cost, and every deviation.

## Layout

Branch claude/calc-rrsi. docs/bench/rrsi_criteria.md (this file, first commit alone);
brain/calc/harness/ ; brain/calc/rrsi_select.py (ported selection, schedule, history, calibrate with
an Apache 2.0 attribution NOTICE) ; bench/rrsi_eval.py (python -m bench.rrsi_eval --set evolve|id|ood
prints S, C, per-kind) ; runs/rrsi/history.jsonl ; docs/bench/rrsi.md ; tests. Nothing wired into
run.py, the CLI or the roles.
