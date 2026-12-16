# Combination experiment: one memory-recall function built from the tested techniques (fixed before implementation)

Goal (the human's words, summarised): pick one technique per field and chain them into one function;
test it on several difficulty ranges (easy -> general -> complex) to see where it is strong; where a
weakness can be fixed by changing one part of a technique, change it and retest, and undo the change
if any range gets worse; then test on the full range, first the single chained function, then a version
that routes each query to the combination that was best for its range; consider every combination and
show the ten best.

## The function

"Memory recall": given a store of Korean memory episodes (each with a run number = day, a text, and an
`important` flag) and a query (text plus the current run `now`), return the id of the episode that
answers it, or abstain when nothing in the store answers it.

It is a chain of six slots. One option per slot makes one combination.

| slot | field | options (source branch) |
|---|---|---|
| S1 | consolidation (dedup at ingest) | none / exact hash (calc-om-dedup normalize+text_hash) / token Jaccard (calc-om-dedup decide) / Kiwi similarity with contrast veto (calc-nx-contrast decide) / MinHash (calc-minhash, threshold 0.5) |
| S2 | lexical retrieval | char-bigram Jaccard (calc-bm25 baseline) / BM25 over Kiwi morphemes (calc-bm25) |
| S3 | graph expansion arm | none / personalized PageRank (calc-ppr episode_scores) / entity spreading (calc-hs-entity entity_rank) |
| S4 | time arm | none / temporal arm with time-expression parsing (calc-hs-temporal parse_window + temporal_arm) |
| S5 | fusion (only when S3 or S4 adds an arm; otherwise the S2 ranking is used) | RRF k=60 (calc-hs-fusion) / RRF k=1 (graphiti, calc-om-hybrid rrf0) / additive normalised scores (mem0, calc-om-hybrid; with three arms, the same normalisation summed over all arms: design) |
| S6a | re-scoring | none / memory-score (calc-memory-score) / hindsight rerank (calc-hs-rerank) / agent-memory recency (calc-om-recency) / ACT-R base level (calc-actr, one use at the episode's run: design) |
| S6b | answer decision | always answer the top / fixed threshold on the top score / conformal threshold (calc-ex-conformal idea) |

Number of combinations: 5 x 2 x 16 (arm sets with their fusion options: 1 + 5 x 3) x 5 x 3 = 2400.

Dedup semantics (design): merged episodes form a group; the group is represented by its newest member;
the group's score is its best member's score; returning the group counts as returning every member.

Answer decision (design): thresholds are fitted on the dev split only. Fixed threshold: the value of
the top score (after S6a) that maximises dev accuracy. Conformal: the top scores of dev no-answer
queries form the calibration set; abstain unless the top score's conformal p-value against them is
<= 0.1.

Techniques left out, and why: versioning stores (calc-om-bitemporal, calc-nx-cardinality) work on
extracted triples, not text, and there is no LLM-free extractor in the repo; schedulers, caches, bandits,
change detection, replay, QD, causal and incremental computation do not decide which episode answers a
query. Their absence is a scope choice, stated in the result.

## Data (written before any implementation, by a separate worker who does not read the technique code)

`bench/data/combo/` from a deterministic generator (seed stored), Korean text:
- store: 240 episodes over runs 1..120. Fields: id, run, text, important (bool), and hidden labels
  (topic, entities, version group, duplicate group) used only for gold answers, never by the function.
- queries: 3 tiers x (40 dev + 40 test) = 240. Fields: id, tier, kinds, split, text, now, gold (set of
  episode ids; empty = no answer). About 10% of each tier's queries have no answer but share some
  words with the store.
- T1 easy: kind `exact`. The query shares >= 2 content words, in identical surface form, with exactly
  one gold episode, and no other episode shares more than one of them.
- T2 general: kinds `morph` (same words, different particles/endings), `distractor` (>= 2 other episodes
  share some query words; gold shares the most), `duplicate` (gold has near-duplicate rewrites in the
  store; any member counts), `recent` (several episodes of a recurring situation; gold = the latest
  before `now`).
- T3 complex: kinds `multihop` (gold shares no content word with the query; a bridge episode shares an
  entity with both), `temporal` (an explicit natural time expression such as 어제, 지난주, 3일 전,
  3월에; gold is the matching episode in that window among similar ones), `update` (a fact changed over
  time; gold = the latest version as of `now`), `paraphrase` (synonyms; at most one shared content
  word), `combined` (two of these at once).
- Each kind has at least 6 queries in each split of its tier.

## Metrics

Per query: correct if the function returns an episode in gold, or abstains when gold is empty.
- accuracy@1 (primary), per tier and full range (all three tiers pooled).
- for answerable queries also R@3 and MRR (abstention ignored).
- median time per query (machine-dependent).

## Procedure

1. Initial chain (step 1), picked from the earlier rounds' results before seeing this data:
   S1 contrast veto, S2 BM25, S3 PPR, S4 temporal arm, S5 additive (mem0), S6a agent-memory recency,
   S6b conformal. Test it on each tier separately (dev and test).
2. Ranges (step 2): report accuracy@1, R@3, MRR per tier and per kind for the initial chain, and for every
   one of the 2400 combinations per tier on dev.
3. Repair (step 3): for a weakness seen on dev, change ONE part of ONE technique (a constant, a rule,
   or one small function), as a new variant beside the original (originals stay untouched). Rerun all
   2400 combinations that use that technique on every tier, dev split. Keep the variant only if, for
   the initial chain AND for the best dev combination of each tier, no tier's dev accuracy@1 drops (even
   by one query) and at least one rises; otherwise revert it (delete the variant, keep its record). At
   most 8 attempts. Every attempt is logged with before/after numbers per tier, kept or reverted.
   Kept variants become extra options of their slot.
4. Full range (step 4):
   a. the initial chain (with kept variants if they apply) on the full range, dev and test.
   b. routed: from dev per-tier results, take the top 5 combinations of each tier; a router assigns each
      query a tier and sends it to that tier's combination. The router is rule-based on query and store
      features only (never on the tier label), fitted on dev. Every choice of one combination per tier
      is a routed candidate (5 x 5 x 5 = 125). Report the router's tier accuracy on test, and an oracle
      router (true tier) as a ceiling that is not a candidate.
   c. candidates = all single combinations (2400 + those with kept variants) + the 125 routed ones.
      Rank by dev full-range accuracy@1; ties by dev MRR, then fewer active components, then speed.
      Show the top 10 with dev AND test numbers per tier and full range. Selection uses dev only; test
      numbers are reported for the selected ones, never used to choose.

## Pre-registered checks (reported, not fixed)

1. The plain baseline chain (S1 none, S2 bigram, no arms, S6a none, S6b always) has T1 dev accuracy@1
   >= 0.8 (T1 is really easy).
2. The same baseline's dev accuracy@1 falls from T1 to T2 to T3 (the tiers are ordered by difficulty).
3. The top-10 combinations' test full-range accuracy is within 0.05 of their dev accuracy on average
   (selection did not overfit dev). If not, say so.

## Rules

Branch `claude/calc-combo` from `origin/claude/brain-roles`. First commit: this file as
`docs/bench/combo_criteria.md` plus the data and its generator, nothing else; do not edit them afterwards
(report mislabelled items, do not fix them). Technique modules are copied unchanged from their branches
into `brain/calc/` (reconcile identical shared files; if two branches' versions of a shared file differ,
keep both under distinct names and say so). Pure functions, no file IO in `brain/calc/`, deterministic.
Nothing wired into `brain/run.py`, the CLI or role files; existing files unchanged. Benchmark
`bench/combo.py`; results `docs/bench/combo.md` (exact printed output, the repair log, the top 10, limits).
Tests `tests/test_calc_combo.py`; the full suite must pass. numpy, kiwipiepy, datasketch are installed.
Commit trailers:
```
Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01PZqDBnHHb8HjQ8guH2xEkf
```
No model names elsewhere. Push with `git push -u origin claude/calc-combo`.
