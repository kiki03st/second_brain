# calc-actr: ACT-R activation for working-memory state

## What was measured

`brain/calc/actr.py` computes, for each item at the probe run, A = B + spread with
B = ln(sum t_k^-0.5) over past uses (t_k = probe run - use run, time = run number) and
spread = sum over distinct goal words of (1 / number of goal words) x S_ji (S_ji = 1 if the word is
in the item). Active iff A >= 0, else latent. The baseline (`baseline_probe`) calls an item active
iff it shares a word with the goal. Both run on `bench/data/wm_sequences.json`: 14 sequences,
35 labelled probe items (24 active, 11 latent), and 11 cue probes, one per latent item. A cue probe
replaces the goal with the cue words and expects the item to be active again.

Labels were written in the first commit (93be2c5) by rules R1-R4 stated in the dataset, which
operationalise steps 4-5 of the working-memory role in `docs/brain-roles.md`.

## Output of `python bench/actr.py`

```
dataset: 14 sequences, 35 labelled probe items, 11 cue probes

| seq | probe | item | expected | base | spread | total | ACT-R | baseline |
|---|---|---|---|---|---|---|---|---|
| S01 | probe | A | latent | -0.347 | +0.000 | -0.347 | latent | latent |
| S01 | probe | B | active | +0.000 | +0.000 | +0.000 | active | latent x |
| S01 | cue:스크립트 | A | active | -0.347 | +1.000 | +0.653 | active | active |
| S02 | probe | C | active | +0.785 | +0.000 | +0.785 | active | latent x |
| S02 | probe | D | latent | -0.805 | +0.000 | -0.805 | latent | latent |
| S02 | probe | E | active | +0.000 | +0.000 | +0.000 | active | latent x |
| S02 | cue:메일+알림 | D | active | -0.805 | +1.000 | +0.195 | active | active |
| S03 | probe | F | active | -1.040 | +0.500 | -0.540 | latent x | active |
| S03 | probe | G | active | +1.391 | +0.000 | +1.391 | active | latent x |
| S04 | probe | H | active | -0.805 | +1.000 | +0.195 | active | active |
| S04 | probe | I | active | +1.024 | +0.000 | +1.024 | active | latent x |
| S05 | probe | J | latent | -0.805 | +0.333 | -0.471 | latent | active x |
| S05 | probe | K | active | +0.000 | +0.667 | +0.667 | active | active |
| S05 | probe | L | active | +0.579 | +0.000 | +0.579 | active | latent x |
| S05 | cue:배포 | J | active | -0.805 | +1.000 | +0.195 | active | active |
| S06 | probe | M | latent | +0.003 | +0.000 | +0.003 | active x | latent |
| S06 | probe | N | active | +1.391 | +0.500 | +1.891 | active | active |
| S06 | cue:서버 | M | active | +0.003 | +1.000 | +1.003 | active | active |
| S07 | probe | O | active | +0.826 | +0.000 | +0.826 | active | latent x |
| S07 | probe | P | latent | -1.099 | +0.000 | -1.099 | latent | latent |
| S07 | probe | Q | active | +0.000 | +0.000 | +0.000 | active | latent x |
| S07 | cue:가격 | P | active | -1.099 | +1.000 | -0.099 | latent x | active |
| S08 | probe | R | latent | -1.354 | +0.000 | -1.354 | latent | latent |
| S08 | probe | S | active | +1.817 | +0.500 | +2.317 | active | active |
| S08 | cue:비밀번호+초기화 | R | active | -1.354 | +1.000 | -0.354 | latent x | active |
| S09 | probe | T | active | -0.896 | +0.500 | -0.396 | latent x | active |
| S09 | probe | U | active | -0.805 | +0.500 | -0.305 | latent x | active |
| S09 | probe | V | active | +1.024 | +0.000 | +1.024 | active | latent x |
| S10 | probe | W | latent | -0.693 | +0.000 | -0.693 | latent | latent |
| S10 | probe | X | latent | -0.549 | +0.000 | -0.549 | latent | latent |
| S10 | probe | Y | latent | -0.347 | +0.000 | -0.347 | latent | latent |
| S10 | probe | Z | active | +0.000 | +0.000 | +0.000 | active | latent x |
| S10 | cue:검수 | W | active | -0.693 | +1.000 | +0.307 | active | active |
| S10 | cue:사진 | X | active | -0.549 | +1.000 | +0.451 | active | active |
| S10 | cue:영수증+정산 | Y | active | -0.347 | +1.000 | +0.653 | active | active |
| S11 | probe | AA | latent | +0.679 | +0.000 | +0.679 | active x | latent |
| S11 | probe | AB | active | +1.292 | +0.000 | +1.292 | active | latent x |
| S11 | cue:백업 | AA | active | +0.679 | +1.000 | +1.679 | active | active |
| S12 | probe | AC | active | -0.549 | +0.500 | -0.049 | latent x | active |
| S12 | probe | AD | active | +0.535 | +0.000 | +0.535 | active | latent x |
| S13 | probe | AE | active | -0.805 | +1.000 | +0.195 | active | active |
| S13 | probe | AF | latent | -0.347 | +0.500 | +0.153 | active x | active x |
| S13 | probe | AG | active | +0.731 | +0.000 | +0.731 | active | latent x |
| S13 | cue:v2 | AF | active | -0.347 | +1.000 | +0.653 | active | active |
| S14 | probe | AH | active | +0.971 | +0.000 | +0.971 | active | latent x |
| S14 | probe | AI | active | +0.000 | +0.000 | +0.000 | active | latent x |

| kind | items | ACT-R acc | baseline acc |
|---|---|---|---|
| recency | 6 | 1.000 | 0.667 |
| frequency | 8 | 1.000 | 0.250 |
| goal_only | 7 | 0.571 | 0.571 |
| shared_word | 6 | 0.833 | 0.333 |
| goal_switch | 2 | 0.500 | 1.000 |
| old_cue | 2 | 1.000 | 1.000 |
| frequency_without_recency | 2 | 0.500 | 0.500 |
| goal_and_recency | 2 | 0.500 | 0.500 |

| measure | ACT-R | baseline |
|---|---|---|
| state accuracy (35 items) | 0.800 (28/35) | 0.514 (18/35) |
| reactivation on cues (11) | 0.818 (9/11) | 1.000 (11/11) |
| items erased at probe | 0 | 0 |
| max abs(base + spread - total) | 0.0e+00 | n/a |
| sensitivity: items with A exactly == tau | 5 | n/a |
| sensitivity: state accuracy if active needs A > tau | 0.657 (23/35) | 0.514 |

criterion 1 (ACT-R accuracy - baseline >= 0.15): +0.286 -> met
criterion 2 (reactivation >= 0.9, none erased): 0.818, erased 0 -> lower than expected
criterion 3 (parts returned and sum to total): max gap 0.0e+00 -> met
```

## Verdicts

1. ACT-R state accuracy minus baseline >= 0.15: measured 0.800 vs 0.514, +0.286. **Met.**
2. Reactivation accuracy on cues >= 0.9 and none erased: measured 0.818 (9/11), 0 erased.
   **Lower than expected.** Nothing is erased (every item is returned with its history), but two
   latent items could not be brought back by their cue: P in S07 (one use 9 runs ago, A = -0.099)
   and R in S08 (one use 15 runs ago, A = -0.354). Derived from the formula, not measured: with
   W = 1 a cue adds at most +1, so an item used once is beyond any cue once t > e^2, about 7.4 runs.
   The baseline, which ignores history, reactivates 11/11.
3. Activation parts returned and summing to the total: `activation` returns
   `Activation(base, spread, total)`; `tests/test_calc_actr.py::test_parts_sum_to_total` checks the
   sum and the benchmark's largest gap over all 35 items is 0. **Met.**

## What limits these numbers

- Small set: 35 labelled items and 11 cues. One item is 0.029 of accuracy and 0.091 of
  reactivation.
- Criterion 1 rests on the threshold edge. An item used only in the last run has t = 1, B = 0,
  A = 0 exactly, active only because tau is inclusive. Five labelled items sit exactly on A = tau;
  with a strict threshold (A > 0) ACT-R accuracy is 0.657 and the margin is +0.143, under 0.15.
- The labelling rules were written by the same author who knew the ACT-R formula, so they may lean
  towards it (inferred). R2 ("used in the last run, or 3 of the last 6") is a recency/frequency rule
  of the kind ACT-R models, so the baseline, which has no history, loses all 14 such items by
  construction.
- Where ACT-R is wrong it is wrong in the expected direction for a decay model: an old item named by
  the goal stays latent (F in S03, T and U in S09, AC in S12; goal_only accuracy 0.571, same as the
  baseline), and heavy past use keeps an item active after attention left (M in S06, AA in S11).
  AF in S13 is active because a shared goal word adds spread; neither method encodes R1's
  "another goal word already singles out a different item".
- The per-run goals in the dataset are context only; they do not count as uses. Counting them would
  change B.
