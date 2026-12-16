# ex-incr result: incremental 3-hop reach over the structure graph

Branch `claude/calc-ex-incr`, base `origin/claude/brain-roles`. Criteria: `docs/bench/ex_criteria.md`
(section "Branch ex-incr"), committed with the data before the code.

## What was measured

- Structure: `brain.load.load()` at the base, 722 regions and 854 connections (55 directed, 799
  undirected). Directed connections give one edge, undirected ones both directions.
- Changes: `bench/data/incr_changes.json` (seed 20261216, generator `bench/data/gen_incr_changes.py`):
  200 ordinary changes (100 removals, 100 additions, seeded interleaving) then 20 hub changes at the
  5 highest-degree regions (ctx-PoI2 16, TH 15, ctx-A4 15, ctx-MBelt 15, ctx-PGp 15), 10 additions and
  10 removals.
- Computation: reach_3(v) for every region, the regions reachable within 3 hops.
- Method: `brain/calc/ex_incr.py` `IncrementalReach`. Baseline: `full_reach` over all regions after
  each change.
- Time per change: each of the 220 changes timed in each of 5 runs of the whole sequence; the
  per-change median over the 5 runs, then the median over the change group. Both methods are timed
  in the same pass, alternating per change. Peak memory: tracemalloc over building plus all 220
  changes, each method on its own.
- Equality: after each change of the first run, the engine's 722 reach sets against the baseline's
  (exact `==` on the whole dict). The baseline's final result is also checked against an independent
  BFS per region.

## Design choices where the criteria left details open

- reach_k(v) includes v itself (reach_0(v) = {v}); edges follow the data's direction.
- The graph is a multiset of connection rows (a, b, directed). Removing a row removes one
  occurrence; an edge exists while any row gives it (one pair in the base has two rows).
- Additions: a uniformly drawn pair of distinct regions with no connection either way, directed with
  the base share 55/854. Hub changes alternate add/remove per round, round-robin over the 5 hubs;
  degree is counted on the base rows.
- The engine is Adapton-style but eager: dirtiness spreads along recorded reads, and cleaning
  recomputes a dirty node only when its own input (out-edges) changed or a node it read actually
  changed value (cutoff by equality). Since every region's result is demanded after every change,
  there is no lazy demand phase. Memoised nodes are (region, k) for k = 1..3.
- Both methods share the same graph update (`Graph.apply`) inside the timed region; the baseline is
  the same level-by-level recurrence without bookkeeping.
- Garbage collection left on for both.

## Output of `python bench/ex_incr.py`

```
# ex-incr: 722 regions, 854 connections, 220 changes, hops=3, runs=5
# python 3.13.18 on x86_64; times are machine-dependent

| changes | n | engine median us | full median us | ratio full/engine | engine recomputed nodes (mean) | changed nodes (mean) | dirty nodes (mean) |
|---|---|---|---|---|---|---|---|
| ordinary | 200 | 392.1 | 2907.2 | 7.4 | 28.8 | 17.8 | 37.8 |
| hub | 20 | 686.8 | 3012.6 | 4.4 | 50.6 | 37.1 | 59.3 |

full recomputation computes 2166 nodes per change
max engine recomputed nodes in one change: ordinary 78, hub 101
peak memory (tracemalloc, build + all 220 changes): engine 3.04 MB, full 1.68 MB
full recomputation equals BFS after the last change: True

| criterion | measured | verdict |
|---|---|---|
| 1. identical after every change | 220/220 | met |
| 2. ordinary median <= full / 5 | 392.1 us vs 581.4 us (full/engine 7.4x) | met |
| 3. hub median <= 1.5 x full | 686.8 us vs 4518.9 us (engine/full 0.228) | met |
```

## Verdicts

1. Identical results after all 220 changes: 220/220. **Met.**
2. Ordinary changes, median time per change: engine 392.1 us, full recomputation 2907.2 us, a 7.4x
   speed-up against the required 5x. **Met.** Across three runs on this machine the ratio was
   7.2x to 7.8x.
3. Hub changes, median time per change: engine 686.8 us = 0.23 x full recomputation (bound 1.5 x).
   **Met.** The predicted weakness did not appear at this size: a hub change recomputed 50.6 nodes
   on average (at most 101) out of the 2166 that full recomputation computes.

Memory: the engine's peak is 3.04 MB against 1.68 MB for full recomputation (1.8x), from storing all
three levels and the read/reader records. Measured.

## What limits these numbers

- Timing is machine-dependent (one 4-core x86_64 container, Python 3.13) and varies by about 10%
  between runs; the verdicts held in every run tried.
- The speed-up is far smaller than the work ratio: the engine recomputes 28.8 of 2166 nodes per
  ordinary change (1.3%) but takes 13% of the time. Inferred from a profile: per recomputed node the
  engine spends several times what the baseline does, in read-record bookkeeping, the dirty-phase
  stack (which pushes duplicates) and the cutoff checks. The baseline is a tight loop over small
  sets (mean reach_3 size 17, max 106).
- The graph is sparse (mean out-degree 3.3) and the hubs have degree 15-16, so even a hub change
  stays local within 3 hops. On a denser graph, or with more hops, the dirty region would grow and
  criterion 3 could come out differently; not measured.
- One fixed change sequence of 220; no repeated sequences with other seeds.
