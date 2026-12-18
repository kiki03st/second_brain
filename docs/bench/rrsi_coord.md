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

## Phase B: OOD (measured after phase A was committed and pushed, 84a6b64)

Measured with `bench/rrsi_ood_diag.py` (identity roots for H_0, calibration on the dev half, every
query scored). No OOD number fed any choice.

### Fresh set: second KorQuAD 1.0 train sample (hash ranks 281-560: 280 articles, 2003 paragraphs, 11704 questions)

Train file `kq_train/` (sha256 40d51158... checked by the loader) [M]; `--korquad-offset 280`. No
article is in the first sample (280 + 280 distinct articles, 0 shared) [M]. Calibration on even
rank (140 articles, 6130 questions), all 11704 scored, one group of identical paragraphs. All
answerable, so every fit answers everything (threshold -inf) and acc@1 = hit@1 [M].

| arm | acc@1 | R@3 | MRR | hit@1 | fitted params | answered | dev acc@1 |
|---|---|---|---|---|---|---|---|
| H_0 44eb003 | 0.8916 (10435) | 0.9619 | 0.9287 | 0.8916 | threshold -inf | 11704 | 0.8976 |
| N 034dc62 | 0.8952 (10477) | 0.9632 | 0.9311 | 0.8952 | attr 1.0, gate 0, thr -inf, thr_w -inf | 11704 | 0.9055 |
| K1 8da3b53 | 0.8864 (10375) | 0.9610 | 0.9256 | 0.8864 | attr 1.0, gate 0, thr -inf, thr_w -inf | 11704 | 0.8936 |
| K2 dad12c8 | 0.8952 (10477) | 0.9632 | 0.9311 | 0.8952 | attr 1.0, gate 0, thr -inf, thr_w -inf | 11704 | 0.9055 |
| K3 7528425 | 0.8864 (10375) | 0.9610 | 0.9256 | 0.8864 | attr 1.0, gate 0, thr -inf, thr_w -inf | 11704 | 0.8936 |
| **K4 e79c818** | **0.8952** (10477) | 0.9632 | 0.9311 | 0.8952 | attr 1.0, gate 0, thr -inf, thr_w -inf, score ranked | 11704 | 0.9055 |

All [M] (`runs/rrsi_coord/ood/korquad_train2_{a,b,c}.json`, `.log`). One kind (answerable). On
KorQuAD the coord factor helps ranking: removing it (K1, K3) costs 102 questions (-0.0088) [M].
The discount (K2) and the decision fix (K4) change nothing here [M].

### KorQuAD 1.0 dev (seen; 5774 questions)

| arm | acc@1 | R@3 | MRR | hit@1 | fitted params |
|---|---|---|---|---|---|
| H_0 44eb003 (hopfix) | 0.9034 (5216) | 0.9718 | 0.9387 | 0.9034 | threshold -inf |
| N 034dc62 (nohop) | 0.9054 (5228) | 0.9749 | 0.9407 | 0.9054 | attr 1.0, gate 0, thr -inf, thr_w -inf |
| K1 | 0.8995 (5194) | 0.9723 | 0.9366 | 0.8995 | attr 1.0, gate 0, thr -inf, thr_w -inf |
| K2 | 0.9054 (5228) | 0.9751 | 0.9407 | 0.9054 | attr 1.0, gate 0, thr -inf, thr_w -inf |
| K3 | 0.8995 (5194) | 0.9723 | 0.9367 | 0.8995 | attr 1.0, gate 0, thr -inf, thr_w -inf |
| **K4** | **0.9054** (5228) | 0.9749 | 0.9407 | 0.9054 | attr 1.0, gate 0, thr -inf, thr_w -inf, score ranked |

All [M]; H_0 cited from `runs/rrsi_hopfix/ood/korquad.json`, N from
`runs/rrsi_nohop/ood/korquad_dev.json`, K1-K4 from `runs/rrsi_coord/ood/korquad_dev.json`
(answered 5772 each).

### KLUE-MRC dev (seen; 5841 queries, calibration half 2919)

| arm | acc@1 | lexical | paraphrase | noanswer | R@3 | MRR | hit@1 | fitted params | answered | dev acc@1 |
|---|---|---|---|---|---|---|---|---|---|---|
| H_0 44eb003 (diag) | 0.5934 (3466) | 0.754 | 0.803 | 0.200 | 0.9147 | 0.8764 | 0.8278 | threshold 0.4967 | 4930 | |
| N 034dc62 (nohop) | 0.5554 (3244) | 0.746 (1819) | 0.836 (1314) | 0.061 (111) | 0.9039 | 0.8575 | 0.7984 | attr 1.0, gate 0.4, thr 0.6442, thr_w 0.7819 | 5544 | 0.5618 |
| K1 | 0.5867 (3427) | 0.737 (1797) | 0.787 (1236) | 0.215 (394) | 0.9144 | 0.8701 | 0.8159 | attr 1.0, gate 0, thr 0.9942, thr_w 0.9962 | 4866 | 0.5923 |
| K2 | 0.5554 (3244) | 0.746 (1819) | 0.836 (1314) | 0.061 (111) | 0.9039 | 0.8575 | 0.7984 | attr 1.0, gate 0.4, thr 0.6442, thr_w 0.7819 | 5544 | 0.5618 |
| K3 | 0.5867 (3427) | 0.737 (1797) | 0.787 (1236) | 0.215 (394) | 0.9147 | 0.8702 | 0.8159 | attr 1.0, gate 0, thr 0.9942, thr_w 0.9962 | 4866 | 0.5923 |
| **K4** | **0.5814** (3396) | 0.706 (1721) | 0.777 (1221) | 0.248 (454) | 0.9039 | 0.8575 | 0.7984 | attr 1.0, gate 0, thr 0.9941, thr_w 0.9962, score evidence | 4697 | 0.5865 |

All [M]; H_0 from `runs/rrsi/ood_diag/full.json`, N from `runs/rrsi_nohop/ood/klue_full.json`,
K1-K4 from `runs/rrsi_coord/ood/klue_full_{a,b}.json` (per kind n: lexical 2437, paraphrase 1571,
noanswer 1833). K2 equals N and K3 equals K1 on every KLUE number but R@3/MRR in the fourth
decimal: Q_DISCOUNT has (almost) no effect on KLUE [M]. K4 keeps N's rankings (same R@3, MRR,
hit@1) and reads the evidence score (dev 1712 vs 1640 for the top score); it recovers 152 of the
183 questions between N and K1 (0.5814), not all: the rest is the coord factor's ranking loss
(hit@1 0.7984 vs 0.8159), which a decision fix cannot touch [M/I]. K4 came out 5 questions under the
offline estimate (3401) because recency hands the top score on, as noted in phase A [M].

## Verdicts

| criterion | rule | numbers | verdict |
|---|---|---|---|
| D0 | K1 KLUE = 0.5867 within 0.001 | 0.5867 (3427), the same per-kind hits, R@3, MRR and params as the diagnosis [M] | **holds** |
| D1 | an arm of K1-K3 >= 0.5744 on KLUE | K1 and K3 0.5867; they close 0.0313 of N's 0.0380 gap to H_0 (82%) [M]; K2 0.5554 closes none [M] | **holds** |
| D2 | that arm's noanswer >= 0.15 | K1, K3 0.215 [M] | **holds** |
| D3 | K1-K3 each evolve S < 0.6256 | K1 0.6152 (-0.0104), K2 0.6206 (-0.0051), K3 0.6117 (-0.0140) [M] | **holds** |
| D4 | every arm fresh >= H_0 - 0.01 = 0.8816 | N 0.8952, K1 0.8864, K2 0.8952, K3 0.8864, K4 0.8952 [M] | **holds** |
| D5 | K4 KLUE >= 0.584, evolve S >= 0.6206, fresh >= N - 0.005 | KLUE 0.5814 (short by 0.0026); evolve 0.6256; fresh 0.8952 = N [M] | **fails** (KLUE part) |
| D6 | the selected harness (K4) passes G1-G6 | G1 ID 0.6092 > 0.4607 holds; G2 fresh 0.8952 >= 0.8816 holds; G3 fresh 0.8952 >= N - 0.005 = 0.8902 holds; G4 KLUE 0.5814 < 0.584 fails; G5 KorQuAD dev 0.9054 >= 0.8934 holds; G6 evolve - ID 0.0164 > 0.0057 fails [M] | **fails** (G4, G6) |

What this says:

- Cause: round 6's coord factor is the KLUE gap left after removing the hop; the discount change
  is not (K2 = N on KLUE) [M]. With the coord factor off, KLUE is 0.5867, 0.0067 under H_0, and
  noanswer is back to 0.215 [M].
- The coord factor costs KLUE in two places: the decision (the top score becomes mostly coverage,
  so the fit answers 95% of queries) and the ranking (hit@1 0.7984 vs 0.8159) [M]. K4 repairs the
  first only, so it lands between N and K1 (0.5814) [M].
- The RRSI rule keeps the coord factor: every arm that removes it loses evolve S (D3) and is
  rejected, and on both KorQuAD sets the coord factor is worth 0.006-0.009 [M]. So the rule's
  pick cannot be the arm without the KLUE loss; its pick, K4, removes most of the noanswer loss
  (0.061 -> 0.248) and costs nothing on evolve, ID, KorQuAD dev or the fresh sample [M].
- K4 won round 9 only on a dC that is measurement noise (phase A); with a different timing the
  rule would have kept N, whose OOD numbers are K4's except KLUE (0.5554) [M/I].
- K1 and K3 generalise better ID (evolve-to-ID drop -0.003; combo2 test 231 vs 221) [M], but the
  rule never sees ID. G6 fails for N and K4 alike (0.0164), as in the nohop rerun [M].

## Commands (from the repository root)

    # arms: one worktree per arm (git worktree add ../cd-<arm> coord/<arm>; N: b7a8110)
    python -m bench.rrsi_eval --set evolve --harness-root ../cd-<arm> --runs 3 --jobs 2 --label <arm> \
        --commit <sha> --edits runs/rrsi_coord/<arm>/edits.json --diff runs/rrsi_coord/<arm>/diff.patch \
        --traces 25 --traces-out runs/rrsi_coord/<arm>/traces.json --json runs/rrsi_coord/<arm>/eval.json
    python -m bench.rrsi_eval --set id --harness-root ../cd-<arm> --runs 1 --jobs 2 --label <arm> \
        --commit <sha> --json runs/rrsi_coord/id/<arm>.json
    # round 9 (from the seeded frontier: copy runs/rrsi_coord/ and drop round 9's records,
    # trajectory entry t = 10 and the round-10 held-out line to re-judge)
    python -m brain.calc.rrsi_select --runs-dir runs/rrsi_coord judge --round 9 \
        --incumbent runs/rrsi_coord/N/eval.json --candidates runs/rrsi_coord/K{1,2,3,4}/eval.json
    python -m brain.calc.rrsi_select --runs-dir runs/rrsi_coord heldout --round 10 --json runs/rrsi_coord/id/K4.json
    # OOD
    python -I bench/korquad.py /path/to/empty_dir --fetch --train --offset 280   # download, sha256, counts
    python -m bench.rrsi_ood_diag --data korquad --korquad /path/to/train_dir --korquad-set train \
        --korquad-offset 280 --commits H_0,N --ablations base --jobs 2 \
        --json runs/rrsi_coord/ood/korquad_train2_a.json         # about 7 min; _b K1,K2; _c K3,K4
    python -m bench.rrsi_ood_diag --data full --commits K1,K2 --jobs 2 \
        --json runs/rrsi_coord/ood/klue_full_a.json              # about 23 min; _b K3,K4
    python -m bench.rrsi_ood_diag --data korquad --korquad /path/to/dev_dir --commits K1,K2,K3,K4 \
        --jobs 2 --json runs/rrsi_coord/ood/korquad_dev.json      # about 2.5 min

Seeding `runs/rrsi_coord/` (done once): `frontier.json`, `history.jsonl`, `heldout.jsonl` of
`runs/rrsi_nohop/`, the trajectory extended to t = 9 with the incumbent 034dc62 and its C from
`runs/rrsi_coord/N/eval.json` (recorded under `seeded` in the frontier).

## Code and tests

- Arms: branches `coord/K1`-`coord/K4` (local; reachable from this branch through the merges
  95bdd6e, K4 with its tree, and 73f5e59, K1-K3 recorded with the tree unchanged). This branch's
  `brain/calc/harness/` is K4, the round-9 pick. Nothing is wired into run.py or roles.
- `bench/korquad.py`: `sample_split(..., offset)`, `convert(..., offset)`, `load(..., offset)`,
  `--offset N`, `SAMPLE2_OFFSET = 280`. `bench/rrsi_ood_diag.py`: `--korquad-offset`, aliases N,
  K1-K4; the JSON's `data` is `korquad/train@280`. Tests (inline fixture, no network): the offset
  sample is the next hash ranks, disjoint from the first, dev on the even rank from the sample's
  start; convert/load/diag store with an offset. `tests/test_rrsi.py` (from K4): the decision score
  falls back to the top score; the calibration reads evidence only where it separates better.
- Full pytest: 541 passed, 5 skipped [M].
- The KorQuAD files (raw or converted) are not committed. The OOD result files and logs hold no
  Hangul; no Hangul run of 10 or more characters in any file changed on this branch since b7a8110
  occurs in a KorQuAD dev or train title, context, question or answer [M].

## Deviations

- Round 9's frontier needed a trajectory entry for round 8 (an ID-only round with no candidates);
  it was added with the unchanged incumbent and its C re-measured in this session (see Seeding).
- N's evolve was re-run (same S and digest as `runs/rrsi_nohop/r7/`) to give round 9 a same-session
  C; N's ID was re-run too (equal to `runs/rrsi_nohop/id/final_id.json`).
- The C check after round 9 (`runs/rrsi_coord/c_check/`) is extra and logged only; it did not
  change the judgment.
- K4's offline estimate used the rank-1 memory's score before the coord factor; the committed fix
  reads the score of the memory whose score the top carries (they differ only when recency
  reorders). Its KLUE number was measured after the commit (phase B), not before.
- The first fresh-sample run (all six arms in one call) was cut off by a machine restart after
  four arms (`korquad_train2_cut.log`, numbers equal to the rerun for those four [M]); the rerun
  split the arms into three calls (`korquad_train2_{a,b,c}`), KLUE into two.
- The branch's harness is K4 (merged), following the nohop rerun's practice of making the branch
  harness the selected one.
