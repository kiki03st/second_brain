# calc-td result

## What was measured

TD(0) over a chain of cues within one episode (`brain/calc/td.py`, `td0_episode`, online updates
front to back, alpha = 0.5, gamma = 0.9, terminal V = 0) against the Rescorla-Wagner baseline on the
cue present at the reward (`rw_episode`, V += alpha*(r - V), alpha = 0.5). Both run on the same four
chains of `bench/data/td_chains.json`, written by the deterministic generator
`bench/data/make_td_chains.py`:

- `reward`: A -> B -> C -> reward 1, 50 repetitions.
- `control`: X -> Y -> Z -> reward 0, 50 repetitions (TD expected not to help).
- `extinction`: P -> Q -> R, reward 1 for 25 repetitions, then 0 for 25. Criterion 3 names "V(C)";
  in this chain the cue at the reward step is R, so R plays the role of C.
- `single`: S -> reward 1, 50 repetitions (one cue, so TD is expected to equal RW; no criterion).

Dataset size: 4 chains, 200 episodes, 10 cues. All numbers below are measured by `python bench/td.py`;
the run is deterministic, so a rerun prints the same output.

## Output of `python bench/td.py`

```
# calc-td benchmark (alpha=0.5, gamma=0.9, terminal V=0)

## Values after the last repetition

| chain | reps | rule | values |
|---|---|---|---|
| reward | 50 | td | A=0.810000, B=0.900000, C=1.000000 |
| reward | 50 | rw | A=0.000000, B=0.000000, C=1.000000 |
| control | 50 | td | X=0.000000, Y=0.000000, Z=0.000000 |
| control | 50 | rw | X=0.000000, Y=0.000000, Z=0.000000 |
| extinction | 50 | td | P=0.000008, Q=0.000001, R=0.000000 |
| extinction | 50 | rw | P=0.000000, Q=0.000000, R=0.000000 |
| single | 50 | td | S=1.000000 |
| single | 50 | rw | S=1.000000 |

## reward chain: V(A) and reward-step delta by repetition (TD)

| rep | TD V(A) | TD V(B) | TD V(C) | RW V(A) | RW V(C) | TD delta at reward |
|---|---|---|---|---|---|---|
| 1 | 0.0000 | 0.0000 | 0.5000 | 0.0000 | 0.5000 | 1.000000 |
| 2 | 0.0000 | 0.2250 | 0.7500 | 0.0000 | 0.7500 | 0.500000 |
| 3 | 0.1013 | 0.4500 | 0.8750 | 0.0000 | 0.8750 | 0.250000 |
| 5 | 0.4050 | 0.7312 | 0.9688 | 0.0000 | 0.9688 | 0.062500 |
| 10 | 0.7657 | 0.8903 | 0.9990 | 0.0000 | 0.9990 | 0.001953 |
| 15 | 0.8070 | 0.8996 | 1.0000 | 0.0000 | 1.0000 | 0.000061 |
| 20 | 0.8098 | 0.9000 | 1.0000 | 0.0000 | 1.0000 | 0.000002 |
| 25 | 0.8100 | 0.9000 | 1.0000 | 0.0000 | 1.0000 | 0.000000 |
| 30 | 0.8100 | 0.9000 | 1.0000 | 0.0000 | 1.0000 | 0.000000 |
| 40 | 0.8100 | 0.9000 | 1.0000 | 0.0000 | 1.0000 | 0.000000 |
| 50 | 0.8100 | 0.9000 | 1.0000 | 0.0000 | 1.0000 | 0.000000 |

first repetition with TD V(A) > 0.5: 6

## extinction chain: TD V(R) after reward removal (removed from rep 26)

| reps after removal | TD V(R) | RW V(R) | TD V(P) |
|---|---|---|---|
| 0 | 1.000000 | 1.000000 | 0.809992 |
| 1 | 0.500000 | 0.500000 | 0.809996 |
| 2 | 0.250000 | 0.250000 | 0.809998 |
| 3 | 0.125000 | 0.125000 | 0.708749 |
| 4 | 0.062500 | 0.062500 | 0.556874 |
| 5 | 0.031250 | 0.031250 | 0.405000 |
| 6 | 0.015625 | 0.015625 | 0.278437 |
| 7 | 0.007812 | 0.007812 | 0.183516 |
| 8 | 0.003906 | 0.003906 | 0.117070 |
| 9 | 0.001953 | 0.001953 | 0.072773 |
| 10 | 0.000977 | 0.000977 | 0.044297 |

repetitions after removal until TD V(R) < 0.1: 4
repetitions after removal until TD V(P) < 0.1: 9

## Criteria

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | after 50 reps TD V(A) > 0.5 and RW V(A) == 0 | TD V(A)=0.810000, RW V(A)=0.000000 | met |
| 2 | control chain stays at V = 0 under both | max abs(V) over all reps, both rules = 0.000000 | met |
| 3 | after removal TD V(R) < 0.1 within 10 reps | 4 reps | met |
| 4 | reward-step abs(delta) shrinks, last 5 mean < 0.05 | first 5 mean=0.387500, last 5 mean=1.10e-14 | met |

extra (no criterion): single-cue chain, TD values equal RW values at every rep: True
```

## Verdict per criterion

1. After 50 repetitions TD V(A) = 0.81 > 0.5, RW V(A) = 0.0: **met**. TD passes V(A) > 0.5 from
   repetition 6. RW V(A) == 0 holds by construction: the baseline never updates a cue that is not
   present at the reward.
2. Control chain: max abs(V) over every repetition under both rules = 0.0: **met**. With zero reward
   and zero start values every error is 0, so this also holds by construction.
3. After reward removal TD V(R) falls below 0.1 after 4 repetitions (limit 10): **met**.
4. Reward-step abs(delta): first 5 mean 0.3875, last 5 mean 1.1e-14 (limit 0.05): **met**.

No criterion came in lower than expected.

## What limits these numbers

- The setting is noiseless and deterministic, with a fixed chain order and a high learning rate
  (alpha = 0.5). Every criterion is reached by a wide margin, and criteria 1 (the RW half) and 2 are
  true by construction rather than by learning. The benchmark shows that the update rule is
  implemented as specified and behaves as theory predicts; it does not test noisy rewards, variable
  chain order, delays, or how the values would be used by the model.
- Criteria 3 and 4 do not separate TD from the baseline: at the last cue the next state is terminal,
  so the TD update there is exactly the RW update. The extinction table shows TD V(R) and RW V(R)
  identical at every repetition, and the reward-step error is the same quantity under both. The
  part only TD adds is the value on earlier cues (criterion 1).
- Measured but not a criterion: under TD the earliest cue unlearns later than the last one. After
  reward removal, TD V(P) stays at 0.81 for 2 repetitions (the error has to travel back from R) and
  falls below 0.1 only after 9 repetitions, against 4 for V(R).
- Measured but not a criterion: on the single-cue chain TD and RW give identical values at every
  repetition, so TD brings nothing when only one cue precedes the reward.
- The cue texts are Korean labels for readability; the functions see only the cue ids, so the text
  plays no part in the numbers.
