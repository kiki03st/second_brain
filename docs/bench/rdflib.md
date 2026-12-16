# calc-rdflib: SPARQL over an RDF export vs plain Python

Criteria: `docs/bench/criteria.md`, section calc-rdflib (fixed before the code).

## What was measured

- Technique (`brain/calc/rdflib.py`): `export(brain, records)` builds an rdflib graph of the regions
  (with `partOf`), sources, connections (one node each, with ends, evidence, directed flag and source,
  plus region-to-region edges, see below), networks and memberships, every run's record (relay status,
  each role's result, its steps, and the regions it visited with an order index and the connection used),
  and the threat memory after the last run. `answer(graph, qid)` runs that question's SPARQL query.
- Baseline (`brain/calc/baseline.py`): the same 11 questions answered by plain Python functions over
  the loaded `Brain` and the records. `replay` produces the records by running
  `bench/data/runs.json` through the existing `brain.run.process` and `threat_learning.learn`,
  starting from the hand-written memory `bench/data/memory.json`. Nothing in the existing code changed.
- Dataset: 11 questions (`bench/data/questions.json`), 11 runs, 3 starting memory traces;
  the structure has 722 regions and 854 connections; the graph has 11,240 triples.
- Correctness: SPARQL answer == Python answer, per question.
- Ease: non-blank lines of each SPARQL query vs non-blank lines of each Python answer function body
  (def line and docstring left out). For `shortest_hops` the SPARQL side is the ASK template plus
  its Python driver loop (13 lines would be the pure-Python BFS).
- Cost: `export` + one query (`threat_ibn`), timed in-process (median of 20) and in a fresh
  process (max of 5, which includes the first-query parser warm-up). `import rdflib` timed separately
  in a fresh process; installed size from the packages' RECORD files.

## Output of `python bench/rdflib.py`

```
dataset: 11 questions, 11 runs, 3 memory traces at start, 722 regions, 854 connections, graph 11240 triples

question               equal sparql_lines python_lines sparql_ms python_ms
threat_ibn               yes            4            8      61.6       0.0
amg_connected            yes            4            2       4.6       0.4
cue_under_cx             yes            4            2       7.6       0.0
count_by_source          yes            4            1      33.7       0.1
textbook_reach           yes            4            8       1.6       0.0
failed_roles             yes            3            1       4.0       0.0
th_isolated_children     yes            4            2       3.5       0.2
first_extinction         yes            4            6       4.3       0.0
auditory_sections        yes            3            1       2.0       0.0
language_walk_order      yes            4            7       5.2       0.0
shortest_hops            yes            5           13     551.8       0.4
total                  11/11           43           51

shared code outside the answers: sparql side (PREFIXES, export, _run, answer, query) 90 lines; python side (results, ancestors, connected) 7 lines
totals with shared code: sparql 133, python 58

build graph, median of 20:                             71.1 ms
build + one query (threat_ibn), warm, median of 20:     80.8 ms
build + first query in a fresh process, max of 5:     147.9 ms
import rdflib + sparql in a fresh process, median of 5:    109.0 ms
added dependency size (rdflib 7.6.0 + pyparsing 3.1.1): 2.4 MB installed

sparql shorter than python on 5 of 11 questions

criterion                              number                             verdict
1 correctness: sparql == python        11/11 equal                        met
2 ease: sparql lines < python lines    43 vs 51                           met
3 cost: build + one query < 2 s        0.148 s cold, 0.257 s with import  met
```

## Verdicts

1. Correctness, SPARQL answers equal the Python answers on every question: **met** (11/11).
   Limit: one question needed the export changed before it could be right. The first
   `textbook_reach` query, `r:ctx-A1 (^ex:a/ex:b)+ ?r`, walked through connection nodes and
   could not filter them by evidence or direction inside the property path; it silently returned
   62 regions where the answer is 1 (`LA`). The fix was an extra per-evidence directed edge
   `<urn:brain:to:EVIDENCE>` between regions in the export. `shortest_hops` is equal only through
   a Python loop of ASK queries of length 1, 2, ...: SPARQL 1.1 cannot return a path length
   (predicted in questions.json as the failing case). So 9 of 11 questions are answered by one plain
   query on the first export; all 11 are equal after those two adjustments.
2. Ease, total SPARQL lines lower than total Python lines: **met**, 43 vs 51 (measured).
   Limits: SPARQL is shorter on only 5 of 11 questions; the margin comes mostly from
   `shortest_hops` (5 vs 13), `threat_ibn` (4 vs 8) and `textbook_reach` (4 vs 8). On the
   lookup and aggregation questions Python is shorter (1-2 lines vs 3-4). Counting shared code, the
   SPARQL side needs 90 lines of export, prefixes and runner against 7 lines of Python helpers, so
   with shared code it is 133 vs 58: for 11 questions the export does not pay for itself. Line
   counts depend on formatting style (both sides written in the repo's style, one clause per line).
3. Cost, building the graph plus one query under 2 s: **met**. Fresh process 0.148 s (max of 5),
   0.257 s adding the rdflib import (about 0.11 s); warm about 0.08 s. Added dependency: rdflib 7.6.0
   plus pyparsing 3.1.1, 2.4 MB installed (RECORD files; the rdflib folder with bytecode caches is
   about 3.8 MB on disk). Limit: per query SPARQL is 10-1000x slower than the Python answer
   (e.g. `shortest_hops` about 0.55 s vs 0.4 ms, `threat_ibn` about 60 ms vs under 0.1 ms); the
   criterion only bounds one query. The brain load (TOML parse, shared by both sides) is not timed.
   Timings vary between runs by tens of ms.

## Other limits

- The records come from one scripted replay; only one real cue (human_text at ctx-A1) can be
  learned by the model, so the memory questions rest partly on the hand-written sample traces
  (the VPL trace cannot arise from a run).
- Answers are only compared with each other, not with hand-written expected values: a question that
  both sides get wrong the same way would not show.
- Lines are a proxy for ease; reading SPARQL requires knowing the export's vocabulary, which lives in
  `export`.
