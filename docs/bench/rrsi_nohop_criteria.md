# RRSI hop-removal rerun: criteria (fixed before any code)

Goal: remove the graph second hop (round 3) outright, replay the RRSI rounds on the harness
without it, and measure again. The hop fix (V1, `docs/bench/rrsi_hopfix.md`) closed only part of
the out-of-distribution loss; on KorQuAD dev removing the hop restored H_0's level. Nothing is
wired into run.py or roles.

## Contamination

KLUE-MRC and KorQuAD 1.0 dev have both been read while diagnosing the hop, so both are reported as
"seen". The fresh set is KorQuAD 1.0 train
(raw.githubusercontent.com/korquad/korquad.github.io/master/dataset/KorQuAD_v1.0_train.json,
sha256 40d5115879a701751781df721d901abfa736d8db5f89000f2619433f39bf2dd2; 1420 articles, 9681
paragraphs, 60407 questions; CC BY-ND 2.0 KR, fetched and hash-checked at run time, never
committed). Its articles differ from dev but come from the same source (Korean Wikipedia) and the
same annotation process, so it is fresh data, not a fresh distribution. TyDi QA GoldP was the
first choice; its storage refuses anonymous access (HTTP 403 from the site).

Sample, to keep runtime near the dev set's: the 280 articles with the smallest sha256 of their
UTF-8 title, all their paragraphs in one store; calibration on those whose rank in that order is
even, all questions scored. All answerable; acc@1 = gold paragraph at rank 1 and answered.

## Replay

Start from the round-2 incumbent. Round 3's accepted bundle without its hop edit (V0 in
`runs/rrsi_hopfix/variants/`), then the accepted edits of rounds 4, 5, 6, 7 in order, each judged
by the unchanged selection rule against the replay incumbent with a 3-run evolve evaluation. A
failing edit is dropped and the replay goes on. No new proposals. No OOD run before the replay
final is committed.

## Arms and expectations

Arms: H_0 (no dedup), F_old (d716534), F_fix (ac58822), F_nohop (the replay final).

- G1: ID held-out of F_nohop > H_0 (0.4607).
- G2: fresh KorQuAD-train sample acc@1 of F_nohop >= H_0's - 0.01.
- G3: fresh sample acc@1 of F_nohop > F_fix's.
- G4: KLUE (seen) acc@1 of F_nohop >= 0.594 - 0.01.
- G5: KorQuAD dev (seen) acc@1 of F_nohop >= 0.9034 - 0.01.
- G6: evolve-to-ID drop of F_nohop <= 0.0057.

Each holds or fails with numbers, per-kind tables, R@3, MRR, hit@1 and fitted params.
