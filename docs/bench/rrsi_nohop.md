# RRSI hop-removal rerun: replay, ID, OOD

Criteria: `docs/bench/rrsi_nohop_criteria.md` (fixed before any code, unchanged). Background:
`docs/bench/rrsi_hopfix.md` (the V1 hop fix closed only part of the out-of-distribution loss).

Every number is **[M]** measured (files under `runs/rrsi_nohop/`, or the cited earlier runs) or
**[I]** inferred. Nothing was tuned on any number here: the replay is fixed edits judged by the
unchanged rule, and no OOD run started before the replay final was committed and pushed (43b3882).

## Replay (judged by the unchanged `brain/calc/rrsi_select.py`)

Separate frontier and history: `runs/rrsi_nohop/frontier.json`, `history.jsonl`, seeded as phase 1
seeded `runs/rrsi_hopfix/`: rounds 0-2 of the history copied, trajectory up to t = 3, incumbent
the r2 harness 62c985d (31759a0 plus a docstring repair, the accepted round-2 commit) re-evaluated
here (S 0.5769, identical to every earlier measurement; C 598 ms replaces the recorded C so that
round 3's dC compares two measurements on this box). `runs/rrsi/` and `runs/rrsi_hopfix/` are
untouched.

The replay commits are on branch `nohop/replay` (merged into this branch in a1339e8):

- round 3: ce7feee's bundle without the hop. The other two edits (Korean stop-morphemes, the
  looser recency cohort) are as in ce7feee; the hop is removed outright with its code: `graph.py`,
  the proper-noun index (`store["proper"]`, used by nothing else), and the chain in `search`
  (the ranking and the coverage/attribution of the top group are as they were before round 3).
  Behaviour equals V0 (`second_hop` returns []): the same evolve S 0.5919 and the same per-set hits
  as V0 in phase 1 [M].
- rounds 4-7: the accepted original commits cherry-picked in order (cdfd485; 1f9cca8; 41a0f83;
  c08ab24 + d716534 squashed, as the round-7 candidate was evaluated after its critic repair).
  Rounds 4 and 7 conflicted only around `second_hop`; each conflict was resolved by keeping the
  incoming edit and dropping the hop (round 4: its `[graph]` question-to-reply handoff stays, the
  hop's named-author link rule goes; round 7: the identity-group ranking without the chain).
  Rounds 5 and 6 applied cleanly. Each candidate's diff against the replay incumbent passed
  `rrsi_select screen` (no violations; warnings only on literal words already in the originals).

| round | edit (original commit) | replay commit | evolve S | dS | C ms | dC | shaped | accepted? |
|---|---|---|---|---|---|---|---|---|
| r2 incumbent | (62c985d) | 62c985d | 0.5769 | | 598 | | | start |
| 3 | stop-morphemes + recency cohort, **no hop** (ce7feee minus hop) | 1e53c48 | 0.5919 | +0.0150 | 612 | +0.024 | +2.95 | yes |
| 4 | header-as-metadata index + question-to-reply handoff (cdfd485) | 88a84ca | 0.6020 | +0.0101 | 586 | -0.043 | +2.61 | yes |
| 5 | English tokenizer fixes (1f9cca8) | 6ce4583 | 0.6117 | +0.0096 | 590 | +0.007 | +1.91 | yes |
| 6 | coord factor, Q_DISCOUNT 1.0 (41a0f83) | e93ca49 | 0.6256 | +0.0140 | 595 | +0.009 | +2.78 | yes |
| 7 | identity groups, dedup removed (c08ab24 + d716534) | 034dc62 | 0.6256 | +0.0000 | 8.8 | -0.985 | +1.97 | yes |

All [M] (`runs/rrsi_nohop/r<t>/eval.json`, `judge.json`, `eval.log`). Every edit is accepted on the
shaped score (dS under delta 0.0424 each time, as in the original run and in phase 1); nothing was
dropped. Per set (evolve): r3 combo2 229/300, LoCoMo 415/987; r4 229, 435; r5 229, 454; r6 and r7
231, 475 [M].

**Replay final: 034dc62** (= this branch's `brain/calc/harness/`, digest 8d61a0669568d50e).
Evolve S **0.6256** [M] (combo2 dev 231/300, LoCoMo dev 475/987), C 8.8 ms per query [M]. Against
the hop-fix final (ac58822, S 0.6390, combo2 239, LoCoMo 475): the hop was worth 8 evolve combo2
hits (multihop 9/17 there, 0/17 here) and nothing on LoCoMo [M]. Its harness code differs from
08120a7 (d716534 with `second_hop` returning []) only in removed dead code [M: `git diff 08120a7
034dc62 -- brain/calc/harness/`], and every ID outcome below equals 08120a7's [M].

Load: the r2 re-evaluation ran next to round 3, round 4 next to round 5, round 6 next to round 7
(round 7 takes 41 s, so round 6 ran alone for the rest); load about 3-4 on 4 cores while two ran
[M, `eval.log` start/end lines]. Rounds 4 and 5 were started together on the assumption that round
4 would be accepted (it was, so round 5's base was right); no judgment was near the cost-rule
boundary (smallest shaped score +1.91).

## ID held-out (`--set id --runs 1 --jobs 2`, logged only)

| arm | harness | ID S | combo2 test | LoCoMo test | evolve S | evolve - ID |
|---|---|---|---|---|---|---|
| H_0 (rrsi.md) | 44eb003 | 0.4607 | 204/300 | 239/990 | 0.4786 | 0.0179 |
| dev-argmax chain (rrsi.md) | | 0.4747 | 203/300 | 270/990 | 0.4804 | 0.0057 |
| F_old / F_fix (rrsi_hopfix.md) | d716534 / ac58822 | 0.6259 | 231/300 | 477/990 | 0.6390 | 0.0131 |
| **F_nohop, replay final** | 034dc62 | **0.6092** | 221/300 | 477/990 | 0.6256 | **0.0164** |

All [M] (`runs/rrsi_nohop/id/final_id.json`, logged in `runs/rrsi_nohop/heldout.jsonl` as round 8;
C 4.8 ms). The per-query outcomes equal `runs/rrsi_hopfix/id/old_nohop_id.json` (08120a7) exactly
[M]. Removing the hop costs 10 combo2 test hits (231 -> 221) and nothing on LoCoMo [M].

## OOD

Measured with `bench/rrsi_ood_diag.py` (identity roots for H_0, as in the diagnosis; calibration on
the dev half, every query scored). F_nohop = 034dc62 (label `F_nohop`).

### Fresh set: KorQuAD 1.0 train sample (280 articles, 1985 paragraphs, 12813 questions)

Fetched into a new empty directory with `python -I bench/korquad.py <dir> --fetch --train`, sha256
40d51158... checked [M] (the copy in `dl_kqt/` has the same hash [M]); 1420 articles in the file
[M]. Sample per the criteria: the 280 articles with the smallest sha256 of the UTF-8 title, one
store of all their paragraphs; calibration on even hash rank (140 articles, 6298 questions), all
12813 questions scored; one group of identical paragraphs (either copy is gold, as for dev). All
answerable, so every fit answers everything (threshold -inf) and acc@1 = hit@1 [M].

| arm | acc@1 | R@3 | MRR | hit@1 | fitted params | answered | dev acc@1 | hop fired | blocked by V1 |
|---|---|---|---|---|---|---|---|---|---|
| H_0 44eb003 | 0.8772 (11239) | 0.9528 | 0.9179 | 0.8772 | threshold -inf | 12813 | 0.8908 | - | - |
| F_old d716534 | 0.4865 (6234) | 0.9482 | 0.7182 | 0.4865 | attr 1.0, gate 0, thr -inf, thr_w -inf | 12813 | 0.4754 | 5804 | - |
| F_fix ac58822 | 0.6543 (8384) | 0.9510 | 0.8045 | 0.6543 | attr 1.0, gate 0, thr -inf, thr_w -inf | 12813 | 0.6423 | 3336 | 2468 |
| **F_nohop 034dc62** | **0.8807** (11285) | 0.9561 | 0.9208 | 0.8807 | attr 1.0, gate 0, thr -inf, thr_w -inf | 12813 | 0.8930 | - | - |

All [M] (`runs/rrsi_nohop/ood/korquad_train.json`, `.log`). One kind (answerable) only. Where the
hop fired: F_old gold = hop 2 of 5804, gold = displaced bridge 5053, lower 749; F_fix gold = hop 0
of 3336, bridge 2901, lower 435; where V1 blocked (2468) gold is at rank 1 in 2152 [M]. Fired +
blocked for F_fix = 5804 = F_old's fires [M], as on dev.

### KorQuAD 1.0 dev (seen; 140 articles, 964 paragraphs, 5774 questions)

| arm | acc@1 | R@3 | MRR | hit@1 | fitted params | answered |
|---|---|---|---|---|---|---|
| H_0 44eb003 (hopfix) | 0.9034 (5216) | 0.9718 | 0.9387 | 0.9034 | threshold -inf | 5772 |
| F_old d716534 (hopfix) | 0.5220 (3014) | 0.9688 | 0.7444 | 0.5220 | attr 1.0, gate 0, thr -inf, thr_w -inf | 5772 |
| F_fix ac58822 (hopfix) | 0.6888 (3977) | 0.9728 | 0.8303 | 0.6888 | attr 1.0, gate 0, thr -inf, thr_w -inf | 5772 |
| **F_nohop 034dc62** | **0.9054** (5228) | 0.9749 | 0.9407 | 0.9054 | attr 1.0, gate 0, thr -inf, thr_w -inf | 5772 |

All [M]; "(hopfix)" rows cited from `runs/rrsi_hopfix/ood/korquad.json`, F_nohop from
`runs/rrsi_nohop/ood/korquad_dev.json` (dev acc@1 0.9012, 2828/3138). F_nohop equals the
`hop_off` ablation of F_old and of F_fix there on every reported number [M].

### KLUE-MRC dev (seen; 5841 queries, calibration half 2919)

| arm | acc@1 | lexical | paraphrase | noanswer | R@3 | MRR | hit@1 | fitted params | answered |
|---|---|---|---|---|---|---|---|---|---|
| H_0 44eb003 (diag) | 0.5934 (3466) | 0.754 | 0.803 | 0.200 | 0.9147 | 0.8764 | 0.8278 | threshold 0.4967 | 4930 |
| F_old d716534 (hopfix) | 0.3256 (1902) | 0.103 | 0.199 | 0.730 | 0.8865 | 0.6329 | 0.3678 | attr 1.0, gate 0.6, thr 0.9141, thr_w -inf | 1791 |
| F_fix ac58822 (hopfix) | 0.4052 (2367) | 0.427 | 0.561 | 0.243 | 0.8957 | 0.7402 | 0.5721 | attr 1.0, gate 0.6, thr 0.7749, thr_w -inf | 4463 |
| **F_nohop 034dc62** | **0.5554** (3244) | 0.746 (1819/2437) | 0.836 (1314/1571) | 0.061 (111/1833) | 0.9039 | 0.8575 | 0.7984 | attr 1.0, gate 0.4, thr 0.6442, thr_w 0.7819 | 5544 |
| F_old, hop and coord removed (diag) | 0.5867 (3427) | 0.737 | 0.787 | 0.215 | 0.9144 | 0.8701 | 0.8159 | attr 1.0, gate 0, thr 0.9942, thr_w 0.9962 | 4866 |

All [M]. "(diag)" from `runs/rrsi/ood_diag/full.json`, "(hopfix)" from
`runs/rrsi_hopfix/ood/klue_full.json`, F_nohop from `runs/rrsi_nohop/ood/klue_full.json`. F_nohop
dev acc@1 0.5618 (1640/2919), equal to the best cell of its grid; plain top-score threshold 0.5605
dev, 0.5549 all [M]. F_nohop reproduces the diagnosis's "F_old, hop removed" row exactly (3244,
same per-kind hits, R@3, MRR, params, answered) [M].

## Verdicts

| criterion | rule | numbers | verdict |
|---|---|---|---|
| G1 | ID held-out of F_nohop > H_0 | 0.6092 > 0.4607 (+0.1485) [M] | **holds** |
| G2 | fresh sample F_nohop >= H_0 - 0.01 | 0.8807 >= 0.8772 - 0.01 = 0.8672 (+0.0035 above H_0) [M] | **holds** |
| G3 | fresh sample F_nohop > F_fix | 0.8807 > 0.6543 (+0.2264, +2901 questions) [M] | **holds** |
| G4 | KLUE F_nohop >= 0.594 - 0.01 = 0.584 | 0.5554; short by 0.0286 [M] | **fails** |
| G5 | KorQuAD dev F_nohop >= 0.9034 - 0.01 = 0.8934 | 0.9054 [M] | **holds** |
| G6 | evolve-to-ID drop of F_nohop <= 0.0057 | 0.6256 - 0.6092 = 0.0164 [M] | **fails** |

What this says:

- Removing the hop restores KorQuAD: on the fresh train sample F_nohop is 0.0035 above H_0 and on
  dev 0.0020 above it [M]; the rest of the r3-r7 edits are neutral on KorQuAD-style stores [I].
- KLUE stays 0.038 under H_0 (0.5554 vs 0.5934) [M]. The loss is in noanswer (0.061 vs 0.200;
  answered 5544 vs 4930), while lexical is about level and paraphrase is above H_0 [M]. Removing
  the coord factor as well gives 0.5867 in the diagnosis [M], so the rest of the gap is mostly the
  round-6 coord factor's effect on the answer decision [I]; this rerun did not touch it (no new
  proposals).
- G6: dropping the hop costs 8 evolve combo2 hits but 10 ID combo2 hits, so the evolve-to-ID drop
  grows from 0.0131 (F_fix) to 0.0164 [M]. The hop's ID gain was real; its OOD loss was larger.

## Commands (from the repository root)

    # replay: one worktree per candidate (git worktree add --detach ../X <sha>), then
    python -m bench.rrsi_eval --set evolve --harness-root ../X --runs 3 --jobs 2 --label A \
        --commit <sha> --edits runs/rrsi_nohop/r<t>/edits.json --diff runs/rrsi_nohop/r<t>/diff.patch \
        --traces 25 --traces-out runs/rrsi_nohop/r<t>/traces.json --json runs/rrsi_nohop/r<t>/eval.json
    python -m brain.calc.rrsi_select --runs-dir runs/rrsi_nohop judge --round <t> \
        --candidates runs/rrsi_nohop/r<t>/eval.json            # about 21 min per round (r7: 41 s)
    # ID held-out of the final
    python -m bench.rrsi_eval --set id --harness-root ../X --runs 1 --jobs 2 --label replay_final \
        --commit 034dc62... --json runs/rrsi_nohop/id/final_id.json
    python -m brain.calc.rrsi_select --runs-dir runs/rrsi_nohop heldout --round 8 \
        --json runs/rrsi_nohop/id/final_id.json
    # OOD
    python -I bench/korquad.py /path/to/empty_dir --fetch --train   # download, check sha256, counts
    python -m bench.rrsi_ood_diag --data korquad --korquad /path/to/empty_dir --korquad-set train \
        --commits H_0,F_old,F_fix,F_nohop --ablations base --jobs 2 \
        --json runs/rrsi_nohop/ood/korquad_train.json            # about 20 min
    python -m bench.rrsi_ood_diag --data korquad --korquad /path/to/dev_dir --commits F_nohop \
        --jobs 1 --json runs/rrsi_nohop/ood/korquad_dev.json      # about 1 min
    python -m bench.rrsi_ood_diag --data full --commits F_nohop --jobs 1 \
        --json runs/rrsi_nohop/ood/klue_full.json                 # about 22 min

`judge` refuses a round already in the history; to re-judge, start from a copy of
`runs/rrsi_nohop/` with the round's records and trajectory entry removed. Seeding the frontier
(done once): rounds 0-2 of `runs/rrsi_hopfix/history.jsonl`, `runs/rrsi_hopfix/frontier.json` cut
to t = 3 with the r2 entry's C and the incumbent taken from `runs/rrsi_nohop/base_r2/eval.json`.

## Code and tests

- `brain/calc/harness/`: the replay final; `graph.py` deleted, no `second_hop`.
- `tests/test_rrsi.py`: the two tests whose subject is gone (the fixed hop follows a naming bridge;
  the link-share rule) are replaced by "no hop past a bridge that only names a link" (the bridge
  stays first, the other memory is not ranked) and "the hop code is gone"; the long-passage test
  is kept.
- `bench/korquad.py`: `load(path, which="train")` and `--train`: the train file (its own URL and
  sha256), the 280-article hash sample, even-rank calibration. `bench/rrsi_ood_diag.py`:
  `--korquad-set dev|train`, label `F_nohop`. Tests in `tests/test_korquad_data.py` with an inline
  fixture (sample selection, split, conversion, hash check, diag store), no network.
- Full pytest: 537 passed, 5 skipped [M].
- The KorQuAD files (raw or converted) are not committed. Check: the OOD result files and logs
  hold no Hangul at all, and no Hangul run of 10 or more characters in any file changed on this
  branch since cdecf61 occurs in a KorQuAD dev or train title, context, question or answer [M].

## Deviations

- The replay starts at 62c985d, the accepted round-2 commit, as phase 1 did; the kickoff named
  31759a0, which differs from it only in a docstring.
- Round 3 is judged as one bundle of its two remaining edits (as phase 1 judged the round-3 bundle).
- Rounds 4 and 5 were evaluated in parallel before round 4 was judged (see Load).
- Replay commits 6ce4583 and e93ca49 keep the original messages (cherry-pick `-x`).
- KorQuAD dev and KLUE were run with `--jobs 1` each, side by side (2 processes in all).
- The train sample is 1985 paragraphs and 12813 questions, about twice the dev set's size, not
  "near" it; the sample rule is the criteria's and was not changed.
