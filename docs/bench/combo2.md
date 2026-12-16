# Combination benchmark, second run: the two design defects fixed

Criteria: `docs/bench/combo_criteria.md` (first run) as changed by `docs/bench/combo2_criteria.md`
(this run; it wins where they disagree). Data: `bench/data/combo2/` (480 episodes, 600 queries,
seed 20261216). Code: `brain/calc/combo2.py` (per-tier decisions, kept repairs, router),
`bench/combo2.py` (benchmark), `tests/test_calc_combo2.py`; the first run's `brain/calc/combo.py`
and `bench/combo.py` are reused unchanged. Full per-combination table: `docs/bench/combo2_all.tsv`
(per-tier fits and pooled fits, dev and test).

Run: `python -m bench.combo2 --table docs/bench/combo2_all.tsv` (about 11 minutes on this machine;
one attempt: `python -m bench.combo2 --try <name>` with the attempt in `ATTEMPTS`).

## Summary

- **Initial chain** (contrast / BM25 / PPR / temporal / additive / agent-memory recency /
  conformal, one pooled fit) ranks well (dev R@3 1.000 / 0.988 on T1 / T2) but abstains on most
  queries, as in the first run: dev acc@1 T1 0.170, T2 0.300, T3 0.200; full range dev 0.223,
  test 0.217 [0.173, 0.267]. With the kept variants (calendar parser + this week / last weekend)
  T3 rises to 0.240 dev / 0.260 test; full range dev 0.237, test 0.230 [0.183, 0.280].
- **Ranges** (per-tier fits): T1 best dev 1.000 (2-gram Jaccard + conformal, test 1.000); T2 best
  0.820 (BM25 + conformal, test 0.750); T3 best 0.430 (2-gram + PPR + calendar arm + RRF k=60 +
  rerank + fixed, test 0.390). Every query that no combination answers is T3: all multihop
  (33 of 34), 24 combined and 8 paraphrase queries over both splits.
- **Repairs**: 6 attempts. Kept: A1 (Korean calendar parser; the first run reverted it) and the
  new A6 (이번 주 / 지난 주말). Reverted: A2, A3, A4 (each loses dev queries with fits frozen)
  and A5 (literal reading: no watched combination changes; the other reading would keep it).
- **Full range**: best single class contrast/bm25/none/temporal_kr_week/additive/none/fixed,
  dev 0.710, test 0.680 [0.630, 0.733]. Routing: router tier accuracy dev 0.763, test 0.747; the
  best of the 125 routed candidates scores dev 0.660 / test 0.610, so no routed candidate reaches
  the top 10. The oracle router (true tier) with each tier's best class is a ceiling of dev 0.750,
  test 0.713 [0.660, 0.763]: routing would pay only with a better router.
- **Top 10**: ten single-combination classes, dev 0.690-0.710, test 0.647-0.687. All use BM25, the
  calendar arm (7 with A6's variant), additive fusion, no re-scoring and a fixed threshold.
- **Plain baseline** (none/bigram/none/none/-/none/always): dev 0.573, test 0.560 [0.503, 0.617].
- **Pre-registered checks**: 1 pass (baseline T1 dev 0.870), 2 pass (0.870 > 0.670 > 0.180),
  3 pass (top-10 mean dev 0.699, test 0.671, gap +0.029; the first run's gap was +0.112),
  4 pass (best candidate test 0.680 - baseline 0.560 = +0.120 > half-width 0.057).

## What changed from the first run (design)

Everything in the first run's design section (`docs/bench/combo.md`, items 1-6 and 8) holds:
store at query time, S1 groups, S2, arms, fusion, re-scoring, metrics. Changes and new choices:

1. **Data and hidden labels.** `bench/combo2.load` reads the three files and keeps only `id`,
   `run`, `text`, `important` of an episode and `id`, `tier`, `split`, `kind`, `kinds`, `text`,
   `now`, `gold` of a query; `labels` never enter memory beside the function (tested). The
   function sees a query's `text` and `now` only; tier, kind and gold are used for scoring, fits
   and the router's fitting target. Per-kind rows use `kind`.
2. **Three fit scopes for S6b** (fixed threshold, conformal calibration; same rules as the first
   run). *Pooled*: one fit on all 300 dev queries (45 no-answer for conformal) - used for single
   combinations, the initial chain and the full-range ranking of singles. *Per tier*: one fit per
   tier on that tier's 100 dev queries (15 no-answer: the smallest conformal p-value is 1/16, so
   the rule can answer). A routed candidate answers a query with the fit of the tier the router
   sent it to ("routed" mode). The per-tier view of a combination (step 2, tier bests, top 5)
   answers each query with the fit of its true tier ("true" mode): it measures the combination as
   a tier specialist, which is how routing uses it. Per-tier fits are fitted on true-tier dev
   queries, not on the dev queries the router sends to that tier (the criteria's "that tier's dev
   queries").
3. **Repair rule** (Fix 1 b-c). A variant replaces its original in every combination that uses
   it. Every combination keeps the fit it had before the change (frozen threshold value or
   calibration list), in both scopes. Watched: the initial chain (with earlier kept variants; pooled
   fit) and each tier's best dev class (per-tier fits), each compared on all three tiers' dev hits.
   Literal reading (decides): each tier's best over all combinations. Other reading (logged): each
   tier's best among the combinations that use the technique. Keep iff no watched tier drops and
   one rises. After a kept repair the next attempt starts from fresh fits. A kept variant becomes
   an extra option of its slot and replaces its original in the initial chain (attempt order:
   temporal -> temporal_kr -> temporal_kr_week).
4. **Equivalence classes** (Fix 2b). Two candidates are equivalent when they return the same
   episode id, or both abstain, on every dev query (300 for the full-range ranking; the tier's 100
   in "true" mode for the per-tier lists). A class is shown by its simplest member (fewest
   components, then name) and ranked by that member's dev hits, dev MRR, components, name (Fix 2c;
   timing is printed but never ranks). Tier bests, the per-tier top 5 for routing and the top 10 are
   class representatives; single and routed candidates may share a class (no top-10 class holds a routed one).
5. **Routing.** Top 5 classes per tier -> 125 routed candidates; components = 1 for the router +
   distinct active (slot, option) pairs (as before). The router (`combo2.route`) is the first
   run's rule plus an update-word switch (T3 on 바뀌/바뀐/최신/지금/현재) and a calendar list that
   adds the meta's 이번 주 and 주말 (plus 나흘 전); 128 settings searched on dev tier accuracy.
   The update words were written after reading dev queries only.
6. **Bootstrap** (Fix 2d). One matrix of 1000 resamples of the 300 test query positions,
   `numpy.random.default_rng(7)`, shared by every candidate (paired); 95% percentile interval of
   test full-range accuracy@1.
7. **Memory.** Candidate groups are rebuilt per combination instead of cached, and the kept
   repairs are re-judged before the main evaluation; the numbers are unchanged (the cache only
   held derived values).

## Repair log

Every attempt is a module beside the original (originals untouched), committed, judged on dev with
frozen fits, then kept or deleted in a revert commit (its record stays here and in history). Format:
dev hits before->after per tier for each watched combination (test in brackets, reported only),
under both readings; then counts over every combination that uses the technique, with per-tier
("true") and pooled fits.

### A1: calendar expressions in the temporal parser (S4 temporal, `hs_temporal_kr.parse_window`) - KEPT

The first run's variant unchanged (오늘/어제/그저께/N일 전/지난주/지난달/N월, run 1 = Monday
2026-03-02, falling back to the original rules). The original parser parses none of the queries.
The first run reverted it because the pooled threshold, refitted after the change, flipped a T1
no-answer query; with fits frozen that cannot happen, and no T1 or T2 query changes at all.

```
  A1 temporal calendar parser: s4 temporal -> temporal_kr; 1350 of 2400 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1 17->17  T2 30->30  T3 20->24   (test T1 20->20  T2 23->23  T3 22->26)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bigram/ppr/none/rrf60/rerank/fixed              dev T1 63->63  T2 61->61  T3 35->35   (test T1 67->67  T2 64->64  T3 21->21)
    -> KEEP (dev: no drop, a rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1 17->17  T2 30->30  T3 20->24   (test T1 20->20  T2 23->23  T3 22->26)
    best T1  none/bm25/none/temporal/additive/none/conformal      dev T1 100->100  T2 82->82  T3 16->27   (test T1 100->100  T2 79->79  T3 15->26)
    best T2  none/bm25/none/temporal/additive/none/conformal      dev T1 100->100  T2 82->82  T3 16->27   (test T1 100->100  T2 79->79  T3 15->26)
    best T3  none/bigram/ppr/temporal/rrf60/rerank/fixed          dev T1 63->63  T2 61->61  T3 35->39   (test T1 67->67  T2 64->64  T3 21->32)
    -> KEEP (dev: no drop, a rise)
    true   fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 1144, down 31, same 175; best dev hits over all combinations 35 -> 42
    pooled fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 1188, down 20, same 142; best dev hits over all combinations 33 -> 41
    decision (literal reading): KEEP; other reading would KEEP
```

### A2: agent-memory recency without scaling by the top (S6a recency, `om_recency_abs`) - reverted

The first run's variant unchanged (rel x w x recency with the relevance as given).

```
  A2 recency without scaling by the top: s6a recency -> recency_abs; 750 of 3750 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->15  T2 30->15  T3 24->15   (test T1 20->15  T2 23->15  T3 26->15)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->78  T2 77->76  T3 42->34   (test T1 84->84  T2 76->79  T3 35->37)
    -> REVERT (dev: a drop, no rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->15  T2 30->15  T3 24->15   (test T1 20->15  T2 23->15  T3 26->15)
    best T1  none/bm25/none/none/-/recency/always                 dev T1 85->85  T2 78->78  T3 31->31   (test T1 83->83  T2 77->77  T3 23->23)
    best T2  none/bigram/ppr/none/additive/recency/always         dev T1 85->85  T2 78->78  T3 31->31   (test T1 85->85  T2 81->81  T3 29->29)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->78  T2 77->76  T3 42->34   (test T1 84->84  T2 76->79  T3 35->37)
    -> REVERT (dev: a drop, no rise)
    true   fits T1: combinations using it, dev acc@1 up 65, down 235, same 450; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 65, down 265, same 420; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 75, down 364, same 311; best dev hits over all combinations 42 -> 41
    pooled fits T1: combinations using it, dev acc@1 up 105, down 255, same 390; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 100, down 270, same 380; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 110, down 285, same 355; best dev hits over all combinations 41 -> 41
    decision (literal reading): REVERT; other reading would REVERT
```

With fits frozen, A2 is judged against thresholds and calibration lists fitted on the old score
scale (the top was w x recency, up to 1.5, whatever the match); the new top is the relevance
times w x recency (a fused score below 1, or raw BM25 / 2-gram Jaccard), so the frozen fits no
longer separate anything: the initial chain falls below its whole calibration and abstains on
every query (15 per tier = the no-answer queries). Frozen fits are what Fix 1b asks for; a repair that changes the score scale cannot pass them.

### A3: soft PPR seeds (S3 ppr, `ppr_soft`) - reverted

The first run's variant unchanged (restart also at store terms with Kiwi CoNg similarity >= 0.7 to
a query term).

```
  A3 PPR soft seeds: s3 ppr -> ppr_soft; 1350 of 3750 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->22   (test T1 20->21  T2 23->22  T3 26->26)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->84  T2 77->77  T3 42->42   (test T1 84->84  T2 76->76  T3 35->35)
    -> REVERT (dev: a drop, no rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->22   (test T1 20->21  T2 23->22  T3 26->26)
    best T1  none/bm25/ppr/none/additive/none/conformal           dev T1 100->53  T2 80->34  T3 16->15   (test T1 100->55  T2 76->36  T3 17->15)
    best T2  none/bm25/ppr/none/additive/none/conformal           dev T1 100->53  T2 80->34  T3 16->15   (test T1 100->55  T2 76->36  T3 17->15)
    best T3  none/bigram/ppr/temporal_kr/rrf60/rerank/fixed       dev T1 63->63  T2 61->46  T3 41->33   (test T1 67->63  T2 64->56  T3 37->24)
    -> REVERT (dev: a drop, no rise)
    true   fits T1: combinations using it, dev acc@1 up 165, down 840, same 345; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 195, down 960, same 195; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 87, down 1051, same 212; best dev hits over all combinations 42 -> 42
    pooled fits T1: combinations using it, dev acc@1 up 300, down 855, same 195; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 205, down 946, same 199; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 131, down 1071, same 148; best dev hits over all combinations 41 -> 41
    decision (literal reading): REVERT; other reading would REVERT
```

### A4: recency half-life 25 runs instead of 50 (S6a recency, `om_recency_hl25`) - reverted

```
  A4 recency half-life 25: s6a recency -> recency_hl25; 750 of 3750 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->16  T2 30->24  T3 24->21   (test T1 20->18  T2 23->20  T3 26->23)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->83  T2 77->66  T3 42->39   (test T1 84->82  T2 76->73  T3 35->32)
    -> REVERT (dev: a drop, no rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->16  T2 30->24  T3 24->21   (test T1 20->18  T2 23->20  T3 26->23)
    best T1  none/bm25/none/none/-/recency/always                 dev T1 85->82  T2 78->76  T3 31->30   (test T1 83->81  T2 77->79  T3 23->25)
    best T2  none/bigram/ppr/none/additive/recency/always         dev T1 85->84  T2 78->77  T3 31->29   (test T1 85->85  T2 81->81  T3 29->28)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->83  T2 77->66  T3 42->39   (test T1 84->82  T2 76->73  T3 35->32)
    -> REVERT (dev: a drop, no rise)
    true   fits T1: combinations using it, dev acc@1 up 40, down 588, same 122; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 60, down 660, same 30; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 181, down 475, same 94; best dev hits over all combinations 42 -> 41
    pooled fits T1: combinations using it, dev acc@1 up 30, down 668, same 52; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 58, down 627, same 65; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 295, down 371, same 84; best dev hits over all combinations 41 -> 41
    decision (literal reading): REVERT; other reading would REVERT
```

### A5: entity expansion from the top hit only (S3 entity, `hs_entity_one_seed`) - reverted

```
  A5 entity expansion from one seed: s3 entity -> entity_1seed; 1350 of 3750 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->24   (test T1 20->20  T2 23->23  T3 26->26)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->84  T2 77->77  T3 42->42   (test T1 84->84  T2 76->76  T3 35->35)
    -> REVERT (dev: no drop, no rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->24   (test T1 20->20  T2 23->23  T3 26->26)
    best T1  none/bm25/entity/none/additive/none/conformal        dev T1 100->100  T2 82->82  T3 16->16   (test T1 100->100  T2 79->79  T3 15->15)
    best T2  contrast/bm25/entity/none/additive/none/conformal    dev T1 100->100  T2 82->82  T3 16->16   (test T1 100->100  T2 79->79  T3 16->16)
    best T3  contrast/bigram/entity/temporal_kr/additive/recency/fixed dev T1 67->79  T2 68->73  T3 40->40   (test T1 75->82  T2 69->76  T3 30->28)
    -> KEEP (dev: no drop, a rise)
    true   fits T1: combinations using it, dev acc@1 up 840, down 12, same 498; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 900, down 120, same 330; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 524, down 394, same 432; best dev hits over all combinations 42 -> 42
    pooled fits T1: combinations using it, dev acc@1 up 1023, down 0, same 327; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 975, down 85, same 290; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 710, down 328, same 312; best dev hits over all combinations 41 -> 41
    decision (literal reading): REVERT; other reading would KEEP
```

No watched combination of the literal reading uses the entity arm, so nothing it watches moves
("no drop, no rise") and the rule reverts it, although among the combinations that use the entity
arm it raises 840 / 900 / 524 of 1350 per tier (per-tier fits) and the other reading would keep it.

### A6 (new): 이번 주 and 지난 주말 in the calendar parser (S4 temporal_kr, `hs_temporal_kr_week`) - KEPT

Motivation (dev): five T3 dev queries name 이번 주 (q409, q478, q492) or 지난 주말 (q460, q497).
The kept calendar parser has no rule for 이번 주 (no window, empty arm) and reads 지난 주말 as the
whole of last week. Change: two rules before the calendar parser, with the data's calendar
convention: 이번 주 = Monday of now's week .. now - 1, 지난 주말 = Saturday..Sunday of the week
before now's week. The original of this attempt is A1's variant.

```
  A6 calendar parser: this week, last weekend: s4 temporal_kr -> temporal_kr_week; 1350 of 3750 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->24   (test T1 20->20  T2 23->23  T3 26->26)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->84  T2 77->77  T3 42->43   (test T1 84->84  T2 76->76  T3 35->37)
    -> KEEP (dev: no drop, a rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->24   (test T1 20->20  T2 23->23  T3 26->26)
    best T1  none/bm25/none/temporal_kr/additive/none/conformal   dev T1 100->100  T2 82->82  T3 28->30   (test T1 100->100  T2 79->79  T3 28->29)
    best T2  none/bm25/none/temporal_kr/additive/none/conformal   dev T1 100->100  T2 82->82  T3 28->30   (test T1 100->100  T2 79->79  T3 28->29)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->84  T2 77->77  T3 42->43   (test T1 84->84  T2 76->76  T3 35->37)
    -> KEEP (dev: no drop, a rise)
    true   fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 617, down 10, same 723; best dev hits over all combinations 42 -> 43
    pooled fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 640, down 20, same 690; best dev hits over all combinations 41 -> 43
    decision (literal reading): KEEP; other reading would KEEP
```

### Why six attempts and not eight

The remaining dev weaknesses of the watched combinations (read on dev failures of the T3 best
classes) are:

- calendar numbers in the query tokens: 4월 and 5일 전 put the token 4 / 5 into the BM25 query,
  which matches 주 4일제 (e203) and makes it the answer of three 4월 dev queries (q472, q483,
  q486). The fix belongs to the query tokenisation that S2 BM25, the PPR seeds and the router share
  (`bm25.tokenize` via `combo.query_context`), not to one part of one slot's technique, so it was
  not attempted;
- multihop (0 of 17 dev for every combination): the bridge episode ranks first; reaching the
  answer needs the entity arm, which no watched combination of the literal reading uses, so no
  entity change can pass (A5 shows it);
- paraphrase and update + paraphrase: no shared content word; A3 showed Kiwi's similarity is too
  loose for soft matching;
- no-answer decisions of the T3 best (fixed threshold answers most no-answer queries): the
  per-tier fit already maximises dev accuracy; this is S6b's design, not a technique part.

No other one-part change had a dev-grounded reason to pass, so two attempts were left unspent.

## Printed output

Exact output of `python -m bench.combo2 --table docs/bench/combo2_all.tsv` at this commit (the
timing figures depend on the machine; everything else is deterministic). Long representative names
in the table are cut; the full slot choices follow it.

```
data: 480 episodes, 600 queries; seed 20261216; hidden labels dropped at load
options: s1=none,hash,jaccard,contrast,minhash; s2=bigram,bm25; s3=none,ppr,entity; s4=none,temporal,temporal_kr,temporal_kr_week; s5=rrf60,rrf1,additive; s6a=none,memscore,rerank,recency,actr; s6b=always,fixed,conformal
combinations: 5100

== step 1: initial chain contrast/bm25/ppr/temporal/additive/recency/conformal (one pooled dev fit)
  T1 dev 0.170 ( 17/100)  R@3 1.000  MRR 0.982   test 0.200 ( 20/100)  R@3 1.000  MRR 1.000
  T2 dev 0.300 ( 30/100)  R@3 0.988  MRR 0.942   test 0.230 ( 23/100)  R@3 0.988  MRR 0.952
  T3 dev 0.200 ( 20/100)  R@3 0.494  MRR 0.432   test 0.220 ( 22/100)  R@3 0.506  MRR 0.412
  per kind:
  T1 exact       dev 0.035 (  3/ 85)  R@3 1.000  MRR 0.982   test 0.106 (  9/ 85)  R@3 1.000  MRR 1.000
  T1 noanswer    dev 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000   test 0.733 ( 11/ 15)  R@3 0.000  MRR 0.000
  T2 distractor  dev 0.048 (  1/ 21)  R@3 1.000  MRR 1.000   test 0.095 (  2/ 21)  R@3 1.000  MRR 1.000
  T2 duplicate   dev 0.429 (  9/ 21)  R@3 1.000  MRR 0.952   test 0.048 (  1/ 21)  R@3 1.000  MRR 0.944
  T2 morph       dev 0.182 (  4/ 22)  R@3 1.000  MRR 1.000   test 0.136 (  3/ 22)  R@3 1.000  MRR 1.000
  T2 noanswer    dev 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000   test 1.000 ( 15/ 15)  R@3 0.000  MRR 0.000
  T2 recent      dev 0.095 (  2/ 21)  R@3 0.952  MRR 0.813   test 0.095 (  2/ 21)  R@3 0.952  MRR 0.861
  T3 combined    dev 0.000 (  0/ 17)  R@3 0.059  MRR 0.061   test 0.059 (  1/ 17)  R@3 0.176  MRR 0.149
  T3 multihop    dev 0.000 (  0/ 17)  R@3 0.059  MRR 0.090   test 0.000 (  0/ 17)  R@3 0.118  MRR 0.159
  T3 noanswer    dev 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000   test 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000
  T3 paraphrase  dev 0.059 (  1/ 17)  R@3 0.588  MRR 0.554   test 0.000 (  0/ 17)  R@3 0.588  MRR 0.400
  T3 temporal    dev 0.059 (  1/ 17)  R@3 0.765  MRR 0.512   test 0.059 (  1/ 17)  R@3 0.647  MRR 0.384
  T3 update      dev 0.235 (  4/ 17)  R@3 1.000  MRR 0.941   test 0.353 (  6/ 17)  R@3 1.000  MRR 0.971

   with kept variants: contrast/bm25/ppr/temporal_kr_week/additive/recency/conformal
  T1 dev 0.170 ( 17/100)  R@3 1.000  MRR 0.982   test 0.200 ( 20/100)  R@3 1.000  MRR 1.000
  T2 dev 0.300 ( 30/100)  R@3 0.988  MRR 0.942   test 0.230 ( 23/100)  R@3 0.988  MRR 0.952
  T3 dev 0.240 ( 24/100)  R@3 0.541  MRR 0.522   test 0.260 ( 26/100)  R@3 0.588  MRR 0.520
  per kind:
  T1 exact       dev 0.035 (  3/ 85)  R@3 1.000  MRR 0.982   test 0.106 (  9/ 85)  R@3 1.000  MRR 1.000
  T1 noanswer    dev 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000   test 0.733 ( 11/ 15)  R@3 0.000  MRR 0.000
  T2 distractor  dev 0.048 (  1/ 21)  R@3 1.000  MRR 1.000   test 0.095 (  2/ 21)  R@3 1.000  MRR 1.000
  T2 duplicate   dev 0.429 (  9/ 21)  R@3 1.000  MRR 0.952   test 0.048 (  1/ 21)  R@3 1.000  MRR 0.944
  T2 morph       dev 0.182 (  4/ 22)  R@3 1.000  MRR 1.000   test 0.136 (  3/ 22)  R@3 1.000  MRR 1.000
  T2 noanswer    dev 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000   test 1.000 ( 15/ 15)  R@3 0.000  MRR 0.000
  T2 recent      dev 0.095 (  2/ 21)  R@3 0.952  MRR 0.813   test 0.095 (  2/ 21)  R@3 0.952  MRR 0.861
  T3 combined    dev 0.118 (  2/ 17)  R@3 0.235  MRR 0.232   test 0.059 (  1/ 17)  R@3 0.294  MRR 0.240
  T3 multihop    dev 0.000 (  0/ 17)  R@3 0.059  MRR 0.090   test 0.000 (  0/ 17)  R@3 0.118  MRR 0.159
  T3 noanswer    dev 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000   test 0.933 ( 14/ 15)  R@3 0.000  MRR 0.000
  T3 paraphrase  dev 0.059 (  1/ 17)  R@3 0.588  MRR 0.554   test 0.000 (  0/ 17)  R@3 0.588  MRR 0.400
  T3 temporal    dev 0.176 (  3/ 17)  R@3 0.824  MRR 0.794   test 0.294 (  5/ 17)  R@3 0.941  MRR 0.828
  T3 update      dev 0.235 (  4/ 17)  R@3 1.000  MRR 0.941   test 0.353 (  6/ 17)  R@3 1.000  MRR 0.971

== baseline none/bigram/none/none/-/none/always
  T1  dev 0.870 ( 87/100)  R@3 1.000  MRR 1.000   test 0.870 ( 87/100)  R@3 1.000  MRR 1.000
  T2  dev 0.670 ( 67/100)  R@3 0.882  MRR 0.851   test 0.710 ( 71/100)  R@3 0.906  MRR 0.884
  T3  dev 0.180 ( 18/100)  R@3 0.412  MRR 0.320   test 0.100 ( 10/100)  R@3 0.388  MRR 0.272
  all dev 0.573 (172/300)  R@3 0.765  MRR 0.724   test 0.560 (168/300)  R@3 0.765  MRR 0.719
  test full-range 95% bootstrap interval [0.503, 0.617] (half-width 0.057)

== step 2: all 5100 combinations per tier (dev, per-tier fits); evaluated in 151.1 s after 495.3 s of shared work

  T1: 263 classes on T1 dev; top 10 (ties: MRR, fewer components, name)
   1 none/bigram/none/none/-/none/conformal               n=130  dev 1.000 (100/100)  R@3 1.000  MRR 1.000   test 1.000
   2 none/bigram/ppr/none/additive/none/fixed             n=60   dev 0.920 ( 92/100)  R@3 1.000  MRR 1.000   test 0.920
   3 none/bigram/none/none/-/none/always                  n=165  dev 0.870 ( 87/100)  R@3 1.000  MRR 1.000   test 0.870
   4 none/bigram/none/none/-/rerank/always                n=40   dev 0.870 ( 87/100)  R@3 1.000  MRR 1.000   test 0.870
   5 none/bigram/entity/none/additive/rerank/always       n=40   dev 0.870 ( 87/100)  R@3 1.000  MRR 1.000   test 0.870
   6 none/bm25/ppr/none/rrf1/none/fixed                   n=40   dev 0.870 ( 87/100)  R@3 1.000  MRR 1.000   test 0.930
   7 none/bm25/none/none/-/none/always                    n=220  dev 0.860 ( 86/100)  R@3 1.000  MRR 1.000   test 0.850
   8 none/bm25/none/none/-/rerank/always                  n=50   dev 0.860 ( 86/100)  R@3 1.000  MRR 1.000   test 0.850
   9 none/bigram/ppr/none/additive/none/always            n=80   dev 0.860 ( 86/100)  R@3 1.000  MRR 1.000   test 0.850
  10 none/bigram/ppr/none/rrf1/none/always                n=60   dev 0.860 ( 86/100)  R@3 1.000  MRR 1.000   test 0.850
     distribution of dev acc@1 over combinations: min 0.040  median 0.310  max 1.000

  T2: 374 classes on T2 dev; top 10 (ties: MRR, fewer components, name)
   1 none/bm25/none/none/-/none/conformal                 n=4    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.872   test 0.750
   2 none/bm25/none/none/-/none/fixed                     n=3    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.872   test 0.780
   3 contrast/bm25/none/none/-/none/conformal             n=1    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.872   test 0.750
   4 contrast/bm25/none/none/-/none/fixed                 n=1    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.872   test 0.780
   5 jaccard/bm25/none/none/-/none/fixed                  n=1    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.872   test 0.780
   6 contrast/bm25/entity/none/additive/none/conformal    n=7    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.869   test 0.790
   7 contrast/bm25/entity/none/additive/none/fixed        n=7    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.869   test 0.780
   8 none/bm25/entity/none/additive/none/conformal        n=21   dev 0.820 ( 82/100)  R@3 0.882  MRR 0.868   test 0.790
   9 none/bm25/entity/none/additive/none/fixed            n=21   dev 0.820 ( 82/100)  R@3 0.882  MRR 0.868   test 0.780
  10 jaccard/bm25/entity/none/additive/none/conformal     n=7    dev 0.820 ( 82/100)  R@3 0.882  MRR 0.868   test 0.790
     distribution of dev acc@1 over combinations: min 0.130  median 0.410  max 0.820

  T3: 1316 classes on T3 dev; top 10 (ties: MRR, fewer components, name)
   1 none/bigram/ppr/temporal_kr_week/rrf60/rerank/fixed  n=5    dev 0.430 ( 43/100)  R@3 0.588  MRR 0.551   test 0.390
   2 none/bm25/none/temporal_kr_week/additive/recency/fixed n=5    dev 0.430 ( 43/100)  R@3 0.541  MRR 0.516   test 0.370
   3 none/bigram/ppr/temporal_kr_week/rrf60/rerank/always n=5    dev 0.420 ( 42/100)  R@3 0.588  MRR 0.551   test 0.380
   4 contrast/bigram/none/temporal_kr_week/additive/recency/always n=4    dev 0.420 ( 42/100)  R@3 0.612  MRR 0.542   test 0.390
   5 none/bigram/none/temporal_kr_week/additive/recency/always n=6    dev 0.420 ( 42/100)  R@3 0.612  MRR 0.542   test 0.390
   6 contrast/bigram/none/temporal_kr_week/rrf60/rerank/fixed n=1    dev 0.420 ( 42/100)  R@3 0.600  MRR 0.527   test 0.310
   7 none/bigram/none/temporal_kr_week/rrf60/rerank/fixed n=4    dev 0.420 ( 42/100)  R@3 0.600  MRR 0.527   test 0.280
   8 none/bm25/none/temporal_kr_week/additive/recency/always n=5    dev 0.420 ( 42/100)  R@3 0.541  MRR 0.516   test 0.360
   9 none/bm25/none/temporal_kr/additive/recency/fixed    n=5    dev 0.420 ( 42/100)  R@3 0.529  MRR 0.504   test 0.350
  10 none/bigram/ppr/temporal_kr_week/additive/recency/fixed n=5    dev 0.410 ( 41/100)  R@3 0.624  MRR 0.548   test 0.410
     distribution of dev acc@1 over combinations: min 0.040  median 0.210  max 0.430

  best dev acc@1 per tier for each slot option (max over the other slots; per-tier fits):
   s1  none         T1 1.000  T2 0.820  T3 0.430
   s1  hash         T1 1.000  T2 0.820  T3 0.430
   s1  jaccard      T1 1.000  T2 0.820  T3 0.430
   s1  contrast     T1 1.000  T2 0.820  T3 0.430
   s1  minhash      T1 1.000  T2 0.820  T3 0.430
   s2  bigram       T1 1.000  T2 0.780  T3 0.430
   s2  bm25         T1 1.000  T2 0.820  T3 0.430
   s3  none         T1 1.000  T2 0.820  T3 0.430
   s3  ppr          T1 1.000  T2 0.800  T3 0.430
   s3  entity       T1 1.000  T2 0.820  T3 0.400
   s4  none         T1 1.000  T2 0.820  T3 0.350
   s4  temporal     T1 1.000  T2 0.820  T3 0.350
   s4  temporal_kr  T1 1.000  T2 0.820  T3 0.420
   s4  temporal_kr_week T1 1.000  T2 0.820  T3 0.430
   s5  rrf60        T1 0.920  T2 0.720  T3 0.430
   s5  rrf1         T1 0.920  T2 0.720  T3 0.400
   s5  additive     T1 1.000  T2 0.820  T3 0.430
   s5  None         T1 1.000  T2 0.820  T3 0.330
   s6a none         T1 1.000  T2 0.820  T3 0.370
   s6a memscore     T1 0.540  T2 0.530  T3 0.310
   s6a rerank       T1 0.870  T2 0.760  T3 0.430
   s6a recency      T1 0.850  T2 0.780  T3 0.430
   s6a actr         T1 0.540  T2 0.570  T3 0.350
   s6b always       T1 0.870  T2 0.780  T3 0.420
   s6b fixed        T1 1.000  T2 0.820  T3 0.430
   s6b conformal    T1 1.000  T2 0.820  T3 0.310
  full table written to docs/bench/combo2_all.tsv

== step 3: kept repairs, each re-judged against the state before it
  A1 temporal calendar parser: s4 temporal -> temporal_kr; 1350 of 2400 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1 17->17  T2 30->30  T3 20->24   (test T1 20->20  T2 23->23  T3 22->26)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bigram/ppr/none/rrf60/rerank/fixed              dev T1 63->63  T2 61->61  T3 35->35   (test T1 67->67  T2 64->64  T3 21->21)
    -> KEEP (dev: no drop, a rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal/additive/recency/conformal dev T1 17->17  T2 30->30  T3 20->24   (test T1 20->20  T2 23->23  T3 22->26)
    best T1  none/bm25/none/temporal/additive/none/conformal      dev T1 100->100  T2 82->82  T3 16->27   (test T1 100->100  T2 79->79  T3 15->26)
    best T2  none/bm25/none/temporal/additive/none/conformal      dev T1 100->100  T2 82->82  T3 16->27   (test T1 100->100  T2 79->79  T3 15->26)
    best T3  none/bigram/ppr/temporal/rrf60/rerank/fixed          dev T1 63->63  T2 61->61  T3 35->39   (test T1 67->67  T2 64->64  T3 21->32)
    -> KEEP (dev: no drop, a rise)
    true   fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 1144, down 31, same 175; best dev hits over all combinations 35 -> 42
    pooled fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 1188, down 20, same 142; best dev hits over all combinations 33 -> 41
    decision (literal reading): KEEP; other reading would KEEP
  A6 calendar parser: this week, last weekend: s4 temporal_kr -> temporal_kr_week; 1350 of 3750 combinations use it; fits frozen at their pre-repair values
   reading 'literal': initial chain (pooled fit) and each tier's best dev class over all combinations (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->24   (test T1 20->20  T2 23->23  T3 26->26)
    best T1  none/bigram/none/none/-/none/conformal               dev T1 100->100  T2 68->68  T3 18->18   (test T1 100->100  T2 65->65  T3 14->14)
    best T2  none/bm25/none/none/-/none/conformal                 dev T1 100->100  T2 82->82  T3 15->15   (test T1 100->100  T2 75->75  T3 16->16)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->84  T2 77->77  T3 42->43   (test T1 84->84  T2 76->76  T3 35->37)
    -> KEEP (dev: no drop, a rise)
   reading 'using': initial chain (pooled fit) and each tier's best dev class over the combinations using it (per-tier fits); dev hits before->after
    initial  contrast/bm25/ppr/temporal_kr/additive/recency/conformal dev T1 17->17  T2 30->30  T3 24->24   (test T1 20->20  T2 23->23  T3 26->26)
    best T1  none/bm25/none/temporal_kr/additive/none/conformal   dev T1 100->100  T2 82->82  T3 28->30   (test T1 100->100  T2 79->79  T3 28->29)
    best T2  none/bm25/none/temporal_kr/additive/none/conformal   dev T1 100->100  T2 82->82  T3 28->30   (test T1 100->100  T2 79->79  T3 28->29)
    best T3  none/bm25/none/temporal_kr/additive/recency/fixed    dev T1 84->84  T2 77->77  T3 42->43   (test T1 84->84  T2 76->76  T3 35->37)
    -> KEEP (dev: no drop, a rise)
    true   fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    true   fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    true   fits T3: combinations using it, dev acc@1 up 617, down 10, same 723; best dev hits over all combinations 42 -> 43
    pooled fits T1: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 100 -> 100
    pooled fits T2: combinations using it, dev acc@1 up 0, down 0, same 1350; best dev hits over all combinations 82 -> 82
    pooled fits T3: combinations using it, dev acc@1 up 640, down 20, same 690; best dev hits over all combinations 41 -> 43
    decision (literal reading): KEEP; other reading would KEEP
  every attempt, kept or reverted, is logged in docs/bench/combo2.md

== step 4a: full range, single functions (one pooled dev fit)
  initial chain: contrast/bm25/ppr/temporal/additive/recency/conformal
    dev  0.223 ( 67/300)  R@3 0.827  MRR 0.785
    test 0.217 ( 65/300)  R@3 0.831  MRR 0.788  95% [0.173, 0.267]
    per tier dev/test: T1 0.170/0.200  T2 0.300/0.230  T3 0.200/0.220
  initial chain with kept variants: contrast/bm25/ppr/temporal_kr_week/additive/recency/conformal
    dev  0.237 ( 71/300)  R@3 0.843  MRR 0.816
    test 0.230 ( 69/300)  R@3 0.859  MRR 0.824  95% [0.183, 0.280]
    per tier dev/test: T1 0.170/0.200  T2 0.300/0.230  T3 0.240/0.260
  best single class (dev): contrast/bm25/none/temporal_kr_week/additive/none/fixed (1 members)
    dev  0.710 (213/300)  R@3 0.800  MRR 0.771
    test 0.680 (204/300)  R@3 0.796  MRR 0.749  95% [0.630, 0.733]
    per tier dev/test: T1 1.000/0.970  T2 0.820/0.780  T3 0.310/0.290

== step 4b: routing (per-tier fits)
  T1 top 5 classes: none/bigram/none/none/-/none/conformal (n=130), none/bigram/ppr/none/additive/none/fixed (n=60), none/bigram/none/none/-/none/always (n=165), none/bigram/none/none/-/rerank/always (n=40), none/bigram/entity/none/additive/rerank/always (n=40)
  T2 top 5 classes: none/bm25/none/none/-/none/conformal (n=4), none/bm25/none/none/-/none/fixed (n=3), contrast/bm25/none/none/-/none/conformal (n=1), contrast/bm25/none/none/-/none/fixed (n=1), jaccard/bm25/none/none/-/none/fixed (n=1)
  T3 top 5 classes: none/bigram/ppr/temporal_kr_week/rrf60/rerank/fixed (n=5), none/bm25/none/temporal_kr_week/additive/recency/fixed (n=5), none/bigram/ppr/temporal_kr_week/rrf60/rerank/always (n=5), contrast/bigram/none/temporal_kr_week/additive/recency/always (n=4), none/bigram/none/temporal_kr_week/additive/recency/always (n=6)
  router parameters (fitted on dev): {'use_time': True, 'use_update': True, 'use_recent': True, 't1_min': 3, 't1_second_max': 1, 't2_shared': 3}
  router tier accuracy dev: 0.763; true->routed T1->T1:75 T1->T2:8 T1->T3:17 T2->T1:14 T2->T2:68 T2->T3:18 T3->T1:4 T3->T2:10 T3->T3:86
  router tier accuracy test: 0.747; true->routed T1->T1:72 T1->T2:12 T1->T3:16 T2->T1:20 T2->T2:64 T2->T3:16 T3->T1:2 T3->T2:10 T3->T3:88
  oracle router (true tier) with each tier's best class (ceiling, not a candidate): dev 0.750 (225/300)  R@3 0.824  MRR 0.808
  oracle router (true tier) with each tier's best class (ceiling, not a candidate): test 0.713 (214/300)  R@3 0.816  MRR 0.801
    oracle test 95% [0.660, 0.763]
  routed with each tier's best class: none/bigram/none/none/-/none/conformal | none/bm25/none/none/-/none/conformal | none/bigram/ppr/temporal_kr_week/rrf60/rerank/fixed
    dev 0.647 (194/300)  R@3 0.820  MRR 0.799
    test 0.627 (188/300)  R@3 0.816  MRR 0.791
    test 95% [0.570, 0.680]; per tier dev/test: T1 0.840/0.870  T2 0.690/0.660  T3 0.410/0.350
  best of the 125 routed candidates on dev: none/bigram/ppr/none/additive/none/fixed | none/bm25/none/none/-/none/fixed | none/bm25/none/temporal_kr_week/additive/recency/fixed
    dev 0.660 (198/300)  R@3 0.812  MRR 0.793
    test 0.610 (183/300)  R@3 0.804  MRR 0.768
    test 95% [0.553, 0.663]; per tier dev/test: T1 0.860/0.860  T2 0.710/0.650  T3 0.410/0.320

== step 4c: top 10 classes of all candidates by dev full-range acc@1 (classes: identical dev predictions; ties: dev MRR, fewer components, name)
  5225 candidates (5100 single, 125 routed) in 1469 classes
 #  representative (S1/S2/S3/S4/S5/S6a/S6b)                 n  T1 dev T1 test   T2 dev T2 test   T3 dev T3 test  all dev all test  MRR dev MRR test comp  test 95% CI
 1  contrast/bm25/none/temporal_kr_week/additive/none...    1   1.000   0.970    0.820   0.780    0.310   0.290    0.710   0.680    0.771    0.749    5  [0.630, 0.733]
 2  jaccard/bm25/none/temporal_kr_week/additive/none/...    1   1.000   0.970    0.820   0.780    0.310   0.260    0.710   0.670    0.771    0.744    5  [0.620, 0.723]
 3  none/bm25/none/temporal_kr_week/additive/none/fixed     3   1.000   0.970    0.820   0.780    0.300   0.260    0.707   0.670    0.769    0.743    4  [0.620, 0.723]
 4  contrast/bm25/none/temporal_kr/additive/none/fixed      1   1.000   0.970    0.820   0.780    0.280   0.290    0.700   0.680    0.763    0.741    5  [0.630, 0.733]
 5  jaccard/bm25/none/temporal_kr/additive/none/fixed       1   1.000   0.970    0.820   0.780    0.280   0.260    0.700   0.670    0.763    0.736    5  [0.617, 0.723]
 6  none/bm25/none/temporal_kr/additive/none/fixed          3   1.000   0.970    0.820   0.780    0.270   0.260    0.697   0.670    0.761    0.735    4  [0.617, 0.723]
 7  jaccard/bm25/ppr/temporal_kr_week/additive/none/f...    1   1.000   1.000    0.800   0.760    0.280   0.270    0.693   0.677    0.771    0.760    6  [0.623, 0.727]
 8  contrast/bm25/entity/temporal_kr_week/additive/no...    1   1.000   0.970    0.820   0.780    0.260   0.220    0.693   0.657    0.755    0.734    6  [0.603, 0.710]
 9  jaccard/bm25/entity/temporal_kr_week/additive/non...    1   1.000   0.970    0.820   0.780    0.260   0.190    0.693   0.647    0.754    0.729    6  [0.593, 0.697]
10  contrast/bm25/ppr/temporal_kr_week/additive/none/...    1   1.000   1.000    0.800   0.760    0.270   0.300    0.690   0.687    0.769    0.765    6  [0.633, 0.740]
  representatives' slot choices and members:
   1 single  contrast/bm25/none/temporal_kr_week/additive/none/fixed  (1 members: 1 single, 0 routed)
   2 single  jaccard/bm25/none/temporal_kr_week/additive/none/fixed  (1 members: 1 single, 0 routed)
   3 single  none/bm25/none/temporal_kr_week/additive/none/fixed  (3 members: 3 single, 0 routed)
   4 single  contrast/bm25/none/temporal_kr/additive/none/fixed  (1 members: 1 single, 0 routed)
   5 single  jaccard/bm25/none/temporal_kr/additive/none/fixed  (1 members: 1 single, 0 routed)
   6 single  none/bm25/none/temporal_kr/additive/none/fixed  (3 members: 3 single, 0 routed)
   7 single  jaccard/bm25/ppr/temporal_kr_week/additive/none/fixed  (1 members: 1 single, 0 routed)
   8 single  contrast/bm25/entity/temporal_kr_week/additive/none/fixed  (1 members: 1 single, 0 routed)
   9 single  jaccard/bm25/entity/temporal_kr_week/additive/none/fixed  (1 members: 1 single, 0 routed)
  10 single  contrast/bm25/ppr/temporal_kr_week/additive/none/fixed  (1 members: 1 single, 0 routed)
  median time per query of the representatives (s, this machine, 30 dev queries; not used to rank):
   1:0.0007  2:0.0007  3:0.0007  4:0.0007  5:0.0007  6:0.0007  7:0.0852  8:0.0025  9:0.0025  10:0.0898  initial:0.0811

== pre-registered checks
  1. baseline T1 dev acc@1 0.870 >= 0.8: pass
  2. baseline dev acc@1 T1 0.870 > T2 0.670 > T3 0.180: pass
  3. top-10 mean dev 0.699, mean test 0.671, gap (dev - test) +0.029; |gap| <= 0.05: pass
  4. best candidate test 0.680 - baseline test 0.560 = +0.120 > half-width 0.057: pass

total 660.6 s
```

## Top 10 (from the output above)

All ten are single combinations (one pooled fit); each class has the members listed. Per-tier
numbers of a single combination use its pooled fit.

| # | representative (S1/S2/S3/S4/S5/S6a/S6b) | members | dev T1 / T2 / T3 / all | test T1 / T2 / T3 / all | MRR dev / test | test 95% |
|---|---|---|---|---|---|---|
| 1 | contrast/bm25/none/temporal_kr_week/additive/none/fixed | 1 | 1.000 / .820 / .310 / .710 | .970 / .780 / .290 / .680 | .771 / .749 | [.630, .733] |
| 2 | jaccard/bm25/none/temporal_kr_week/additive/none/fixed | 1 | 1.000 / .820 / .310 / .710 | .970 / .780 / .260 / .670 | .771 / .744 | [.620, .723] |
| 3 | none/bm25/none/temporal_kr_week/additive/none/fixed | 3 | 1.000 / .820 / .300 / .707 | .970 / .780 / .260 / .670 | .769 / .743 | [.620, .723] |
| 4 | contrast/bm25/none/temporal_kr/additive/none/fixed | 1 | 1.000 / .820 / .280 / .700 | .970 / .780 / .290 / .680 | .763 / .741 | [.630, .733] |
| 5 | jaccard/bm25/none/temporal_kr/additive/none/fixed | 1 | 1.000 / .820 / .280 / .700 | .970 / .780 / .260 / .670 | .763 / .736 | [.617, .723] |
| 6 | none/bm25/none/temporal_kr/additive/none/fixed | 3 | 1.000 / .820 / .270 / .697 | .970 / .780 / .260 / .670 | .761 / .735 | [.617, .723] |
| 7 | jaccard/bm25/ppr/temporal_kr_week/additive/none/fixed | 1 | 1.000 / .800 / .280 / .693 | 1.000 / .760 / .270 / .677 | .771 / .760 | [.623, .727] |
| 8 | contrast/bm25/entity/temporal_kr_week/additive/none/fixed | 1 | 1.000 / .820 / .260 / .693 | .970 / .780 / .220 / .657 | .755 / .734 | [.603, .710] |
| 9 | jaccard/bm25/entity/temporal_kr_week/additive/none/fixed | 1 | 1.000 / .820 / .260 / .693 | .970 / .780 / .190 / .647 | .754 / .729 | [.593, .697] |
| 10 | contrast/bm25/ppr/temporal_kr_week/additive/none/fixed | 1 | 1.000 / .800 / .270 / .690 | 1.000 / .760 / .300 / .687 | .769 / .765 | [.633, .740] |

The intervals of all ten overlap each other: on test they cannot be told apart. All ten test
accuracies lie above the baseline's interval [0.503, 0.617]; their own intervals reach into it only
at the edge (rows 5 and 6 at 0.617, rows 8 and 9 at 0.603 and 0.593).

## Data check

No item looked mislabelled. The 65 queries that no combination answers correctly (with either fit
scope) are all T3: 33 multihop, 24 combined (update + paraphrase or temporal + paraphrase) and 8
paraphrase, split evenly over dev and test. They were read with their gold and hidden labels (for
this check only): each gold follows the generator's stated rules (multihop gold shares no content
word with the query; combined windows match the meta's calendar, e.g. q517 지난 주말 at run 27 =
runs 20-21; update gold is the latest version before `now`), and the paraphrases share no content
word, as defined.

## Limits

- 100 queries per tier and split: one query is 0.01 of a tier and 0.0033 of the full range; the
  95% interval of a full-range test accuracy is about +-0.05.
- Fits are in-sample on dev: dev numbers of fixed / conformal candidates are optimistic; the test
  columns and check 3 show by how much (+0.029 on average for the top 10).
- Frozen fits judge a repair that changes the score scale (A2) against thresholds that no longer
  fit it; the literal reading cannot see a repair to a technique the tier bests do not use (A5).
  Both follow the criteria and are reported, not worked around.
- The router reaches 0.747 tier accuracy on test; routed candidates lose to single combinations
  because 25% of queries go to another tier's specialist (whose per-tier fit was not fitted on
  such queries). The oracle ceiling (0.713 test) is not a candidate.
- Re-scoring uses the episode's own run as its last retrieval and `important` from the data, as in
  the first run.
- Left out by the criteria's scope: versioning stores, schedulers, caches, bandits, change
  detection, replay, QD, causal and incremental computation.
- Nothing is wired into `brain/run.py`, the CLI or role files; the first run's files are unchanged.
