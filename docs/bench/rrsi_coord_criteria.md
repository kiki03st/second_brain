# RRSI coord rerun: criteria (fixed before any code)

Goal: find out whether round 6's edit (coord factor `COORD_POWER = 0.5` and `Q_DISCOUNT` 0.5 -> 1.0,
e93ca49 in the hop-removal replay) causes the KLUE gap that is left after removing the hop
(F_nohop 0.5554 against H_0 0.5934, mostly in noanswer: 0.061 against 0.200), and whether a
harness without that loss is still the one the RRSI rule keeps. Nothing is wired into run.py or
roles.

## Contamination

KLUE-MRC, KorQuAD 1.0 dev and the first KorQuAD 1.0 train sample (the 280 hash-smallest titles,
`docs/bench/rrsi_nohop_criteria.md`) have all been read, so all three are reported as "seen".

The fresh set is a second KorQuAD 1.0 train sample (same file, sha256 40d5115879a7…): the 280
articles at ranks 281-560 when articles are ordered by the sha256 of their UTF-8 title. No article
of it is in the first sample. Calibration on even rank, all questions scored, all answerable.
Same source and annotation as the other KorQuAD sets: fresh data, not a fresh distribution.
Neither the file nor a converted copy is committed (CC BY-ND).

## Arms

All arms are F_nohop (034dc62, branch harness at ba2d8a0) with one change:

- N: unchanged.
- K1: `COORD_POWER = 0` (no coord factor), `Q_DISCOUNT = 1.0`.
- K2: `COORD_POWER = 0.5`, `Q_DISCOUNT = 0.5` (round 6's discount change undone).
- K3: `COORD_POWER = 0`, `Q_DISCOUNT = 0.5` (round 6 undone).
- K4: one fix, designed from a mechanism diagnosis of the noanswer loss on KLUE (seen data) and
  the evolve sets only, committed with its reason before any run on the fresh sample. If the
  diagnosis finds no mechanism, K4 is dropped and that is reported.

Each arm is committed on a local branch. Evolve (3 runs) and ID held-out are measured for every
arm before any fresh-sample run.

## Selection

Round 9 of the rule: `rrsi_select judge` with N as incumbent and K1-K4 as candidates, on the
`runs/rrsi_coord/` frontier seeded from `runs/rrsi_nohop/`, rule unchanged (δ 0.0424, β0 0.15,
β1 20, w_s 200, w_c 2, w_n 0.5). The rule's pick (N if none is accepted) is the selected harness.
OOD numbers never feed the choice; they are reported for every arm.

## Expectations

- D0 (reproduce): K1's KLUE acc@1 equals the diagnosis's hop+coord-off 0.5867 within 0.001.
- D1 (cause): an arm among K1-K3 closes at least half of N's KLUE gap to H_0 (acc@1 >= 0.5744).
- D2 (noanswer): that arm's KLUE noanswer accuracy >= 0.15.
- D3 (cost): K1-K3 each lose evolve S against N (S < 0.6256). Reported with the size.
- D4 (fresh): every arm's fresh-sample acc@1 >= H_0's - 0.01 on the same sample.
- D5 (fix): K4's KLUE acc@1 >= 0.584, its evolve S >= 0.6256 - 0.005, and its fresh-sample acc@1
  >= N's - 0.005.
- D6 (selection): the selected harness passes G1-G6 of `rrsi_nohop_criteria.md`, with G2/G3 on
  the new fresh sample (G3 read as: >= N's - 0.005) and G4/G5 on the seen sets as before.
