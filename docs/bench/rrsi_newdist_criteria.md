# RRSI new-distribution test: criteria (fixed before any code)

Goal: every out-of-distribution set so far is Korean Wikipedia (KorQuAD dev, two KorQuAD train
samples) or partly Wikipedia (KLUE-MRC). Measure the RRSI arms on a Korean set from another
source, to see whether the conclusions of the hop and coord reruns hold off Wikipedia. Measurement
only; no arm is changed and nothing is wired into run.py or roles.

## Data

Ko-RealtimeQA (github.com/UpstageAI/Ko-RealtimeQA, commit f8f46b5), months 2026-06 to 2026-11.
Each month has one question per article; the question's id equals its source article's id.
Only `<month>_source.jsonl` (articles) and `<month>_qa_public.jsonl` (questions) are read, both
CC BY 4.0 (korea.kr policy news, KOGL type 1). `_qa.jsonl` (answers) and `_retrieve.jsonl`
(third-party web pages, research use only) are not read. sha256, checked at run time:

| month | source | qa_public |
|---|---|---|
| 2026-06 | 08e4ac74bd4704b897e9c562f41d8c45d3b0f8524f03644d0048ae82d58ad640 | a02364128ead3c761b9cc5015018bc57b3e31d389647c5c43c646b49320b535c |
| 2026-07 | 0ae6ea45b119ca4e4589d227578c6559236e3374551fa3a30ac907a0e5f3d8e9 | a7c634cc86850b5ed433db2ec49653edc5af89950dcdefaf72d97e7e7bb00199 |
| 2026-08 | 35d38cfe346590a65ca23e0166529d3b5eec42f1d65e5fe829d44ea90f07f383 | 123ccc387ae749769badd1d18d1bd70cc41978324af24fd1b59892ae98007cb5 |
| 2026-09 | 1d36378a2a43d283f4eb2bb637652a3c169079a8c39dfa83ff6260c24ca4ee74 | 8018592ef71c2d0ad2013a145d028ca24b9312dcd8919f99476014abe0e538bc |
| 2026-10 | 85e561e97467e603276de8dad572b4c08cd354695c10bf15c0372a4fd82245a1 | 270714b49abb9abd83ece07e8ce61dba5130de3a98bb70973255c5dcb67a042c |
| 2026-11 | c77d8fad2fb2727d5a6ea5cfda6d8f9017c168621b3b363db0ddd5a390b175c6 | 99d6f56aac8676907eeb653c9a4ba4497574bf283ae1fc327cac651a2964f297 |

1478 articles, 1478 questions. Nothing of it is committed; result files hold ids and numbers only.

Why it is a new distribution: government policy news (not encyclopedia), written after every
set used so far, questions generated about dated events. Caveat: KLUE-MRC also holds news
(economic and tech press), so news as a genre is not wholly unseen; policy press releases are.

## Task

- One memory per article: title, a newline, the text. No timestamps (as in the KorQuAD
  conversion).
- Abstention: the articles whose sha256 of the UTF-8 id is among the smallest third (493 of 1478)
  are left out of the store; their questions are no-answer queries. The other 985 are answerable,
  gold = their own article.
- Calibration on the queries whose rank by sha256 of the id (over all 1478) is even; all queries
  scored. Same metrics as `bench.rrsi_ood_diag` (acc@1 overall and answerable / noanswer, hit@1,
  R@3, MRR, fitted params).

## Arms

H_0 (44eb003), F_old (d716534), F_fix (ac58822), N = F_nohop (034dc62), K1 (8da3b53),
K3 (7528425), K4 (e79c818). K2 is left out: on every set so far it equals N.

## Expectations

With about 1478 queries one acc@1 point is 15 queries, so pairwise claims use an exact two-sided
sign test on the queries where the two arms differ (p < 0.05); numbers are reported either way.

- E1 (hop): F_old acc@1 < H_0's - 0.05 (the hop's collapse recurs off Wikipedia).
- E2 (hop removed): N acc@1 >= H_0's - 0.01.
- E3 (coord, decision): K4 noanswer accuracy > N's, significant.
- E4 (coord, ranking): K1 hit@1 >= N's (the coord factor does not help ranking off Wikipedia).
- E5 (selection): K4 acc@1 >= max(N, K1, K3) - 0.01, i.e. the rule's pick is not worse here than
  the arms it rejected.
- E6 (order): Spearman correlation between the arms' evolve S (H_0 and N, K1, K3, K4 from
  runs/rrsi_coord; F_old, F_fix from runs/rrsi_hopfix) and their acc@1 here is > 0. Reported
  with its value; seven arms make it a weak test.
