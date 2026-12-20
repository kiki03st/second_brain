# RRSI selection-rule rerun: criteria (fixed before any code)

Goal: the RRSI rule judges candidates on evolve S alone (combo2 dev + LoCoMo dev). Off
Wikipedia that score ranks the arms backwards (Ko-RealtimeQA: Spearman -0.22, -0.97 without
H_0; `docs/bench/rrsi_newdist.md`). Test whether a rule that also reads small validation sets
from other distributions ends at a harness that does better on unseen test sets, without losing
the in-distribution score. Nothing is wired into run.py or roles.

## Sets

Validation (read by the rules; may be seen):

- V_kq: KorQuAD 1.0 train, the 100 articles at ranks 561-660 by sha256 of the UTF-8 title
  (unseen until now), calibration on even rank, all questions scored.
- V_rt: Ko-RealtimeQA months 2026-06, 2026-07, 2026-08 (commit f8f46b5, same files and sha256
  as `rrsi_newdist_criteria.md`), built as there but over these three months only: a third of the
  articles (ceil, smallest sha256 of the id) left out as no-answer, calibration on even rank.
  Seen in aggregate (all six months) in the newdist test.

Test (never read by a rule; reported once, after every replay final is committed):

- T_kq: KorQuAD 1.0 train, articles at ranks 841-1120 (unseen).
- T_rt: Ko-RealtimeQA months 2026-09, 2026-10, 2026-11, built as V_rt. Caveat: these months
  were inside the newdist aggregate, so T_rt is not clean; no later month exists at f8f46b5.
- ID held-out (combo2 test + LoCoMo test), and KLUE-MRC full (seen) for reference.

No KorQuAD or Ko-RealtimeQA text is committed; result files hold ids and numbers only.

## Candidate pool

Round t's candidates are the recorded A and B of `runs/rrsi/r<t>/` (t = 0..7), plus two
decompositions found later by the OOD diagnosis: round 3's accepted bundle without the second
hop (V0 of `runs/rrsi_hopfix/variants/`), and round 6's accepted bundle split into coord-only and
Q_DISCOUNT-only. These two were found with seen OOD data; the pool is the same for every rule, so
it biases no rule against another, but it is a pool a live run would not have had.

A candidate whose recorded base is not the rule's current incumbent is rebuilt by applying its
diff to the incumbent (as in the hop-removal replay); one that does not apply is dropped and
logged. A harness whose `brain/calc/harness/` tree equals one already measured reuses that
measurement (evolve S and C from the committed runs, V_kq/V_rt from this rerun's runs).
Otherwise evolve is measured with 3 runs. V_kq and V_rt are measured for every state with
`bench.rrsi_ood_diag` (identity roots).

## Rules

All start from H_0 (44eb003), keep the schedule, δ 0.0424, β0 0.15, β1 20, w_s 200, w_c 2,
w_n 0.5 and the cost term, and change only what is compared.

- R0: unchanged (evolve S).
- R1 (floor): R0's decision, and a candidate is admissible only if its acc@1 on V_kq and on V_rt
  is each >= the incumbent's - 0.005.
- R2 (pooled): R0 with S replaced by the mean of evolve S, V_kq acc@1 and V_rt acc@1; S* and
  the floor use that pooled S.
- R3 (worst case): R0 with dS replaced by the smallest of the three per-set gains (evolve S, V_kq
  acc@1, V_rt acc@1, each candidate minus incumbent); S* tracks pooled S as in R2.

## Expectations

Sign tests are exact and two-sided on the queries where two finals differ (p < 0.05).

- F1 (sanity): R0 on the extended pool accepts the same candidates as the recorded run in rounds
  where the extensions are not better on evolve S; any difference is listed.
- F2 (test, non-Wikipedia): at least one of R1-R3 ends at a final whose T_rt acc@1 is above R0's
  final's, significant.
- F3 (test, Wikipedia): that final's T_kq acc@1 >= R0's final's - 0.005.
- F4 (in distribution): that final's ID S >= R0's final's - 0.01.
- F5 (generalisation gap): that final's evolve-to-ID drop is smaller than R0's final's.

If several rules pass F2-F4, the recommended rule is the one with the highest mean of T_kq and
T_rt acc@1. The recommendation is recorded, not wired in.
