# Calculation experiments: expected effects and pass criteria (fixed before implementation)

Goal (the human's words): "각 기능별로 새 브랜치 파서 구현해보고, 실제 테스트까지 진행해서 기대 효과보다 낮게 나왔는지 확인해."
Each technique gets its own branch, a pure implementation, a benchmark with a fixed dataset, and a
verdict: did it reach the expected effect below, or come in lower?

## Rules for every branch

1. Branch from `claude/brain-roles` (or from the branch named under "base"). Name: `claude/calc-<name>`.
2. First commit on the branch: this file, copied to `docs/bench/criteria.md`, plus the benchmark
   dataset(s) under `bench/data/`. Nothing else. This proves the criteria and data came before the
   code. Do not edit them afterwards. If a dataset item turns out to be mislabelled, leave it, and
   report it in the result file.
3. Datasets are written by hand (or by a deterministic generator script committed in the same first
   commit), in Korean where the item is text, and MUST include the cases where the technique is
   expected to fail or not help (listed per branch). Never tune a dataset to the implementation.
4. Implementation: pure functions in `brain/calc/<name>.py` (no file IO, no global state, no clock,
   deterministic: any randomness takes an explicit seed). Standard library plus only the packages
   named for that branch (`kiwipiepy`, `rdflib`, `datasketch` are installed). Do not wire anything into
   `brain/run.py`, the CLI or the role files: this is an experiment, kept off the existing path, so
   every existing test and command output stays byte-identical.
5. Baseline: each branch also implements the baseline named for it, in the same module or
   `brain/calc/baseline.py`, and the benchmark runs both on the same data.
6. Benchmark: `bench/<name>.py`, runnable as `python bench/<name>.py` from the repo root, prints a
   table of numbers and the verdict per criterion. Its exact output is saved to
   `docs/bench/<name>.md` together with: what was measured, the dataset size, the numbers, the
   verdict per criterion (met / lower than expected / not measurable, and why), and anything that
   limits what the number means. Numbers are measured; anything else is labelled inferred.
7. Tests: `tests/test_calc_<name>.py` checks the functions' behaviour on small cases. The whole suite
   (`python -m pytest -q`) must pass.
8. Commit messages in English, imperative, ending with the two trailer lines the session uses:
   ```
   Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   Claude-Session: https://claude.ai/code/session_01PZqDBnHHb8HjQ8guH2xEkf
   ```
   No model names anywhere else. Push with `git push -u origin claude/calc-<name>`.
9. Report back: branch name, head commit, the benchmark's printed table, each criterion's verdict
   with its number, and anything that went wrong. Do not soften a lower-than-expected result.

## Shared retrieval dataset (branches bm25, ppr, minhash, memory-score)

`bench/data/episodes.json`: about 60 short Korean episodes as an agent would see them (requests, tool
results, error messages, file names). `bench/data/queries.json`: queries, each with its category and
the id(s) of the correct episode(s). Categories, at least 10 queries each:
- `morph`: same words as the target but different endings or particles ("배포해줘" vs "배포를 해 주세요").
- `exact`: an identifier, file name, error code or proper noun that appears in the target.
- `synonym`: same meaning, different words ("서버가 죽었다" vs "장애가 났다"). Expected to fail for lexical methods.
- `multihop`: the target shares no content word with the query, but an intermediate episode shares a
  word with both (query → episode X → target). The target is the one the query is really after.
- `distractor`: near-duplicate episodes exist (same words, one detail different), and the query names the detail.

## Per branch

### calc-bm25 (base: claude/brain-roles)
- Technique: Kiwi morpheme tokens (content tags: nouns, verb/adjective stems, foreign words, numbers,
  identifiers) + BM25 (k1=1.2, b=0.75, standard formula, implemented by hand).
- Baseline: character 2-gram Jaccard over the whole string.
- Expected effects and pass criteria (Recall@1 on the shared queries):
  1. `morph`: BM25 Recall@1 is at least 0.15 higher than the baseline.
  2. `exact`: BM25 Recall@1 is not lower than the baseline.
  3. `synonym`: BM25 Recall@1 is below 0.5 (the expected weakness; met means the weakness is real as predicted).
  4. Overall (all categories): BM25 MRR is higher than the baseline.

### calc-ppr (base: claude/calc-bm25)
- Technique: concept graph (nodes = content morphemes from Kiwi and episodes; edges = morpheme appears
  in episode), Personalized PageRank seeded by the query's morphemes (damping 0.85, power iteration to
  1e-8), episodes ranked by their PPR score. Implemented by hand.
- Baseline: the BM25 of calc-bm25.
- Expected effects and pass criteria:
  1. `multihop`: PPR Recall@3 is at least 0.2 higher than BM25 Recall@3.
  2. Other categories: PPR MRR is no more than 0.1 below BM25 MRR (it should not break direct lookup).
  3. Cost: one query on 60 episodes takes under 50 ms (median of 20 runs).

### calc-minhash (base: claude/brain-roles)
- Technique: MinHash over character 2-gram shingles (128 permutations, seeded) for pattern
  separation; `datasketch` MinHashLSH for candidate search at scale.
- Baseline: exact character 2-gram Jaccard over all pairs.
- Expected effects and pass criteria:
  1. Agreement: on all pairs of the shared episodes, the decision "similar (>= 0.5) but not identical
     -> store separately" agrees with the exact baseline on at least 95% of pairs.
  2. Small scale: with 60 episodes, MinHash gives no speed advantage worth having (expected: not faster
     than exact; met if exact is within 2x or faster).
  3. Large scale: with 20,000 generated episodes (deterministic generator from the shared ones with
     substitutions), LSH finds the near-duplicates of 100 probe items at least 10x faster than
     brute-force exact Jaccard, with recall of true >= 0.5 pairs at least 0.9.

### calc-memory-score (base: claude/calc-bm25)
- Technique: Generative Agents score = recency (0.995 ** runs since last retrieval) + importance
  (0..1, here from a given label per episode: 1 if the episode came with a failure or a reward of
  magnitude >= 1, else 0) + relevance (BM25 normalised to 0..1), each min-max normalised, weights 1.
- Baseline: relevance only (BM25).
- Extra dataset (first commit): `bench/data/score_cases.json`, at least 15 cases. Each case is a set of
  near-identical episodes with different ages and importance, a query, and the episode a careful
  person should get first (decided before implementation, with the reason written in the case).
  Include at least 5 cases where the most relevant episode should win despite being old and unimportant.
- Expected effects and pass criteria:
  1. On `score_cases`, combined Top-1 accuracy is at least 0.2 higher than relevance-only.
  2. On the shared queries, combined MRR is no more than 0.05 below relevance-only.

### calc-actr (base: claude/brain-roles)
- Technique: ACT-R base-level activation B = ln(sum t_k^-d) over past uses (d = 0.5), plus spreading
  activation from the current goal's words (W = 1 split equally over goal words, S_ji = 1 if the word
  is in the item else 0), retrieval threshold tau = 0. Item is active if A >= tau, else latent.
  Implemented by hand. Time is the run number.
- Baseline: binary rule "active iff the item shares a word with the goal".
- Dataset (first commit): `bench/data/wm_sequences.json`, at least 12 scripted sequences of runs
  (inputs, goal per run, later probe) with the expected active/latent state of named items at the
  probe, decided by the document's steps 4-5 (held items stay latent, not erased; a cue brings a
  latent item back), written before implementation. Include cases where frequency/recency should
  matter and cases where only the goal should matter.
- Expected effects and pass criteria:
  1. ACT-R state accuracy over all labelled items is at least 0.15 higher than the baseline.
  2. Every latent item is still retrievable (none erased): reactivation accuracy on probe cues >= 0.9.
  3. Each decision can be explained: the function returns the activation's parts (base, spread), and a
     test checks they sum to the total.

### calc-td (base: claude/brain-roles)
- Technique: TD(0) over a chain of cues within an episode, V(s) += alpha * (r + gamma*V(s') - V(s)),
  alpha = 0.5, gamma = 0.9, terminal V = 0.
- Baseline: Rescorla-Wagner on the cue present when the reward arrives, V += alpha*(r - V).
- Dataset: generated deterministically: chain A -> B -> C -> reward 1, repeated 50 times; a control
  chain X -> Y -> Z -> reward 0; and a chain where the reward is removed after 25 repetitions.
- Expected effects and pass criteria:
  1. After 50 repetitions, TD gives V(A) > 0.5 while RW gives V(A) == 0 (value reaches earlier cues).
  2. The control chain stays at V = 0 under both.
  3. After reward removal, V(C) under TD falls below 0.1 within 10 repetitions (it unlearns).
  4. Prediction error at the reward step shrinks toward 0 as learning proceeds (last 5 mean |delta| < 0.05).

### calc-ddm (base: claude/brain-roles)
- Technique: accumulate signed evidence for two options with Gaussian noise (seeded), decide when the
  accumulated difference reaches +-theta. Implemented by hand.
- Dataset: simulated trials with drift v in {0.05, 0.1, 0.2} and noise sigma = 1, 2000 trials per
  setting, theta in {1, 2, 4, 8}. Plus `bench/data/options.json`: at least 20 Korean decision items
  (an input sequence and two options, with the option a careful person would choose), evidence per run
  = char 2-gram similarity of the input to each option.
- Expected effects and pass criteria:
  1. Speed-accuracy trade-off: for each drift, as theta rises, accuracy does not fall and mean steps rise
     (monotonic across the four theta values).
  2. Accuracy at theta = 8 is at least 0.15 higher than at theta = 1 for drift 0.05.
  3. On `options.json`, the accumulated decision matches the labelled choice on at least 70% of items,
     and beats a single-run argmax by at least 0.1.

### calc-conflict (base: claude/calc-ddm)
- Technique: Botvinick conflict = product of the two options' normalised activations (accumulated
  evidence passed through max(0, x) and scaled to 0..1); if conflict >= 0.25 the next decision's theta
  is raised. EVC variant: raise theta by the amount that maximises
  (value difference at stake * accuracy gain) - c * extra steps, with cost c = 0.01 per step (design).
- Baseline: the human mark (`--conflict`) only, i.e. no detection.
- Dataset: `bench/data/conflict_cases.json`, at least 20 decision cases labelled before
  implementation as "close" (a careful person would hesitate) or "clear", each with a stakes value.
- Expected effects and pass criteria:
  1. Detection: the conflict score separates "close" from "clear" with ROC AUC >= 0.8.
  2. Adjustment: on simulated trials after a detected conflict, accuracy rises by at least 0.05 versus
     no adjustment, at the cost of more steps.
  3. EVC: theta increase correlates positively with stakes (Spearman rho > 0.5); a fixed-raise policy
     has rho = 0 by construction.

### calc-rdflib (base: claude/brain-roles)
- Technique: export the structure (regions, part-of, connections with source) and a sample threat
  memory and run records to an rdflib graph; answer questions with SPARQL.
- Baseline: the same questions answered in plain Python over the loaded `Brain` and records.
- Questions (first commit, `bench/data/questions.json`, at least 8), for example "which connections
  does the threat role walk that come from openstax_ibn", "which regions inside Amg have any
  connection", "which learned cues arrived at a region whose ancestor is Cx".
- Expected effects and pass criteria:
  1. Correctness: SPARQL answers equal the Python answers on every question.
  2. Ease: total lines of SPARQL is lower than total lines of the Python answers.
  3. Cost: building the graph plus one query takes under 2 s; record the import time and the added
     dependency size. If the cost criterion fails, say so plainly.

### model2vec (not built)
- Blocked: the model is served from huggingface.co, which this session's network does not allow
  (measured: HTTP 403 from the proxy). No branch.
