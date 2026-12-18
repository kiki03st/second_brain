# RRSI coord rerun: arms N, K1-K4

Criteria: `docs/bench/rrsi_coord_criteria.md` (fixed before any code, unchanged). Background:
`docs/bench/rrsi_nohop.md` (F_nohop = N: KLUE 0.5554 against H_0 0.5934, noanswer 0.061 against
0.200).

Every number is **[M]** measured (files under `runs/rrsi_coord/`, or the cited earlier runs) or
**[I]** inferred.

## Phase A: arms, evolve, ID, round 9 (before any fresh-sample run)

### Arms (each a commit on a local branch, off b7a8110 whose harness is 034dc62)

| arm | branch | commit | change against N |
|---|---|---|---|
| N | (b7a8110) | 034dc62 harness | none |
| K1 | coord/K1 | 8da3b53 | `COORD_POWER = 0` |
| K2 | coord/K2 | dad12c8 | `Q_DISCOUNT = 0.5` |
| K3 | coord/K3 | 7528425 | `COORD_POWER = 0`, `Q_DISCOUNT = 0.5` |
| K4 | coord/K4 | e79c818 | the decision may threshold the top memory's score before the coord factor |

### K4: mechanism and fix (designed on KLUE, seen, and the evolve sets only)

Per-query dumps of N and K1 on KLUE full (all 5841 queries) and of N on the evolve sets: for every
query the top score, the top memory's score before the coord factor, its BM25, coverage, window,
kind and gold rank (scratch script, not committed; the dumps reproduce N's 3244 and K1's 3427 hits
exactly through `pipeline.calibrate`/`decide`) [M].

- On KLUE the fused score before the coord factor saturates near 1: its median is 1.000 for
  answerable hits and for no-answer queries alike (q10 0.996 vs 0.965); what separates them is the
  tail just under 1, where K1's threshold sits (0.9942) [M].
- The coord factor multiplies that score by coverage ** 0.5, and coverage separates the two worse
  than the score it multiplies. AUC (answerable hit above no-answer), N: coverage 0.555, score
  before the coord factor 0.631, top score after it 0.565 [M]. The top score is then mostly
  coverage (N's top-score q10..q90: 0.70-0.99 no-answer, 0.73-1.00 hits) [M].
- The calibration's best cell on that score (gate 0.4, threshold 0.644, window 0.782) answers 5544
  of 5841 queries, so noanswer accuracy is 0.061 [M]. Coverage already reaches the decision through
  the gate, so the threshold counts it twice [I].
- Offline, with N's rankings unchanged and the threshold reading the rank-1 memory's score before
  the coord factor: KLUE 3401 (0.5823; dev 1716 vs 1640), noanswer 0.250 [M, approximation: the
  dump has the rank-1 memory's score, not the score of the memory whose score recency hands to
  it]. On the evolve sets the same swap loses combo2 (227 vs 231; recent and update) and leaves
  LoCoMo equal (475) [M]. The best non-saturating alternative tried, the store's largest score
  before the coord factor, gives KLUE 3353 and combo2 228 [M]; not used.

Fix (K4, e79c818, committed with this reason before any K4 run): the ranking, coord factor
included, is unchanged. `Ranking.evidence` carries the score before the coord factor of the memory
whose score the top carries (the first memory before recency). The calibration also chooses which
score the threshold reads, `DECISION_SCORES = ("ranked", "evidence")`, the top score first so the
old rule wins ties; `decide` reads the chosen one. Per data set, the calibration queries decide.
Tests: `decision_score` falls back to the top score; the calibration reads evidence only where it
separates better.

### Evolve (3 runs) and ID held-out (`--runs 1`, logged only)

| arm | evolve S | combo2 dev | LoCoMo dev | C ms (runs) | ID S | combo2 test | LoCoMo test | evolve - ID |
|---|---|---|---|---|---|---|---|---|
| N | 0.6256 | 231/300 | 475/987 | 8.82 (8.42, 8.90, 8.82) | 0.6092 | 221/300 | 477/990 | 0.0164 |
| K1 | 0.6152 | 229 | 461 | 8.95 | 0.6183 | 231 | 462 | -0.0031 |
| K2 | 0.6206 | 231 | 465 | 8.83 | 0.6057 | 221 | 470 | 0.0149 |
| K3 | 0.6117 | 229 | 454 | 8.90 | 0.6143 | 231 | 454 | -0.0026 |
| K4 | 0.6256 | 231 | 475 | 8.02 (8.30, 8.02, 7.67) | 0.6092 | 221 | 477 | 0.0164 |

All [M] (`runs/rrsi_coord/<arm>/eval.json`, `.log`; `runs/rrsi_coord/id/<arm>.json`, `.log`). N's
evolve and ID equal `runs/rrsi_nohop/` exactly (same digest 8d61a0669568d50e) [M]. K3 (round 6
undone) equals the replay's round-5 incumbent (0.6117) [M]. K4's calibration picks the top score on
combo2 and LoCoMo (evolve and ID), so its evolve and ID outcomes equal N's query by query [M].
All runs alone or one after another (load 0-2 on 4 cores) [M].

### Round 9 (`rrsi_select judge`, rule unchanged)

Frontier `runs/rrsi_coord/`, seeded from `runs/rrsi_nohop/`: its frontier, `history.jsonl` and
`heldout.jsonl` copied; round 8 there was the ID held-out only (no candidates), so the trajectory
is extended to t = 9 with the unchanged incumbent 034dc62, its S and digest re-checked and its C
re-measured here (`runs/rrsi_coord/N/eval.json`) so that dC compares measurements of this session
(as the nohop replay did for its start). Candidates in order K1, K2, K3, K4.

| arm | S | dS | dC | shaped (200 dS - 2 dC) | outcome |
|---|---|---|---|---|---|
| K1 | 0.6152 | -0.0104 | +0.015 | -2.11 | rejected |
| K2 | 0.6206 | -0.0051 | +0.002 | -1.02 | rejected |
| K3 | 0.6117 | -0.0140 | +0.010 | -2.81 | rejected |
| K4 | 0.6256 | 0.0000 | -0.090 | +0.18 | **accepted** |

All [M] (`runs/rrsi_coord/judge_r9.json`, `history.jsonl`, `frontier.json`). **Selected harness:
K4 (e79c818)**; its ID logged as round 10 in `heldout.jsonl`. K4 equals N on every evolve query, so
it is accepted on cost alone, and its dC (-0.090) is measurement noise: a logged-only check after
the judgment (N, K4, N, K4 back to back, `runs/rrsi_coord/c_check/`) gave C 8.02, 8.56, 8.13,
7.81 ms [M]. The rule took the single measurement it is given; another measurement could as well
have kept N [I]. Nothing about K4's evolve outcome differs from N's, so the selection between them
is a coin toss decided by timing; what separates them is OOD only, which never feeds the choice.
