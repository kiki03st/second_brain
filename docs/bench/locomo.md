# The combo2 grid on LoCoMo, a published memory benchmark

Criteria: `docs/bench/locomo_criteria.md` (fixed before any code; first commit of this branch).
Data: `bench/data/locomo/` (LoCoMo `locomo10.json`, snap-research/locomo at 3eb6f2c, sha256
79fa87e9...698ff4, CC BY-NC 4.0, see `NOTICE`; `convert.py` writes `episodes.json`,
`queries.json`, `meta.json`). Code: `bench/locomo.py`; it imports combo2's bench and the combo2
implementation tables and changes no technique code. Tests: `tests/test_locomo_data.py`. Full
per-chain table: `docs/bench/locomo_all.tsv` (overall and per kind, dev and test, acc@1 / R@3 /
MRR).

Run: `python -m bench.locomo --table docs/bench/locomo_all.tsv`: 1081 s (18 minutes) wall on this
machine, 3 processes, the whole grid of 5100 chains (under 90 minutes, so no fallback). A second
identical run gave the same table byte for byte and the same output apart from timings.

## Why

Every accuracy number before this run came from `bench/data/combo2/`, 480 Korean episodes and 600
queries written by hand for this project. LoCoMo (Maharana et al., ACL 2024) is a published,
independently built long-term conversational memory benchmark: 10 English conversations of
19-32 sessions each, with question-answer items and the dialogue turns that hold each answer.

## Summary

- **All four expectations hold** (E1-E4 below), so the structural conclusions of the synthetic
  run survive: the fixed threshold is the decision to use, the decision slot matters most, and B
  does not overfit its dev split.
- **The absolute level does not survive.** B scores dev 0.247 / test 0.241 [0.214, 0.269] on
  LoCoMo against 0.710 / 0.680 on combo2. The best chain of the grid reaches test 0.278. A chain
  that always abstains would score 0.225 on test (223 noanswer of 990), so B is 0.016 above that
  floor and the best chain 0.053 above it.
- **The slot rankings change.** On combo2 the top 10 all used no graph arm and the calendar arm;
  on LoCoMo the top 10 all use PPR (S3) and no time arm. B's own chain is rank 321 of 5100 on
  test (40 chains tie with it); the two combo2 top-10 chains with PPR are rank 41.
- **The Korean-only parts never fire**: 0 of 1977 queries for every temporal parser and every
  router word list, 0 of 5882 turns for the word lists. The three time-arm options then only
  dilute the fusion with an empty arm (S4 swing 0.003).
- **Consolidation does nothing**: S1 merges 0 to 17 of 5882 turns (minhash 153), and every S1
  option has the same mean (0.185 test).

## Converted data

| | |
|---|---|
| conversations | 10 (each its own store) |
| episodes (turns) | 5882 (419, 369, 663, 629, 680, 675, 689, 681, 509, 568) |
| queries | 1977 of 1986 qa items; 9 dropped (evidence names no existing turn) |
| dropped | conv-26:q30, q37, q46 (two with empty evidence, one `D8:6; D9:17`); conv-49:q31, q38, q46 (space-separated lists); conv-50:q39, q42 (empty), q69 (`D30:05`) |
| per kind, dev / test | single 420 / 421, multihop 140 / 141, temporal 160 / 160, open 44 / 45, noanswer 223 / 223 |
| runs | day number from session 1 (session 1 = run 1); now = last session's run + 1 (169 to 296) |

No noanswer (category 5) query was dropped. Four kept queries name an evidence id that does not
exist beside ones that do; their gold is the existing ones.

## Expectations

| | test | LoCoMo | verdict | combo2 |
|---|---|---|---|---|
| E1 | B's test acc@1 in the top 10% of 5100 chains | B 0.241; 320 chains strictly higher, rank 321 (6.3%); 40 chains tie with it, so 7.1% with ties counted against B | **holds** | B 0.680, 22 higher, 0.5%: holds |
| E2 | S6b has the largest swing of mean test acc@1 | S6b 0.106; next S6a 0.053, S3 0.031, S2 0.025, S5 0.019, S4 0.003, S1 0.000 | **holds** | S6b 0.218, S6a 0.186, S5 0.131: holds |
| E3 | mean test acc@1 fixed > always and fixed > conformal | fixed 0.221, conformal 0.218, always 0.115 | **holds** (fixed over conformal by 0.003) | 0.426, 0.208, 0.412: holds |
| E4 | B \|dev - test\| <= 0.05 | dev 0.247, test 0.241, gap 0.006 | **holds** | 0.710 / 0.680, gap 0.030: holds |

E2 and E3 hold for a reason the synthetic data did not show: 22.6% of LoCoMo queries are
noanswer (15% on combo2), and `always` can never get one right, so `always` loses 0.106 on
average. Fixed and conformal fits mostly abstain: their mean test accuracy on noanswer queries is
0.811 and 0.920, and on single-hop queries 0.058 and 0.016 (`always`: 0.000 and 0.172). Their
means (0.221, 0.218) sit just under the always-abstain floor of 0.225; the gap between fixed and
conformal is small enough that E3 is a narrow pass.

## B, plain and the best-dev chain per kind

Pooled dev fit of B: threshold 0.3275. 95% intervals: test, 1000 bootstrap resamples, seed 7.

| | B dev | B test [95%] | best-dev chain of the kind | its dev | its test [95%] |
|---|---|---|---|---|---|
| all | 0.247 | 0.241 [0.214, 0.269] | minhash/bm25/ppr/none/rrf1/none/fixed (top-1 class) | 0.274 | 0.278 [0.251, 0.305] |
| single | 0.255 | 0.304 [0.261, 0.352] | jaccard/bigram/ppr/none/additive/rerank/always | 0.348 | 0.378 [0.335, 0.425] |
| multihop | 0.129 | 0.043 [0.014, 0.078] | minhash/bigram/ppr/none/additive/none/always | 0.229 | 0.170 [0.113, 0.234] |
| temporal | 0.287 | 0.281 [0.212, 0.350] | minhash/bm25/ppr/none/additive/none/always | 0.444 | 0.406 [0.331, 0.481] |
| open | 0.045 | 0.133 [0.044, 0.244] | minhash/bm25/ppr/none/rrf1/none/always | 0.136 | 0.178 [0.067, 0.289] |
| noanswer | 0.318 | 0.242 [0.188, 0.300] | none/bigram/entity/none/additive/none/conformal | 1.000 | 1.000 [1.000, 1.000] |

The noanswer winner is a chain whose conformal fit abstains on everything; it scores 0 on every
other kind. Per kind, the best chains all use PPR and, except noanswer, answer always: once a kind
is taken alone there is nothing to abstain on. B's R@3 / MRR (all, test) are 0.449 / 0.389: the
gold turn is in the top 3 for under half the answerable queries.

Plain (none/bigram/none/none/-/none/always): dev 0.097, test 0.102 (combo2: 0.573 / 0.560); 0 on
noanswer by construction. B is +0.139 over plain on test (combo2: +0.120).

combo2's B per kind cannot be set beside these (combo2's kinds are different), except noanswer:
combo2 dev 0.889 (40/45), test 0.822 (37/45); LoCoMo 0.318 / 0.242.

## Top 10 by dev (classes of identical dev predictions)

As in combo2 step 4c: chains with identical dev predictions form a class, shown by its simplest
member; order by dev hits, dev MRR, fewer components, name. 5100 chains, 419 classes.

| # | representative | n | dev | test | MRR dev | MRR test | test 95% |
|---|---|---|---|---|---|---|---|
| 1 | minhash/bm25/ppr/none/rrf1/none/fixed | 8 | 0.274 | 0.278 | 0.419 | 0.430 | [0.251, 0.305] |
| 2 | none/bm25/ppr/none/rrf1/none/fixed | 32 | 0.274 | 0.278 | 0.419 | 0.430 | [0.251, 0.305] |
| 3 | minhash/bigram/ppr/none/additive/none/fixed | 4 | 0.268 | 0.253 | 0.433 | 0.439 | [0.223, 0.279] |
| 4 | none/bigram/ppr/none/additive/none/fixed | 16 | 0.268 | 0.253 | 0.433 | 0.439 | [0.223, 0.279] |
| 5 | minhash/bm25/ppr/none/additive/none/fixed | 4 | 0.267 | 0.273 | 0.429 | 0.439 | [0.246, 0.299] |
| 6 | none/bm25/ppr/none/additive/none/fixed | 16 | 0.267 | 0.273 | 0.429 | 0.439 | [0.246, 0.299] |
| 7 | minhash/bigram/ppr/none/additive/none/always | 4 | 0.254 | 0.255 | 0.433 | 0.439 | [0.228, 0.282] |
| 8 | none/bigram/ppr/none/additive/none/always | 16 | 0.254 | 0.255 | 0.433 | 0.439 | [0.228, 0.282] |
| 9 | minhash/bm25/ppr/none/additive/rerank/always | 8 | 0.254 | 0.268 | 0.428 | 0.440 | [0.238, 0.295] |
| 10 | none/bm25/ppr/none/additive/rerank/always | 32 | 0.253 | 0.267 | 0.427 | 0.439 | [0.237, 0.294] |

Class sizes are multiples of 4 because the four S4 options (no time arm and three that never
fire) give the same answers in these chains; classes 1 and 2 also hold rrf60 beside rrf1 (k makes
no difference to the top answer here). minhash forms classes of its own because it is the only S1
rule that merges a noticeable number of turns; the other four S1 options share a class. Top-10
mean dev 0.263, test 0.265.

combo2's top 10 replayed on LoCoMo: the eight without PPR all score dev 0.247 / test 0.241
(B's numbers, rank 321), the two with PPR (jaccard/ and contrast/bm25/ppr/temporal_kr_week/
additive/none/fixed) dev 0.268 / test 0.273 (rank 41).

## Per-slot option means (acc@1 over all chains with that option)

combo2 numbers from `docs/bench/combo2_all.tsv` (pooled fits, the same grid; rerun for this
check, byte-identical).

| slot | option | LoCoMo dev | LoCoMo test | combo2 dev | combo2 test |
|---|---|---|---|---|---|
| S1 | none | 0.182 | 0.185 | 0.363 | 0.348 |
| S1 | hash | 0.182 | 0.185 | 0.363 | 0.348 |
| S1 | jaccard | 0.182 | 0.185 | 0.363 | 0.348 |
| S1 | contrast | 0.182 | 0.185 | 0.363 | 0.351 |
| S1 | minhash | 0.182 | 0.185 | 0.363 | 0.349 |
| S2 | bigram | 0.171 | 0.173 | 0.356 | 0.344 |
| S2 | bm25 | 0.192 | 0.197 | 0.370 | 0.354 |
| S3 | none | 0.172 | 0.177 | 0.396 | 0.382 |
| S3 | ppr | 0.201 | 0.204 | 0.351 | 0.341 |
| S3 | entity | 0.170 | 0.173 | 0.348 | 0.329 |
| S4 | none | 0.184 | 0.187 | 0.359 | 0.343 |
| S4 | temporal | 0.181 | 0.184 | 0.354 | 0.339 |
| S4 | temporal_kr | 0.181 | 0.184 | 0.368 | 0.355 |
| S4 | temporal_kr_week | 0.181 | 0.184 | 0.371 | 0.356 |
| S5 | rrf60 | 0.172 | 0.174 | 0.294 | 0.279 |
| S5 | rrf1 | 0.189 | 0.193 | 0.366 | 0.350 |
| S5 | additive | 0.185 | 0.189 | 0.420 | 0.409 |
| S5 | - (no arm) | 0.176 | 0.181 | 0.459 | 0.440 |
| S6a | none | 0.202 | 0.206 | 0.435 | 0.419 |
| S6a | memscore | 0.180 | 0.185 | 0.281 | 0.268 |
| S6a | rerank | 0.197 | 0.202 | 0.448 | 0.424 |
| S6a | recency | 0.177 | 0.180 | 0.409 | 0.395 |
| S6a | actr | 0.153 | 0.152 | 0.241 | 0.237 |
| S6b | always | 0.105 | 0.115 | 0.428 | 0.412 |
| S6b | fixed | 0.223 | 0.221 | 0.445 | 0.426 |
| S6b | conformal | 0.218 | 0.218 | 0.215 | 0.208 |

Swing (test, max - min over the slot's options), LoCoMo / combo2: S1 0.000 / 0.003, S2 0.025 /
0.010, S3 0.031 / 0.054, S4 0.003 / 0.017, S5 0.019 / 0.131, S6a 0.053 / 0.186, S6b 0.106 / 0.218.

What survives and what does not, by slot:

- S2: BM25 over 2-gram Jaccard holds (+0.024 test; combo2 +0.010).
- S3: reverses. No graph arm was best on combo2; PPR is best on LoCoMo (+0.027 over none).
- S4: the calendar arm's gain on combo2 (+0.013 over none) is gone; it cannot fire on English.
- S5: additive was clearly best on combo2; on LoCoMo rrf1 edges it (0.193 vs 0.189).
- S6a: none and rerank stay best, actr stays worst, as on combo2.
- S6b: fixed stays best; conformal stays well under fixed on combo2 but nearly ties it on LoCoMo,
  and always falls from close behind fixed to far below it (the noanswer share).

## Korean-only parts on LoCoMo

| part | fires on |
|---|---|
| `hs_temporal.parse_window` (S4 temporal) | 0 / 1977 queries |
| `hs_temporal_kr.parse_window` (S4 temporal_kr) | 0 / 1977 queries |
| `hs_temporal_kr_week.parse_window` (S4 temporal_kr_week) | 0 / 1977 queries |
| `C2.TIME_WORDS` | 0 / 1977 queries, 0 / 5882 turns |
| `C2.RECENT_WORDS` | 0 / 1977 queries, 0 / 5882 turns |
| `C2.UPDATE_WORDS` | 0 / 1977 queries, 0 / 5882 turns |
| `C._TIME_WORDS` | 0 / 1977 queries, 0 / 5882 turns |
| `C._RECENT_WORDS` | 0 / 1977 queries, 0 / 5882 turns |

As expected, nothing fires. The word lists only feed the router, which this run does not use.
The temporal arms return an all-zero arm, which still takes a share in additive fusion and a
ranking in RRF, so a chain with a time arm can differ from the same chain without one. LoCoMo's
320 temporal questions ("When did Caroline go to the LGBTQ support group?") are answered by
lexical match and PPR alone; an English date parser would be the next thing to try, and was not
added here, as the criteria require.

## combo2 unchanged

- `python -m bench.locomo` first rebuilds combo2's B on combo2's data through combo2's own bench:
  dev 0.710 (213/300), test 0.680 (204/300), reproduced.
- A full `python -m bench.combo2 --table` rerun on this branch (643 s) wrote a table
  byte-identical to `docs/bench/combo2_all.tsv`, and every line of its output, apart from the
  timings, appears verbatim in `docs/bench/combo2.md`.
- No file under `brain/`, `bench/combo*.py`, `bench/decoy*.py` or `bench/data/combo*` changed.
  Nothing is wired into `run.py`, the CLI or the roles.

## Deviations and choices the criteria left open

1. **Memory and parallelism (harness only).** Conversations run in 3 processes. Each worker uses
   combo2's analyser wrapper without its similarity memo (`TokenMemoKiwi`): `Bench` already
   memoises similarity in its own cache, and the two copies of the ~3 million pairs of one
   LoCoMo conversation's contrast ingest (6.8 GB) did not fit 3 processes in 16 GB. Each S1 store
   is ingested first and that cache emptied afterwards. The analyser is deterministic, so
   results are unchanged; a second run reproduced the table byte for byte.
2. **Top 10 as classes.** The criteria say "the top 10 chains by dev"; the table above shows the
   top 10 classes of identical dev predictions, as combo2 did, because the 10 best single chains
   all sit in the first two classes (40 chains with the same dev and test accuracy).
3. **Split of odd counts.** Per kind, after shuffling with `random.Random(7)` (kinds in the order
   multihop, temporal, open, single, noanswer), the first half rounded down is dev, so test holds
   the extra query of multihop, open and single.
4. **Evidence matching.** An evidence entry counts only if it equals an existing dia_id exactly;
   malformed entries (`D8:6; D9:17`, space-separated lists, `D30:05`) count as not existing. This
   gives the expected 9 drops; 4 kept queries lose a malformed entry beside a valid one.
5. **E1 ties.** "Within the top 10%" is read as fewer than 10% of chains strictly above B (321st
   of 5100, cut-off 510). Counting the 40 ties against B (rank 360) gives the same verdict.
6. **E2 options.** S5's "-" (no arm, forced when S3 and S4 are none) is not one of S5's options
   (`C.S5`), so it is left out of the swing. With it, the S5 swing is 0.019 on LoCoMo and 0.161 on
   combo2; neither changes the verdict.
7. **Accuracy@1 with groups.** As in combo2, a top answer counts when its group (S1) holds a gold
   turn. With at most 153 of 5882 turns merged (minhash), this matters little.
8. **Store order.** As in combo, turns enter the store in (run, id) order, so inside one session
   `D1:10` comes before `D1:2`. No two sessions share a day. This only affects which earlier turn
   a merge joins and ties by id.
9. **Extra report.** The bench also prints how many turns each S1 rule merges (none 0, hash 2,
   jaccard 14, contrast 17, minhash 153) and the combo2 B check (24 s).

## Reading

The synthetic data's structural conclusions hold on independent data: use a fixed threshold, the
answer decision matters most, B generalises from dev to test. The synthetic data overstated the
level by about 0.44 (0.680 to 0.241) and favoured the parts written for it: the Korean calendar
arm and the absence of a graph arm both reverse once the questions are not written to the store.
On LoCoMo every chain is close to the always-abstain floor (0.225), and the gain left is in
retrieval (R@3 0.449 for B), not in the decision.
