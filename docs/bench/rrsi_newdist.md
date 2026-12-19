# RRSI new-distribution test: Ko-RealtimeQA policy news

Criteria: `docs/bench/rrsi_newdist_criteria.md` (fixed before any code at 41546eb, unchanged).
Measurement only: no arm is changed, nothing is wired into run.py or roles, no number here fed
any choice.

Every number is **[M]** measured (files under `runs/rrsi_newdist/ood/`, or the cited earlier
runs) or **[I]** inferred.

## Data

Ko-RealtimeQA, commit f8f46b5, months 2026-06 to 2026-11: 1478 articles (256, 272, 242, 251,
227, 230) and one question per article, the question's id the article's id [M]. Read: only
`release/<month>/<yyyymm>_source.jsonl` and `<yyyymm>_qa_public.jsonl` (answers blank), as JSON
lines, after the sha256 check of all twelve files against the criteria's table (all twelve match)
[M]. The answer files and the retrieval files were never opened; nothing in the clone was run.
Neither the data nor a converted copy is committed; the result files hold ids and numbers only (no
Hangul character in any file under `runs/rrsi_newdist/`) [M].

Attribution: the articles and questions are from Ko-RealtimeQA (Upstage,
github.com/UpstageAI/Ko-RealtimeQA), licensed CC BY 4.0; the articles are korea.kr policy news
(KOGL type 1). Only derived numbers appear here; the data was not changed or redistributed.

## Task (bench/realtimeqa.py, `--data realtimeqa` of bench.rrsi_ood_diag)

- Store: one memory per article, title + newline + text, no date, run 1. The 493 articles with the
  smallest sha256 of the UTF-8 id (ceil(1478 / 3)) are left out: 985 memories [M].
- Queries: all 1478 questions, now 2. Answerable 985 (gold = own article), noanswer 493 (gold
  empty) [M].
- Calibration: the questions at even rank of sha256(id) over all 1478: 739 (answerable 492,
  noanswer 247); test 739 (493, 246); every question is scored [M].
- Metrics as `bench.rrsi_ood_diag`: acc@1 (top group holds gold, or no gold and the harness
  abstains), per-kind acc, hit@1 and R@3 / MRR of the answerable queries, fitted params. H_0 runs
  with identity roots (the dedup call replaced, as in every earlier OOD run); the other arms have
  no dedup.

## Results per arm

| arm | commit | acc@1 | answerable | noanswer | hit@1 | R@3 | MRR | answered | dev acc@1 | fitted params |
|---|---|---|---|---|---|---|---|---|---|---|
| H_0 | 44eb003 | 0.7578 (1120) | 0.858 (845) | 0.558 (275) | 0.9391 (925) | 0.9898 | 0.9648 | 1104 | 0.7537 | threshold 0.49999 |
| F_old | d716534 | 0.8004 (1183) | 0.821 (809) | 0.759 (374) | 0.8721 (859) | 0.9898 | 0.9305 | 1033 | 0.8106 | attr 1.0, gate 0.5, thr 0.8354, thr_w 0.8392 |
| F_fix | ac58822 | 0.8234 (1217) | 0.856 (843) | 0.759 (374) | 0.9107 (897) | 0.9919 | 0.9505 | 1033 | 0.8322 | attr 1.0, gate 0.5, thr 0.8354, thr_w 0.8392 |
| N (F_nohop) | 034dc62 | 0.8309 (1228) | 0.867 (854) | 0.759 (374) | 0.9218 (908) | 0.9919 | 0.9561 | 1033 | 0.8390 | attr 1.0, gate 0.5, thr 0.8354, thr_w 0.8392 |
| K1 | 8da3b53 | 0.8491 (1255) | 0.870 (857) | 0.807 (398) | 0.9310 (917) | 0.9888 | 0.9605 | 991 | 0.8471 | attr 1.0, gate 0.7, thr 0.9747, thr_w 0.9992 |
| K3 | 7528425 | **0.8498** (1256) | 0.870 (857) | 0.809 (399) | 0.9310 (917) | 0.9898 | 0.9606 | 990 | 0.8484 | attr 1.0, gate 0.7, thr 0.9873, thr_w 0.9992 |
| K4 | e79c818 | 0.8363 (1236) | 0.865 (852) | 0.779 (384) | 0.9218 (908) | 0.9919 | 0.9561 | 1014 | 0.8403 | attr 1.0, gate 0.7, thr 0.9918, thr_w 0.9992, score evidence |

All [M] (`runs/rrsi_newdist/ood/realtimeqa_{a,b,c,d}.json`, `.log`; n 1478, answerable 985,
noanswer 493). About 1.5 min per arm, two at a time.

Hop detail [M]: F_old's second hop fired on 99 queries (54 answerable); in 49 of them gold was the
bridge the hop displaced, never the hop's memory, which is exactly F_old's hit@1 gap to N (908 -
859 = 49). F_fix's link-share check blocked 77 hops and let 22 fire (11 answerable, gold the
displaced bridge in all 11 = N's 908 - F_fix's 897). The hop costs ranking here as on KorQuAD, but
no hop arm's decision differs from N's (same params, same 374 noanswer hits) [M].

## Sign tests (exact, two-sided, on the queries where the two arms differ)

| comparison | outcome | first better | second better | p |
|---|---|---|---|---|
| F_old vs H_0 | acc@1, all | 205 | 142 | 0.00085 |
| N vs H_0 | acc@1, all | 213 | 105 | 1.4e-9 |
| K4 vs N | noanswer acc (493) | 12 | 2 | 0.013 |
| K1 vs N | hit@1 (985 answerable) | 32 | 23 | 0.28 |
| K4 vs N | acc@1, all | 12 | 4 | 0.077 |
| K4 vs K1 | acc@1, all | 26 | 45 | 0.032 |
| K4 vs K3 | acc@1, all | 25 | 45 | 0.023 |
| F_fix vs F_old | acc@1, all | 34 | 0 | 1.2e-10 |
| F_fix vs H_0 | acc@1, all | 212 | 115 | 9.0e-8 |
| N vs F_old | acc@1, all | 45 | 0 | 5.7e-14 |
| K1 vs N | acc@1, all | 52 | 25 | 0.0028 |
| K4 vs N | answerable acc | 0 | 2 | 0.5 |

All [M] (`runs/rrsi_newdist/ood/analysis.json`, `analyse.py`, from the per-query dumps).

## Expectations

| E | rule | numbers | verdict |
|---|---|---|---|
| E1 | F_old acc@1 < H_0 - 0.05 = 0.7078 | F_old 0.8004 > H_0 0.7578; F_old better on 205 vs 142 differing queries, p = 0.00085 (the opposite direction) [M] | **fails** |
| E2 | N acc@1 >= H_0 - 0.01 = 0.7478 | N 0.8309; better on 213 vs 105, p = 1.4e-9 [M] | **holds** |
| E3 | K4 noanswer > N's, significant | 0.779 (384) vs 0.759 (374); 12 vs 2, p = 0.013 [M] | **holds** |
| E4 | K1 hit@1 >= N's | 0.9310 (917) vs 0.9218 (908); 32 vs 23, p = 0.28 (not significant) [M] | **holds** |
| E5 | K4 acc@1 >= max(N, K1, K3) - 0.01 = 0.8498 - 0.01 = 0.8398 | K4 0.8363, short by 0.0035 (about 6 queries); K3 better than K4 on 45 vs 25, p = 0.023; K1 on 45 vs 26, p = 0.032 [M] | **fails** |
| E6 | Spearman(evolve S, acc@1 here) > 0 over the seven arms | rho = -0.218 [M] | **fails** |

E6 inputs (evolve S [M], from committed runs): H_0 0.4786 (`runs/rrsi_coord/frontier.json`,
trajectory t = 0, commit 44eb003); F_old 0.6390 (`runs/rrsi/r7/A/eval.json`, d716534); F_fix
0.6390 (`runs/rrsi_hopfix/r7/eval.json`); N 0.6256, K1 0.6152, K3 0.6117, K4 0.6256
(`runs/rrsi_coord/<arm>/eval.json`). Ranks with ties averaged: S 1, 6.5, 6.5, 4.5, 3, 2, 4.5;
acc@1 1, 2, 3, 4, 6, 7, 5 (H_0, F_old, F_fix, N, K1, K3, K4). H_0 is last on both and alone keeps
rho from being strongly negative: over the six later arms rho = -0.971 [M] (logged only, not a
criterion).

## What this says

- The hop's acc@1 collapse (KLUE, KorQuAD) does not recur here: F_old beats H_0 by 0.043 [M].
  The hop still costs ranking (49 hit@1, exactly its displaced bridges), and F_fix and N recover
  it in steps (F_old < F_fix < N; F_fix beats F_old on 34 vs 0 differing queries, N on 45 vs 0) [M]. F_old beats H_0 on
  the decision: H_0's fit answers 1104 of 1478 and gets noanswer 0.558, the later arms' coverage
  gate 0.759 [M]; H_0 has the best ranking of all arms (hit@1 0.9391, MRR 0.9648) [M]. So "the
  hop collapses OOD" is a Wikipedia finding; "the hop costs ranking OOD" holds off Wikipedia [I].
- Removing the hop (N) is safe here (E2), and N is the best of the three hop arms [M].
- Coord: off Wikipedia the coord factor does not help ranking (K1 >= N, E4, not significant), and
  removing it helps acc@1 overall (K1 vs N 52 vs 25, p = 0.0028), mostly through the decision
  (noanswer 0.807 vs 0.759) [M]. This matches KLUE (K1 > N) and not KorQuAD (where the coord
  factor was worth 0.006-0.009) [M].
- K4's decision fix helps no-answer queries significantly (E3) and keeps N's rankings (same hit@1,
  R@3, MRR), but it lands between N and K1/K3, as on KLUE, and under the E5 margin [M]. The rule's
  pick is worse here than the coord-free arms it rejected (E5 fails, K3 and K1 significant) [M].
- Evolve S does not order the arms here (E6, rho -0.22): the arms selected for higher evolve S
  (F_old, F_fix, N/K4) are below the coord-free arms the rule rejected (K1, K3) [M]. Seven arms
  make it a weak test, as the criteria say [I].

## Deviations

- The criteria write the files as `<month>_source.jsonl`; in the clone they are
  `release/2026-06/202606_source.jsonl` etc. (month without the hyphen). The sha256 table matched
  every file as written, so only the name pattern differs.
- E6: the criteria take F_old's S from `runs/rrsi_hopfix`; there is no F_old evolve file there
  (docs/bench/rrsi_hopfix.md cites F_old from rrsi.md), so F_old's S is from
  `runs/rrsi/r7/A/eval.json` (commit d716534, S 0.63896, equal to F_fix's). H_0's S is from the
  trajectory in `runs/rrsi_coord/frontier.json` (no H_0 eval.json under runs/rrsi_coord). Ties in
  S (F_old = F_fix, N = K4) take average ranks.
- "The smallest third (493 of 1478)" is implemented as ceil(n / 3) (= 493); the loader also
  refuses any count other than 1478 articles and 493 held out on the real data.
- `bench.rrsi_ood_diag` gained `--dump` (per-query id, split, kind, gold rank, hit, answered,
  correct) for the sign tests. The dumps are kept outside the repository
  (scratch directory), as asked, though they hold ids and numbers only; `analysis.json` holds the
  derived counts.
- Beyond the criteria, the sign-test table adds F_fix vs F_old / H_0, N vs F_old, K1 vs N (acc@1)
  and K4 vs N (answerable); they decide nothing.

## Commands (from the repository root)

    python -I bench/realtimeqa.py /path/to/Ko-RealtimeQA        # sha256 of all 12 files, counts
    for c in "a H_0,F_old" "b F_fix,N" "c K1,K3" "d K4"; do set -- $c
      python -m bench.rrsi_ood_diag --data realtimeqa --realtimeqa /path/to/Ko-RealtimeQA \
        --commits $2 --ablations base --jobs 2 --dump /path/outside/realtimeqa_$1.jsonl \
        --json runs/rrsi_newdist/ood/realtimeqa_$1.json        # about 2 min each
    done
    python runs/rrsi_newdist/ood/analyse.py /path/outside runs/rrsi_newdist/ood/analysis.json

`/path/to/Ko-RealtimeQA` is a clone of github.com/UpstageAI/Ko-RealtimeQA at f8f46b5 (or its
`release/` directory). Delete old dump files before a rerun (`--dump` appends).

## Code and tests

- `bench/realtimeqa.py`: sha256 table, `read_checked` (every file checked before any is parsed),
  `convert`, `load`, `held_out`. `bench/rrsi_ood_diag.py`: `--data realtimeqa --realtimeqa PATH`,
  `--dump`, `per_query`; the K1/K3/K4 aliases were already there.
- `tests/test_realtimeqa_data.py` (inline fixture, no network, no real data): held-out third by
  id hash with empty gold, title + newline + text and no date, even-hash-rank dev, mismatched or
  duplicate ids refused, every hash and the criteria's counts checked, the answer and retrieval
  files never read, the diag store shape and CLI, and one `run_one` on the fixture in a fresh
  process with the dump.
- Full pytest: 549 passed, 5 skipped [M].
