# Hindsight-derived experiments: expected effects and pass criteria (fixed before implementation)

Goal (the human's words): "hindsight 관련 적용하면 좋을 기능들을 기능 단위로 브랜치 파서 각각 구현해줘. 그리고 마찬가지로 테스트해서 기대 효과보다 낮게 나오는지 확인까지 해줘"
Each technique gets its own branch, a pure implementation, a benchmark with a fixed dataset, and a
verdict: did it reach the expected effect below, or come in lower?

## Rules for every branch

1. Branch from `claude/brain-roles` (or from the branch named under "base"). Name: `claude/calc-hs-<name>`.
2. First commit on the branch: this file, copied to `docs/bench/hs_criteria.md`, plus the benchmark
   dataset(s) under `bench/data/`. Nothing else. This proves the criteria and data came before the
   code. Do not edit them afterwards. If a dataset item turns out to be mislabelled, leave it, and
   report it in the result file.
3. Datasets are written by hand (or by a deterministic generator script committed in the same first
   commit), in Korean where the item is text, and MUST include the cases where the technique is
   expected to fail or not help (listed per branch). Never tune a dataset to the implementation.
4. Implementation: pure functions in `brain/calc/hs_<name>.py` (no file IO, no global state, no clock,
   deterministic: any randomness takes an explicit seed). Standard library plus only the packages
   named for that branch (`kiwipiepy`, `rdflib`, `datasketch` are installed). Do not wire anything into
   `brain/run.py`, the CLI or the role files: this is an experiment, kept off the existing path, so
   every existing test and command output stays byte-identical.
5. Baseline: each branch also implements the baseline named for it, in the same module or
   `brain/calc/baseline.py`, and the benchmark runs both on the same data.
6. Benchmark: `bench/hs_<name>.py`, runnable as `python bench/hs_<name>.py` from the repo root, prints a
   table of numbers and the verdict per criterion. Its exact output is saved to
   `docs/bench/hs_<name>.md` together with: what was measured, the dataset size, the numbers, the
   verdict per criterion (met / lower than expected / not measurable, and why), and anything that
   limits what the number means. Numbers are measured; anything else is labelled inferred.
7. Tests: `tests/test_calc_hs_<name>.py` checks the functions' behaviour on small cases. The whole suite
   (`python -m pytest -q`) must pass.
8. Commit messages in English, imperative, ending with the two trailer lines the session uses:
   ```
   Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   Claude-Session: https://claude.ai/code/session_01PZqDBnHHb8HjQ8guH2xEkf
   ```
   No model names anywhere else. Push with `git push -u origin claude/calc-hs-<name>`.
9. Report back: branch name, head commit, the benchmark's printed table, each criterion's verdict
   with its number, and anything that went wrong. Do not soften a lower-than-expected result.


## Source of the techniques

All techniques come from hindsightai/hindsight at commit 39803fb (MIT). Constants below were read
from its code (paths under hindsight-api-slim/hindsight_api/engine/). Re-implement them from this
description; do not copy its code and do not install its packages. Its LLM and neural parts
(fact extraction, embeddings, cross-encoder, consolidation verdicts, reflect) are out of scope:
every branch here is LLM-free and model-free.

Existing measured results these experiments respond to (from the earlier calc branches):
- calc-bm25: Kiwi+BM25 equals the 2-gram baseline on this data (overall MRR 0.6133 vs 0.6131).
- calc-ppr: multihop R@3 0.000 -> 0.700 over BM25, but distractor MRR -0.050 and R@1 multihop 0.
- calc-memory-score: min-max sum of recency+importance+relevance lowered shared-query MRR
  0.6133 -> 0.3371 and score_cases top-1 0.333 -> 0.222.

## Branch hs-fusion (base: origin/claude/calc-ppr)

Technique: reciprocal rank fusion, score(d) = sum over arms of 1/(60 + rank_arm(d)), rank from 1,
equal weights, arms = BM25 (brain/calc/bm25.py) and PPR (brain/calc/ppr.py) as they are on that
branch. A document missing from an arm contributes nothing for that arm. Ties broken by episode id.
Plus hindsight's token-budget trim: keep results in rank order until a token budget is reached
(count tokens as Kiwi tokens); report how many results fit a 200-token budget, no criterion.
Data: the shared bench/data/episodes.json and queries.json already on the base; no new data
(the first commit is only the criteria file).
Baselines: BM25 alone and PPR alone.
Criteria:
1. multihop R@3 of fusion >= 0.6 (keeps most of PPR's +0.7).
2. every non-multihop category: fusion MRR >= BM25 MRR - 0.02 (PPR lost 0.05 on distractor).
3. median cost per query < 50 ms (both arms included).
Expected weak spot: multihop R@1 stays 0 (the intermediate still wins both arms' top).

## Branch hs-rerank (base: origin/claude/calc-memory-score)

Technique: hindsight's multiplicative combination instead of the min-max sum.
final = rel * (1 + 0.2*(recency - 0.5)) * (1 + 0.1*(evidence - 0.5)),
rel = BM25 score of the episode for the query scaled to [0,1] by dividing by the query's top score
(rel = 0 when the top score is 0),
recency = max(0.1, 1 - (now_run - last_retrieved_run)/100) (hindsight uses days/365; runs/100 is the
design mapping to this dataset), evidence = 1.0 if the episode is important (the importance label
already defined on the base branch) else 0.5 (design mapping of proof_norm).
Data: the base's episodes/queries and score_cases.json; no new data.
Baselines: relevance only, and the base branch's min-max sum.
Criteria:
1. shared queries: overall MRR >= relevance-only MRR - 0.05.
2. score_cases: top-1 >= relevance-only + 0.2.
3. score_cases: top-1 >= the min-max sum's top-1 (0.222).
Expected weak spot (stated in advance): a factor of at most about +-10% rarely overturns a
relevance gap, so criterion 2 is expected to be hard; recency- and importance-decided cases are
where it should fail.

## Branch hs-temporal (base: origin/claude/calc-bm25)

Technique: hindsight's temporal arm.
- Window parsing by rules from Korean query text, in runs (the model's unit of time): at least
  "실행 N", "실행 N~M" / "N번째부터 M번째 실행", "최근 K번", "지난 실행" / "직전 실행", "처음 K번".
  No window parsed -> the arm returns nothing.
- Proximity: 1.0 if the episode's run is inside the window, else
  1 - min(distance_outside / (window_length/2), 1) with window_length at least 1;
  an episode with no run: 0.5.
- Entry points: the up-to-10 best-proximity episodes (ties by BM25 score, then id).
- Spreading over links: temporal links between episodes whose runs differ by <= 2, weight
  max(0.3, 1 - diff/3); causal links given in the data (caused_by), weight 1.0, boost 2.0.
  propagated = parent * weight * boost * 0.7; node score = max(own proximity, propagated);
  a node joins the frontier only if > 0.2; at most 5 iterations; top 10 links per node.
- The arm's ranking is fused with BM25 by RRF k = 60.
New data (first commit): bench/data/timeline.json, at least 40 Korean episodes, each with a run
number (some with none) and optional caused_by ids; queries in categories:
  temporal (window only decides, >= 10), causal (asks for what led to an event inside a window,
  target outside the window but linked by caused_by, >= 8), plain (no time words, >= 10),
  parse (>= 20 expressions with the expected window, including >= 4 that must parse to no window).
Baselines: BM25 alone; and the arm with proximity only (no spreading) for criterion 3.
Criteria:
1. window parsing accuracy >= 0.9 on the parse set.
2. temporal: fused R@3 >= BM25 R@3 + 0.3.
3. causal: fused R@3 >= BM25 R@3 + 0.2 and >= proximity-only fused R@3 + 0.1.
4. plain: fused MRR >= BM25 MRR - 0.02.
Expected weak spot: time expressions outside the rule set (e.g. "그저께", "얼마 전") parse to nothing.

## Branch hs-entity (base: origin/claude/calc-bm25)

Technique: hindsight's entity link expansion, with BM25 hits as seeds instead of embeddings.
- Entities of an episode: Kiwi nouns tagged NNP, SL (Latin), SN+unit or identifiers matched by
  r"[A-Za-z_][A-Za-z0-9_.:/-]*\d*" of length >= 3, plus NNG nouns that occur in <= 3 episodes.
- Seeds: BM25 top 3 for the query.
- One hop: each non-seed episode scores tanh(0.5 * number of distinct entities shared with any
  seed); final list = seeds in BM25 order, then expanded episodes by score (ties by id).
- Cap 200 episodes per entity.
Data: the shared episodes/queries on the base; no new data.
Baselines: BM25 alone; PPR from the calc-ppr branch (read its numbers from docs/bench/ppr.md on
origin/claude/calc-ppr: multihop R@3 0.700, median 9.18 ms; do not merge that branch).
Criteria:
1. multihop R@3 >= BM25 R@3 + 0.2.
2. multihop R@3 >= PPR's 0.700 - 0.1.
3. every non-multihop category MRR >= BM25 MRR - 0.02.
4. median cost per query <= half of PPR's (<= 4.6 ms).
Expected weak spot: if the shared entity is a common noun (NNG in > 3 episodes) the link is not made.

## Branch hs-observation (base: origin/claude/brain-roles)

Technique: hindsight's consolidation of facts into observations with proof_count, but rule-based
on structured facts (the model's records are already structured, so no extraction step).
A fact = (subject, attribute, value, run, ended: bool). Rule:
- key = (subject, attribute). No observation for the key -> create one (proof_count 1).
- same value -> "repeats": add the fact as evidence, proof_count = number of distinct supporting
  facts.
- different value -> "changes": the observation takes the value of the fact with the later run
  (hindsight compares mentioned_at); history keeps every past value with its run range.
- ended = true -> "ends": the observation is marked ended at that run (keeps its value).
- time bounds widen: earliest run, latest run.
Facts may arrive out of run order; the result must not depend on arrival order.
Query "current value of (subject, attribute)" answered from observations.
New data (first commit): bench/data/facts.json generated by a deterministic script with seed,
>= 300 facts over >= 40 keys, Korean subject/attribute/value strings, with repeats, changes,
ends, and a shuffled-arrival copy; the expected final observation per key and the expected
effect per fact written by the generator from the true run order.
Also a text set: the shared episodes' near-duplicate pairs (e51-e60 in episodes.json on
origin/claude/calc-bm25; copy that file into bench/data/ in the first commit) for a text
dedup test: two episodes are "repeats" if character-2-gram Jaccard >= 0.6 (design threshold
standing in for hindsight's cosine 0.97 plus an LLM verdict).
Baseline: answer "current value" by taking the raw fact whose text best matches the key by
2-gram Jaccard (ties by arrival order: first one), and count raw facts as stored items.
Criteria:
1. per-fact effect (create/repeats/changes/ends) accuracy >= 0.95, in run order.
2. current-value accuracy >= baseline + 0.3, and >= 0.95, on the shuffled arrival.
3. stored items: observations <= 30% of raw facts.
4. text dedup on the near-duplicate pairs: precision >= 0.9 and recall >= 0.8 over all pairs of
   the 60 episodes.
Stated in advance: criteria 1-3 test a rule on structured data and are close to true by
construction; criterion 4 is the part that tests anything hard.

## Branch hs-resolve (base: origin/claude/brain-roles)

Technique: hindsight's entity resolution score for deciding that two mentions name one entity.
score = 0.5 * difflib.SequenceMatcher ratio (lower-cased) + 0.3 * co-occurrence overlap
+ 0.2 * max(0, 1 - run_gap/7); co-occurrence overlap = weighted Jaccard of the two mentions'
co-mentioned entities, each co-mentioned entity weighted 1/sqrt(its degree). Pre-filter: character
3-gram Jaccard >= 0.3 (else no merge). Merge if round(score, 6) >= 0.6.
Data (first commit): bench/data/mentions.json, hand-written, >= 80 mentions in Korean and
English for >= 25 entities, each mention with its run, its co-mentioned entities and its true
entity id. Include: case/spacing variants ("PostgreSQL"/"postgresql"), abbreviations
("Amg"/"amygdala"), Korean-English pairs ("편도체"/"amygdala"), and distinct entities with
similar names ("LA" lateral amygdala vs "LA" the city, "TH" vs "TH2"). Region names may be taken
from brain/data in this repository.
Baseline: merge only when lower-cased strings with spaces removed are equal.
Criteria (pairwise over all mention pairs):
1. F1 >= baseline F1 + 0.3.
2. precision >= 0.9.
3. Predicted weakness: recall on cross-script pairs (Korean vs Latin) < 0.5.
