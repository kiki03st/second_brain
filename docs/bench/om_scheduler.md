# calc-om-scheduler: MemOS working-memory monitor for working-memory state

## What was measured

`brain/calc/om_scheduler.py` re-implements the MemOS working-memory monitor as fixed in
`docs/bench/om_criteria.md` (branch om-scheduler): importance = 0.9 x sorting +
min(kw x 0.05, 5) x 0.05 + min(count x 0.05, 2) x 0.05; per run the retrieved list gives
sorting = N - idx, keywords = count of the run's goal keywords (Kiwi NNG/NNP) in the item text,
re-retrieved items get count + 1; of the items not retrieved, the top 3 by importance stay with
scores reset to (0, 0, 1) and the rest are dropped; capacity 30. Active = in the monitor.

Data: the base's `bench/data/wm_sequences.json`, unchanged: 14 sequences, 35 labelled probe items
(24 active, 11 latent), 11 cue probes. No new data.

Mapping (design choices, stated here because the criteria leave them open):
- each run's `inputs`, in the order given, are that run's retrieved list; the run's `goal` words
  give its keywords; an item's text is its word list joined by spaces;
- the probe is one more monitor step with an empty retrieved list and the probe goal as keywords;
  a cue probe is the same step from the same pre-probe monitor with the cue words as keywords;
- ties in importance are broken by item id. Only S10 has a tie that decides membership (W, X, Y
  all at 0.0025, one must go); all three are labelled latent, so any tie order gives the same
  accuracy.

Baselines re-run here from the base's `brain/calc/actr.py`: word-overlap baseline and ACT-R.

## Output of `python bench/om_scheduler.py`

```
dataset: 14 sequences, 35 labelled probe items (24 active), 11 cue probes

| seq | probe | item | expected | importance before probe | scheduler | ACT-R | baseline |
|---|---|---|---|---|---|---|---|
| S01 | probe | A | latent | 0.0025 | active x | latent | latent |
| S01 | probe | B | active | 0.9050 | active | active | latent x |
| S01 | cue:스크립트 | A | active | 0.0025 | active | active | active |
| S02 | probe | C | active | 0.0025 | active | active | latent x |
| S02 | probe | D | latent | 0.0025 | active x | latent | latent |
| S02 | probe | E | active | 0.9050 | active | active | latent x |
| S02 | cue:메일+알림 | D | active | 0.0025 | active | active | active |
| S03 | probe | F | active | 0.0025 | active | latent x | active |
| S03 | probe | G | active | 0.9200 | active | active | latent x |
| S04 | probe | H | active | 0.0025 | active | active | active |
| S04 | probe | I | active | 0.9100 | active | active | latent x |
| S05 | probe | J | latent | 0.0025 | active x | latent | active x |
| S05 | probe | K | active | 0.9050 | active | active | active |
| S05 | probe | L | active | 0.0025 | active | active | latent x |
| S05 | cue:배포 | J | active | 0.0025 | active | active | active |
| S06 | probe | M | latent | 0.0025 | active x | active x | latent |
| S06 | probe | N | active | 0.9200 | active | active | active |
| S06 | cue:서버 | M | active | 0.0025 | active | active | active |
| S07 | probe | O | active | 0.0025 | active | active | latent x |
| S07 | probe | P | latent | 0.0025 | active x | latent | latent |
| S07 | probe | Q | active | 0.9050 | active | active | latent x |
| S07 | cue:가격 | P | active | 0.0025 | active | latent x | active |
| S08 | probe | R | latent | 0.0025 | active x | latent | latent |
| S08 | probe | S | active | 0.9375 | active | active | active |
| S08 | cue:비밀번호+초기화 | R | active | 0.0025 | active | latent x | active |
| S09 | probe | T | active | 0.0025 | active | latent x | active |
| S09 | probe | U | active | 0.0025 | active | latent x | active |
| S09 | probe | V | active | 0.9125 | active | active | latent x |
| S10 | probe | W | latent | 0.0025 | active x | latent | latent |
| S10 | probe | X | latent | 0.0025 | active x | latent | latent |
| S10 | probe | Y | latent | 0.0025 | latent | latent | latent |
| S10 | probe | Z | active | 0.9050 | active | active | latent x |
| S10 | cue:검수 | W | active | 0.0025 | active | active | active |
| S10 | cue:사진 | X | active | 0.0025 | active | active | active |
| S10 | cue:영수증+정산 | Y | active | 0.0025 | active | active | active |
| S11 | probe | AA | latent | 0.0025 | active x | active x | latent |
| S11 | probe | AB | active | 0.9175 | active | active | latent x |
| S11 | cue:백업 | AA | active | 0.0025 | active | active | active |
| S12 | probe | AC | active | 0.0025 | active | latent x | active |
| S12 | probe | AD | active | 0.9075 | active | active | latent x |
| S13 | probe | AE | active | 0.0025 | active | active | active |
| S13 | probe | AF | latent | 0.0025 | active x | active x | active x |
| S13 | probe | AG | active | 0.9075 | active | active | latent x |
| S13 | cue:v2 | AF | active | 0.0025 | active | active | active |
| S14 | probe | AH | active | 0.0025 | active | active | latent x |
| S14 | probe | AI | active | 0.9050 | active | active | latent x |

| kind | items | scheduler acc | ACT-R acc | baseline acc |
|---|---|---|---|---|
| recency | 6 | 0.500 | 1.000 | 0.667 |
| frequency | 8 | 0.750 | 1.000 | 0.250 |
| goal_only | 7 | 1.000 | 0.571 | 0.571 |
| shared_word | 6 | 0.667 | 0.833 | 0.333 |
| goal_switch | 2 | 0.500 | 0.500 | 1.000 |
| old_cue | 2 | 0.500 | 1.000 | 1.000 |
| frequency_without_recency | 2 | 0.500 | 0.500 | 0.500 |
| goal_and_recency | 2 | 1.000 | 0.500 | 0.500 |

| measure | scheduler | ACT-R (re-run) | baseline (re-run) |
|---|---|---|---|
| state accuracy (35 items) | 0.714 (25/35) | 0.800 (28/35) | 0.514 (18/35) |
| reactivation on cues (11) | 1.000 (11/11) | 0.818 (9/11) | 1.000 (11/11) |
| reference: call every item active | 0.686 (24/35) | | |
| sensitivity: no probe step (monitor after last run) | 0.686 (24/35) | | |
| goals/cues with no Kiwi noun | 1: S13 cue ['v2'] | | |

criterion 1 (accuracy >= baseline + 0.15): 0.714 vs 0.514, +0.200 -> met
criterion 2 (accuracy >= ACT-R - 0.05): 0.714 vs 0.800, -0.086 -> lower than expected
criterion 3 (reactivation on cues >= 0.9): 1.000 -> met
```

## Verdicts

1. State accuracy >= baseline + 0.15: 0.714 vs 0.514, +0.200. **Met**, but see the limits: calling
   every item active scores 0.686, and the scheduler differs from that only on Y in S10.
2. State accuracy >= ACT-R - 0.05: 0.714 vs 0.800, -0.086. **Lower than expected.**
3. Reactivation on cues >= 0.9: 1.000 (11/11; ACT-R 0.818). **Met**, trivially: no cued item had
   ever left the monitor, so the cue reactivates nothing. The S13 cue `v2` yields no Kiwi noun
   (keywords empty) and AF is still active for that reason alone.

## What limits these numbers

- The monitor almost never drops anything on this data. Each sequence has 2-4 items and each run
  retrieves at most one, so "keep the top 3 unretrieved" holds every item ever seen. 10 of the 11
  latent-labelled items are called active; the one latent call (Y in S10, the only 4-item
  sequence) is a tie decided by item id. The scheduler's accuracy is therefore the base rate of
  the "active" label plus one, not evidence that importance tracks working-memory state.
- The predicted weakness shows in the importance column, measured: every item not retrieved in
  the last run is reset to 0.0025 whatever its history (C in S02, used 4 of 6 runs, equals D,
  used once), and the item retrieved last is at about 0.9. Frequency is erased after one
  unretrieved run; ranking is "last retrieved first, the rest tied". It costs nothing here only
  because the keep-3 rule never has to choose.
- Goal and cue keywords move importance by 0.0025 per occurrence, so they can only break ties
  among reset items; they never overturn a retrieved item (0.9 or more).
- Small set: 35 items (one item = 0.029 accuracy) and 11 cues. The labels were written for the
  ACT-R branch by rules R1-R4, not for this mechanism (inferred: they reward decay and goal match,
  which this monitor does not model beyond the keep-3 cut).
- Sensitivity: reading the state from the monitor after the last run, without the probe step,
  gives 0.686 (every item active).
