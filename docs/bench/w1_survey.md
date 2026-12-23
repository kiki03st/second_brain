# Survey for the three-stage technique search (December 2026)

Goal: find free, published, LLM-free techniques that could raise the accuracy of the memory search
(R1 final harness, commit b4fa5df), and say for each whether stage 1 tests it. Four search passes
covered ranking, refusal, vocabulary and memory systems. The search was made by reading papers and
source code; no downloaded code was run.

How a source was read: **code** = the formula was read in the source, **paper** = in the paper's
text, **extract** = only an automatic extract or abstract was visible. A number quoted here was
measured by the authors of the technique on their own data, unless it says "own check".

## Where the baseline loses (selection data only)

| set | right | main losses |
|---|---|---|
| combo2 (Korean notes) | 211 of 300 | multi-hop 0 of 17, paraphrase 0 of 17, combined 2 of 17, update 9 of 17, recent 7 of 21, 13 of 45 no-answer questions answered |
| LoCoMo (English dialogue) | 479 of 987 | the right turn at ranks 2-5: 178, 6-20: 80; no shared word: 91; 94 of 223 no-answer questions answered |
| KorQuAD | 4149 of 4614 | 377 of 465 errors have the right paragraph at rank 2-5, mostly of the same article |
| Ko-RealtimeQA | 654 of 770 | no-answer questions |
| KLUE-MRC | 574 of 878 | no-answer questions; their top scores look like those of answerable ones (AUROC 0.573) |

So there are four needs: (a) put the right memory first, (b) recognise that nothing answers, (c) bridge
different words, (d) follow a second step.

## Tested in stage 1

### The lexical score (a)

| name | technique | source | published effect |
|---|---|---|---|
| length | BM25 with weaker length normalisation and term saturation | [Ferguson et al. 2012](https://scispace.com/papers/an-investigation-of-term-weighting-approaches-for-microblog-3lub4lhxli) (extract) | tweets, P@30 0.3435 to 0.4259 |
| dfr | divergence from randomness: DPH, DFReeKLIM | [Terrier](https://github.com/terrier-org/terrier-core) (code) | none seen for short texts |
| dirichlet | Dirichlet-smoothed language model | [Anserini](https://github.com/castorini/anserini) (code) | tweets, MAP 0.3384 to 0.3584; paragraphs, MRR 0.2321 to 0.2013 |
| bmx | entropy-weighted BM25 with a coverage bonus | [arXiv 2408.06643](https://arxiv.org/abs/2408.06643) (paper, code) | BEIR mean 40.36 to 41.52; Korean 33.89 to 35.72 |
| tf_floor | BM25+, TF-LDP (a floor under tf) | [arXiv 2408.06643](https://arxiv.org/abs/2408.06643) (paper) | BM25+ 40.36 to 40.37 |
| feedback | RM3; nouns shared by the first hits (SmartSearch) | [Anserini](https://github.com/castorini/anserini) (code), [arXiv 2603.15599](https://arxiv.org/abs/2603.15599) (paper) | one right answer: RR@10 0.1840 to 0.1566; LoCoMo answers -0.1 |
| word_class | proper nouns 3, nouns 2, verbs 1 (SmartSearch) | [arXiv 2603.15599](https://arxiv.org/abs/2603.15599) (paper) | no separate number |

### Near words (c)

| name | technique | source | published effect |
|---|---|---|---|
| near_plain | extended translation: near words count into tf, table = spaCy vectors | [Rekabsaz et al. 2016](https://raw.githubusercontent.com/navid-rekabsaz/navid-rekabsaz.github.io/master/papers/cikm16-ge.pdf) (paper) | news, MAP .250 to .283 |
| near_synonym | the same with synonym-aware tables: Numberbatch and the NIKL learner's dictionary (Korean), counter-fitted vectors (English) | [Numberbatch](https://github.com/commonsense/conceptnet-numberbatch), [NIKL](https://github.com/spellcheck-ko/korean-dict-nikl), [counter-fitting](https://github.com/nmrksic/counter-fitting) | own check: a dictionary synonym is among the 15 nearest words 72% of the time, 25% in the spaCy table |
| near_learned | the same with a word table learned from question-answer pairs | see model1 | none |
| model1 | IBM Model 1 score added to BM25 | [arXiv 2102.06815](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/2102/2102.06815v2.pdf) (paper, [code](https://github.com/oaqa/FlexNeuART)) | Natural Questions sample NDCG@10 .4004 to .4996; MS MARCO MRR .256 to .274 |
| maxsim | IDF-weighted best cosine of every question word | [arXiv 1608.01972](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/1608/1608.01972v2.pdf) (paper) | MAP .3136 to .3732 and .2463 to .2601 |
| centroid | averaged vectors with the common direction removed (SIF) | [code](https://github.com/PrincetonML/SIF) | BM25 .4004 to .4023 |
| bridge | near words only for missing terms, only among the named person's turns (MGMem) | [arXiv 2611.33174](https://arxiv.org/abs/2611.33174) (paper, code) | LoCoMo hit@1 .534 without it, .591 with it, with a neural encoder |
| bigrams | Hangul character pairs beside morphemes | [Anserini](https://github.com/castorini/anserini) (measured mix: WordPiece) | MIRACL-ko nDCG@10 0.4533 to 0.4857 |

### Evidence around a memory (a)

| name | technique | source | published effect |
|---|---|---|---|
| session_own | a share of the session's BM25 for turns that match | [agent-memory](https://github.com/hammasbuilds/agent-memory) (code) | LoCoMo recall@1 0.3285 to 0.3373, @5 0.5648 to 0.5955 |
| session_any | half turn, half session, for every turn (EdgeMem) | [arXiv 2609.05553](https://arxiv.org/abs/2609.05553) (paper) | LoCoMo answers 49.74 to 58.18 with 14 turns read |
| neighbours | the scores of the turns before and after | [Doko 2013](https://scispace.com/papers/a-recursive-tf-isf-based-sentence-retrieval-method-with-3fivkbslgv) (extract) | MAP up, P@10 unchanged |
| word_pairs | sequential dependence model | [Anserini](https://github.com/castorini/anserini) (code) | news, P@10 0.4660 to 0.4960 |
| closeness | smallest distance between two matched words | [arXiv 1606.07188](https://arxiv.org/abs/1606.07188) (paper quoting Tao and Zhai) | news, MAP 0.2220 to 0.2265 |
| fact_prior | a model of which turns state facts, blind to the question | [arXiv 2606.20954](https://arxiv.org/abs/2606.20954) (paper) | AUC 0.829 for evidence turns; as a ranking bonus it is untested |
| hub_norm | subtract how well a memory matches in general (S-norm, CSLS) | [wespeaker](https://github.com/wenet-e2e/wespeaker) (code) | none for text |
| listener | halve a turn that only addresses the other speaker | [Recallix](https://github.com/AyishikD/Recallix) (code) | with two other rules: 56 to 77 of 237 trick questions declined, 49 to 60 of 760 wrongly declined |
| calendar | a date in the question opens the time window | [EdgeMem](https://arxiv.org/abs/2609.05553), [MemFit](https://arxiv.org/abs/2610.00872) (paper) | +0.58 [0.07, 1.15] |

### The decision to refuse (b)

The gate is a three-way logistic model (right first, wrong first, no answer) that answers when P(first is
right) > P(no answer). The published gates are two-way; the three-way form follows from our score, which
counts a right refusal like a right answer.

| name | signs added to the basic ones | source |
|---|---|---|
| gate | what the thresholds read today: top score, its share of the attainable, coverage, other speaker, question length, window | [RCS, arXiv 2609.22056](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/2609/2609.22056v2.pdf), [Lee, arXiv 2609.18672](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/2609/2609.18672v1.pdf) |
| gate_spread | margin, NQC, WIG | [arXiv 2609.15578](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/2609/2609.15578v1.pdf) |
| gate_tail | exponential-tail p-value, Gumbel tail, robust z | [arXiv 2610.34507](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/2610/2610.34507v4.pdf), [FASTA](https://github.com/wrpearson/fasta36) |
| gate_rem | log odds of the memory model REM | [DOI 10.3758/s13421-026-01875-5](https://doi.org/10.3758/s13421-026-01875-5), [REM.jl](https://github.com/itsdfish/GlobalMatchingModels.jl) |
| gate_agree | agreement of the question with its parts | [Yom-Tov et al. 2005](https://scispace.com/papers/learning-to-estimate-query-difficulty-including-applications-4vs6h3cz2s) (extract) |
| gate_speaker | best turn of the named speaker against the other's | [lcm-x issue 1591](https://github.com/electricsheephq/lcm-x/issues/1591) |
| gate_clash | a different number, name or negation in the memory | types from [SQuAD 2.0](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/1806/1806.03822v1.pdf) |
| gate_near | coverage with near words, best cosine | extended translation, above |
| gate_rarity | rarest missing word, share of words the store never uses | [QPP4CS](https://github.com/ChuanMeng/QPP4CS), [SuperLocalMemory](https://github.com/qualixar/superlocalmemory) (definitions only) |
| gate_sentence | the best single sentence's coverage | own form of passage-level evidence |
| gate_all | all of them | - |

### Learned rankers (a)

| name | technique | source | published effect |
|---|---|---|---|
| rank_linear | one linear weight vector over all arms, pairwise logistic loss | [Metzler and Croft 2007](https://scispace.com/papers/linear-feature-based-models-for-information-retrieval-2aid6fw12d) (extract) | no number visible |
| rank_trees | boosted trees over turn and evidence features | [AgentMemRec, arXiv 2610.34673](https://arxiv.org/abs/2610.34673) (paper) | LongMemEval-S 0.940 against 0.915 for an LLM reranker, with neural features |

## Not tested, and why

| technique | reason |
|---|---|
| second search below rank 1 ([MemFit](https://arxiv.org/abs/2610.00872)), reserved slots (EdgeMem) | by design they never change the first result, which is what we score |
| hops that start from a name in the question ([LinearRAG](https://arxiv.org/abs/2510.10114), [NexusRAG](https://arxiv.org/abs/2609.37661), [E2GraphRAG](https://arxiv.org/abs/2505.24226)) | 15 of the 17 multi-hop questions of the notes contain no name, so they would not start; a hop that starts from the first hit is a stage 3 idea |
| spreading activation ([SYNAPSE](https://arxiv.org/abs/2601.02744)), PageRank ([SPRIG](https://arxiv.org/abs/2602.23372)), RRF | same families as earlier experiments of this project, which they lost |
| anything that calls an LLM ([CueMem](https://arxiv.org/abs/2609.12354), [KITE](https://arxiv.org/pdf/2610.41521)) | rule of this phase |
| cross-encoders, sentence encoders, multilingual e5 | neural; the only candidates known to separate KLUE's no-answer questions (AUC .806 where score features reach .697, [arXiv 2609.18672](https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/2609/2609.18672v1.pdf)) |
| static multilingual tables (shimmer, blink, potion) | free and not neural at run time, but their weights are on a host this session cannot reach |
| Weibull w-score ([libMR](https://github.com/Vastlab/libMR)) | free for non-commercial use only |
| fly-inspired hashing ([arXiv 2610.09114](https://arxiv.org/abs/2610.09114)) | reported worse than plain projections |

## Outside data used by the tables

| data | licence | use |
|---|---|---|
| spaCy ko_core_news_lg, en_core_web_lg | CC BY-SA 4.0, MIT | word vectors |
| Numberbatch 19.08, Korean rows | CC BY-SA 4.0 | word vectors |
| counter-fitted vectors | Apache-2.0 | word vectors |
| NIKL learner's dictionary | CC BY-SA 2.0 KR | synonym and antonym pairs |
| KorQuAD 1.0 train, KLUE-MRC train, SQuAD 2.0 train | CC BY-ND 2.0 KR, CC BY-SA 4.0, CC BY-SA 4.0 | question-answer pairs for Model 1, without any paragraph of a set used here |

None of these files, nor a table learned from them, is committed.
