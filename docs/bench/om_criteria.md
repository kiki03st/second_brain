# Open-source memory experiments (second round): expected effects and pass criteria (fixed before implementation)

Goal (the human's words): "다른 오픈소스 기억 기술도 찾아서 같은 방식으로 실험해줘" (same method as the hindsight round: one branch per mechanism, criteria fixed first, LLM-free).
Each technique gets its own branch, a pure implementation, a benchmark with a fixed dataset, and a
verdict: did it reach the expected effect below, or come in lower?

## Rules for every branch

1. Branch from `claude/brain-roles` (or from the branch named under "base"). Name: `claude/calc-om-<name>`.
2. First commit on the branch: this file, copied to `docs/bench/om_criteria.md`, plus the benchmark
   dataset(s) under `bench/data/`. Nothing else. This proves the criteria and data came before the
   code. Do not edit them afterwards. If a dataset item turns out to be mislabelled, leave it, and
   report it in the result file.
3. Datasets are written by hand (or by a deterministic generator script committed in the same first
   commit), in Korean where the item is text, and MUST include the cases where the technique is
   expected to fail or not help (listed per branch). Never tune a dataset to the implementation.
4. Implementation: pure functions in `brain/calc/om_<name>.py` (no file IO, no global state, no clock,
   deterministic: any randomness takes an explicit seed). Standard library plus only the packages
   named for that branch (`kiwipiepy`, `rdflib`, `datasketch` are installed). Do not wire anything into
   `brain/run.py`, the CLI or the role files: this is an experiment, kept off the existing path, so
   every existing test and command output stays byte-identical.
5. Baseline: each branch also implements the baseline named for it, in the same module or
   `brain/calc/baseline.py`, and the benchmark runs both on the same data.
6. Benchmark: `bench/om_<name>.py`, runnable as `python bench/om_<name>.py` from the repo root, prints a
   table of numbers and the verdict per criterion. Its exact output is saved to
   `docs/bench/om_<name>.md` together with: what was measured, the dataset size, the numbers, the
   verdict per criterion (met / lower than expected / not measurable, and why), and anything that
   limits what the number means. Numbers are measured; anything else is labelled inferred.
7. Tests: `tests/test_calc_om_<name>.py` checks the functions' behaviour on small cases. The whole suite
   (`python -m pytest -q`) must pass.
8. Commit messages in English, imperative, ending with the two trailer lines the session uses:
   ```
   Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   Claude-Session: https://claude.ai/code/session_01PZqDBnHHb8HjQ8guH2xEkf
   ```
   No model names anywhere else. Push with `git push -u origin claude/calc-om-<name>`.
9. Report back: branch name, head commit, the benchmark's printed table, each criterion's verdict
   with its number, and anything that went wrong. Do not soften a lower-than-expected result.



## Sources and scope

Mechanisms come from these repositories, read at the commits shown (all checked out read-only):
getzep/graphiti 7a8efd5 (Apache-2.0), BAI-LAB/MemoryOS 587ed77 (Apache-2.0), MemTensor/MemOS 3a16e5f
(Apache-2.0), tigerless-labs/agent-memory 2648ba0 (MIT), Dataojitori/nocturne_memory 6a1f11c (MIT),
mem0ai/mem0 0cb85ae (Apache-2.0). Re-implement from the descriptions below; do not copy their code and do
not install them. Their LLM and embedding steps are out of scope: every branch here is LLM-free and
model-free. Where a constant is in hours or days and this model counts runs, the mapping is marked
"design".

Earlier measured results these respond to:
- calc-hs-fusion: RRF k=60 of BM25+PPR gave multihop R@3 0.500 (PPR alone 0.700), distractor MRR -0.05.
- calc-hs-rerank: hindsight's +-10% multiplicative factors changed no shared-query rank; score_cases
  top-1 0.556 vs relevance-only 0.333, importance cases 0/6.
- calc-hs-observation: a character-2-gram Jaccard >= 0.6 "repeats" rule merged pairs that state
  different facts (staging vs production server, March vs April report).
- calc-actr: working-memory state accuracy 0.800 vs binary baseline 0.514.

## Branch om-hybrid (base: origin/claude/calc-ppr)

Question: was the hindsight fusion failure the fusion constant or the fusion idea?
Methods, all over the base's BM25 and PPR arms, on the shared episodes/queries (no new data):
(a) graphiti RRF: score = sum 1/(rank0 + 1), rank0 counted from 0 (k = 1).
(b) mem0 additive: bm25_n = 1/(1+exp(-s*(raw-m))) with (m, s) by number of query tokens:
    <=3 (5, 0.7), <=6 (7, 0.6), <=9 (9, 0.5), <=15 (10, 0.5), else (12, 0.5);
    ppr_n = PPR score divided by the query's top PPR score; combined = (bm25_n + ppr_n) / 2.
Ties by episode id. An episode with score 0 in an arm is absent from that arm (as in calc-hs-fusion).
Baselines: BM25, PPR, and the k = 60 numbers from calc-hs-fusion (read from its docs/bench/hs_fusion.md).
Criteria, for each of (a) and (b) separately:
1. multihop R@3 >= 0.6.
2. every non-multihop category MRR >= BM25 MRR - 0.02.
Predicted: (a) k = 1 weights top ranks heavily, so ties between the arms' top-2 decide distractors as
before; (b) depends on the sigmoid centre, and m = 5 may squash BM25 for short Korean queries.

## Branch om-bitemporal (base: origin/claude/brain-roles)

Technique (graphiti): each fact is an edge (subject, relation, object) with valid_at, invalid_at,
created_at, expired_at. On adding edge E with candidates C = live edges with the same subject and
relation and a different object (graphiti asks an LLM which edges contradict; this rule replaces it):
- if some c in C has c.valid_at > E.valid_at (E is older news arriving late): E.invalid_at =
  the smallest such c.valid_at, E.expired_at = now;
- for each c in C overlapping E in valid time with c.valid_at < E.valid_at: c.invalid_at = E.valid_at,
  c.expired_at = now.
Exact duplicates (same subject, relation, object, valid_at) are not added again.
Point-in-time query "as of t": valid_at <= t and (invalid_at is None or invalid_at > t).
Time unit: runs (design). "now" = the arrival index.
New data: bench/data/edges.json from a deterministic generator with seed: >= 300 edges, >= 40
(subject, relation) keys, Korean strings, arrivals partly out of valid-time order; >= 8 keys use
multi-valued relations (e.g. "사용 언어", "참여 프로젝트") where several objects are true at once;
>= 100 as-of queries with expected object sets, from the true timeline.
Baselines: (1) overwrite store (one object per key, last arrival wins, no history);
(2) append-only store answering as-of t with the latest valid_at <= t per key.
Criteria:
1. as-of accuracy on single-valued keys >= 0.95 and >= overwrite baseline + 0.4.
2. as-of accuracy on single-valued keys >= append-only baseline (the invalidation must not lose).
3. Predicted weakness: on multi-valued keys the contradiction rule wrongly invalidates; as-of accuracy
   there < 0.7.

## Branch om-heat (base: origin/claude/brain-roles)

Technique (MemoryOS): short-term FIFO of 10 items; overflow moves the oldest item into its mid-term
segment (segment = the item's topic id given in the data; MemoryOS forms segments with embeddings and
an LLM, out of scope). Segment heat H = N_visit + L_interaction + exp(-dt/tau), alpha = beta =
gamma = 1. N_visit += 1 when a request hits the segment; L_interaction = items in the segment;
dt = runs since the segment's last visit, tau = 24 runs (design: hours -> runs). Mid-term holds at most
C segments; on overflow evict the one with the lowest access count (LFU, as MemoryOS does, not lowest
heat), ties by oldest last visit. When the hottest segment has H >= 5, promote it: mark it long-term,
reset N_visit and L_interaction to 0.
New data: bench/data/access.json, deterministic generator with seed: a stream of >= 5000 requests over
>= 200 topics, three phases: stationary Zipf (s = 1.1), a drift phase where the popular set changes,
and a phase with one-off bursts. C = 20.
Baselines: LRU and FIFO caches of 20 segments.
Criteria:
1. stationary phase: hit rate >= LRU + 0.05.
2. drift phase: hit rate >= LRU - 0.05.
3. promotion: of the segments promoted, >= 0.8 belong to the generator's top-20 popular topics of
   their phase.
Predicted weakness: LFU keeps formerly popular segments after drift (criterion 2), and bursts inflate
N_visit (criterion 3).

## Branch om-scheduler (base: origin/claude/calc-actr)

Technique (MemOS working-memory monitor): each item has sorting_score, keywords_score,
recording_count. importance = 0.9*sorting + min(kw*0.05, 5)*0.05 + min(count*0.05, 2)*0.05
(the weight applied twice is how MemOS writes it; copy it). Per run: the run's retrieved list in
order gives sorting_score = N - idx; keywords_score = sum over the run's goal keywords (Kiwi nouns) of
the item text's count of the keyword; items retrieved again get recording_count += 1; of the items
not retrieved this run keep the top 3 by importance with scores reset to (0, 0, 1) and drop the rest;
truncate to capacity 30 by importance. "Active" = in the monitor.
Data: the base's bench/data/wm_sequences.json and its labels; no new data. Map its per-run uses to
the retrieved list in the order given.
Baselines: the base branch's binary baseline (0.514) and ACT-R (0.800), re-run here.
Criteria:
1. state accuracy >= binary baseline + 0.15.
2. state accuracy >= ACT-R - 0.05.
3. reactivation on cues >= 0.9 (ACT-R got 0.818).
Predicted weakness: sorting carries weight 0.9 and the others at most 0.25 and 0.1, so it behaves like
"last retrieval order"; frequency-decided items may be lost.

## Branch om-recency (base: origin/claude/calc-memory-score)

Technique (agent-memory recall): final = rel * w * recency, rel = BM25 score / query's top score,
recency = max(0.25, 0.5 ** (age / 50)), age = now_run - last_retrieved_run (design: 180 days -> 50
runs), w = 1.5 for important episodes and 1.0 otherwise (design: one sleep with one read gives +0.5).
Data: the base's score_cases.json and shared queries; no new data.
Baselines: relevance only; hindsight multiplicative (numbers from calc-hs-rerank's
docs/bench/hs_rerank.md: score_cases 0.556, shared MRR 0.6133).
Criteria:
1. shared queries MRR >= relevance-only MRR - 0.05.
2. score_cases top-1 >= relevance-only + 0.2.
3. importance cases top-1 >= 0.5 (hindsight got 0/6).
Predicted: a factor range of 0.25..1.5 can overturn relevance gaps, so criterion 3 may pass but
criterion 1 may fail.

## Branch om-dedup (base: origin/claude/calc-bm25)

Technique (agent-memory manage + mem0): exact duplicate = same normalized text (strip, lower-case,
collapse spaces; mem0 uses md5 of this). Merge proposal = Jaccard over Kiwi content tokens (NNG, NNP,
VV, VA, SL, SN; agent-memory's ascii tokenizer drops Hangul, so Kiwi is the design substitute) >= 0.75;
if one token set is a subset of the other, "supersede" instead of "merge".
New data: bench/data/dupes.json, hand-written Korean, >= 120 sentence pairs: exact duplicates (>= 20),
true paraphrases (>= 30: particle and word-order changes, synonyms), near-but-different (>= 40: one
detail changes the fact, e.g. 스테이징/프로덕션, 3월/4월, 성공/실패, 사용자/주문), and unrelated (>= 30).
Baseline: character-2-gram Jaccard >= 0.6 (the rule from calc-hs-observation).
Criteria:
1. exact duplicates: precision and recall 1.0.
2. near-but-different pairs: false merge rate <= 0.1 (merge or supersede counts as a false merge).
3. true paraphrases: recall >= 0.5.
4. the baseline's false merge rate on near-but-different is >= 0.3 (confirms the earlier problem).
Predicted weakness: a one-token change in a long sentence still gives Jaccard >= 0.75 (criterion 2),
and synonyms share no tokens (criterion 3).

## Branch om-resurface (base: origin/claude/brain-roles)

Technique (nocturne_memory): integer priority p (lower = more important). Staleness threshold
T(p) = 3 if p == 0 else int(3.5 * 2**p) runs (design: days -> runs), p capped 0..20. Stale if
runs since last access >= T(p). Each review session draws R = 5 items without replacement from the
stale items with weight w = max(stale_runs, 0.5) * 0.5**p (missing p counts as 2), seeded; a drawn
item's last access becomes now. Also versioning: an edit adds a new version and marks the old one
deprecated with migrated_to = new id; rollback reactivates a target version and deprecates the current
one; deleting a version relinks migrated_to across it.
New data: bench/data/items.json, deterministic generator with seed: >= 300 items with priorities 0..5,
initial last-access runs; a 200-run simulation, one session per run; an edit/rollback/delete script of
>= 100 operations with the expected active version after each.
Baseline: uniform random draw of 5 from all items each run (same seed stream).
Criteria:
1. mean runs from becoming stale to being reviewed, priority 0-1 items: <= 0.5 x baseline's mean runs
   between reviews for those items.
2. coverage: >= 0.9 of all items reviewed at least once in 200 runs.
3. versioning: active version correct after every operation (1.0).
Predicted weakness: priority >= 4 items have T >= 56 and weight <= 1/16, so few are ever drawn
(criterion 2).
