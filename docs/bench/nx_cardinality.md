# calc-nx-cardinality: ontology cardinality (SHACL sh:maxCount 1) on the bi-temporal store

## What was measured

`bench/data/schema.ttl` (first commit 7ef2444, before any code) declares the 10 relation names of
the base's `bench/data/edges.json` as RDF properties with a Korean rdfs:label and a one-line
reason, and a SHACL node shape on ex:Person with `sh:maxCount 1` on 7 relations (거주 도시, 담당
고객사, 담당 서버, 사용 노트북, 소속 팀, 직책, 출근 사무실) and no maxCount on 3 (보유 자격증, 사용 언어,
참여 프로젝트).

`brain/calc/nx_cardinality.py` parses that schema (rdflib), applies the base's invalidation rule
(`om_bitemporal.add_edge`, unchanged) only to relations with maxCount 1, and for the other
relations appends the edge without invalidating anything (exact duplicates still skipped). As-of
queries use the base's `as_of`. `snapshot_graph` exports the as-of-t view of a store as RDF (one
ex:Person node per subject, one triple per valid object, objects as literals); `validate` runs
pySHACL 0.40.2 (rdflib 7.6.0, inference none) against the schema.

Baselines, re-run on the same stream: the base rule on every relation (no schema), and the base's
append-only store (latest valid_at <= t).

Data: the base's edges.json unchanged: 302 arriving edges (288 distinct), 48 keys, 144 as-of
queries (114 on single-valued keys, 30 on multi-valued keys). Accuracy = exact match of the
returned object set.

Criterion 3 is measured on one snapshot per query: the queried (subject, relation) key's as-of-t
view of the cardinality store. As a secondary check the whole store is exported at each of the 101
distinct query times and the SHACL verdict is compared with a direct count of single-valued keys
holding >= 2 objects.

## Output of `python bench/nx_cardinality.py`

```
dataset: 302 arriving edges, 48 keys, 144 as-of queries; schema: 7 single-valued, 3 multi-valued relations (10/10 agree with the generator's labels)
cardinality store: 288 edges, 201 expired; base store: 288 edges, 240 expired

| query group | n | cardinality | base rule | append-only |
|---|---|---|---|---|
| single | 114 | 0.939 | 0.939 | 1.000 |
| single, key with late arrival | 99 | 0.929 | 0.929 | 1.000 |
| single, key all in order | 15 | 1.000 | 1.000 | 1.000 |
| multi | 30 | 1.000 | 0.333 | 0.333 |

SHACL on per-query snapshots of the cardinality store:
  snapshots with >= 2 objects on a single-valued key: 7, flagged 7
  correct snapshots: 137, flagged 0
  other wrong snapshots (not >= 2 on a single key): 0, flagged 0
SHACL on whole-store snapshots at 101 distinct query times: 67 contain a single-valued key with >= 2 objects, 67 flagged, 101/101 agree

cardinality misses:
  [single] 권민재 / 사용 노트북 @ 163: expected ['그램'], got ['그램', '맥북 에어'], SHACL violation
  [single] 권민재 / 사용 노트북 @ 132: expected ['맥북 에어'], got ['갤럭시북', '맥북 에어', '맥북 프로'], SHACL violation
  [single] 신예린 / 담당 고객사 @ 24: expected ['누리텔레콤'], got ['누리텔레콤', '새벽물류'], SHACL violation
  [single] 윤재원 / 소속 팀 @ 113: expected ['검색팀'], got ['검색팀', '추천팀'], SHACL violation
  [single] 정하늘 / 직책 @ 35: expected ['수석'], got ['수석', '주임'], SHACL violation
  [single] 조수아 / 소속 팀 @ 127: expected ['보안팀'], got ['보안팀', '플랫폼팀'], SHACL violation
  [single] 한지민 / 직책 @ 105: expected ['팀장'], got ['수석', '팀장'], SHACL violation

| criterion | target | measured | verdict |
|---|---|---|---|
| 1. multi-valued as-of accuracy | >= 0.9 (base 0.333) | 1.000 | met |
| 2. single-valued as-of accuracy | >= base 0.939 (re-run 0.939) | 0.939 | met |
| 3. SHACL flags every >=2-object single snapshot, no correct one | 7/7 flagged, 0/137 | 7/7 flagged, 0/137 | met |
```

## Verdict per criterion

1. Multi-valued as-of accuracy 1.000 (30/30), target >= 0.9, base 0.333. **Met.** Without
   invalidation every object added up to t is returned; in this dataset multi-valued objects only
   accumulate (no fact ends), so "everything so far" is the truth by construction.
2. Single-valued as-of accuracy 0.939 (107/114), equal to the re-run base rule (107/114, the same
   7 queries). Target: not lower than the base. **Met** (a tie, as predicted). The schema does not
   touch the late-arrival flaw: single-valued relations still go through the same rule.
3. pySHACL flags 7/7 per-query snapshots in which the store returns two or more objects for a
   single-valued key (exactly the base's 7 misses) and 0/137 correct snapshots. **Met.** There
   are no other wrong snapshots (0), so every miss in this run is a detected one. Whole-store
   snapshots: 67 of 101 query times contain at least one single-valued key with >= 2 objects, and
   SHACL flags exactly those 67 (101/101 agree).

## Limits

- The schema was written by meaning, but not blind: the base's report (read before writing it)
  names the multi-valued relations (사용 언어, 참여 프로젝트, 보유 자격증), and its miss list shows 담당
  고객사 as single. 담당 고객사 and 담당 서버 are ambiguous by meaning (a person can hold several
  clients or servers); they were read as handover assignments and declared single. The benchmark
  compares the schema with the generator's labels only after the fact: 10/10 agree. Inferred: on
  real data with a wrong cardinality guess, a multi relation marked single falls back to the
  base's 0.333-style loss, and a single relation marked multi returns every past object.
- Criterion 1's 1.000 relies on multi-valued facts never ending in this dataset. With removals
  (a project left, a language dropped) and no retraction events, plain append would over-answer.
- Criterion 3 shows SHACL detects the inconsistency; it does not repair it. Which of the two
  objects is wrong is not something maxCount can say.
- The whole-store number (67 of 101 time points inconsistent) shows the late-arrival flaw is
  widespread in the store even though only 7 of 144 queries hit it.
- pySHACL is imported inside `validate` so the rest of the module and the existing code do not
  need it; it is not added to any requirements file (existing files unchanged).
