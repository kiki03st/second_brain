# ex-replay: prioritized replay (Mattar & Daw 2018) in the Dyna maze

Criteria: `docs/bench/ex_criteria.md`, branch ex-replay (fixed before the code, first commit).
Code: `brain/calc/ex_replay.py`. Benchmark: `python bench/ex_replay.py`. Tests: `tests/test_calc_ex_replay.py`.

## What was measured

Sutton's 6 x 9 Dyna maze (`bench/data/replay_maze.json`, generator `bench/data/gen_replay_maze.py`):
start (2,0), goal (0,8), seven wall cells, deterministic moves, reward 1 at the goal. Phase A: 50 episodes;
phase B: goal moved to (5,8) for 30 episodes, the agents keep their values and model. 10 run seeds.
Agent: tabular Q-learning (alpha 1, gamma 0.9), softmax policy (inverse temperature 5), learned
deterministic model, exactly 5 replay slots after every real step. Four replay rules on the same data:
(a) Mattar-Daw gain x need, (b) prioritized sweeping (|TD error|, predecessor propagation, threshold 1e-4),
(c) uniform Dyna-Q replay, (d) no replay. Measure: real steps per episode, cumulative over each phase,
mean over the 10 seeds. Dataset size: 1 maze, 80 episodes per run, 10 seeds per method (40 runs).

## Design choices (where the criteria leave details open)

- Gain = sum_a (pi_new(a|s) - pi_old(a|s)) Q_new(s,a) for the backup of (s,a); need = row of the current
  state in (I - gamma T)^-1, recomputed before every replay decision (one linear solve per decision).
  One-step backups only, as the criteria state.
- In T, a state-action not yet in the model is a self-transition; a transition the model marks terminal
  adds no mass (the episode ends).
- After the terminal step of an episode the current state for need is the start state (the agent is put
  back at the start, as in the paper).
- Ties in gain x need (all zero before any reward has been seen) are broken uniformly at random with the
  run's replay random stream. So before the first reward (a) behaves like uniform replay.
- Prioritized sweeping treats the real-step Q update as a backup: the experienced pair and the
  predecessors of its state are (re)prioritized after it. When the queue is empty the step's remaining
  replay slots stay unused (classic prioritized sweeping); the table reports backups made against slots.
- Every method makes the real-step Q-learning update; replay is on top of it.
- Episode cap 100000 steps (never reached: 0 truncated episodes).
- Timing covers choosing and making the replay backups of each real step (for (b) including the
  insertion of the real step's predecessors), injected clock `time.perf_counter`.

## Output of `python bench/ex_replay.py`

```
Dyna maze 6x9, phase A 50 episodes, phase B 30 episodes (goal moved), 10 seeds, 5 replay updates per real step

| method | cum. steps A (mean) | min..max over seeds | cum. steps B (mean) | min..max over seeds | backups made / slots | truncated episodes |
|---|---:|---:|---:|---:|---:|---:|
| (a) Mattar-Daw gain x need | 4619.2 | 3583..5267 | 1730.5 | 1332..2436 | 317485/317485 | 0 |
| (b) prioritized sweeping | 6278.6 | 5115..7988 | 2310.1 | 1768..3278 | 6546/429435 | 0 |
| (c) uniform (Dyna-Q) | 6245.9 | 5134..7937 | 2368.2 | 1780..3258 | 430705/430705 | 0 |
| (d) no replay | 6665.1 | 5198..9249 | 2804.2 | 2347..3764 | 0/473465 | 0 |

Steps per episode (mean over seeds); episodes numbered from 1, 51+ is phase B

| episode | (a) Mattar-Daw gain x need | (b) prioritized sweeping | (c) uniform (Dyna-Q) | (d) no replay |
|---:|---:|---:|---:|---:|
| 1 | 935.7 | 935.7 | 935.7 | 935.7 |
| 2 | 27.3 | 116.4 | 201.9 | 700.6 |
| 3 | 46.9 | 146.5 | 82.7 | 431.3 |
| 5 | 42.2 | 112.2 | 93.8 | 159.7 |
| 10 | 63.8 | 83.5 | 96.4 | 159.3 |
| 20 | 80.4 | 159.2 | 130.4 | 66.3 |
| 30 | 89.5 | 89.4 | 104.1 | 73.8 |
| 50 | 93.4 | 107.4 | 120.2 | 95.0 |
| 51 | 132.2 | 128.7 | 129.6 | 287.3 |
| 52 | 40.6 | 107.0 | 113.7 | 198.2 |
| 53 | 35.0 | 83.1 | 75.6 | 123.6 |
| 55 | 44.0 | 99.8 | 58.3 | 124.5 |
| 60 | 50.5 | 76.2 | 60.9 | 99.5 |
| 70 | 71.8 | 70.7 | 70.8 | 57.6 |
| 80 | 51.5 | 96.2 | 115.0 | 103.8 |

Per seed: (a) <= 0.8 x (c) in phase A on 6/10 seeds; (a) <= (b) in phase A on 10/10; (a) <= 0.8 x (c) in phase B on 7/10

Diagnostic after n phase-A episodes (mean over seeds): max |TD error| over remembered state-actions, share of them with |TD error| > 1e-4, mean over visited states of the softmax probability of the best action

| n | method | max abs TD | share abs TD > 1e-4 | mean max pi |
|---:|---|---:|---:|---:|
| 2 | (a) Mattar-Daw gain x need | 0.8730 | 0.426 | 0.532 |
| 2 | (b) prioritized sweeping | 0.0000 | 0.000 | 0.354 |
| 2 | (c) uniform (Dyna-Q) | 0.5744 | 0.125 | 0.360 |
| 5 | (a) Mattar-Daw gain x need | 0.8730 | 0.308 | 0.480 |
| 5 | (b) prioritized sweeping | 0.0000 | 0.000 | 0.341 |
| 5 | (c) uniform (Dyna-Q) | 0.1009 | 0.034 | 0.348 |
| 50 | (a) Mattar-Daw gain x need | 0.7110 | 0.064 | 0.345 |
| 50 | (b) prioritized sweeping | 0.0000 | 0.000 | 0.317 |
| 50 | (c) uniform (Dyna-Q) | 0.0000 | 0.000 | 0.319 |

Wall time per replay decision (seed 163643302, whole sequence, median of 5 runs; machine dependent)

| method | per backup made (us) | per replay slot (us) |
|---|---:|---:|
| (a) Mattar-Daw gain x need | 109.1 | 109.1 |
| (b) prioritized sweeping | 167.4 | 1.9 |

| criterion | measured | target | verdict |
|---|---:|---:|---|
| 1. (a) cum. steps A <= 0.8 x (c) | 4619.2 (ratio 0.740) | <= 4996.7 | met |
| 2. (a) cum. steps A <= (b) | 4619.2 (ratio 0.736) | <= 6278.6 | met |
| 3. (a) cum. steps B <= 0.8 x (c) | 1730.5 (ratio 0.731) | <= 1894.6 | met |
```

## Verdicts

1. (a) cumulative steps in phase A <= 0.8 x (c): **met**. 4619.2 against 6245.9, ratio 0.740 (target 0.8).
   Per seed the ratio is <= 0.8 on only 6 of 10 seeds; the criterion is on the mean and the margin is
   moderate.
2. (a) cumulative steps in phase A <= (b): **met**. 4619.2 against 6278.6 (ratio 0.736); (a) is lower on
   10/10 seeds. The predicted weakness (prioritized sweeping matching or beating (a)) did not occur.
3. (a) cumulative steps in phase B <= 0.8 x (c): **met**. 1730.5 against 2368.2, ratio 0.731; per seed
   7/10.

Wall time per replay decision (first run seed 163643302, whole sequence, median of 5 runs, machine dependent):
(a) about 109 us per backup; (b) about 167 us per backup it made, but it made only 6546 of 429435
possible backups over the 10 seeds (1.5 %), so per replay slot (b) costs about 1.9 us, roughly 57 x less
than (a).

## What limits these numbers

- Measured, in the diagnostic table: prioritized sweeping has the values exactly converged to its model
  (max |TD error| 0.0000) already after 2 episodes, and its queue is empty for most slots. More backups
  could not help it. (a)'s advantage is therefore not faster value propagation. What differs is the
  policy: after 2 episodes (a) leaves 42.6 % of remembered state-actions un-backed-up (max |TD error|
  0.87) and its softmax is much sharper (mean best-action probability 0.532 against 0.354 for (b)).
  Inferred: gain x need backs up the actions whose rise changes the policy and skips the rest, so the
  non-greedy actions keep value 0 and the softmax with inverse temperature 5 (values here are at most 1,
  about 0.25 at the start) becomes greedier. With converged values the softmax is close to uniform far
  from the goal, which caps (b), (c) and (d) at roughly 100 steps per episode. The result is real for this
  agent, but it is largely an interaction between gain-based selection and a soft policy over small
  values, not evidence that (a) picks better backups for learning the values themselves. With a higher
  inverse temperature or greedy action selection the gap would likely shrink (inferred, not measured).
- By episode 50 all methods are near the same per-episode steps (about 93-120, noisy); the cumulative
  differences come mostly from the first 10 episodes of each phase.
- Steps per episode are noisy (softmax exploration); the seed spread (min..max) overlaps between (a) and
  (c). 10 seeds only.
- The dataset has no stochastic transitions; that is the case where the criteria predicted (b) would
  match (a). Phase B is the changed-world case. No dataset items were found mislabelled.
- Timing is Python with numpy on this machine; it measures the implementation, not the method's floor.
