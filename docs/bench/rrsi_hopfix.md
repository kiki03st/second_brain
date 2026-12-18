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

## OOD (to fill)

Phase 2 (another worker): KorQuAD 1.0 dev acc@1 for H_0, F_old, F_fix and F_old with the hop
removed; KLUE (seen) for F_fix. Arms to evaluate: F_fix = this branch's harness (ac58822 content);
F_old = d716534; hop removed = 08120a7 (branch-local commit, reproduce with the patch in
`runs/rrsi_hopfix/variants/V0/diff_vs_r3.patch` applied to d716534's `second_hop`).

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
