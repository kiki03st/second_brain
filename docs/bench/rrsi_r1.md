# RRSI rounds 5-7 under rule R1: live rounds and test

Criteria: `docs/bench/rrsi_r1_criteria.md` (fixed at 528f1e3 before any proposal, unchanged).
Nothing is wired into run.py or roles.

Every number is **[M]** measured (files under `runs/rrsi_r1/`, or the cited earlier runs) or
**[I]** inferred. The round-7 final was committed and pushed (ec79f2b) before any test-set run.

## Summary

- Rounds 5, 6 and 7 each accepted a candidate under R1 (r5A, r6B, r7A) [M]. The final, r7A
  (b4fa5df, called R1F below), has evolve S 0.6065, against 0.5947 for 21317b7 [M].
- On ID, R1F scores S 0.5981, below the F4 bar of 0.6159. **H1 fails** [M]. Over the three
  rounds the evolve S gain was +0.0118 and the ID gain was +0.0030 [M].
- On the test sets R1F is level with 21317b7. Its differences are 0-9 queries per set, and the
  only significant one is T_kq: 6 queries worse, none better, p = 0.031 [M]. R1F stays far above
  d716534 on KorQuAD and KLUE and above it on T_rt [M]. **H2-H6 hold** [M].

## Rounds

The candidates came from the proposers, two per round (A and B), and R1 judged each one
(`brain/calc/rrsi_rules.py`). The bundle size b_t was 1, 2 and 2. C is the median evolve cost in
s/query over 3 runs. V_kq and V_rt are acc@1 from `bench.rrsi_ood_diag`. R1's floor is the
incumbent's V_kq and V_rt minus 0.005. All values below are [M] (`runs/rrsi_r1/r<t>/`,
`history.jsonl`, `heldout.jsonl`).

| round | incumbent (S / C / V_kq / V_rt) | cand. | edits (component) | evolve S | C | V_kq | V_rt | critic | R1 verdict, reason |
|---|---|---|---|---|---|---|---|---|---|
| 5 | 21317b7 0.5947 / 0.561 / 0.8992 / 0.8506 | r5A fc3a6eb | a named author whose every mention follows to/with/for/about is an addressee, not an actor (rescoring) | 0.5957 | 0.587 | 0.8992 | 0.8506 | passed, no repair | **accepted**: admissible, gain +0.0010 within delta 0.0424, shaped +0.107 |
| 5 | | r5B 604a192 | question-frame nouns (kind/type/sort of) dropped from English query terms (tokenizer) | 0.5937 | 0.593 | 0.8992 | 0.8506 | passed, no repair | rejected: cost rule, gain -0.0010, shaped -0.317 |
| 6 | r5A 0.5957 / 0.587 / 0.8992 / 0.8506 | r6A 2392a34 | Porter2 li-ending rule for -ly adverbs (tokenizer) | 0.5957 | 0.603 | 0.8992 | 0.8506 | passed, no repair | rejected: cost rule, gain 0.0000, shaped -0.054 |
| 6 | | r6B 3142566 | lazy exact dedup with the same merge decisions (dedup); Korean change words cue recency, and cue words and predicates are left out of the version match (rescoring) | 0.5974 | 0.016 | 0.8992 | 0.8519 | passed, no repair | **accepted**: admissible, gain +0.0017, shaped +2.279 (C 0.587 to 0.016) |
| 7 | r6B 0.5974 / 0.016 / 0.8992 / 0.8519 | r7A b4fa5df | HANDOFF 0.8 to 1.0 (graph); Q_DISCOUNT 0.5 to 0.7 (rescoring) | 0.6065 | 0.0156 | 0.8992 | 0.8506 | passed, no repair | **accepted**: admissible (V_rt 0.8506 >= 0.8469), gain +0.0091, shaped +1.871 |
| 7 | | r7B e6bed0d | unit-bound numerals (lexical); IDF-share version cohort (rescoring) | 0.6085 | 0.0148 | 0.8992 | **0.8351** | one repair (generic example in a docstring) | rejected: validation floor, V_rt 0.8351 < 0.8519 - 0.005 |

The critic outcomes come from the commit history. Only r7B has a repair commit, and every
candidate reached evaluation [I].

ID held out after each accepted round (`heldout.jsonl`, logged and never read by the loop) [M]:

| after | ID S | combo2 / LoCoMo test | evolve S | evolve - ID |
|---|---|---|---|---|
| start, 21317b7 (`runs/rrsi_rule/test/id_6970171ac6c0.json`) | 0.5951 | 214 / 472 | 0.5947 | -0.0004 |
| r5A (t = 6) | 0.5956 | 214 / 473 | 0.5957 | 0.0001 |
| r6B (t = 7) | 0.5956 | 214 / 473 | 0.5974 | 0.0018 |
| r7A (t = 8, the final) | 0.5981 | 214 / 478 | 0.6065 | 0.0084 |

R1's floor decided exactly one verdict. In round 7, r7B had the higher evolve S (0.6085 against
0.6065) and would have won under R0, but it lost 0.017 on V_rt [M]. All other rejections came from
the cost rule. V_kq never moved in rounds 5-7 [M].

## Test

The test runs used four arms. R1F is commit b4fa5df, measured as that commit; its
`brain/calc/harness` tree abc0d69f2f55 is identical to the branch head ec79f2b's. The other three
are 21317b7 (round-4 R1), d716534 (R0's final) and H_0 (44eb003). Each arm was run once per set
with `bench.rrsi_ood_diag` (identity roots, calibration on the dev half, every query scored,
`--jobs 1`, 5 GB RLIMIT_DATA, two processes at most). The per-query dumps are outside the
repository. ID reuses earlier runs with the same commit and set (see Deviations): R1F
`runs/rrsi_r1/r8_id.json`, 21317b7 `runs/rrsi_rule/test/id_6970171ac6c0.json`, d716534
`id_bf9382224672.json`, H_0 `id_f7b09bfd7497.json`.

T_kq2 is KorQuAD 1.0 train, sha256-of-title ranks 1121-1420: 300 articles, 1950 paragraphs and
12405 questions, 6421 of them in the dev half. It has no article in common with any earlier sample
[M].

| arm | T_kq2 acc@1 | T_kq acc@1 | T_rt acc@1 | KLUE full acc@1 | ID S (combo2 / LoCoMo) | evolve S | evolve - ID |
|---|---|---|---|---|---|---|---|
| **R1F** b4fa5df | 0.8902 (11043/12405) | 0.8863 (9404/10610) | 0.8757 (620/708) | 0.5881 (3435/5841) | 0.5981 (214 / 478) | 0.6065 | 0.0084 |
| 21317b7 | 0.8906 (11048) | 0.8869 (9410) | 0.8757 (620) | 0.5886 (3438) | 0.5951 (214 / 472) | 0.5947 | -0.0004 |
| d716534 | 0.4939 (6127) | 0.4747 (5037) | 0.8489 (601) | 0.3256 (1902) | **0.6259** (231 / 477) | 0.6390 | 0.0131 |
| H_0 44eb003 | **0.8930** (11078) | 0.8872 (9413) | 0.7895 (559) | 0.5934 (3466) | 0.4607 (204 / 239) | 0.4786 | 0.0179 |

All values are [M] (`runs/rrsi_r1/test/analysis.json`, per-set runs in `runs/rrsi_r1/test/<set>/`).
21317b7, d716534 and H_0 reproduce their T_kq, T_rt and KLUE hits in `runs/rrsi_rule/test/`
exactly [M]. Further details, all [M]:

- T_kq2 R@3 / MRR: R1F 0.9620 / 0.9283, 21317b7 0.9622 / 0.9285, d716534 0.9553 / 0.7253, H_0
  0.9630 / 0.9299. Every arm answers 12404 of the 12405 questions.
- T_rt answerable / noanswer: R1F and 21317b7 both 0.936 / 0.754, d716534 0.873 / 0.801, H_0
  0.856 / 0.657.
- KLUE lexical / paraphrase / noanswer: R1F 0.745 / 0.796 / 0.201.

### Sign tests against the final

The tests are exact, two-sided and per query. "Better" counts the queries R1F gets right and the
arm gets wrong; "worse" counts the reverse. ID covers combo2 test and LoCoMo test.

| arm | T_kq2 | T_kq | T_rt | KLUE full | ID |
|---|---|---|---|---|---|
| 21317b7 | 2 / 7, p = 0.18 | 0 / 6, **p = 0.031** (21317b7 better) | 0 / 0, p = 1 | 2 / 5, p = 0.45 | 20 / 14, p = 0.39 |
| d716534 | 5048 / 132, **log10 p = -1293.5** | 4473 / 106, **log10 p = -1160.7** | 51 / 32, **p = 0.0475** | 2548 / 1015, **p = 4.8e-150** | 35 / 51, p = 0.105 |
| H_0 | 80 / 115, **p = 0.015** (H_0 better) | 65 / 74, p = 0.50 | 89 / 28, **p = 1.4e-8** | 61 / 92, **p = 0.015** (H_0 better) | 301 / 52, **p = 9.5e-44** |

All values are [M].

## Verdicts

| | criterion | numbers | verdict |
|---|---|---|---|
| H1 | final ID S >= 0.6159 | 0.5981, short by 0.0178 [M]. On ID, d716534 is right on 51 queries R1F misses and R1F on 35 that d716534 misses, p = 0.105 [M] | **fails** [M] |
| H2 | final T_kq2 >= H_0's - 0.01, and above d716534's (significant) | 0.8902 >= 0.8930 - 0.01 = 0.8830; above 0.4939 with 5048 / 132 [M] | **holds** [M] |
| H3 | final T_rt >= 21317b7's - 0.005 | 0.8757 = 0.8757, with the same 708 outcomes [M] | **holds** [M] |
| H4 | final evolve-to-ID drop <= 0.0131 | 0.6065 - 0.5981 = 0.0084 [M] | **holds** [M] |
| H5 | final KLUE >= 0.584 | 0.5881 [M] | **holds** [M] |
| H6 | at least one of rounds 5-7 accepts | r5A, r6B, r7A [M] | **holds** [M] |

What the results say:

- The live rounds moved evolve S by +0.0118 and ID by +0.0030 [M]. The ID gap to R0's final
  narrowed from 0.0308 to 0.0278, but H1 needs a gap of 0.0100 or less. Closing it at the evolve-to-ID
  rate of these rounds would have taken about 0.07 more evolve S [I]. The three accepted rounds
  produced 0.0118.
- Most of the evolve gain did not carry over to ID. r7A gained +0.0091 on evolve S and +0.0025 on
  ID [M], and the final's drop grew from -0.0004 to 0.0084 [M]. That is still under R0's 0.0131,
  so H4 holds [M]. Of the final's evolve gain, 18 more LoCoMo dev hits came from r7A
  (462 to 480) against 5 more on LoCoMo test (473 to 478) [M].
- Out of distribution, the rounds changed almost nothing. R1F and 21317b7 give identical T_rt
  outcomes (r7A's handoff acts only in attributed stores, which T_rt lacks, and r6B's dedup is
  bypassed by identity roots [I]). R1F loses a handful of KorQuAD and KLUE queries to 21317b7:
  9 + 6 + 5 against 2 + 0 + 2, and only T_kq (0 / 6) reaches p < 0.05 [M]. V_kq (4614 questions)
  did not register this, being at 0.8992 for every candidate [M].
- Against H_0, R1F is behind on the fresh KorQuAD set (0.8902 against 0.8930, p = 0.015) and on
  KLUE (p = 0.015). It is far ahead on T_rt (+0.086) and ID (+0.137) [M]. The KorQuAD gap stays
  inside H2's 0.01 margin.

## Deviations

- **Probe scripts in the proposers.** Proposers swept constants on evolve with probe scripts
  outside the per-candidate check budget. In round 7, A went beyond its 8-check budget this way.
  The judged evolve S comes from the orchestrator's 3-run evaluation in every case, not from these
  probes [M]. Because the constants were picked on evolve itself, part of r7A's evolve gain is
  selection on the evolve set, which fits the small ID transfer [I].
- **r7B's critic repair.** r7B carried one critic repair, a one-line change to a docstring example
  (e6bed0d on 7a131e6). The orchestrator applied it, not the proposer. It changes no behaviour [I].
  r7B was rejected on V_rt in any case [M].
- **Load during rounds 5-6.** The proposers' own evolve checks in rounds 5 and 6 ran under parallel
  load, so the C values in their commit messages differ from the judged ones. The judged C is the
  orchestrator's 3-run median [M].
- **KLUE full under the 5 GB cap.** The first KLUE full attempts for R1F, 21317b7 and H_0 failed
  with MemoryError in `hs_temporal.build_links` (`runs/rrsi_r1/test/full/batches.log`) [M]. On a
  query with a time window it materialises every pair of the 5310 same-run paragraphs (about 28M
  links). The earlier KLUE runs had no cap. `bench.rrsi_ood_diag` now swaps in
  `lazy_build_links`, which produces the same output: each node's links are generated in the
  original order and cut by `heapq.nsmallest`, which equals `sorted(...)[:10]`, and the result is
  memoised per episode set. `tests/test_rrsi_ood_diag_links.py` checks it equal to `build_links`
  on 100 random stores and on a one-run store. All four KLUE runs used it [M]. It is exact by
  construction and test [M], and the three repeated arms reproduce their earlier KLUE hits
  (3438, 1902, 3466) [M]. The T_kq2, T_kq and T_rt runs predate the swap and reproduce the earlier
  T_kq and T_rt hits too [M]. The task asked for chunking. Splitting the queries would not help,
  because the memory is spent on one query's link graph, and splitting the store would change the
  measurement [I].
- **ID reused, not re-run.** R1F's ID is `runs/rrsi_r1/r8_id.json`, run at the branch head
  (harness tree identical to b4fa5df's, digest 1495fb0b3720a53f). The other arms' ID comes from
  `runs/rrsi_rule/test/id_*.json`, with the same commits and the same set [M]. ID is deterministic
  for these harnesses: the rule rerun reproduced earlier ID runs query by query
  (`docs/bench/rrsi_rule.md`) [M].
- **Identity roots on the test sets.** All OOD runs use identity roots, as V_kq, V_rt and every
  earlier OOD run do. R1F's r6B dedup is therefore not exercised on T_kq2, T_kq, T_rt or KLUE [M].
- **T_kq and T_rt are not clean.** T_kq was seen once and T_rt twice, as the criteria note. KLUE has
  been seen. T_kq2 had never been used before this run [M].

## Commands (from the repository root)

    S=/path/to/scratch   # holds kq_train/ (KorQuAD_v1.0_train.json) and krt_raw/ (Ko-RealtimeQA)
    python -I bench/korquad.py $S/kq_train --train --offset 1120 --n 300   # T_kq2 counts
    # one arm on one set (sets t_kq2 t_kq t_rt full; arms R1F=b4fa5df, 21317b7, d716534, H_0=44eb003)
    prlimit --data=5368709120 python -m bench.rrsi_ood_diag --data t_kq2 --commits b4fa5df \
        --ablations base --jobs 1 --korquad $S/kq_train \
        --dump $S/r1_dump/t_kq2_R1F.jsonl --json runs/rrsi_r1/test/t_kq2/R1F.json
    #   t_kq: --korquad $S/kq_train; t_rt: --realtimeqa $S/krt_raw; full: neither
    # table, sign tests against R1F, H1-H6 (reads the dumps named <set>_<arm>.jsonl)
    python -m bench.rrsi_r1_test analyse --dump $S/r1_dump
    # rounds (orchestrator CLI): python -m bench.rrsi_r1 {context,val,judge,heldout,status}

## Code and tests

- `bench/korquad.py`: `T_KQ2 = (1120, 300)`. `bench.rrsi_ood_diag --data t_kq2` and
  `lazy_build_links`. `bench/rrsi_r1_test.py` computes the table, the sign tests and H1-H6.
- Tests: `tests/test_korquad_data.py` covers T_kq2's ranks, its store, the even-rank calibration
  and its disjointness from T_kq, using inline fixtures and no network.
  `tests/test_rrsi_ood_diag_links.py` covers the link equivalence.
- Full pytest: 571 passed, 7 skipped [M].
- No KorQuAD, Ko-RealtimeQA or KLUE text is committed, and no file under `runs/rrsi_r1/test/`
  contains a Hangul character [M].
