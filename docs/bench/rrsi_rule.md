# RRSI selection-rule rerun: R0-R3 over the recorded candidate pool

Criteria: `docs/bench/rrsi_rule_criteria.md` (fixed before any code at 56311c2, unchanged).
Nothing is wired into run.py or roles.

Every number is **[M]** measured (files under `runs/rrsi_rule/`, or the cited earlier runs) or
**[I]** inferred. The replay trajectories and finals were committed and pushed (c46f4a6, built
commits made reachable in 27ea9d5) before any test-set run started.

## Sets

| set | what | stores / queries | role |
|---|---|---|---|
| V_kq | KorQuAD 1.0 train, sha256-of-title ranks 561-660 (100 articles), dev = even rank | 733 paragraphs, 4614 questions (dev 2405) | read by R1-R3 |
| V_rt | Ko-RealtimeQA 2026-06..08, ceil third (257) held out as no-answer, dev = even hash rank | 513 memories, 770 questions (noanswer 257) | read by R1-R3 |
| T_kq | KorQuAD 1.0 train, ranks 841-1120 (280 articles) | 1729 paragraphs, 10610 questions | test |
| T_rt | Ko-RealtimeQA 2026-09..11, built as V_rt (236 held out) | 472 memories, 708 questions (noanswer 236) | test (not clean: inside the newdist aggregate) |
| ID | combo2 test + LoCoMo test | 300 + 990 | test |
| KLUE | KLUE-MRC full (seen) | 5841 | reference |

V_kq and T_kq share no article with each other or with the two earlier train samples (ranks 1-560)
[M]. Loaders: `bench/korquad.py` (`load(..., which="train", offset, n)`, `V_KQ`, `T_KQ`),
`bench/realtimeqa.py` (`load(..., months=...)`, `MONTHS_V`, `MONTHS_T`; only the named months'
`_source` / `_qa_public` files are read and hash-checked), `bench.rrsi_ood_diag --data
v_kq|v_rt|t_kq|t_rt` (identity roots, as every earlier OOD run).

## Pool

Round t's candidates: the recorded A and B of `runs/rrsi/r<t>/`, plus r3V0 (round 3's accepted
bundle without the hop: 899cd6f, `runs/rrsi_hopfix/variants/V0`) and the two halves of round 6's
accepted bundle 41a0f83, committed here on 1f9cca8: r6Bc coord factor only (41b497f, Q_DISCOUNT
left at 0.5) and r6Bq Q_DISCOUNT 1.0 only (3927904, no coord factor). Candidate order in a round:
A, B, then the extensions (a tie goes to the first listed).

A candidate whose recorded base harness tree is not the rule's incumbent's is rebuilt: its diff
(recorded base -> candidate, `brain/calc/harness/` only) is applied to the incumbent with
`git apply --3way`; a conflict drops it (logged in `runs/rrsi_rule/builds.json`). Measurements are
keyed by the git tree of `brain/calc/harness/`: evolve S and C from the committed evaluation of the
same tree (the original run first), else a fresh 3-run evolve; V_kq and V_rt measured here for
every state.

Measured fresh here: evolve of r6Bc (S 0.6339, combo2 239, LoCoMo 465), r6Bq (0.6285; 237, 461)
and r4B rebuilt on r3B (21317b7, 0.5947; 217, 460) [M]; V_kq and V_rt of 21 states [M]
(`runs/rrsi_rule/val/`). r1B (soft lexical matching, an unbounded similarity cache) could not be
measured on either validation set: its worker grew to 14 GB on V_kq and took the machine down once;
under a 5 GB per-process cap it fails with MemoryError on both sets, alone [M]. R1-R3 read that as
"no validation measurement" (not admissible); R0 does not read V.

Validation acc@1 of the states the rules met [M]:

| state | commit | evolve S | V_kq | V_rt |
|---|---|---|---|---|
| H_0 | 44eb003 | 0.4786 | 0.8984 | 0.7662 |
| r0A / r0B | cc1b132 / 44b7db4 | 0.4855 / 0.4643 | 0.8979 / 0.8984 | 0.8013 / 0.7961 |
| r1A / r1B | 3cd68a1 / 6f7393a | 0.5283 / 0.4853 | 0.8973 / OOM | 0.8545 / OOM |
| r2A / r2B | 62c985d / 89aa9f7 | 0.5769 / 0.5566 | 0.8971 / 0.5180 | 0.8519 / 0.8169 |
| r3A / r3B / r3V0 | ce7feee / 6deb3ab / 899cd6f | 0.6052 / 0.5886 / 0.5919 | 0.5178 / 0.8971 / 0.8916 | 0.8156 / 0.8519 / 0.8506 |
| r4A / r4B | cdfd485 / a5f90ba | 0.6154 / 0.6105 | 0.5178 / 0.5184 | 0.8156 / 0.8117 |
| r4B on r3B | 21317b7 | 0.5947 | 0.8992 | 0.8506 |
| r5A / r5B | 1f9cca8 / 04ba962 | 0.6250 / 0.6197 | 0.5176 / 0.5178 | 0.8156 / 0.8182 |
| r6A / r6B / r6Bc / r6Bq | 3814a60 / 41a0f83 / 41b497f / 3927904 | 0.6298 / 0.6390 / 0.6339 / 0.6285 | 0.5176 / 0.5251 / 0.5254 / 0.5173 | 0.8182 / 0.8117 / 0.8130 / 0.8143 |
| r7A / r7B | d716534 / 519ae4d | 0.6390 / 0.6390 | 0.5251 / 0.5251 | 0.8117 / 0.8117 |

Every state with the graph second hop (r2B, r3A and its descendants) is at 0.52 on V_kq; the
others are at 0.89-0.90 [M].

## Trajectories (accept / reject per round)

All [M] (`runs/rrsi_rule/R<k>.json`: per round the incumbent, S*, every candidate's measurement,
dS, dC, novelty, gains and the rule's reason). delta 0.0424 for every rule.

| round | R0 | R1 | R2 | R3 |
|---|---|---|---|---|
| 0 | **r0A**; r0B rejected (cost) | **r0A**; r0B rejected (cost) | **r0A** (pooled +0.0139); r0B lost (+0.0052) | none: r0A rejected (worst gain V_kq -0.0004, shaped -0.10), r0B rejected |
| 1 | **r1A**; r1B lost | **r1A**; r1B no V | **r1A** (+0.0318); r1B no V | r1A, r1B do not apply on H_0 |
| 2 | **r2A**; r2B lost | **r2A**; r2B V floor (V_kq -0.379) | **r2A**; r2B below floor (pooled 0.6305 < 0.7600 - delta) | both do not apply |
| 3 | **r3A**; r3B, r3V0 lost | **r3B** (+0.0117 evolve, nu 1); r3A V floor (V_kq -0.379), r3V0 V floor (V_kq -0.0054) | **r3B** (pooled +0.0039); r3A below floor; r3V0 lost (+0.0028) | none apply |
| 4 | **r4A**; r4B lost | **r4B rebuilt on r3B** (21317b7, +0.0061); r4A does not apply | **r4B rebuilt** (+0.0023); r4A does not apply | none apply |
| 5 | **r5A**; r5B lost | none: r5A applies as no change (shaped 0), r5B does not apply | none (same) | none apply |
| 6 | **r6B**; r6A rejected (cost); r6Bc, r6Bq lost | none: r6A, r6B, r6Bc, r6Bq do not apply | none (same) | none apply |
| 7 | **r7A**; r7B lost | none: r7A, r7B do not apply | none (same) | none apply |

Notes [M]: R0's per-candidate decisions (admissible, reason, S, dS) equal `rrsi_select`'s on the
recorded inputs in every round (`tests/test_rrsi_rules.py`), and on the extended pool R0 accepts the
recorded winner in every round. r5A on 21317b7 is "no change": r4B's tokenizer edit already holds
r5A's (r5A ported it), so the rebuilt candidate is the incumbent itself. R1 and R2 make the same
winners in every round; they differ only in why losers lose (r0B and r3V0 lost under R2,
rejected under R1; the hop states fail R1's validation floor and R2's pooled floor).

## Finals (committed before any test run)

| rule | final | commit | tree of brain/calc/harness | evolve S | V_kq | V_rt |
|---|---|---|---|---|---|---|
| R0 | r7A (the recorded final, F_old) | d716534 | bf9382224672 | 0.6390 | 0.5251 | 0.8117 |
| R1 | r4B rebuilt on r3B | 21317b7 | 6970171ac6c0 | 0.5947 | 0.8992 | 0.8506 |
| R2 | r4B rebuilt on r3B | 21317b7 | 6970171ac6c0 | 0.5947 | 0.8992 | 0.8506 |
| R3 | H_0 | 44eb003 | f7b09bfd7497 | 0.4786 | 0.8984 | 0.7662 |

`runs/rrsi_rule/summary.json`. 21317b7 = r3B (6deb3ab: attributed-store header indexing,
question-to-answer handoff, calendar-term decision) + r4B's English tokenizer fixes and BM25_B 0.5;
no graph second hop, no coord factor, the contrast dedup still in.

## Test

Each distinct final measured once per set (`runs/rrsi_rule/test/`): T_kq, T_rt and KLUE full with
`bench.rrsi_ood_diag` (identity roots, calibration on the dev half, every query scored); ID with
`bench.rrsi_eval --set id --runs 1`. ID was run once: evolve is deterministic for every harness here
(3-run identity check in every evolve evaluation), and the two ID runs that repeat an earlier one
reproduce it query by query (d716534 = `runs/rrsi/r8_id.json`, H_0 = `runs/rrsi/h0_id.json`) [M].
KLUE likewise reproduces the earlier rows for d716534 (1902) and H_0 (3466) [M].

| final | T_kq acc@1 | T_rt acc@1 | T_rt answerable / noanswer | ID S | combo2 / LoCoMo test | evolve S | evolve - ID | KLUE acc@1 |
|---|---|---|---|---|---|---|---|---|
| R0 d716534 | 0.4747 (5037/10610) | 0.8489 (601/708) | 0.873 / 0.801 | **0.6259** | 231 / 477 | 0.6390 | 0.0131 | 0.3256 (1902) |
| R1 = R2 21317b7 | **0.8869** (9410) | **0.8757** (620) | 0.936 / 0.754 | 0.5951 | 214 / 472 | 0.5947 | **-0.0004** | 0.5886 (3438) |
| R3 H_0 44eb003 | 0.8872 (9413) | 0.7895 (559) | 0.856 / 0.657 | 0.4607 | 204 / 239 | 0.4786 | 0.0179 | 0.5934 (3466) |

All [M]. More per final [M]: T_kq R@3 / MRR / hit@1: R0 0.9514 / 0.7143 / 0.4747, R1=R2
0.9570 / 0.9246 / 0.8869, H_0 0.9579 / 0.9252 / 0.8872; every T_kq fit answers everything (all
answerable). R0's hop fired on 5037 T_kq questions, gold never the hop's memory, the displaced
bridge in 4431; on T_rt it fired on 47, gold the bridge in all 25 answerable ones. T_rt hit@1: R0 0.8983, R1=R2 0.9703,
H_0 0.9661; answered 502 / 511 / 498 of 708. KLUE per kind (lexical / paraphrase / noanswer):
R0 0.103 / 0.199 / 0.730, R1=R2 0.746 / 0.797 / 0.201, H_0 0.754 / 0.803 / 0.200.

### Sign tests against R0's final (exact, two-sided, per query; better / worse = queries where the final is right and R0's wrong / the reverse)

| final | T_kq | T_rt | ID (combo2 + LoCoMo test) | KLUE |
|---|---|---|---|---|
| R1 = R2 | 4477 / 104, p < 1e-1100 (log10 p -1164.5) | 51 / 32, **p = 0.0475** | 31 / 53, p = 0.021 (R0 better) | 2550 / 1014, p = 1.3e-150 |
| R3 | 4486 / 110, p < 1e-1100 (log10 p -1159.1) | 58 / 100, p = 0.0010 (R0 better) | 59 / 324, p = 2.1e-45 (R0 better) | 2574 / 1010, p = 2.4e-155 |

All [M] (`runs/rrsi_rule/test/analysis.json`; per-query dumps, ids and numbers only, kept outside
the repository).

## Verdicts

| criterion | rule | numbers | verdict |
|---|---|---|---|
| F1 | R0 on the extended pool accepts the recorded candidates where the extensions are not better on evolve S | winners r0A r1A r2A r3A r4A r5A r6B r7A = recorded; r3V0 0.5919 < r3A 0.6052, r6Bc 0.6339 and r6Bq 0.6285 < r6B 0.6390, all lost [M] | **holds** (no difference) |
| F2 | some R1-R3 final's T_rt above R0's, significant | R1 = R2: 0.8757 vs 0.8489, 51 vs 32, p = 0.0475 [M]; R3: 0.7895, below R0 (p = 0.0010) [M] | **holds** for R1 = R2 (just under 0.05); fails for R3 |
| F3 | that final's T_kq >= R0's - 0.005 | R1 = R2 0.8869 vs 0.4747 [M] | **holds** |
| F4 | that final's ID S >= R0's - 0.01 = 0.6159 | R1 = R2 0.5951, short by 0.0208; R0 better on 53 vs 31 ID queries, p = 0.021 [M] | **fails** |
| F5 | that final's evolve-to-ID drop < R0's | R1 = R2 -0.0004 vs R0 0.0131 [M] | **holds** |

No rule passes F2-F4, so **no rule is recommended** (criteria: a recommendation needs F2-F4). R3
fails F2 and F4 (it never left H_0).

What this says:

- The validation sets catch the hop: every state carrying the graph second hop is at 0.52 on V_kq
  against 0.89-0.90 without it [M], and R1 and R2 reject r2B and r3A on exactly that, then keep
  the hop out to the end [M]. On the test sets their final is far above R0's on KorQuAD (+0.41) and
  KLUE (+0.26), and above it on the non-Wikipedia T_rt (+0.027, p = 0.0475, about 19 queries) [M].
- The price is in distribution: leaving the r3A line also leaves every later recorded edit (r4A,
  r5B, r6*, r7*), because those diffs were written on the hop line and do not apply on r3B [M].
  R1/R2 stop at round 4 with evolve 0.5947 and ID 0.5951 against R0's 0.6390 / 0.6259 [M]. Part of
  that gap is the replay, not the rule: in a live run with R1 or R2 the proposers would have written
  rounds 5-7 on r3B [I].
- R1 and R2 generalise better in the sense of F5: their final's ID equals its evolve S (drop
  -0.0004) [M], against 0.0131 for R0 and 0.0179 for H_0.
- R3 is too strict for this pool: the worst of three gains is negative for r0A by two V_kq
  questions (-0.0004), and once it stays at H_0 every later diff conflicts with H_0 [M]. Its final
  is H_0, which is level with R1/R2 on T_kq and KLUE but well below on T_rt and ID [M].
- R1's V_rt floor never decided alone: every R1 floor rejection fails on V_kq (r2B and r3A also on
  V_rt, r3V0 on V_kq only) [M]. R2's pooled S moved with V_kq too (the hop's -0.38 on V_kq outweighs any evolve
  gain in the pool) [M].

## Deviations

- r1B has no V_kq / V_rt measurement (memory, see Pool); R1-R3 treated it as not admissible. It
  could not have won those rounds on the rules' terms: its evolve S (0.4853) is below r1A's
  (0.5283) by more than V could make up under R2 [I], and R1 picks by evolve S.
- The validation processes run under a 5 GB RLIMIT_DATA per process (evolve too, after the second
  machine restart), after r1B's 14 GB worker took the machine down. No other measurement hit it [M].
- The machine restarted twice during the replay (once from r1B's memory, once during the r4B-on-r3B
  evolve with memory at about 2.4 GB, cause not seen); the replay was restarted from the cache each
  time and the interrupted evolve run was repeated from scratch [M].
- Conflicts drop a candidate (criteria: "one that does not apply is dropped"); unlike the
  hop-removal replay, no conflict was resolved by hand. That is what drops r4A and every candidate of
  rounds 5-7 for R1/R2, and every candidate of rounds 1-7 for R3 (`runs/rrsi_rule/builds.json` has
  each `git apply` log).
- Fresh evolve C values (r6Bc 0.638 s, r6Bq 0.642 s, 21317b7 0.643 s per query) were measured on
  a quiet machine (load about 2) while the recorded C values carry the original run's load; the
  cost rule mixes them as the criteria say. No decision that used a fresh C was near the cost-rule
  boundary: the closest is r4B rebuilt under R2, shaped +0.61 [M].
- R3's argmax: the criteria replace only dS and say S* tracks pooled S, so R3 picks the admissible
  candidate with the highest pooled S (as R2); its cost rule reads the worst gain. With R3 never
  accepting anything, this choice changed nothing [M].
- ID is one run per final (see Test); C of the ID runs is logged, not used.
- The round-6 split commits (41b497f, 3927904) and the rebuilt 21317b7 live on local branches
  `rule/x6-coord`, `rule/x6-qdisc`, `rule/build/r4B-on-6deb3abc`, made reachable from this branch by
  the `-s ours` merge 27ea9d5 (tree unchanged).
- T_rt is not clean (inside the newdist aggregate), as the criteria note.

## Commands (from the repository root)

    S=/path/to/scratch   # holds kq_train/ (KorQuAD_v1.0_train.json) and krt_raw/ (Ko-RealtimeQA at f8f46b5)
    python -I bench/korquad.py $S/kq_train --train --offset 560 --n 100   # V_kq counts
    python -I bench/realtimeqa.py $S/krt_raw --months 2026-06,2026-07,2026-08
    # replay (resumable; measurements cached in runs/rrsi_rule/; about 2 h from an empty cache)
    python -m bench.rrsi_rule_replay run --korquad $S/kq_train --realtimeqa $S/krt_raw --scratch $S
    python -m bench.rrsi_rule_replay run ... --dry        # decide from the cache, list what is missing
    # test (finals from runs/rrsi_rule/summary.json; about 1.5 h)
    python -m bench.rrsi_rule_test measure --korquad $S/kq_train --realtimeqa $S/krt_raw --scratch $S
    python -m bench.rrsi_rule_test analyse --scratch $S

To re-measure from scratch, delete `runs/rrsi_rule/{evolve,val,test,builds,builds.json}` and the
local `rule/build/*` branches; the recorded evolve evaluations are read from `runs/rrsi*/`.

## Code and tests

- `brain/calc/rrsi_rules.py`: R0-R3 as pure functions (`judge`, `select`, `start`, `step`); R0
  calls `rrsi_select.judge`.
- `bench/rrsi_rule_replay.py`: pool, rebuild, tree-keyed cache, replay. `bench/rrsi_rule_test.py`:
  test runs, sign tests, F2-F5.
- `tests/test_rrsi_rules.py`: R0 reproduces `rrsi_select`'s decisions and the recorded outcomes on
  every recorded round; R1 floor, R2 pooled, R3 worst gain, unevaluated candidates, step state; the
  pool; the sign test. Loader tests in `tests/test_korquad_data.py` and
  `tests/test_realtimeqa_data.py` (inline fixtures, no network).
- Full pytest: 563 passed, 5 skipped [M].
- No KorQuAD or Ko-RealtimeQA text is committed; no file under `runs/rrsi_rule/` holds a Hangul
  character [M].
