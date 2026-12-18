# RRSI hop-fix rerun, phase 1: the fix, the replay, evolve and ID

Criteria: `docs/bench/rrsi_hopfix_criteria.md` (fixed before any code, unchanged). Cause being
repaired: `docs/bench/rrsi_ood_diag.md` (the round-3 graph second hop puts a memory with no query
term above a bridge that already answers the query).

Every number is **[M]** measured (files under `runs/rrsi_hopfix/`) or **[I]** inferred. No KLUE or
KorQuAD data was read or run in this phase; the fix was designed on evolve traces only and chosen
on evolve S only; ID held-out was logged after the choice and never used to choose.

## Design (evolve only)

On evolve the r3 hop (ce7feee) fires on 14 queries, all in combo2 dev, never on LoCoMo [M]
(`runs/rrsi_hopfix/design/probe_r3.json`). On 11 multihop queries the hop target is gold at rank 1
(9 of them answered and correct; without the hop combo2 multihop is 0/17), and it also fires on 2
temporal queries (gold elsewhere) and 1 noanswer query [M]. In every case the bridge is a short identity statement ("고등학교 은사님 성함은 최병철
선생님이다"): 4 to 7 distinct tokens, exactly one link noun, and the link noun holds 0.16 to 0.28 of
the bridge's IDF mass [M] (`design/feat.py`). Bridge coverage of the query does not separate the
cases: the helpful bridges cover 0.21 to **1.0** of the query's IDF mass [M] (one helpful bridge,
"여자친구 오빠 이름은 이도현이다", holds every query term, because the query's "what did he ask"
part has no content morpheme).

What separates a bridge that only names the thing from one that answers: an identity bridge is
about the name, so the name is a large share of it; a passage that tells about the thing (and so
may answer the query by itself, as KLUE's gold paragraphs do per the diagnosis text) holds many
other words and the name is a small share. That is variant V1.

## Variants (built on the round-3 incumbent ce7feee; 3-run evolve, `--jobs 2`)

| variant | rule | commit | evolve S | combo2 dev | multihop | LoCoMo dev | C ms | diff lines |
|---|---|---|---|---|---|---|---|---|
| r3 original (reference, not a candidate) | hop as in ce7feee | ce7feee | 0.6052 | 237/300 | 9/17 | 415/987 | 664 | 0 |
| V0 hop removed | `second_hop` returns [] | 899cd6f | 0.5919 | 229 | 0 | 415 | 625 | 16 |
| **V1 link share** | hop only when the link nouns hold >= `LINK_SHARE` = 0.1 of the bridge's IDF mass (`graph.names_only`) | aa39beb | **0.6052** | 237 | 9 | 415 | 620 | 21 |
| V2 coverage | no hop when the bridge holds every query term (coverage = 1) | e3e3ab3 | 0.6036 | 236 | 8 | 415 | 609 | 6 |
| V3 placement | hop target right after the bridge (rank 2), not above it | 94af526 | 0.5919 | 229 | 0 | 415 | 638 | 10 |

All [M] (`runs/rrsi_hopfix/variants/*/eval.json`, `choice.json`). LoCoMo is 415 in every arm: the
hop never fires there.

**Choice: V1** (committed in 98bf5a1 before the replay; rule: highest evolve S, ties to the
smaller diff; V1 has the highest S alone). V1 keeps every evolve per-query outcome and MRR of the
original hop [M]. `LINK_SHARE` = 0.1 was fixed by reasoning ("the link is one of the bridge's
handful of content words"), not fitted; the evolve fires sit at 0.16 and above [M], so any value in
about (0, 0.16] gives the same evolve S [I]. No switch on language, script, benchmark or store name.
V2 loses one multihop hit (the full-coverage bridge above); V3 keeps the bridge first, so every
multihop gain goes to rank 2 and V3 scores as V0.

Expected effect on long-passage stores [I, not measured here]: a paragraph of ~80 content tokens
holds a single rare name at about 1/80 of its IDF mass, far under 0.1, so the hop stays off where
the diagnosis saw it fire on 3208 of 5841 KLUE queries. Measuring that is phase 2.

## Replay (judged by the unchanged `brain/calc/rrsi_select.py`)

Separate frontier and history: `runs/rrsi_hopfix/frontier.json`, `history.jsonl` (rounds 0-2
copied from `runs/rrsi/`; `runs/rrsi/` untouched). The replay starts at the r2 incumbent 62c985d,
re-evaluated on this box (S 0.5769 identical, C 625 ms) so that round 3 is judged on a C measured
under the same conditions. Round 3's accepted candidate was one bundle (Korean stop-morphemes, hop,
recency cohort; ce7feee); its replay candidate is that bundle with the V1 hop (aa39beb). Rounds
4-7 are the accepted commits cherry-picked in order onto the replay incumbent (branch
`hopfix/replay`, merged into this branch in 0d26b2a); round 7 is c08ab24 with its critic repair
d716534, the `second_hop` conflict resolved to the identity-group candidates with the V1 check
kept.

| round | edit (original commit) | replay commit | evolve S | dS | C ms | dC | shaped | accepted? |
|---|---|---|---|---|---|---|---|---|
| r2 incumbent | (62c985d) | 62c985d | 0.5769 | | 625 | | | start |
| 3 | stop-morphemes + **fixed hop** + recency cohort (ce7feee) | aa39beb | 0.6052 | +0.0283 | 620 | -0.008 | +5.68 | yes |
| 4 | header-as-metadata index + question-to-reply handoff (cdfd485) | c02fc8c | 0.6154 | +0.0101 | 677 | +0.092 | +2.34 | yes |
| 5 | English tokenizer fixes (1f9cca8) | b502a97 | 0.6250 | +0.0096 | 638 | -0.057 | +2.04 | yes |
| 6 | coord factor, Q_DISCOUNT 1.0 (41a0f83) | bee65e8 | 0.6390 | +0.0140 | 631 | -0.010 | +2.81 | yes |
| 7 | identity groups, dedup removed (c08ab24 + d716534) | ac58822 | 0.6390 | +0.0000 | 9.1 | -0.986 | +1.97 | yes |

All [M] (`runs/rrsi_hopfix/r<t>/eval.json`, `judge.json`). Every edit is accepted; dS is below
delta (0.0424) each time, so each was accepted on the shaped score, as in the original run. Each
replay evaluation has the same per-query outcomes and MRR as the original round's evaluation [M];
only C differs (machine load).

**Final harness: ac58822** (= this branch's `brain/calc/harness/`, digest 02b6a833b40ee3fa) =
d716534 plus the V1 check (graph.py +13 lines, pipeline.py +3/-2). Evolve S **0.6390** [M]
(combo2 239/300, LoCoMo 475/987), C 9.1 ms per query [M].

## ID held-out (`--set id --runs 1 --jobs 2`, logged only)

| arm | harness | ID S | combo2 test | LoCoMo test | evolve - ID |
|---|---|---|---|---|---|
| H_0 (from rrsi.md) | 44eb003 | 0.4607 | 204/300 | 239/990 | 0.0179 |
| round 3 + fix | aa39beb | 0.6113 | 241/300 | 415/990 | -0.0061 |
| F_fix, replay final | ac58822 | **0.6259** | 231/300 | 477/990 | 0.0131 |
| F_old (from rrsi.md) | d716534 | 0.6259 | 231/300 | 477/990 | 0.0131 |
| F_old, hop removed | 08120a7 (d716534, `second_hop` returns []) | 0.6092 | 221/300 | 477/990 | |

All [M] (`runs/rrsi_hopfix/id/*.json`; the first two replay rows also in
`runs/rrsi_hopfix/heldout.jsonl` as rounds 4 and 8). F_fix equals F_old on every ID query (same
outcomes, same MRR) [M]. On ID the hop is worth 10 combo2 test hits (231 vs 221) and the fix keeps
all of them [M].

Against the criteria (phase-1 part only): H1 holds (0.6259 > 0.4607) [M]. H5 fails as for F_old:
evolve-to-ID drop 0.0131 > 0.0057 [M]; the fix does not touch ID, so it cannot change H5 [I].
H2-H4 need the OOD runs.

## OOD (phase 2)

Harness code unchanged since the choice (98bf5a1) and the replay final (ac58822); nothing was tuned
on these numbers. Measured with `bench/rrsi_ood_diag.py` (identity roots for H_0, as in the
diagnosis; calibration on the dev half, every query scored, as `--set ood` does). Results:
`runs/rrsi_hopfix/ood/korquad.json`, `klue_full.json`, `link_share_*.json` and their logs.

Arms: H_0 = 44eb003 (identity roots); F_old = d716534; F_fix = ac58822 (this branch's harness);
"F_old, hop removed" = d716534 with the `hop_off` ablation (`pipeline.second_hop` returns []),
the same code as 08120a7.

### KorQuAD 1.0 dev (fresh OOD; 140 articles, 964 paragraphs, 5774 questions, all answerable)

Converter: `bench/korquad.py` (fetches or reads the raw dev file, checks sha256 25ffeb51...,
converts in memory; the data and any converted copy are not committed, CC BY-ND). One store of
964 paragraphs; gold = the question's paragraph (plus its identical-text copies, see deviations).
Calibration split by article: titles sorted, even positions dev (70 articles, 3138 questions),
odd test (70 articles, 2636). With no unanswerable question, every fit answers everything
(threshold -inf), so acc@1 = hit@1.

| arm | acc@1 | R@3 | MRR | hit@1 | fitted params | answered | hop fired | blocked by V1 |
|---|---|---|---|---|---|---|---|---|
| H_0 44eb003 | **0.9034** (5216) | 0.9718 | 0.9387 | 0.9034 | threshold -inf | 5772 | - | - |
| F_old d716534 | 0.5220 (3014) | 0.9688 | 0.7444 | 0.5220 | attr 1.0, gate 0, thr -inf, thr_w -inf | 5772 | 2449 | - |
| **F_fix ac58822** | **0.6888** (3977) | 0.9728 | 0.8303 | 0.6888 | attr 1.0, gate 0, thr -inf, thr_w -inf | 5772 | 1372 | 1077 |
| F_old, hop removed | 0.9054 (5228) | 0.9749 | 0.9407 | 0.9054 | attr 1.0, gate 0, thr -inf, thr_w -inf | 5772 | 0 | - |

All [M]. Dev acc@1 under the fit: H_0 0.8999, F_old 0.5118, F_fix 0.7068, hop removed 0.9012 [M];
the fit equals the best cell of each commit's own grid and the plain top-score threshold [M].
"answered" is 5772 of 5774 in every arm: two questions get an empty ranking [I]. F_fix with the hop
removed scores the same 5228 as F_old with the hop removed [M], so the hop is the only difference
between the two finals [M]. Fired + blocked for F_fix = 1372 + 1077 = 2449 = F_old's fires [M].

Where gold sits when the hop fired [M]: F_old 2449 fires, gold = hop 0, gold = displaced bridge
(rank 2) 2214, lower 235; F_fix 1372 fires, gold = hop 0, bridge 1251, lower 121. Where V1 blocked
the hop (1077), gold is at rank 1 in 963, rank 2 in 71, lower in 43 [M].

### KLUE-MRC dev (seen; 5841 queries, dev 2919)

| arm | acc@1 | lexical | paraphrase | noanswer | R@3 | MRR | hit@1 | fitted params | answered | hop fired | blocked by V1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H_0 44eb003 (diag) | 0.5934 (3466) | 0.754 | 0.803 | 0.200 | 0.9147 | 0.8764 | 0.8278 | threshold 0.4967 | 4930 | - | - |
| F_old d716534 (rerun) | 0.3256 (1902) | 0.103 | 0.199 | 0.730 | 0.8865 | 0.6329 | 0.3678 | attr 1.0, gate 0.6, thr 0.9141, thr_w -inf | 1791 | 3208 | - |
| **F_fix ac58822** | **0.4052** (2367) | 0.427 (1040/2437) | 0.561 (881/1571) | 0.243 (446/1833) | 0.8957 | 0.7402 | 0.5721 | attr 1.0, gate 0.6, thr 0.7749, thr_w -inf | 4463 | 1579 | 1629 |
| F_old, hop removed (diag) | 0.5554 (3244) | 0.746 | 0.836 | 0.061 | 0.9039 | 0.8575 | 0.7984 | attr 1.0, gate 0.4, thr 0.6442, thr_w 0.7819 | 5544 | 0 | - |
| F_old, hop and coord removed (diag) | 0.5867 (3427) | 0.737 | 0.787 | 0.215 | 0.9144 | 0.8701 | 0.8159 | attr 1.0, gate 0, thr 0.9942, thr_w 0.9962 | 4866 | 0 | - |

All [M]. "(diag)" rows are from `runs/rrsi/ood_diag/full.json`; F_old was rerun here and
reproduces it exactly (1902/5841, same per-kind hits, params, R@3, MRR and fires) [M]. F_fix dev
acc@1 0.4152 (1212/2919), equal to the best cell of its grid; plain top-score threshold 0.4138 dev
[M].

### Verdicts

| criterion | rule | numbers | verdict |
|---|---|---|---|
| H1 | ID held-out of F_fix > H_0 | 0.6259 > 0.4607 (phase 1) [M] | **holds** |
| H2 | KorQuAD F_fix >= H_0 - 0.01 | 0.6888 vs 0.9034 - 0.01 = 0.8934; short by 0.2046 [M] | **fails** |
| H3 | KorQuAD F_fix > F_old | 0.6888 > 0.5220 (+0.1668, +963 questions) [M] | **holds** |
| H4 | KLUE F_fix >= 0.594 - 0.01 = 0.584 | 0.4052; short by 0.1788 [M] | **fails** |
| H5 | evolve-to-ID drop of F_fix <= 0.0057 | 0.0131 (phase 1) [M] | **fails** |

### Why: the fix blocks only about half of the harmful hops

- KLUE: V1's check blocked 1629 of the 3208 hops F_old makes (50.8%) and let 1579 through [M].
  The hop target is still never gold (0 of 1108 answerable fires), and in 907 of them the bridge it
  displaced was gold [M]. Where the check blocked, gold is at rank 1 in 819 of 1077 answerable
  queries [M]. hit@1 rises from 0.3678 to 0.5721 but stays under the hop-off 0.7984 [M], and the
  calibration still abstains a lot more than with the hop off (answered 4463 vs 5544) [M].
- F_fix reaches neither reference level: 0.4052 against 0.5554 (hop off) and 0.5867 (hop and coord
  off) [M]. It closes about 35% of the gap from F_old to hop-off ((0.4052 - 0.3256) /
  (0.5554 - 0.3256)) [I]. The coord-factor loss (0.5554 -> 0.5867) is untouched by the fix, which
  only changes the hop [I].
- Why the check lets these through: the phase-1 expectation ("a paragraph holds a single rare
  name at about 1/80 of its IDF mass") was wrong for these stores. Bridges that pass hold many link
  nouns, not one. On KorQuAD the passing bridges hold a median of 8 link nouns (quartiles 6-11),
  none holds just one, and their link share has quartiles 0.12 / 0.15 / 0.19; the blocked ones
  hold 2-4 link nouns, share quartiles 0.03 / 0.06 / 0.08 [M] (`link_share_korquad.json`; counted
  per call of the check, 5266 calls, before the candidate step). KLUE (5488 calls): passing
  bridges hold a median of 11 link nouns (quartiles 8-15), none holds one, share quartiles 0.12 /
  0.15 / 0.19; blocked ones 2-5 link nouns, share 0.03 / 0.05 / 0.07 [M] (`link_share_klue.json`).
  A Wikipedia or news paragraph names many people, places and works that the query does not, and
  where each name appears in only a few paragraphs most of them are rare (df <= 3), so
  together they pass 0.1 of the IDF mass [I]. On evolve every fire had exactly one link noun
  (phase 1), so evolve could not show this [I].
- KorQuAD is hurt more than its H_0 margin allows for the same reason: the hop fires on 1372 of
  5774 questions (23.8%), never on gold, with the bridge gold in 1251 [M]. With the hop removed
  F_old scores 0.9054, 0.0020 above H_0 [M], so on KorQuAD the rest of the r3-r7 edits are neutral
  and the hop alone accounts for the whole loss [I].

### Commands (from the repository root)

    python -I bench/korquad.py /path/to/empty_dir --fetch     # download, check sha256, print counts
    python -m bench.rrsi_ood_diag --data korquad --korquad /path/to/empty_dir \
        --commits H_0,F_old,F_fix --ablations base,hop_off --jobs 2 \
        --json runs/rrsi_hopfix/ood/korquad.json                 # about 5 min
    python -m bench.rrsi_ood_diag --data full --commits F_fix,F_old --ablations base --jobs 2 \
        --json runs/rrsi_hopfix/ood/klue_full.json               # about 30 min
    PYTHONPATH=. python runs/rrsi_hopfix/ood/link_share.py korquad /path/to/empty_dir \
        runs/rrsi_hopfix/ood/link_share_korquad.json
    PYTHONPATH=. python runs/rrsi_hopfix/ood/link_share.py full - runs/rrsi_hopfix/ood/link_share_klue.json

`--commits` takes the labels F_old (d716534) and F_fix (ac58822) besides the incumbent labels.
The `hop_blocked` count (and its detail) is made by calling `second_hop` a second time with
`graph.names_only` passing every bridge, so it counts the hops the unchecked rule would have made
[M: fired + blocked = F_old's fires on both sets].

### Deviations (phase 2)

- Gold for KorQuAD also includes identical-text copies of the paragraph: the dev file holds two
  groups of identical contexts (3 paragraphs in article 68, 2 in article 125; 31 questions), which
  identity roots keep as separate memories that cannot be told apart.
- The article split gives 70/70 articles but 3138/2636 questions, not equal query halves.
- Before the full KorQuAD run, the new code paths were smoke-tested on 14 of the 140 articles for
  F_fix, F_old and H_0 (no files kept); nothing was changed after it except a default-argument
  refactor in `bench/korquad.py` (the hash check reads `SHA256` at call time, for the tests).
- F_fix with the hop removed was also run on KorQuAD (not asked; 5228, equal to F_old's).
- The hop-removed arm is the `hop_off` ablation on d716534, not a checkout of 08120a7 (same code).
- KLUE rows marked "(diag)" are cited from the diagnosis, not rerun; F_old was rerun to confirm.
- Converter tests: `tests/test_korquad_data.py` (inline fixture, no network). Full pytest:
  534 passed, 5 skipped [M].

## Reproduce

From the root of this checkout, a worktree per harness (`git worktree add --detach ../X <sha>`):

    # variants (base ce7feee) and the replay steps; same flags for each
    python -m bench.rrsi_eval --set evolve --harness-root ../X --runs 3 --jobs 2 --label A \
        --commit <sha> --edits runs/rrsi_hopfix/r<t>/edits.json --diff runs/rrsi_hopfix/r<t>/diff.patch \
        --traces 25 --traces-out runs/rrsi_hopfix/r<t>/traces.json --json runs/rrsi_hopfix/r<t>/eval.json
    python -m brain.calc.rrsi_select --runs-dir runs/rrsi_hopfix judge --round <t> \
        --candidates runs/rrsi_hopfix/r<t>/eval.json
    # ID held-out
    python -m bench.rrsi_eval --set id --runs 1 --jobs 2 --json runs/rrsi_hopfix/id/final_id.json
    python -m bench.rrsi_eval --set id --harness-root ../X --runs 1 --jobs 2 --json ...

`judge` refuses a round already in `runs/rrsi_hopfix/history.jsonl`; to re-judge, start from a
copy of the directory with the round's records and trajectory entry removed.

Tests: `tests/test_rrsi.py` adds three tests of the fixed hop as callers see it (a bridge that
only names a link still hops; a long passage that mentions a rare name is not displaced; the link
share rule). The second fails on the old hop (d716534 puts the other memory first) [M]. Full pytest on the final harness:
529 passed, 5 skipped [M].

## Deviations

- Round 3 was accepted in the original run as one candidate of three edits, so the replay judges
  that bundle (with the fixed hop) against the r2 incumbent rather than each of its edits
  separately; "the other accepted edits of round 3" are part of that candidate.
- The r2 incumbent was re-evaluated here (S identical) and its C replaces the recorded one in the
  replay frontier, so dC in round 3 compares two measurements on this box.
- Load: evaluations ran two at a time (load 2-4 on 4 cores) except round 6 and round 7, which ran
  alone (load about 1.5); the start and end load is in each `eval.log`. C moves with load (r3
  original 664 ms vs V1 620 ms for the same work); no judgment was near the cost-rule boundary
  (smallest shaped score +1.97).
- Replay commits are cherry-picks that keep the original messages (with `-x`); the round-7 commit
  ac58822 squashes c08ab24 and d716534, as the original round-7 candidate was evaluated after the
  repair.
- The variant and reference commits (899cd6f, aa39beb, e3e3ab3, 94af526, 08120a7) live on local
  branches `hopfix/V0..V3` and `hopfix/old-nohop`; only aa39beb is reachable from this branch
  (through the replay merge). Each variant's diff against ce7feee is committed in
  `runs/rrsi_hopfix/variants/<V>/diff_vs_r3.patch`.
