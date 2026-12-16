# Combination benchmark: one memory-recall function chained from the tested techniques

Criteria: `docs/bench/combo_criteria.md` (fixed before implementation). Data:
`bench/data/combo/combo.json` (240 episodes, 240 queries, seed 20261216). Code:
`brain/calc/combo.py` (the chained function and the router), `bench/combo.py` (benchmark),
`tests/test_calc_combo.py`. Full per-combination table: `docs/bench/combo_all.tsv`.

Run: `python -m bench.combo --table docs/bench/combo_all.tsv` (about 50 s on this machine).

## Summary

- **Initial chain** (contrast / BM25 / PPR / temporal / additive / agent-memory recency /
  conformal) ranks well on T1 and T2 (dev R@3 1.000, MRR 1.000 / 0.972) but abstains on almost
  every query: dev acc@1 T1 0.125, T2 0.125, T3 0.200; full range dev 0.150, test 0.183.
  Cause: agent-memory recency divides each query's relevance by its top, so the top score is
  weight x recency whatever the match, and the conformal rule (p <= 0.1 against 12 dev no-answer
  tops) answers only above all of them. The same chain with S4 none and S6b always is the best
  single combination on the full range (dev 0.700, test 0.642).
- **Ranges**: T1 is easy for almost everything (best dev 0.950); T2 best 0.875 (2-gram Jaccard +
  recency); T3 best 0.375 (2-gram + PPR + RRF k=1 + recency + fixed threshold). Multihop,
  paraphrase and combined queries stay at <= 2 of 7 on dev for every combination.
- **Repairs**: 5 attempts, none kept (the rule asks for no dev drop in any tier for the initial
  chain and for each tier's best combination; every attempt that helped somewhere cost one of
  those a dev query, often through the refitted pooled threshold).
- **Full range**: the top 10 are all routed candidates (router per tier -> per-tier best):
  dev 0.733, test 0.617-0.625. The router's tier accuracy is 0.742 dev / 0.775 test; the oracle
  router with each tier's best scores dev 0.733 / test 0.625.
- **Pre-registered checks**: 1 pass (baseline T1 dev 0.900), 2 pass (0.900 > 0.825 > 0.225),
  3 **fail**: the top 10 lose 0.112 from dev to test on average (selection overfits dev; T2
  0.900 -> 0.675 and T3 0.375 -> 0.250).

## Design (choices the criteria leave open)

Technique modules are copied byte-for-byte from their branches into `brain/calc/` (baseline,
bm25, om_dedup, nx_contrast, minhash, ppr, hs_entity, hs_temporal, hs_fusion, om_hybrid,
memory_score, hs_rerank, om_recency, actr, ex_conformal and its dependency nx_bocpd). Shared
files are identical across branches except `brain/calc/__init__.py`, whose docstring differs on
calc-actr and calc-ex-conformal; a package has one `__init__.py`, so the calc-bm25 copy (the one
most branches share) is kept and the others are not stored. `tests/test_calc_combo.py` pins each
module's sha256.

1. **Store at query time.** The episodes with run <= now, in ingest order (run, id). Every store
   statistic (BM25 index and idf, the PPR term-episode graph, entity NNG document frequencies,
   temporal links) is built over that visible store. Future episodes never enter.
2. **S1 consolidation** is sequential: an episode joins the group of the most recent earlier
   episode its rule merges it with. Rules: hash = equal `om_dedup.text_hash`; jaccard =
   `om_dedup.decide` is not keep (duplicate, supersede or merge); contrast =
   `nx_contrast.decide_tokens` action merge; minhash = `minhash.decide(estimate, 0.5)` is not
   distinct (pairwise estimate over 128-permutation signatures of the 2-gram shingles; no LSH).
   A group is its visible members; it scores as its best member, is represented by its newest
   visible member (whose run and important flag S6a uses), and counts as returning every member.
3. **S2** scores every visible episode: `baseline.bigram_jaccard_scores` or `bm25.bm25_scores`
   over `bm25.tokenize` morphemes.
4. **Arms.** PPR: `ppr.episode_scores` with the query's BM25 tokens as seeds (independent of S2).
   Entity: `hs_entity.entity_rank` with the S2 scores as seed scores; arm score 1.0 for the (up
   to 3) seeds, tanh(0.5 x shared) for expanded episodes, 0 otherwise. Temporal:
   `hs_temporal.parse_window` + `hs_temporal.temporal_arm` (with spreading; no causal links; the
   S2 score as its tie-break), arm score 1 / rank. The original parser knows only run expressions
   (실행 N, 최근 K번, ...) and parses **none** of the 240 queries, so S4 temporal is a no-op in
   every combination (attempt A1 tried to change that).
5. **S5 fusion** is per episode. RRF k=60 = `hs_fusion.rrf_scores`; RRF k=1 =
   `om_hybrid.rrf0_scores`; each arm's ranking holds its positive scores. Additive (mem0) = the
   mean over arms of normalised scores: BM25 through `om_hybrid.mem0_bm25_norm` (query length =
   number of BM25 query tokens), 2-gram Jaccard and every other arm divided by its top; with BM25
   + PPR this equals `om_hybrid.mem0_scores` exactly (tested).
6. **S6a** re-scores the candidate groups (relevance > 0) only. memscore:
   `memory_score.combined_scores` with recency 0.995^(now - run), importance 1/0, min-max over the
   candidates. rerank: `hs_rerank.rerank_scores`. recency: `om_recency.recall_scores`. actr:
   relevance over its top + `actr.base_level([run], now + 1)` (the query comes after the run's
   episodes are stored, so the age is >= 1). Final ties go to the representative's id (older
   first), as the techniques' own `rank` functions keep dataset order.
7. **S6b** is fitted once per combination on the **pooled dev split** (all three tiers), so one
   function serves every tier and the full range. Fixed: the threshold on the top score that
   maximises dev accuracy (candidates -inf and every dev top; ties to the smallest). Conformal:
   calibration = the 12 dev no-answer tops (a query with no candidate counts as -inf),
   `ex_conformal.conformal_pvalue`, answer iff p <= 0.1. Per-tier calibration was not used: with
   4 no-answer queries per tier the smallest p-value is 1/5 and the rule could never answer. Dev
   numbers of fixed / conformal combinations are in-sample.
8. **Metrics.** Correct = the returned group holds a gold id, or abstention on empty gold. R@3 and
   MRR over answerable queries on the group ranking (abstention ignored; a gold not among the
   candidates is a miss). Per-kind rows use `kinds[0]` (combined counted as combined).
9. **Ordering within a tier** (tier bests, top 5 for routing): dev hits, then dev MRR, then fewer
   active components, then the name. Components: S2 always; S1, S3, S4, S6a when not none; S5
   when it fuses; S6b when not always. A routed candidate counts 1 for the router plus the
   distinct active (slot, option) pairs of its three combinations.
10. **Router** (`combo.route`): T3 on a calendar time word (오늘, 어제, 그저께, N일 전, 지난주,
    지난달, N월, ...); T2 on a recency word (최근, 마지막, 지난번, 요즘); T1 when one visible
    episode contains >= t1_min of the query's words verbatim (whitespace words, punctuation
    stripped, >= 2 characters) and no other contains more than t1_second_max; T2 when an episode
    shares >= t2_shared distinct BM25 tokens with the query; else T3. The two word switches and
    three integers are fitted by exhaustive search (64 settings) on dev tier accuracy. The word
    lists were written after reading dev queries; test queries were not read for it.
11. **Top 10.** Candidates are the 2400 single combinations and the 125 routed ones, ranked by dev
    full-range hits, dev MRR, fewer components, then median time per query of the uncached chain
    on 30 dev queries, measured only for candidates still tied at the top-10 boundary (then the
    name). Timing is machine-dependent, so the order inside a tied group can change between runs;
    the accuracy columns cannot.
12. **Repair rule** (step 3). The criteria say "for the initial chain AND for the best dev
    combination of each tier". Read literally (each tier's best over all combinations) the rule
    cannot see a technique that the tier bests do not use: A1 was first judged that way and came
    out "no drop, no rise". The rule used for every decision here watches the initial chain and,
    per tier, the best dev combination **among the combinations that use the repaired technique**
    (before the change), comparing each of them before/after on all three tiers. A variant is
    evaluated by replacing the original's implementation in every combination that uses it.

## Repair log

Every attempt is a new module beside the original (the original untouched), committed, judged
on dev, and deleted again when reverted (its commit stays in history). Format: dev hits
before->after per tier for the watched combinations (test in brackets, reported only), then
counts over every combination that uses the technique.

### A1: calendar expressions in the temporal parser (S4 temporal, `hs_temporal.parse_window`) - reverted

Motivation (dev): all 8 T3 temporal dev queries and the 7 combined ones name days like 어제,
지난주, 3월; the original parser returns no window for any query, so the temporal arm is empty.
Change: `hs_temporal_kr.parse_window` tried 오늘/어제/그저께/N일 전/지난주/지난달/N월 (runs are days,
run 1 = Monday 2026-03-02, the store's calendar in `meta.run_1_date`) and fell back to the
original rules. It fires only on T3 queries (incl. 5 no-answer ones).

```
  A1 temporal calendar parser: s4 temporal -> temporal_kr; 1350 of 2400 combinations use it
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1  5-> 5  T2  5-> 5  T3  8-> 8   (test T1  7-> 7  T2  5-> 5  T3 10->10)
    best T1  none/bm25/none/temporal/additive/none/fixed          dev T1 38->37  T2 31->32  T3  8->10   (test T1 39->39  T2 33->34  T3  9->13)
    best T2  none/bigram/none/temporal/additive/recency/always    dev T1 36->36  T2 35->35  T3 13->16   (test T1 36->36  T2 28->28  T3 15->20)
    best T3  contrast/bigram/ppr/temporal/rrf1/recency/fixed      dev T1 37->36  T2 32->34  T3 15->15   (test T1 31->35  T2 29->30  T3  8->14)
    T1: combinations using it, dev acc@1 up 20, down 25, same 1305; best dev hits over all combinations 38 -> 38
    T2: combinations using it, dev acc@1 up 25, down 5, same 1320; best dev hits over all combinations 35 -> 35
    T3: combinations using it, dev acc@1 up 685, down 145, same 520; best dev hits over all combinations 15 -> 20
    decision: REVERT (dev: a drop, a rise)
```

The literal reading of the rule (first run) gave:

```
  (first run, literal reading: watched = each tier's best over all 2400 combinations)
  A1 temporal calendar parser: s4 temporal -> temporal_kr; 1350 of 2400 combinations use it
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1  5-> 5  T2  5-> 5  T3  8-> 8   (test T1  7-> 7  T2  5-> 5  T3 10->10)
    best T1  none/bigram/none/none/-/none/fixed                   dev T1 38->38  T2 35->35  T3  9-> 9   (test T1 39->39  T2 29->29  T3  9-> 9)
    best T2  none/bigram/none/none/-/recency/always               dev T1 36->36  T2 35->35  T3 13->13   (test T1 36->36  T2 28->28  T3 15->15)
    best T3  contrast/bigram/ppr/none/rrf1/recency/fixed          dev T1 37->37  T2 32->32  T3 15->15   (test T1 31->31  T2 29->29  T3  8-> 8)
    decision: REVERT (dev: no drop, no rise)
```

The T1 drops come from no T1 query changing its ranking: the pooled dev threshold is refitted
once T3 tops change (best T1: 0.314 -> 0.172), and T1 no-answer q030 is then answered. Under
both readings the rule reverts it, although the best T3 dev combination would rise 15 -> 20.

### A2: agent-memory recency without scaling by the top (S6a recency, `om_recency.recall_scores`) - reverted

Motivation (dev): the initial chain abstains on 39/40 T1, 38/40 T2 and 31/40 T3 dev queries;
35 of the T1 abstentions had the gold at rank 1. With relevance divided by the query's top, the
top score is weight x recency, which cannot separate answerable from no-answer queries. Change:
`om_recency_abs.recall_scores` = rel x w x recency with the relevance as given (order within a
query unchanged).

```
  A2 recency without scaling by the top: s6a recency -> recency_abs; 480 of 2400 combinations use it
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1  5->13  T2  5->12  T3  8->11   (test T1  7->14  T2  5->16  T3 10->11)
    best T1  none/bm25/none/temporal/additive/recency/always      dev T1 37->37  T2 33->33  T3 10->10   (test T1 36->36  T2 29->29  T3 12->12)
    best T2  none/bigram/none/none/-/recency/always               dev T1 36->36  T2 35->35  T3 13->13   (test T1 36->36  T2 28->28  T3 15->15)
    best T3  contrast/bigram/ppr/none/rrf1/recency/fixed          dev T1 37->36  T2 32->34  T3 15->13   (test T1 31->35  T2 29->30  T3  8-> 8)
    T1: combinations using it, dev acc@1 up 75, down 30, same 375; best dev hits over all combinations 38 -> 38
    T2: combinations using it, dev acc@1 up 80, down 10, same 390; best dev hits over all combinations 35 -> 36
    T3: combinations using it, dev acc@1 up 50, down 30, same 400; best dev hits over all combinations 15 -> 13
    decision: REVERT (dev: a drop, a rise)
```

The initial chain gains 8 / 7 / 3 dev queries, but the best T3 combination using recency (a
fixed threshold) loses T1 and T3 queries through its refitted threshold.

### A3: soft PPR seeds (S3 ppr, `ppr.episode_scores`) - reverted

Motivation (dev): paraphrase queries name things with synonyms (컴퓨터 / 노트북, 애인 / 여자친구,
버려진 강아지 쉼터 / 유기견 보호소); at most 2 of 7 dev paraphrase queries are answered by any
combination. Change: `ppr_soft.episode_scores` also restarted the walk at every store term whose
Kiwi CoNg similarity to a query term is >= 0.7 (nx_contrast's SOFT_MATCH).

```
  A3 PPR soft seeds: s3 ppr -> ppr_soft; 900 of 2400 combinations use it
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1  5-> 5  T2  5-> 5  T3  8-> 9   (test T1  7-> 7  T2  5-> 5  T3 10-> 9)
    best T1  none/bm25/ppr/none/additive/none/always              dev T1 37->36  T2 31->27  T3  6-> 6   (test T1 37->36  T2 30->29  T3  4-> 5)
    best T2  none/bigram/ppr/none/additive/recency/always         dev T1 36->33  T2 35->30  T3 11-> 9   (test T1 36->30  T2 29->27  T3 11->13)
    best T3  contrast/bigram/ppr/none/rrf1/recency/fixed          dev T1 37->35  T2 32->27  T3 15-> 7   (test T1 31->31  T2 29->26  T3  8-> 9)
    T1: combinations using it, dev acc@1 up 100, down 400, same 400; best dev hits over all combinations 38 -> 38
    T2: combinations using it, dev acc@1 up 40, down 510, same 350; best dev hits over all combinations 35 -> 35
    T3: combinations using it, dev acc@1 up 110, down 520, same 270; best dev hits over all combinations 15 -> 13
    decision: REVERT (dev: a drop, a rise)
```

CoNg similarity is contextual (강아지 ~ 고양이 0.88, 컴퓨터 ~ 노트북 only 0.72), so the extra seeds
mostly add noise.

### A4: recency half-life 25 runs instead of 50 (S6a recency, `om_recency.recency`) - reverted

Motivation (dev): in the best T3 combination, update queries lose to an older version of the
fact (q181: run 48 beats run 88; q197: run 67 beats run 103). Change: `om_recency_hl25.recency`
with HALF_LIFE 25 (floor and weight unchanged).

```
  A4 recency half-life 25: s6a recency -> recency_hl25; 480 of 2400 combinations use it
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1  5-> 4  T2  5-> 5  T3  8-> 8   (test T1  7-> 7  T2  5-> 6  T3 10->10)
    best T1  none/bm25/none/temporal/additive/recency/always      dev T1 37->36  T2 33->35  T3 10->11   (test T1 36->35  T2 29->28  T3 12->13)
    best T2  none/bigram/none/none/-/recency/always               dev T1 36->36  T2 35->34  T3 13->13   (test T1 36->37  T2 28->30  T3 15->16)
    best T3  contrast/bigram/ppr/none/rrf1/recency/fixed          dev T1 37->33  T2 32->33  T3 15->11   (test T1 31->34  T2 29->30  T3  8->12)
    T1: combinations using it, dev acc@1 up 0, down 335, same 145; best dev hits over all combinations 38 -> 38
    T2: combinations using it, dev acc@1 up 51, down 170, same 259; best dev hits over all combinations 35 -> 35
    T3: combinations using it, dev acc@1 up 123, down 95, same 262; best dev hits over all combinations 15 -> 13
    decision: REVERT (dev: a drop, a rise)
```

### A5: entity expansion from the top hit only (S3 entity, `hs_entity.entity_rank` n_seeds) - reverted

Motivation (dev): in multihop queries the gold is reached from the bridge episode, but the 2nd
and 3rd seeds (weak BM25 matches) expand too, and the gold ranks 2nd or 3rd among the expanded
episodes in 4 of 7 dev multihop queries. Change: `hs_entity_one_seed.entity_rank` with
n_seeds 3 -> 1.

```
  A5 entity expansion from one seed: s3 entity -> entity_1seed; 900 of 2400 combinations use it
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1  5-> 5  T2  5-> 5  T3  8-> 8   (test T1  7-> 7  T2  5-> 5  T3 10->10)
    best T1  none/bm25/entity/none/additive/none/fixed            dev T1 38->38  T2 31->31  T3  8-> 8   (test T1 39->39  T2 33->33  T3  9-> 9)
    best T2  none/bigram/entity/none/additive/rerank/always       dev T1 36->36  T2 34->33  T3 12->10   (test T1 37->37  T2 30->30  T3 10-> 9)
    best T3  contrast/bm25/entity/none/additive/actr/always       dev T1 21->30  T2 25->27  T3 13->14   (test T1 19->25  T2 22->23  T3 12->15)
    T1: combinations using it, dev acc@1 up 530, down 0, same 370; best dev hits over all combinations 38 -> 38
    T2: combinations using it, dev acc@1 up 500, down 40, same 360; best dev hits over all combinations 35 -> 35
    T3: combinations using it, dev acc@1 up 350, down 170, same 380; best dev hits over all combinations 15 -> 15
    decision: REVERT (dev: a drop, a rise)
```

It helps T1 in 530 of 900 combinations, but the best T2 combination among them loses one dev
query.

### Why five attempts and not eight

The remaining dev weaknesses are multihop (the gold can only beat the bridge if seeds leave the
entity arm, which would put a neighbour above the answer for every other query), paraphrase (A3
showed Kiwi's similarity is too loose to fix it with one change) and the no-answer decisions
(set by S6b's design, not by a technique part). Every change that moves T3 top scores also moves
the pooled fixed threshold, which the rule then sees as a T1 or T2 drop. No further one-part
change had a dev-grounded reason to pass, so the last three attempts were not spent.

## Printed output

Exact output of `python -m bench.combo --table docs/bench/combo_all.tsv` at this commit (the
time column and the order inside groups tied on accuracy, MRR and components depend on the
machine).

```
data: 240 episodes, 240 queries; seed 20261216
options: s1=none,hash,jaccard,contrast,minhash; s2=bigram,bm25; s3=none,ppr,entity; s4=none,temporal; s5=rrf60,rrf1,additive; s6a=none,memscore,rerank,recency,actr; s6b=always,fixed,conformal
combinations: 2400

== step 1: initial chain contrast/bm25/ppr/temporal/additive/recency/conformal
  T1 dev 0.125 ( 5/40)  R@3 1.000  MRR 1.000   test 0.175 ( 7/40)  R@3 1.000  MRR 0.986
  T2 dev 0.125 ( 5/40)  R@3 1.000  MRR 0.972   test 0.125 ( 5/40)  R@3 0.944  MRR 0.879
  T3 dev 0.200 ( 8/40)  R@3 0.611  MRR 0.504   test 0.250 (10/40)  R@3 0.556  MRR 0.474
  per kind:
  T1 exact       dev 0.028 ( 1/36)  R@3 1.000  MRR 1.000   test 0.083 ( 3/36)  R@3 1.000  MRR 0.986
  T1 no_answer   dev 1.000 ( 4/ 4)  R@3 0.000  MRR 0.000   test 1.000 ( 4/ 4)  R@3 0.000  MRR 0.000
  T2 distractor  dev 0.000 ( 0/ 9)  R@3 1.000  MRR 1.000   test 0.000 ( 0/ 9)  R@3 1.000  MRR 0.815
  T2 duplicate   dev 0.111 ( 1/ 9)  R@3 1.000  MRR 1.000   test 0.111 ( 1/ 9)  R@3 1.000  MRR 1.000
  T2 morph       dev 0.000 ( 0/ 9)  R@3 1.000  MRR 0.944   test 0.111 ( 1/ 9)  R@3 1.000  MRR 1.000
  T2 no_answer   dev 1.000 ( 4/ 4)  R@3 0.000  MRR 0.000   test 0.750 ( 3/ 4)  R@3 0.000  MRR 0.000
  T2 recent      dev 0.000 ( 0/ 9)  R@3 1.000  MRR 0.944   test 0.000 ( 0/ 9)  R@3 0.778  MRR 0.700
  T3 combined    dev 0.000 ( 0/ 7)  R@3 0.571  MRR 0.339   test 0.000 ( 0/ 7)  R@3 0.143  MRR 0.100
  T3 multihop    dev 0.000 ( 0/ 7)  R@3 0.143  MRR 0.240   test 0.000 ( 0/ 7)  R@3 0.143  MRR 0.177
  T3 no_answer   dev 1.000 ( 4/ 4)  R@3 0.000  MRR 0.000   test 1.000 ( 4/ 4)  R@3 0.000  MRR 0.000
  T3 paraphrase  dev 0.000 ( 0/ 7)  R@3 0.286  MRR 0.252   test 0.000 ( 0/ 7)  R@3 0.571  MRR 0.436
  T3 temporal    dev 0.000 ( 0/ 8)  R@3 1.000  MRR 0.667   test 0.125 ( 1/ 8)  R@3 0.875  MRR 0.760
  T3 update      dev 0.571 ( 4/ 7)  R@3 1.000  MRR 1.000   test 0.714 ( 5/ 7)  R@3 1.000  MRR 0.857

== baseline none/bigram/none/none/-/none/always
  T1 dev 0.900 (36/40)  R@3 1.000  MRR 1.000   test 0.925 (37/40)  R@3 1.000  MRR 1.000
  T2 dev 0.825 (33/40)  R@3 0.944  MRR 0.943   test 0.750 (30/40)  R@3 0.944  MRR 0.882
  T3 dev 0.225 ( 9/40)  R@3 0.528  MRR 0.390   test 0.225 ( 9/40)  R@3 0.472  MRR 0.384

== step 2: all 2400 combinations per tier (dev); evaluated in 10.7 s after 23.3 s of shared work

  T1: top 10 on dev (ties: MRR, fewer components)
   1 none/bigram/none/none/-/none/fixed                   dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.975
   2 none/bm25/none/none/-/none/fixed                     dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.950
   3 contrast/bigram/none/none/-/none/fixed               dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.975
   4 contrast/bm25/none/none/-/none/fixed                 dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.950
   5 hash/bigram/none/none/-/none/fixed                   dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.975
   6 hash/bm25/none/none/-/none/fixed                     dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.950
   7 jaccard/bigram/none/none/-/none/fixed                dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.975
   8 jaccard/bm25/none/none/-/none/fixed                  dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.950
   9 minhash/bigram/none/none/-/none/fixed                dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.975
  10 minhash/bm25/none/none/-/none/fixed                  dev 0.950 (38/40)  R@3 1.000  MRR 1.000   test 0.950
     distribution of dev acc@1: min 0.075  median 0.450  max 0.950

  T2: top 10 on dev (ties: MRR, fewer components)
   1 none/bigram/none/none/-/recency/always               dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   2 contrast/bigram/none/none/-/recency/always           dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   3 hash/bigram/none/none/-/recency/always               dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   4 jaccard/bigram/none/none/-/recency/always            dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   5 minhash/bigram/none/none/-/recency/always            dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   6 none/bigram/none/none/-/recency/fixed                dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   7 contrast/bigram/none/none/-/recency/fixed            dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   8 hash/bigram/none/none/-/recency/fixed                dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
   9 jaccard/bigram/none/none/-/recency/fixed             dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
  10 minhash/bigram/none/none/-/recency/fixed             dev 0.875 (35/40)  R@3 1.000  MRR 0.986   test 0.700
     distribution of dev acc@1: min 0.050  median 0.350  max 0.875

  T3: top 10 on dev (ties: MRR, fewer components)
   1 contrast/bigram/ppr/none/rrf1/recency/fixed          dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   2 contrast/bigram/ppr/temporal/rrf1/recency/fixed      dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   3 jaccard/bigram/ppr/none/rrf1/recency/fixed           dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   4 jaccard/bigram/ppr/temporal/rrf1/recency/fixed       dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   5 minhash/bigram/ppr/none/rrf1/recency/fixed           dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   6 minhash/bigram/ppr/temporal/rrf1/recency/fixed       dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   7 hash/bigram/ppr/none/rrf1/recency/fixed              dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   8 hash/bigram/ppr/temporal/rrf1/recency/fixed          dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
   9 none/bigram/ppr/none/rrf1/recency/fixed              dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
  10 none/bigram/ppr/temporal/rrf1/recency/fixed          dev 0.375 (15/40)  R@3 0.556  MRR 0.503   test 0.200
     distribution of dev acc@1: min 0.100  median 0.200  max 0.375

  best dev acc@1 per tier for each slot option (max over the other slots):
   s1  none        T1 0.950  T2 0.875  T3 0.375
   s1  hash        T1 0.950  T2 0.875  T3 0.375
   s1  jaccard     T1 0.950  T2 0.875  T3 0.375
   s1  contrast    T1 0.950  T2 0.875  T3 0.375
   s1  minhash     T1 0.950  T2 0.875  T3 0.375
   s2  bigram      T1 0.950  T2 0.875  T3 0.375
   s2  bm25        T1 0.950  T2 0.875  T3 0.325
   s3  none        T1 0.950  T2 0.875  T3 0.325
   s3  ppr         T1 0.925  T2 0.875  T3 0.375
   s3  entity      T1 0.950  T2 0.850  T3 0.325
   s4  none        T1 0.950  T2 0.875  T3 0.375
   s4  temporal    T1 0.950  T2 0.875  T3 0.375
   s5  rrf60       T1 0.925  T2 0.825  T3 0.300
   s5  rrf1        T1 0.925  T2 0.850  T3 0.375
   s5  additive    T1 0.950  T2 0.875  T3 0.325
   s5  None        T1 0.950  T2 0.875  T3 0.325
   s6a none        T1 0.950  T2 0.875  T3 0.225
   s6a memscore    T1 0.825  T2 0.575  T3 0.300
   s6a rerank      T1 0.925  T2 0.850  T3 0.300
   s6a recency     T1 0.925  T2 0.875  T3 0.375
   s6a actr        T1 0.775  T2 0.725  T3 0.325
   s6b always      T1 0.925  T2 0.875  T3 0.325
   s6b fixed       T1 0.950  T2 0.875  T3 0.375
   s6b conformal   T1 0.875  T2 0.575  T3 0.275
  full table written to docs/bench/combo_all.tsv

== step 3: kept repairs, each against the state before it (dev hits before->after)
  none kept
  every attempt, kept or reverted, is logged in docs/bench/combo.md

== step 4a: initial chain on the full range
  contrast/bm25/ppr/temporal/additive/recency/conformal
    dev  0.150 (18/120)  R@3 0.870  MRR 0.825
    test 0.183 (22/120)  R@3 0.833  MRR 0.780

== step 4b: routing
  T1 top 5: none/bigram/none/none/-/none/fixed, none/bm25/none/none/-/none/fixed, contrast/bigram/none/none/-/none/fixed, contrast/bm25/none/none/-/none/fixed, hash/bigram/none/none/-/none/fixed
  T2 top 5: none/bigram/none/none/-/recency/always, contrast/bigram/none/none/-/recency/always, hash/bigram/none/none/-/recency/always, jaccard/bigram/none/none/-/recency/always, minhash/bigram/none/none/-/recency/always
  T3 top 5: contrast/bigram/ppr/none/rrf1/recency/fixed, contrast/bigram/ppr/temporal/rrf1/recency/fixed, jaccard/bigram/ppr/none/rrf1/recency/fixed, jaccard/bigram/ppr/temporal/rrf1/recency/fixed, minhash/bigram/ppr/none/rrf1/recency/fixed
  router parameters (fitted on dev): {'use_time': True, 'use_recent': True, 't1_min': 2, 't1_second_max': 1, 't2_shared': 3}
  router tier accuracy dev: 0.742; true->routed T1->T1:37 T1->T2:1 T1->T3:2 T2->T1:13 T2->T2:20 T2->T3:7 T3->T1:4 T3->T2:4 T3->T3:32
  router tier accuracy test: 0.775; true->routed T1->T1:36 T1->T3:4 T2->T1:6 T2->T2:27 T2->T3:7 T3->T1:6 T3->T2:4 T3->T3:30
  oracle router (true tier) with each tier's best: dev 0.733 (88/120)  R@3 0.852  MRR 0.830
  oracle router (true tier) with each tier's best: test 0.625 (75/120)  R@3 0.861  MRR 0.766
  best routed candidate on dev: none/bigram/none/none/-/none/fixed | none/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed
    dev 0.733 (88/120)  R@3 0.852  MRR 0.830
    test 0.625 (75/120)  R@3 0.852  MRR 0.762

== step 4c: top 10 of all candidates by dev full-range acc@1 (ties: dev MRR, fewer components, then median time per query)
 #  combination (S1/S2/S3/S4/S5/S6a/S6b)                  T1 dev T1 test   T2 dev T2 test   T3 dev T3 test  all dev all test  MRR dev MRR test comp
 1  routed: contrast/bigram/none/none/-/none/fixed | ...   0.925   0.950    0.900   0.675    0.375   0.250    0.733   0.625    0.830    0.762    7
 2  routed: none/bigram/none/none/-/none/fixed | cont...   0.925   0.950    0.900   0.675    0.375   0.250    0.733   0.625    0.830    0.762    7
 3  routed: none/bigram/none/none/-/none/fixed | none...   0.925   0.950    0.900   0.675    0.375   0.250    0.733   0.625    0.830    0.762    7
 4  routed: contrast/bigram/none/none/-/none/fixed | ...   0.925   0.950    0.900   0.675    0.375   0.250    0.733   0.625    0.830    0.762    7
 5  routed: contrast/bm25/none/none/-/none/fixed | co...   0.925   0.925    0.900   0.675    0.375   0.250    0.733   0.617    0.830    0.762    8
 6  routed: contrast/bm25/none/none/-/none/fixed | no...   0.925   0.925    0.900   0.675    0.375   0.250    0.733   0.617    0.830    0.762    8
 7  routed: none/bm25/none/none/-/none/fixed | none/b...   0.925   0.925    0.900   0.675    0.375   0.250    0.733   0.617    0.830    0.762    8
 8  routed: none/bm25/none/none/-/none/fixed | contra...   0.925   0.925    0.900   0.675    0.375   0.250    0.733   0.617    0.830    0.762    8
 9  routed: hash/bigram/none/none/-/none/fixed | none...   0.925   0.950    0.900   0.675    0.375   0.250    0.733   0.625    0.830    0.762    8
10  routed: contrast/bigram/none/none/-/none/fixed | ...   0.925   0.950    0.900   0.675    0.375   0.250    0.733   0.625    0.830    0.762    8
  full slot choices:
   1 routed  T1 contrast/bigram/none/none/-/none/fixed | T2 none/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   2 routed  T1 none/bigram/none/none/-/none/fixed | T2 contrast/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   3 routed  T1 none/bigram/none/none/-/none/fixed | T2 none/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   4 routed  T1 contrast/bigram/none/none/-/none/fixed | T2 contrast/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   5 routed  T1 contrast/bm25/none/none/-/none/fixed | T2 contrast/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   6 routed  T1 contrast/bm25/none/none/-/none/fixed | T2 none/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   7 routed  T1 none/bm25/none/none/-/none/fixed | T2 none/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   8 routed  T1 none/bm25/none/none/-/none/fixed | T2 contrast/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
   9 routed  T1 hash/bigram/none/none/-/none/fixed | T2 none/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/none/rrf1/recency/fixed
  10 routed  T1 contrast/bigram/none/none/-/none/fixed | T2 none/bigram/none/none/-/recency/always | T3 contrast/bigram/ppr/temporal/rrf1/recency/fixed
  for reference, not a ranking step: the 10 best single combinations by the same key (without the time tie-break)
 #  combination (S1/S2/S3/S4/S5/S6a/S6b)                  T1 dev T1 test   T2 dev T2 test   T3 dev T3 test  all dev all test  MRR dev MRR test comp
 1  contrast/bm25/ppr/none/additive/recency/always         0.925   0.900    0.875   0.725    0.300   0.300    0.700   0.642    0.825    0.780    5
 2  contrast/bm25/ppr/none/additive/recency/fixed          0.925   0.900    0.875   0.700    0.300   0.300    0.700   0.633    0.825    0.780    6
 3  contrast/bm25/ppr/temporal/additive/recency/always     0.925   0.900    0.875   0.725    0.300   0.300    0.700   0.642    0.825    0.780    6
 4  contrast/bm25/ppr/temporal/additive/recency/fixed      0.925   0.900    0.875   0.700    0.300   0.300    0.700   0.633    0.825    0.780    7
 5  jaccard/bm25/ppr/none/additive/recency/always          0.925   0.900    0.875   0.725    0.300   0.300    0.700   0.642    0.825    0.780    5
 6  jaccard/bm25/ppr/none/additive/recency/fixed           0.925   0.900    0.875   0.700    0.300   0.300    0.700   0.633    0.825    0.780    6
 7  jaccard/bm25/ppr/temporal/additive/recency/always      0.925   0.900    0.875   0.725    0.300   0.300    0.700   0.642    0.825    0.780    6
 8  jaccard/bm25/ppr/temporal/additive/recency/fixed       0.925   0.900    0.875   0.700    0.300   0.300    0.700   0.633    0.825    0.780    7
 9  minhash/bm25/ppr/none/additive/recency/always          0.925   0.900    0.875   0.725    0.300   0.300    0.700   0.642    0.825    0.780    5
10  minhash/bm25/ppr/none/additive/recency/fixed           0.925   0.900    0.875   0.700    0.300   0.300    0.700   0.633    0.825    0.780    6
  ties broken by median time per query on 30 dev queries: 21 candidates timed
  median time per query (s, this machine):
   1 0.0012
   2 0.0012
   3 0.0013
   4 0.0013
   5 0.0007
   6 0.0007
   7 0.0007
   8 0.0009
   9 0.0012
  10 0.0012
  initial chain: 0.0535

== pre-registered checks
  1. baseline T1 dev acc@1 0.900 >= 0.8: pass
  2. baseline dev acc@1 T1 0.900 > T2 0.825 > T3 0.225: pass
  3. top-10 mean (dev - test) full-range acc@1 +0.112; |gap| <= 0.05: FAIL

total 47.6 s
```

## Top 10 (from the output above)

All ten are routed candidates: the router sends a query to a per-tier best combination. They tie
on dev (0.733 full range, MRR 0.830) and differ only in S1 / S2 choices that change nothing on
dev; the timing tie-break orders them. The T3 slot is always 2-gram Jaccard + PPR + RRF k=1 +
agent-memory recency + fixed threshold (row 10 adds the temporal arm, a no-op), T2 is 2-gram
Jaccard + recency, T1 is 2-gram or BM25 with a fixed threshold.

| # | T1 combination | T2 combination | T3 combination | dev T1 / T2 / T3 / all | test T1 / T2 / T3 / all | MRR dev / test |
|---|---|---|---|---|---|---|
| 1 | contrast/bigram/none/none/-/none/fixed | none/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .950 / .675 / .250 / .625 | .830 / .762 |
| 2 | none/bigram/none/none/-/none/fixed | contrast/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .950 / .675 / .250 / .625 | .830 / .762 |
| 3 | none/bigram/none/none/-/none/fixed | none/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .950 / .675 / .250 / .625 | .830 / .762 |
| 4 | contrast/bigram/none/none/-/none/fixed | contrast/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .950 / .675 / .250 / .625 | .830 / .762 |
| 5 | contrast/bm25/none/none/-/none/fixed | contrast/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .925 / .675 / .250 / .617 | .830 / .762 |
| 6 | contrast/bm25/none/none/-/none/fixed | none/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .925 / .675 / .250 / .617 | .830 / .762 |
| 7 | none/bm25/none/none/-/none/fixed | none/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .925 / .675 / .250 / .617 | .830 / .762 |
| 8 | none/bm25/none/none/-/none/fixed | contrast/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .925 / .675 / .250 / .617 | .830 / .762 |
| 9 | hash/bigram/none/none/-/none/fixed | none/bigram/none/none/-/recency/always | contrast/bigram/ppr/none/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .950 / .675 / .250 / .625 | .830 / .762 |
| 10 | contrast/bigram/none/none/-/none/fixed | none/bigram/none/none/-/recency/always | contrast/bigram/ppr/temporal/rrf1/recency/fixed | .925 / .900 / .375 / .733 | .950 / .675 / .250 / .625 | .830 / .762 |

Per-tier numbers of a routed candidate are over the queries of that true tier, whatever the
router sent them to. The best single combination (contrast/bm25/ppr/none/additive/recency/always,
dev 0.700, test 0.642) ranks below all routed candidates on dev but scores higher on test.

## Data check

No item looked mislabelled. The 23 queries that no combination answers correctly were read: they
are multihop, paraphrase, combined, one recent (q136: 장 볼 vs 장보기) and one temporal (q188), and
their gold matches the generator's stated rules (for example q175 and q185 name a month in which
an earlier version was still in effect, which the update+temporal rule makes the gold).

## Limits

- 40 queries per tier and split: one query is 0.025 of a tier's accuracy. The tier bests are
  picked from 2400 combinations on 40 dev queries each, and check 3 shows the cost (T2 best
  0.875 dev -> 0.700 test; T3 best 0.375 -> 0.200).
- Many combinations tie: S4 temporal is a no-op with the original parser, and S1 changes only a
  few duplicate groups. Ties are broken by MRR, components and then time or name, not by merit.
- Fixed and conformal thresholds are fitted on the same dev queries they are scored on; the
  pooled fit couples tiers (a T3 change moves T1 decisions).
- Re-scoring uses the episode's own run as its last retrieval (there is no retrieval history),
  and `important` from the data.
- Left out by the criteria's scope: versioning stores, schedulers, caches, bandits, change
  detection, replay, QD, causal and incremental computation.
- Nothing is wired into `brain/run.py`, the CLI or role files.
