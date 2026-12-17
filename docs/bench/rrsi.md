# RRSI-style regularized self-improvement of the retrieval harness

Criteria: `docs/bench/rrsi_criteria.md` (fixed before any code; first commit of this branch).
RRSI: Google Research, arXiv 2609.24972, github.com/google-research/rrsi (Apache 2.0); the pure
parts of its selection side are ported in `brain/calc/rrsi_select.py` (attribution:
`brain/calc/NOTICE`, licence `brain/calc/LICENSE.rrsi`).

Status: **infrastructure and H_0 only; no round has been run.** The loop itself (proposer,
analyst and critic as Opus 5.5 subagents of the main session) is run by the orchestrator with the
commands below, and its results are in "Rounds" and "Final measurement".

## Layout

- `brain/calc/harness/`: the harness, the only code the loop edits. `pipeline.py` is H_0 =
  baseline B (contrast/bm25/none/temporal_kr_week/additive/none/fixed) written out stage by stage
  (tokenizer, ingest order, dedup, index, visible store, lexical, temporal, graph, fusion, groups,
  rescoring, order, decision, config). It calls the existing technique modules, which are
  unchanged, so every earlier bench stays byte-identical. Interface: `build(episodes, kiwi)`,
  `search(store, query, now)`, `calibrate(rankings, correct_if_answered, no_answer)`,
  `decide(ranking, params)`. The harness never sees a query's id, kind, split or gold; the only
  outcome information it gets is the calibration booleans the evaluator passes for each data
  set's dev queries (B's fixed threshold is fitted that way).
- `bench/rrsi_eval.py`: the evaluator (sets, S, C, per kind, traces, grid chains, dev-argmax).
- `brain/calc/rrsi_select.py`: edit budget, cost rule, judge / select_round, noise band, stall
  flag, exploration text, novelty, prune set, History, the critic's denylist screen, and the CLI.
- `runs/rrsi/`: `frontier.json` (delta, S*, incumbent, trajectory), `history.jsonl` (one record
  per edit: component, hypothesis, dS, dC, verdict), `heldout.jsonl` (ID held-out per accepted
  incumbent; never read by selection or the context command), evaluation JSONs and traces.
- `tests/test_rrsi.py`.

## Sets and measures

| set | data | queries | role |
|---|---|---|---|
| evolve | combo2 dev + LoCoMo dev | 300 + 987 | the only data the loop scores and the analyst sees |
| id | combo2 test + LoCoMo test | 300 + 990 | ID held-out: H_0 and every accepted incumbent, logged only |
| ood | KLUE-MRC, all queries | 5841 | H_0, final incumbent, dev-argmax chain, at the end |

- accuracy@1: the top group holds a gold id, or the query has no gold and the harness abstains.
- S = mean of the two per-set accuracies@1 (equal weight); for ood, KLUE's accuracy@1.
- The answer decision is calibrated per data set on that data set's dev queries (as combo2 does
  for single combinations; for KLUE its dev half).
- C = mean wall seconds per searched query: per store, build + search, summed over stores, plus
  calibrate + decide; the median of 3 timed runs. The runs must give identical outcomes, else the
  evaluation exits 3 (not deterministic). Since C sums per-store seconds it does not depend on
  `--jobs`, but load on the machine moves it: evaluate every candidate with the same `--jobs`.
- delta = 2 x sd of the null difference of S between two evaluations of H_0: each evolve set's
  per-query outcomes resampled with replacement (1000 resamples, numpy default_rng(7) per set),
  S_b = mean of the two resampled accuracies, sd(null) = sqrt(2) sd(S_b).

## Hyperparameters (criteria)

T = 8, m = 2, b_min = 1, b_max = 3, w = 3, m_draft = 1 (reserved exploration slot when stalled),
n_prune = 3, beta0 = 0.15, beta1 = 20, w_s = 200, w_c = 2, w_n = 0.5, delta_z = 2, critic repair
rounds 2, analyst traces 25 failing + 5 passing. Components K: tokenizer, lexical, graph, temporal,
fusion, rescoring, decision, dedup, config, new_arm, index; structural K_str: new_arm, index.

Edit budget b_t for t = 0..7: 3, 3, 3, 3, 2, 2, 2, 2 (the ceiling never reaches b_min = 1 within
T = 8 rounds; at t = T it would).

## H_0

Harness `brain/calc/harness/` as committed in 44eb003 (digest 4f96303f438696c0). It reproduces B
exactly: combo2 dev 213/300 = 0.710 and test 204/300 = 0.680 (as `bench.combo2`), LoCoMo dev
244/987 = 0.247 and test 239/990 = 0.241 (as `bench.locomo`). `tests/test_rrsi.py` checks the
combo2 numbers and per-query identical rankings to `brain.calc.combo`'s B on a LoCoMo
conversation.

| | evolve (S) | combo2 | LoCoMo |
|---|---|---|---|
| H_0 evolve (dev) | **0.4786** | 0.7100 (213/300) | 0.2472 (244/987) |
| H_0 ID held-out (test) | 0.4607 | 0.6800 (204/300) | 0.2414 (239/990) |

- C = **0.624 s per evolve query** (median of 3 timed runs: 0.608, 0.624, 0.627; `--jobs 2`;
  the three runs gave identical outcomes). The machine was shared with another benchmark run
  (load about 6 on 4 cores), so C carries that load; candidates must be timed the same way.
- delta = **0.0424** (sd of the null difference 0.0212; 1000 resamples per set, seed 7). The
  noise band is wide: a gain has to exceed 4.2 points of S (about 13 more hits of 300 on combo2
  alone, or 84 of 987 on LoCoMo alone) before the gain branch of the cost rule applies.
- Per kind, evolve (dev): combo2 exact 85/85, distractor 21/21, duplicate 21/21, morph 21/22,
  noanswer 40/45, temporal 15/17, recent 4/21, combined 3/17, update 3/17, multihop 0/17,
  paraphrase 0/17; LoCoMo single 107/420, temporal 46/160, multihop 18/140, open 2/44, noanswer
  71/223.
- Files: `runs/rrsi/h0_evolve.json`, `runs/rrsi/h0_id.json` (logged in `heldout.jsonl` as round 0),
  `runs/rrsi/frontier.json`, the round-0 analyst traces `runs/rrsi/r0/traces.json`.

## The unregularized comparison: dev-argmax chain

`python -m bench.rrsi_eval --argmax`: the chain of the 5100 with the best evolve S, read from the
grid tables (`docs/bench/combo2_all.tsv` pooled dev, `docs/bench/locomo_all.tsv` dev, hits
recovered exactly; ties: fewer components, name), then scored again through `--chain` with the
same evaluator as the harness, which reproduces the tables.

**jaccard/bm25/ppr/temporal_kr_week/additive/none/fixed**

| | evolve (S) | combo2 | LoCoMo |
|---|---|---|---|
| dev-argmax evolve (dev) | **0.4804** | 0.6933 (208/300) | 0.2675 (264/987) |
| dev-argmax ID held-out (test) | 0.4747 | 0.6767 (203/300) | 0.2727 (270/990) |
| H_0 for reference | 0.4786 / 0.4607 | 0.7100 / 0.6800 | 0.2472 / 0.2414 |

Its evolve S is 0.0018 above H_0's, well inside delta (0.0424). Evolve-to-held-out drop: H_0
0.0179, dev-argmax 0.0057 (R4 compares the final incumbent against 0.0057). C of the chain, one
timed run: 0.314 s per evolve query. OOD (KLUE) for both: not measured yet (data not on this
branch). Files: `runs/rrsi/argmax.json`, `runs/rrsi/argmax_evolve.json`, `runs/rrsi/argmax_id.json`.

## Orchestrator commands

Run from the root of this checkout (branch `claude/calc-rrsi`, the incumbent). `R=runs/rrsi`,
`t` the round (0..7), `V` a variant (A, B). Use the same `--jobs` for every evolve evaluation
(C is per-store seconds and moves with machine load).

Once (done; see "H_0"):

    python -m bench.rrsi_eval --set evolve --runs 3 --jobs 2 --traces 25 \
        --traces-out $R/r0/traces.json --json $R/h0_evolve.json
    python -m brain.calc.rrsi_select init --h0 $R/h0_evolve.json --commit <H_0 sha>
    python -m bench.rrsi_eval --set id --runs 1 --jobs 2 --json $R/h0_id.json
    python -m brain.calc.rrsi_select heldout --round 0 --json $R/h0_id.json

Each round t:

1. Analyst input (incumbent failures on evolve only): `$R/r<t>/traces.json`, written by the
   incumbent's own evolve evaluation (`--traces 25 --traces-out ...`; for t = 0 already there).
2. Proposer context: `python -m brain.calc.rrsi_select context --round t > $R/r<t>/context.json`
   (b_t, delta, S*, trajectory, full history table, tried / untried components, stall directive
   and reserved slot, prune set). Give each proposer the incumbent code (`brain/calc/harness/`),
   the analyst's digest and this file; never `runs/rrsi/heldout.jsonl`, `*_id.json`, test or OOD
   data.
3. Each proposer works in its own worktree and commits only under `brain/calc/harness/`:
   `git worktree add -b rrsi/r<t><V> ../rrsi-r<t><V> claude/calc-rrsi`; it writes its tagged
   edits to `$R/r<t>/<V>/edits.json` as `[{"component": "<one of K>", "hypothesis": "..."}]`
   (at most b_t edits).
4. Critic: `git -C ../rrsi-r<t><V> diff claude/calc-rrsi > $R/r<t>/<V>/diff.patch`, then
   `python -m brain.calc.rrsi_select screen --diff $R/r<t>/<V>/diff.patch` (exit 1 on a
   violation; warnings go to the Opus review), then the Opus 5.5 review; up to 2 repair rounds.
   A rejected candidate is recorded as `$R/r<t>/<V>/eval.json` =
   `{"label": "<V>", "edits": [...], "gate_failure": "critic_reject", "detail": "..."}`.
5. Evaluate each screened candidate:

       python -m bench.rrsi_eval --set evolve --harness-root ../rrsi-r<t><V> --runs 3 --jobs 2 \
           --label <V> --edits $R/r<t>/<V>/edits.json --commit <sha> --diff $R/r<t>/<V>/diff.patch \
           --traces 25 --traces-out $R/r<t>/<V>/traces.json --json $R/r<t>/<V>/eval.json

6. Select (Algorithm 2; prints decisions as JSON, appends `$R/history.jsonl`, advances
   `$R/frontier.json`; a round is judged once):

       python -m brain.calc.rrsi_select judge --round t \
           --candidates $R/r<t>/A/eval.json $R/r<t>/B/eval.json

   (`--incumbent` defaults to the frontier's incumbent evaluation.)
7. On a winner: `git merge --ff-only rrsi/r<t><V>` on `claude/calc-rrsi`, copy its traces to
   `$R/r<t+1>/traces.json`, then log ID held-out (never used to select):

       python -m bench.rrsi_eval --set id --runs 1 --jobs 2 --json $R/r<t+1>_id.json
       python -m brain.calc.rrsi_select heldout --round <t+1> --json $R/r<t+1>_id.json

   With no winner, the incumbent's traces carry over to `$R/r<t+1>/traces.json`.

At the end: `python -m bench.rrsi_eval --set ood --json ...` for H_0 (at its commit, via
`--harness-root` of a worktree), the final incumbent, and
`--chain jaccard/bm25/ppr/temporal_kr_week/additive/none/fixed` (needs `bench/data/klue/` from
`claude/calc-klue`; without it the command exits with a message). `python -m
brain.calc.rrsi_select status` prints the frontier.

## Rounds

From `runs/rrsi/history.jsonl` (evolve S, 3 runs; C seconds per evolve store). ID is the held-out
mean logged after the round's winner was merged (`runs/rrsi/heldout.jsonl`, never used to select).

| round | winner | what the winner changed | evolve S | dS | C | ID after | loser (S, why) |
|---|---|---|---|---|---|---|---|
| H_0 | | | 0.4786 | | 0.624 | 0.4607 | |
| 0 | A | English stop words, Porter stemming, empty arms left out of fusion | 0.4855 | +0.0069 | 0.628 | 0.4938 | B 0.4643, rejected (dS < 0) |
| 1 | A | recency ties, window-aware threshold, IDF coverage gate | 0.5283 | +0.0427 | 0.706 | 0.5234 | B 0.4853, lower |
| 2 | A | question discount 0.5, author attribution, attribution factor in the gate | 0.5769 | +0.0486 | 0.634 | 0.5744 | B 0.5566, lower |
| 3 | A | Korean stop morphemes, **graph second hop** (port of r2B), recency versions | 0.6052 | +0.0283 | 0.680 | 0.6113 | B 0.5886, lower |
| 4 | A | author header not indexed, question-then-answer handoff | 0.6154 | +0.0101 | 0.689 | 0.6244 | B 0.6105, lower |
| 5 | A | English tokenizer fixes (trailing dots, stemming) | 0.6250 | +0.0096 | 0.577 | 0.6310 | B 0.6197, lower |
| 6 | B | coord factor (IDF coverage^0.5), Q_DISCOUNT 1.0 | 0.6390 | +0.0140 | 0.667 | 0.6259 | A 0.6298, rejected by the cost rule |
| 7 | A | near-duplicate grouping removed (identity groups) | 0.6390 | 0 | 0.009 | 0.6259 | B 0.6390, lower shaped score |

Every winner from round 3 on moved evolve S by less than delta (0.0424) and was accepted on the
shaped score. ID held-out rose through round 5 and fell for the first time after round 6
(combo2 test 241 -> 231, LoCoMo test 454 -> 477).

## Final measurement

Final incumbent: d716534 (round 7). Files: `runs/rrsi/r8_id.json`, `runs/rrsi/ood_final.json`.

| | evolve S | ID held-out | evolve - ID | OOD (KLUE, all 5841) |
|---|---|---|---|---|
| H_0 | 0.4786 | 0.4607 | 0.0179 | about 0.594 (*) |
| dev-argmax chain | 0.4804 | 0.4747 | 0.0057 | about 0.547 (*) |
| final incumbent | 0.6390 | 0.6259 | 0.0131 | **0.3256** (1902/5841) |

(*) Not through `rrsi_eval --set ood`; see deviations. H_0: the KLUE bench's baseline B on the full
set (dev 0.5978, test 0.5897), which `bench.rrsi_ood_diag` reproduces as H_0 without dedup
(0.5934). Argmax chain: the KLUE bench's full-set row (dev 0.5536, test 0.5397). Both are the
query-weighted mean of dev and test.

| criterion | test | result |
|---|---|---|
| R1 | ID 0.6259 > 0.4607 | holds |
| R2 | OOD 0.3256 >= 0.594 - 0.01 | **fails** |
| R3 | OOD 0.3256 >= 0.547 | **fails** |
| R4 | drop 0.0131 <= 0.0057 | **fails** |

Final OOD per kind: lexical 0.103, paraphrase 0.199, noanswer 0.730; R@3 0.8865, MRR 0.633;
fitted attribution 1.0, gate 0.6, threshold 0.914; C 327 ms per store query. Ranking keeps gold in
the top 3, but the decision almost always abstains (always-abstain scores 0.314).

### Cause of the OOD collapse

`docs/bench/rrsi_ood_diag.md` (branch `claude/calc-rrsi-ood`, merged here). The round-3 graph
second hop moves a paragraph that shares a rare proper noun with the top hit, and no query term,
to rank 1. KLUE paragraphs are dense in proper nouns, so it fires on 3208 of 5841 queries; the hop
target is gold in 0 of 2185 answerable cases, the displaced bridge in 1726. hit@1 falls 0.827 ->
0.368 and the accuracy-optimal threshold abstains. Turning the hop off brings the final incumbent
to 0.5554 on the full set; also turning the round-6 coord factor off brings it to 0.5867. The
calibration is dev-optimal in every run. On evolve the hop fixed combo2 multihop and never fired
on LoCoMo (English names are not tagged NNP), so selection could not see the cost.

Verified by the orchestrator: a fresh rerun of `--data sample --commits r2,r3,r7 --ablations
base,hop_off` gives r2 0.6221, r3 0.3553 -> 0.6169 hop off, r7 0.3432 -> 0.5986 hop off, equal to
the committed sample; pytest 526 passed, 5 skipped.

### Deviations

- Proposers ran evolve evaluations of their own while developing (r0B, r2A, r5A about 4 runs, r5B
  its own sweep). Selection used only the orchestrator's 3-run evaluation, but those proposers saw
  more evolve feedback than the protocol's one evaluation per candidate.
- The literal screen raised false positives on docstrings (for example the word "question"); the
  affected docstrings were reworded and the Opus review judged the code.
- r6A's C (912 ms) was measured while r6B's evaluation shared the CPU; it lost on the cost rule.
  r6B would have won on S regardless.
- Round 7 had no analyst; proposers used the round-6 digest and the round-7 traces.
- r7A was repaired by the critic: dropping only the English recency cues acted as a per-benchmark
  switch, so `recency.py` was restored and the pre-repair evaluation kept in `r7/A/pre_repair/`.
- H_0 and the argmax chain could not run through `rrsi_eval --set ood` on full KLUE (H_0's contrast
  dedup at 60-85 ms per pair over about 14.1M pairs; the chain's PPR at 50-61 s per query). Their
  OOD comes from the KLUE bench (`docs/bench/klue_full.tsv`, exact prefilter and exactly verified
  FastPPR).
- A KLUE worker's broad `pkill` at about 06:40 UTC killed rrsi_eval pool workers of this run; the
  affected logs show no error and a broken pool raises, so the numbers stand (inferred).
