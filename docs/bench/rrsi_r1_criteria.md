# RRSI rounds 5-7 under rule R1: criteria (fixed before any proposal)

Goal: the R1 replay (`docs/bench/rrsi_rule.md`) stopped after round 4 because the recorded edits of
rounds 5-7 were written for the hop line and did not apply to R1's incumbent. Run rounds 5, 6, 7 as
a live RRSI loop on R1's incumbent, with new proposals, and judge every candidate with R1. Then
check whether the final closes the ID gap that failed F4. Nothing is wired into run.py or roles.

## Start

- Incumbent: 21317b7 (R1 = R2 final after round 4; evolve S 0.5947, V_kq 0.8992, V_rt 0.8506).
- History, S*, tried set and prune set: R1's trajectory in `runs/rrsi_rule/R1.json`, rounds 0-4.
  Rounds 5-7 of the recorded run did not happen on this line and are not in its history.
- Run directory `runs/rrsi_r1/`, branch `claude/calc-rrsi-r1`.

## Loop

As `docs/bench/rrsi_criteria.md` and the orchestrator commands of `docs/bench/rrsi.md`, unchanged
except where named here:

- t = 5, 6, 7 of T = 8; b_t from the same annealed schedule; m = 2 candidates (A, B) per round,
  each by an Opus 5.5 proposer in its own worktree; analyst digest from the incumbent's evolve
  traces only; critic = denylist screen plus an Opus 5.5 review, up to 2 repairs.
- Selection = R1 (`brain/calc/rrsi_rules.py`): R0's Algorithm 2 on evolve S, and admissible only
  if acc@1 on V_kq and on V_rt are each >= the incumbent's - 0.005. Evolve with 3 runs, V_kq and
  V_rt with `bench.rrsi_ood_diag`.
- What proposers, analyst and critic see beyond the original loop: the rule's text, and for past
  candidates of this line their V_kq / V_rt acc@1 and verdict. Never a validation or test query,
  text, per-query result, or any KorQuAD / Ko-RealtimeQA / KLUE content.
- No test-set run before the round-7 final is committed and pushed.

## Test

- T_kq2 (fresh): KorQuAD 1.0 train, the 300 articles at ranks 1121-1420 by sha256 of the UTF-8
  title (never used), built like the other KorQuAD train samples (calibration on even rank).
- T_kq (ranks 841-1120, seen once) and T_rt (Ko-RealtimeQA 2026-09..11, seen twice): reported, not
  clean.
- ID held-out, KLUE-MRC full (seen).
- Compared: the final, 21317b7 (round-4 R1), d716534 (R0 final), H_0.

## Expectations

Sign tests exact, two-sided, p < 0.05.

- H1 (in distribution, the F4 bar): final ID S >= 0.6159 (R0 final 0.6259 - 0.01).
- H2 (fresh, Wikipedia): final T_kq2 acc@1 >= H_0's - 0.01, and above d716534's (significant).
- H3 (non-Wikipedia): final T_rt acc@1 >= 21317b7's - 0.005.
- H4 (generalisation gap): final evolve-to-ID drop <= 0.0131 (R0 final's).
- H5 (seen OOD): final KLUE acc@1 >= 0.584.
- H6 (progress): at least one of rounds 5-7 accepts a candidate. If none is accepted, the final is
  21317b7 and H1 fails as in F4.
