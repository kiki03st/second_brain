# RRSI hop-fix rerun: criteria (fixed before any code)

Goal: repair the graph second hop (round 3, `second_hop` in `brain/calc/harness/pipeline.py`) that
caused the KLUE collapse (`docs/bench/rrsi_ood_diag.md`), then replay the RRSI rounds on the
repaired harness and measure again. Nothing is wired into run.py or roles.

## Contamination

KLUE-MRC was used to find the cause, so it is no longer out of distribution for this rerun. It is
reported as "KLUE (seen)". A fresh OOD set is added that no step of the design looks at until the
final measurement: KorQuAD 1.0 dev (github.com/korquad/korquad.github.io, `dataset/KorQuAD_v1.0_dev.json`,
sha256 25ffeb51e6c51ec02c071b60a10188e10005c144110f0d876b26079d80a35bdf; 140 articles, 964
paragraphs; CC BY-ND 2.0 KR, so the data is fetched and checked by hash at run time and not
committed). Every question has an answer; acc@1 is gold paragraph at rank 1 and answered.

## Design of the fix (evolve only)

- The fix is designed and chosen on evolve (combo2 dev, LoCoMo dev) and its traces only. No KLUE
  or KorQuAD number is read before the choice is committed.
- At most 3 fix variants plus "hop removed". The chosen variant is the one with the highest
  3-run evolve S; ties go to the smaller diff. A variant may not switch on language, script,
  benchmark or store name.
- The choice, with every variant's evolve S, is committed before any OOD run.

## Replay

Start from the round-3 incumbent with the fix in place of the original hop. Re-apply the accepted
edits of rounds 3 (other edits), 4, 5, 6 and 7 in order, each judged by the unchanged selection
rule (`brain/calc/rrsi_select.py`, same delta, betas and weights) against the replay incumbent,
3-run evolve evaluation each. An edit that fails the rule is dropped and the replay goes on.
No new proposals.

## Measures and expectations

Arms: H_0; F_old = the old final (d716534); F_fix = the replay final; and hop removed from
F_old as a reference.

- H1: ID held-out of F_fix > H_0 (0.4607).
- H2: KorQuAD acc@1 of F_fix >= H_0's (without dedup, as in the diagnosis) - 0.01.
- H3: KorQuAD acc@1 of F_fix > F_old's.
- H4: KLUE (seen) acc@1 of F_fix >= 0.594 - 0.01.
- H5: evolve-to-ID drop of F_fix <= 0.0057 (the dev-argmax chain's).

Each holds or fails with numbers. Per-kind results, R@3, MRR, hit@1 and fitted params reported
for every arm and set.
