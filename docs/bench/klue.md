# The combo2 grid on KLUE-MRC, a published Korean benchmark

Criteria: `docs/bench/klue_criteria.md` (fixed before any code; first commit of this branch).
Data: `bench/data/klue/` (KLUE-MRC v1.1 dev, `klue-mrc-v1.1_dev.json`, KLUE-benchmark/KLUE at
3efd987, sha256 b31bb073...4f47, CC BY-SA 4.0, see `NOTICE`; `convert.py` writes
`episodes.json`, `queries.json`, `meta.json`). Code: `bench/klue.py`; it imports combo2's bench,
the combo2 implementation tables and `bench/locomo.py`'s pooled scoring, and changes no
technique code. Tests: `tests/test_klue_data.py` (conversion) and `tests/test_klue_bench.py`
(the harness accelerators below). Tables: `docs/bench/klue_all.tsv` (the sample grid, all 5100
chains) and `docs/bench/klue_full.tsv` (the 34 chains run on the full set), each overall and per
kind, dev and test, acc@1 / R@3 / MRR.

Run: `python -m bench.klue --table docs/bench/klue_all.tsv --full-table docs/bench/klue_full.tsv
--jobs 4 --full-jobs 3 --cache <dir>`. The
sample grid was chosen (projection below). The final tables come from four invocations sharing one
checkpoint directory, 10:28 to 18:08 UTC (7 h 40 min wall) on a 4-core, 16 GB machine shared with
another session's job (load 5 to 8): the projection about 4 minutes, the sample-grid evaluation
6323 s (105 min, 4 processes), the FastPPR check 458 s, the full-set S1 stores 5308 s (88 min, 3
processes; contrast is almost all of it), and the full-set evaluation of 96 query chunks, about
5 hours across the invocations (3 processes, then 2), because a worker was killed for memory
three times and the next invocation resumed from the kept chunks. Two earlier complete attempts
(before the checkpoint existed) died the same way at the full-set stage; their sample-grid output
is identical to the final one, line for line.

## Why

Every accuracy number before LoCoMo came from `bench/data/combo2/`, Korean data written by hand
for this project; LoCoMo is real but English, so the Korean tokenizer and the Korean time parts
were never tested on real Korean text. KLUE-MRC (Park et al., NeurIPS 2021 Datasets and
Benchmarks) is a published Korean reading-comprehension set with human-written questions on news
and Wikipedia paragraphs: lexical questions, paraphrased questions written to share few words
with the paragraph, and unanswerable questions. Here every paragraph is one memory and every
question a recall query, so it tests the lexical, fusion and answer-decision parts in Korean. It
does not test time or multi-hop: the data has no time, and no public Korean conversational-memory
set with question/gold pairs and time stamps was found (criteria, "Datasets considered").

## Summary

- **E1, E3, E4 and E5 hold; E2 fails.** B is in the top 0.6% of the 5100-chain sample grid
  (rank 30, test 0.597 [0.557, 0.636]) and second of the 34 chains on the full set (test 0.590
  [0.570, 0.607]; one chain is 0.001 higher). B's dev-test gap is 0.034 on the sample and 0.008
  on the full set. E2 fails because S3 (graph arm) swings more than S6b: 0.155 against 0.139,
  driven by the entity arm under rank fusion.
- **The level is between combo2's and LoCoMo's.** B scores 0.590 on the full test set against
  0.680 on combo2 and 0.241 on LoCoMo; plain scores 0.347. The always-abstain floor is 0.314, and
  B is 0.276 above it (LoCoMo: 0.016).
- **The Korean tokenizer earns its place.** BM25 over Kiwi morphemes beats character 2-grams by
  0.065 on average (sample grid) and by 0.243 on B (full set), and B answers the paraphrased
  questions (written to share few words with the paragraph) as well as the lexical ones: test
  0.793 against 0.752 on the full set, 0.893 against 0.853 on the sample.
- **Retrieval is good; the answer decision is the weak part.** B's gold paragraph is in the top
  3 for 90.7% of answerable full-set questions (MRR 0.870), but B abstains on only 20% of the
  unanswerable ones; a conformal fit abstains on 88% of them but answers only 14% of the
  answerable ones correctly.
  KLUE's unanswerable questions are written on a real paragraph, so their top scores look like
  answerable ones and no threshold on the top score separates them well.
- **The parts written for the synthetic data do not help.** The Korean calendar arms fire on 88
  of 5841 questions (month words in news questions) but carry no time, as every paragraph has run
  1; dropping the arm from B gains five test answers. S1 merges 6 to 8 of 5310 paragraphs
  (the six duplicate pairs, and one or two near duplicates for jaccard and minhash). The
  re-scorers (S6a) lose because, with no time or importance in the data, they make every
  query's top score equal and disable the threshold.
- **Size.** The full grid projects to about 28 hours (the original PPR alone 50 s a question), so
  the whole grid ran on the seeded 1000-document sample and 34 chains ran on the full set, with
  an exact contrast prefilter and a numpy PPR checked equal to the original on the sample
  (deviations 1-3).

## Size: the sample grid

The run first measures each part on the full store (20 queries; 2 for PPR and for the
per-setting cost) and projects the full grid:

| part (full store, 5310 paragraphs) | seconds per query | CPU for 5841 queries |
|---|---|---|
| S2 context, 2-gram Jaccard | 0.555 | 0.9 h |
| S2 context, BM25 | 0.221 | 0.4 h |
| entity arm (bigram / bm25 seeds) | 1.210 / 0.901 | 2.0 h / 1.5 h |
| PPR arm (original `brain.calc.ppr`) | 50.0 | 81.1 h |
| one (S1..S6a) setting | 0.010 | 27.3 h for 1700 settings |

That is 1697 minutes (28 hours) of wall time with 4 processes (the invocations that resumed
measured 1697 to 2057 minutes; the machine was shared), before S1 contrast (14.1 million paragraph
pairs at 60-85 ms each, about 300 CPU hours without the prefilter below). Over 90 minutes, so per
the criteria:

- **the whole grid (5100 chains) on the seeded sample**: 1000 of the 5075 documents
  (`random.Random(7).sample`, recorded in `meta.json`), with all their 1052 paragraphs and 1151
  questions, each question keeping its split;
- **on the full set**: 34 chains, B, plain, combo2's top 10, LoCoMo's top 10 (the
  representatives of its top 10 classes) and B with each single slot swapped to each other
  option (18 chains).

Every expectation that needs slot means (E2, E3, E5) is judged on the sample grid; E1 and E4 are
judged on the sample grid and also reported on the full set.

## Converted data

| | |
|---|---|
| documents | 5075 (news: hankyung 2955, acrofan 703; Wikipedia 1417) |
| episodes (paragraphs) | 5310, one store, run 1 for all; 4939 documents have one paragraph |
| queries | 5841 qas items, now 2 |
| per kind, dev / test (full) | lexical 1218 / 1219, paraphrase 785 / 786, noanswer 916 / 917 |
| per kind, dev / test (sample) | lexical 236 / 238, paraphrase 149 / 150, noanswer 186 / 192 |
| gold | the question's own paragraph (lexical, paraphrase); none for noanswer |
| always-abstain floor (noanswer share of test) | full 0.314 (917 / 2922); sample 0.331 (192 / 580) |

No item was dropped. question_type and is_impossible agree on every item (type 3 iff
impossible); the converter checks it. Six documents hold two paragraphs whose text is the same
after whitespace and case normalisation (documents 106, 191, 721, 1088, 2968, 4095); the hash,
jaccard, contrast and minhash rules merge those pairs (full set: hash 6, contrast 6, jaccard 7,
minhash 8 paragraphs merged into an earlier group; sample: 2 for each), which is why S1 can move
an answer at all.

## Expectations

| | test | KLUE (sample grid unless marked) | verdict | combo2 | LoCoMo |
|---|---|---|---|---|---|
| E1 | B's test acc@1 in the top 10% of all chains run on the same set | sample: B 0.597; 29 of 5100 chains strictly higher, rank 30 (0.6%), 41 tie. Full set: B 0.590; 1 of 34 chains strictly higher (contrast/bm25/none/none/-/none/fixed, 0.591), 8 tie. | **holds** | 22 higher, 0.5%: holds | 320 higher, 6.3%: holds |
| E2 | S6b has the largest swing of mean test acc@1 | S3 0.155 is largest; S6b 0.139, S2 0.065, S5 0.062, S6a 0.018, S4 0.005, S1 0.001 | **fails** | S6b 0.218: holds | S6b 0.106: holds |
| E3 | mean test acc@1 fixed > always and fixed > conformal | fixed 0.474, always 0.467, conformal 0.335 | **holds** (fixed over always by 0.007) | 0.426 / 0.412 / 0.208: holds | 0.221 / 0.115 / 0.218: holds |
| E4 | B \|dev - test\| <= 0.05 | sample: dev 0.630, test 0.597, gap 0.034. Full set: dev 0.598, test 0.590, gap 0.008. | **holds** | gap 0.030: holds | gap 0.006: holds |
| E5 | S2 bm25 (Kiwi morphemes) mean test acc@1 > bigram mean; B's paraphrase beside lexical | bm25 0.458 vs bigram 0.393 (+0.065). B test: lexical 0.853, paraphrase 0.893, noanswer 0.047 (sample); full set: lexical 0.752, paraphrase 0.793, noanswer 0.200 | **holds** | +0.010 | +0.024 |

E2 fails on the graph arm: its swing is PPR (0.494) against entity (0.339). Entity is pulled down
by rank fusion: entity with rrf60 or rrf1 averages 0.285 on test, with additive 0.447 (no arm:
0.453). On paragraphs of ~1000 characters the entity arm expands from the BM25 seeds
to many paragraphs that share a name or number, and rank fusion gives that list the same weight
as the lexical ranking. PPR is the best S3 option on average because it rescues the 2-gram chains
(bigram without an arm 0.386, with PPR 0.491); with BM25 it changes little (0.506 without, 0.498
with). S6b's swing (0.139) is almost all conformal (0.335): calibrated on the noanswer questions'
top scores, it abstains on nearly everything (lexical 0.006, paraphrase 0.012, noanswer 0.995
mean test accuracy).

E3 holds narrowly, for a reason particular to KLUE: an unanswerable question is written on its
paragraph, so its top score looks like an answerable one's and no threshold separates them well.
The fixed threshold answers almost always (B abstains on 9 of 192 test noanswer questions while
keeping lexical at 0.853); fixed and always differ by 0.007 on average. Part of the closeness is
mechanical: in the four fifths of chains with a re-scorer (S6a not none) the top score is the
same for every query (see S6a below), so fixed is identical to always there. On the plain BM25 chain
the fitted threshold abstains on 19% of noanswer test questions and costs 0.038 on lexical and
0.040 on paraphrase; the net is +0.038 over always.

E5 holds: Kiwi-morpheme BM25 beats character 2-grams by 0.065 on average, the largest S2 gap of
the three data sets, and on B paraphrased questions (written to avoid the paragraph's words)
score 0.893 on test, above lexical's 0.853 (dev: 0.872 and 0.911; full set 0.793 and 0.752).
Paraphrasing costs B nothing measurable here, likely because the paraphrased questions still
carry the paragraph's names and numbers, which BM25 matches (not checked further).

## B, plain and the best-dev chain per kind

B = contrast/bm25/none/temporal_kr_week/additive/none/fixed; plain = none/bigram/none/none/-/
none/always. 95% intervals: test, 1000 bootstrap resamples, seed 7. Best-dev chain of a kind:
most dev hits on that kind, then dev MRR, fewer components, name.

Sample grid (5100 chains; B's pooled dev threshold 0.4478):

| kind | B dev | B test [95%] | best-dev chain of the kind | its dev | its test [95%] |
|---|---|---|---|---|---|
| all | 0.630 | 0.597 [0.557, 0.636] | contrast/bm25/none/temporal_kr/additive/none/fixed (top-1 class, B's class) | 0.630 | 0.597 [0.557, 0.636] |
| lexical | 0.911 | 0.853 [0.807, 0.899] | contrast/bm25/none/none/-/none/always | 0.928 | 0.870 [0.828, 0.912] |
| paraphrase | 0.872 | 0.893 [0.840, 0.940] | none/bigram/ppr/none/additive/none/always | 0.913 | 0.913 [0.867, 0.953] |
| noanswer | 0.081 | 0.047 [0.021, 0.078] | none/bigram/none/none/-/actr/conformal | 1.000 | 1.000 [1.000, 1.000] |

Full set (34 chains; B's pooled dev threshold 0.4967):

| kind | B dev | B test [95%] | best-dev chain of the kind (of the 34) | its dev | its test [95%] |
|---|---|---|---|---|---|
| all | 0.598 | 0.590 [0.570, 0.607] | contrast/bm25/none/none/-/none/fixed (B with S4 none) | 0.598 | 0.591 [0.571, 0.609] |
| lexical | 0.757 | 0.752 [0.728, 0.776] | contrast/bm25/none/temporal_kr_week/additive/none/always | 0.814 | 0.806 [0.783, 0.830] |
| paraphrase | 0.814 | 0.793 [0.763, 0.818] | contrast/bm25/none/temporal_kr_week/additive/none/always | 0.866 | 0.846 [0.821, 0.869] |
| noanswer | 0.201 | 0.200 [0.174, 0.225] | contrast/bm25/none/temporal_kr_week/additive/none/conformal | 0.902 | 0.881 [0.861, 0.901] |

On the full set B's R@3 / MRR (all, test) are 0.907 / 0.870 (sample 0.954 / 0.921): the gold
paragraph is in the top 3 for nine in ten answerable questions among 5310 paragraphs. Against
the sample, lexical falls (0.853 to 0.752) and noanswer rises (0.047 to 0.200): with five times
as many paragraphs more wrong ones reach the top, and the fitted threshold is higher (0.497
against 0.448), so B abstains more.

Plain, sample: dev 0.417, test 0.410 [0.372, 0.450] (lexical 0.567, paraphrase 0.687, noanswer 0
by construction). Full set: dev 0.325, test 0.347 [0.330, 0.364] (lexical 0.470, paraphrase
0.561). B is +0.243 over plain on the full-set test and +0.187 on the sample (combo2 +0.120,
LoCoMo +0.139).

The noanswer winners are chains whose conformal fit abstains on everything; they score 0 on every
other kind. Per kind, the answerable winners answer always: once a kind is taken alone there is
nothing to abstain on.

## Top 10 by dev (sample grid, classes of identical dev predictions)

As in combo2 step 4c and LoCoMo: chains with identical dev predictions form a class, shown by its
simplest member; order by dev hits, dev MRR, fewer components, name. 5100 chains, 74 classes.

| # | representative | n | dev | test | MRR dev | MRR test | test 95% |
|---|---|---|---|---|---|---|---|
| 1 | contrast/bm25/none/temporal_kr/additive/none/fixed | 16 | 0.630 | 0.597 | 0.934 | 0.921 | [0.557, 0.636] |
| 2 | none/bm25/none/temporal_kr/additive/none/fixed | 4 | 0.630 | 0.595 | 0.934 | 0.919 | [0.555, 0.636] |
| 3 | contrast/bm25/entity/none/additive/none/fixed | 12 | 0.630 | 0.597 | 0.933 | 0.921 | [0.557, 0.636] |
| 4 | none/bm25/entity/none/additive/none/fixed | 3 | 0.630 | 0.595 | 0.933 | 0.919 | [0.555, 0.636] |
| 5 | contrast/bm25/none/none/-/none/fixed | 4 | 0.629 | 0.628 | 0.934 | 0.921 | [0.588, 0.667] |
| 6 | none/bm25/none/none/-/none/fixed | 1 | 0.629 | 0.626 | 0.934 | 0.919 | [0.586, 0.664] |
| 7 | contrast/bm25/ppr/none/additive/none/fixed | 8 | 0.616 | 0.571 | 0.910 | 0.900 | [0.531, 0.610] |
| 8 | none/bm25/ppr/none/additive/none/fixed | 2 | 0.616 | 0.569 | 0.910 | 0.898 | [0.529, 0.610] |
| 9 | contrast/bigram/ppr/none/additive/none/fixed | 8 | 0.615 | 0.583 | 0.933 | 0.918 | [0.541, 0.622] |
| 10 | none/bigram/ppr/none/additive/none/fixed | 2 | 0.615 | 0.581 | 0.933 | 0.917 | [0.541, 0.622] |

B is in class 1. Its 16 members are hash, jaccard, contrast or minhash (the four S1 rules that
merge the duplicate pairs; S1 none is class 2) times no graph arm or the entity arm times either
Korean calendar arm, all with BM25, additive fusion, no re-scoring and the fixed threshold.
Classes 1-4 and 5-6 differ by one dev answer and by 0.031 on test, so the dev ranking inside the
top 6 is noise: BM25 alone with the fixed threshold (class 5, no arm, no re-scoring) has the best
test score of the whole grid (0.628). Sample-grid test acc@1 over all 5100 chains: min 0.207,
median 0.410, max 0.628.

## The full set (34 chains)

B, plain, combo2's top 10, LoCoMo's top 10 and B with each slot swapped, 34 chains, 19 classes
of identical dev predictions; PPR by FastPPR (deviation 3). Ordered by dev; acc@1, and R@3 / MRR
on test. "swap" is B with one slot changed.

| chain | from | dev | test | R@3 | MRR |
|---|---|---|---|---|---|
| contrast/bm25/none/none/-/none/fixed | swap S4 | 0.598 | 0.591 | 0.907 | 0.870 |
| contrast/bm25/none/temporal/additive/none/fixed | swap S4 | 0.598 | 0.590 | 0.907 | 0.870 |
| contrast/bm25/entity/temporal_kr_week/additive/none/fixed | combo2 #8, swap S3 | 0.598 | 0.590 | 0.907 | 0.868 |
| contrast/bm25/none/temporal_kr/additive/none/fixed | combo2 #4, swap S4 | 0.598 | 0.590 | 0.907 | 0.870 |
| **contrast/bm25/none/temporal_kr_week/additive/none/fixed** | **B**, combo2 #1 | 0.598 | 0.590 | 0.907 | 0.870 |
| hash/bm25/none/temporal_kr_week/additive/none/fixed | swap S1 | 0.598 | 0.590 | 0.907 | 0.870 |
| jaccard/bm25/entity/temporal_kr_week/additive/none/fixed | combo2 #9 | 0.598 | 0.590 | 0.907 | 0.868 |
| jaccard/bm25/none/temporal_kr/additive/none/fixed | combo2 #5 | 0.598 | 0.590 | 0.907 | 0.870 |
| jaccard/bm25/none/temporal_kr_week/additive/none/fixed | combo2 #2, swap S1 | 0.598 | 0.590 | 0.907 | 0.870 |
| minhash/bm25/none/temporal_kr_week/additive/none/fixed | swap S1 | 0.598 | 0.590 | 0.907 | 0.870 |
| none/bm25/none/temporal_kr/additive/none/fixed | combo2 #6 | 0.597 | 0.589 | 0.907 | 0.870 |
| none/bm25/none/temporal_kr_week/additive/none/fixed | combo2 #3, swap S1 | 0.597 | 0.589 | 0.907 | 0.870 |
| minhash/bm25/ppr/none/rrf1/none/fixed | LoCoMo #1 | 0.573 | 0.558 | 0.901 | 0.846 |
| none/bm25/ppr/none/rrf1/none/fixed | LoCoMo #2 | 0.573 | 0.557 | 0.901 | 0.845 |
| contrast/bm25/none/temporal_kr_week/additive/none/always | swap S6b | 0.573 | 0.564 | 0.907 | 0.870 |
| B with S6a memscore, rerank, recency or actr; B with S5 rrf1 or rrf60 | swap (6 chains) | 0.573 | 0.564 | 0.907 | 0.870 |
| minhash/bigram/ppr/none/additive/none/fixed | LoCoMo #3 | 0.560 | 0.552 | 0.889 | 0.852 |
| none/bigram/ppr/none/additive/none/fixed | LoCoMo #4 | 0.560 | 0.552 | 0.889 | 0.851 |
| contrast/bm25/ppr/temporal_kr_week/additive/none/fixed | combo2 #10, swap S3 | 0.554 | 0.539 | 0.876 | 0.813 |
| jaccard/bm25/ppr/temporal_kr_week/additive/none/fixed | combo2 #7 | 0.554 | 0.540 | 0.876 | 0.814 |
| minhash/bigram/ppr/none/additive/none/always | LoCoMo #7 | 0.552 | 0.549 | 0.889 | 0.852 |
| none/bigram/ppr/none/additive/none/always | LoCoMo #8 | 0.552 | 0.548 | 0.889 | 0.851 |
| minhash/bm25/ppr/none/additive/none/fixed | LoCoMo #5 | 0.552 | 0.540 | 0.874 | 0.812 |
| none/bm25/ppr/none/additive/none/fixed | LoCoMo #6 | 0.551 | 0.540 | 0.874 | 0.811 |
| minhash/bm25/ppr/none/additive/rerank/always | LoCoMo #9 | 0.516 | 0.504 | 0.874 | 0.812 |
| none/bm25/ppr/none/additive/rerank/always | LoCoMo #10 | 0.516 | 0.503 | 0.874 | 0.811 |
| contrast/bm25/none/temporal_kr_week/additive/none/conformal | swap S6b | 0.375 | 0.374 | 0.907 | 0.870 |
| contrast/bigram/none/temporal_kr_week/additive/none/fixed | swap S2 | 0.325 | 0.347 | 0.633 | 0.591 |
| none/bigram/none/none/-/none/always | plain | 0.325 | 0.347 | 0.632 | 0.591 |

"combo2 #n" and "LoCoMo #n" are the chain's place in that run's top 10 (`bench/locomo.py`
`COMBO2_TOP10`, `docs/bench/locomo.md`). All of combo2's top 10 without PPR tie with B (within
one test answer); the two with PPR lose 0.05. LoCoMo's top 10 (all PPR) are 0.03 to 0.09 under B.
The six swaps that score exactly like always (dev 0.573) are the re-scorers and rank fusion: the
re-scorers make every query's top score equal (S6a, below), and RRF's top score depends only on
ranks, with a time arm that is empty or a copy of the lexical ranking, so it takes one of two
values; the fixed threshold cannot separate questions and answers all of them. Swapping S2 to
2-gram Jaccard costs 0.243, the largest single swap. The S1 swaps move B by at most one of 2922
test answers; dropping the calendar arm (S4 none) gains five (0.591, the best of the 34).

## Per-slot option means (acc@1 over all chains with that option)

KLUE: the sample grid. combo2 and LoCoMo from `docs/bench/combo2_all.tsv` and
`docs/bench/locomo_all.tsv` (pooled fits, the same grid).

| slot | option | KLUE dev | KLUE test | combo2 dev | combo2 test | LoCoMo dev | LoCoMo test |
|---|---|---|---|---|---|---|---|
| S1 | none | 0.436 | 0.424 | 0.363 | 0.348 | 0.182 | 0.185 |
| S1 | hash | 0.436 | 0.426 | 0.363 | 0.348 | 0.182 | 0.185 |
| S1 | jaccard | 0.436 | 0.426 | 0.363 | 0.348 | 0.182 | 0.185 |
| S1 | contrast | 0.436 | 0.426 | 0.363 | 0.351 | 0.182 | 0.185 |
| S1 | minhash | 0.436 | 0.426 | 0.363 | 0.349 | 0.182 | 0.185 |
| S2 | bigram | 0.400 | 0.393 | 0.356 | 0.344 | 0.171 | 0.173 |
| S2 | bm25 | 0.471 | 0.458 | 0.370 | 0.354 | 0.192 | 0.197 |
| S3 | none | 0.453 | 0.446 | 0.396 | 0.382 | 0.172 | 0.177 |
| S3 | ppr | 0.501 | 0.494 | 0.351 | 0.341 | 0.201 | 0.204 |
| S3 | entity | 0.357 | 0.339 | 0.348 | 0.329 | 0.170 | 0.173 |
| S4 | none | 0.433 | 0.422 | 0.359 | 0.343 | 0.184 | 0.187 |
| S4 | temporal | 0.436 | 0.426 | 0.354 | 0.339 | 0.181 | 0.184 |
| S4 | temporal_kr | 0.437 | 0.427 | 0.368 | 0.355 | 0.181 | 0.184 |
| S4 | temporal_kr_week | 0.437 | 0.427 | 0.371 | 0.356 | 0.181 | 0.184 |
| S5 | rrf60 | 0.414 | 0.404 | 0.294 | 0.279 | 0.172 | 0.174 |
| S5 | rrf1 | 0.417 | 0.404 | 0.366 | 0.350 | 0.189 | 0.193 |
| S5 | additive | 0.474 | 0.466 | 0.420 | 0.409 | 0.185 | 0.189 |
| S5 | - (no arm) | 0.458 | 0.453 | 0.459 | 0.440 | 0.176 | 0.181 |
| S6a | none | 0.451 | 0.439 | 0.435 | 0.419 | 0.202 | 0.206 |
| S6a | memscore | 0.432 | 0.422 | 0.281 | 0.268 | 0.180 | 0.185 |
| S6a | rerank | 0.432 | 0.422 | 0.448 | 0.424 | 0.197 | 0.202 |
| S6a | recency | 0.432 | 0.422 | 0.409 | 0.395 | 0.177 | 0.180 |
| S6a | actr | 0.432 | 0.422 | 0.241 | 0.237 | 0.153 | 0.152 |
| S6b | always | 0.485 | 0.467 | 0.428 | 0.412 | 0.105 | 0.115 |
| S6b | fixed | 0.493 | 0.474 | 0.445 | 0.426 | 0.223 | 0.221 |
| S6b | conformal | 0.329 | 0.335 | 0.215 | 0.208 | 0.217 | 0.218 |

Swing (test, max - min over the slot's options), KLUE / combo2 / LoCoMo: S1 0.001 / 0.003 /
0.000, S2 0.065 / 0.010 / 0.025, S3 0.155 / 0.054 / 0.031, S4 0.005 / 0.017 / 0.003, S5 0.062 /
0.131 / 0.019, S6a 0.018 / 0.186 / 0.053, S6b 0.139 / 0.218 / 0.106.

What survives and what does not, by slot:

- S1: no effect, as on LoCoMo: only the duplicate pairs merge (sample: two), worth at most
  0.002.
- S2: BM25 over Kiwi morphemes beats 2-gram Jaccard on all three data sets; the gap is largest on
  Korean real text (+0.065 test).
- S3: PPR is best on average on KLUE as on LoCoMo (combo2: no arm best), but only through the
  2-gram chains; the best chains use no graph arm. Entity is worst on all three.
- S4: no option matters (swing 0.005); the Korean calendar arms only re-weight lexical evidence
  here (see the Korean-only parts).
- S5: additive stays best (as on combo2); rank fusion is hurt by the entity arm.
- S6a: no re-scoring is best; the other four tie exactly (0.432 dev, 0.422 test). Every
  paragraph has run 1 and none is important, so recency and importance are the same for all, and
  each of the four scales relevance by the query's best candidate: the top candidate's final
  score is the same for every query (memscore 1.0, or 0.0 with one candidate; rerank 1.098;
  recency 0.986; actr 0.653 on B's setting). The ranking is unchanged, but S6b can no longer tell
  queries apart: fixed falls back to always answering (threshold -inf) and conformal to always
  abstaining. On combo2 these re-scorers had real recency and importance to use.
- S6b: fixed stays best and conformal worst, as on combo2; always comes within 0.007 of fixed
  (on LoCoMo it fell far behind).

## Korean-only parts on KLUE-MRC

| part | fires on |
|---|---|
| `hs_temporal.parse_window` (S4 temporal) | 0 / 5841 queries |
| `hs_temporal_kr.parse_window` (S4 temporal_kr) | 88 / 5841 queries |
| `hs_temporal_kr_week.parse_window` (S4 temporal_kr_week) | 88 / 5841 queries (the same 88, the same windows) |
| `C2.TIME_WORDS` | 107 / 5841 queries, 2908 / 5310 paragraphs |
| `C2.RECENT_WORDS` | 58 / 5841 queries, 1351 / 5310 paragraphs |
| `C2.UPDATE_WORDS` | 75 / 5841 queries, 1446 / 5310 paragraphs |
| `C._TIME_WORDS` | 105 / 5841 queries, 2878 / 5310 paragraphs |
| `C._RECENT_WORDS` | 58 / 5841 queries, 1351 / 5310 paragraphs |

Not near zero, as the criteria expected, but the firings carry no time. The two Korean parsers
read month and relative-period words in news questions ("작년 7월 이전 박 회장의 직급은?",
"7월 소비자물가지수는 ...", "지난달과 9년 전 실거래가를 ...") as windows relative to now = 2:
80 queries get the window (1, 1), 5 get (1, 30) and 3 get (2, 2) (32 paraphrase, 30 lexical, 26
noanswer). Every paragraph has run 1, so a (1, 1) or (1, 30) window holds the whole store and the
time arm becomes a second copy of the lexical ranking (1 / rank, with the S2 tie-break); (2, 2)
holds nothing and the arm is empty. So the calendar arm can only re-weight the lexical evidence;
it never brings time. The word lists match month numbers and words like 최근, 마지막, 현재 in
half the paragraphs; they feed only the router, which this run does not use.

## combo2 unchanged

- `python -m bench.klue` first rebuilds combo2's B on combo2's data through combo2's own bench:
  dev 0.710 (213/300), test 0.680 (204/300), reproduced (every run).
- No file under `brain/`, `bench/combo*.py`, `bench/locomo.py`, `bench/decoy*.py`,
  `bench/data/combo*` or `bench/data/locomo` changed; `docs/bench/combo2_all.tsv` and
  `docs/bench/locomo_all.tsv` are read, not written. Nothing is wired into `run.py`, the CLI or
  the roles.

## Deviations and choices the criteria left open

1. **Size: the sample grid.** The full grid projects to about 28 hours with 4 processes (above),
   so the whole grid ran on the criteria's seeded sample of 1000 documents and 34 chosen chains
   ran on the full set. The sampled questions keep the split of the full conversion (so the
   sample's dev/test counts are not exactly halves: lexical 236 / 238, paraphrase 149 / 150,
   noanswer 186 / 192).
2. **S1 contrast: an exact prefilter (harness only).** The contrast rule compares every earlier
   paragraph with every later one; with ~240 content tokens a paragraph a pair costs 60-85 ms, and
   its similarity memo outgrows 16 GB. `bench.klue.contrast_prefilter` skips a pair only when the
   rule's veto is certain without a similarity lookup: a negation word on one side only, or, on
   both sides, a token of the same veto tag (SN, NNP or SL) whose form Kiwi's similarity cannot
   look up (no or several morphemes; such a form soft-matches nothing) and that the other side
   holds fewer times. Such a token stays unaligned until the zero-score pairs, where same-tag
   pairs come first, so a token of that tag on each side ends up aligned with a different form of
   the same tag: the veto. Every other pair (3130 of 552,826 on the sample, 104,470 of 14.1
   million on the full set) is decided by the original rule, in parallel processes. Checked: 0 of
   about 1,400 randomly drawn skipped pairs merge under the original rule (two probes during the
   measurement, plus 25 in `tests/test_klue_bench.py`); identical texts are never skipped.
3. **PPR on the full set: FastPPR (harness only).** The original PPR takes 50 to 61 s a query on
   the full store (81 to 99 CPU hours for 5841 queries). `bench.klue.FastPPR` runs the same
   iteration (graph of `ppr.build_graph`, restart at the query's terms, damping 0.85, stop
   when the L1 change is below 1e-8) with numpy arrays. On the sample, where the grid used the original, every one of
   the 600 PPR settings gave the same (hit, rank, answer) for all 1151 queries with FastPPR (690,600
   of 690,600), the largest top-score difference was 1.6e-15, and none of the 1800 PPR chains
   changed any query's outcome or answer after its own fit. The full-set PPR chains use FastPPR;
   the sample grid uses the original.
4. **Parallelism and memory (harness only).** Queries are evaluated in contiguous chunks in
   parallel processes (4 on the sample, 3 on the full set); a query's results do not depend on
   the other queries (on a 40-document probe, 1 and 3 chunks gave identical results, and both
   equal a plain `Bench2` built the usual way). S1 stores are
   built once and handed to the workers. Workers use `bench.locomo.TokenMemoKiwi` as in LoCoMo.
   The machine was shared with another session's job: one run's contrast stage and another's
   full-set evaluation lost a worker to the kernel's out-of-memory killer, so the final run kept
   each finished chunk (and the S1 roots) in a scratch directory (`--cache`) and would resume
   from it; no result depends on it. The sample-grid output of the three runs is identical.
5. **Top 10 as classes**, as in combo2 and LoCoMo: the 10 best single chains all sit in the
   first two classes (20 chains with dev 0.630).
6. **LoCoMo's top 10** on the full set are the representatives of LoCoMo's top 10 classes (the
   table in `docs/bench/locomo.md`).
7. **B's single-slot swaps**: each slot of B set to each other option of that slot (18 chains).
   Swapping S4 to none leaves no arm, so S5 becomes "-" (contrast/bm25/none/none/-/none/fixed);
   swapping S3 to an arm keeps S4 and the additive fusion.
8. **E1 ties.** As in LoCoMo, "within the top 10%" is read as fewer than 10% of chains strictly
   above B; counting ties against B gives the same verdict.
9. **E2 options.** S5's "-" (no arm) is not one of S5's options and is left out of the swing, as
   in LoCoMo. With it, S5's swing is still 0.062.
10. **Gold and groups.** As in combo2, a top answer counts when its S1 group holds the gold
    paragraph; this only matters for the 6 to 8 merged paragraphs.
11. **Kinds.** noanswer questions keep no gold (their paragraph is not gold), as the criteria
    say; R@3 and MRR are over the answerable kinds.

## Reading

On real Korean text the structure of the synthetic run mostly survives: a BM25 chain over Kiwi
morphemes with a fixed threshold is at the top of the grid, B is in the top 1%, and it does not
overfit its dev split. Two things do not survive. First, the components built for the synthetic
data's time and importance (the Korean calendar arms, recency and importance re-scoring) have
nothing to work on here and either do nothing or, by flattening the top score, switch the answer
decision off. Second, the decision slot is no longer clearly the most important: the graph arm's
choice matters as much, mostly through what the entity arm does to long paragraphs under rank
fusion. The remaining gain on KLUE is in the answer decision: retrieval puts the gold paragraph
first for about four answerable questions in five on the full set (B answering always: lexical
0.806, paraphrase 0.846), but telling an unanswerable
question from an answerable one by the top score alone barely beats always answering. This run
tests the lexical, fusion and decision parts in Korean; time and multi-hop recall in Korean are
still untested, for want of a public Korean memory benchmark with time stamps.
