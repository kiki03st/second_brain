# nx-bandit: non-stationary Thompson sampling for decisions

Criteria: `docs/bench/nx_criteria.md`, branch nx-bandit (fixed before the code).
Code: `brain/calc/nx_bandit.py`. Benchmark: `python bench/nx_bandit.py`.
Data: `bench/data/bandits.json`, written by `bench/data/make_bandits.py` (seed 20261216).

## What was measured

Mean dynamic regret, sum over steps of (best arm's mean at that step - chosen arm's
mean), averaged over 20 seeds per scenario. K = 5 Bernoulli arms, T = 5000 steps.

- S stationary: means drawn once, uniform in [0, 1].
- A abrupt: all means re-drawn uniform in [0, 1] every 1000 steps (5 segments).
- D drift: mean_k(t) = 0.5 + 0.4 sin(2 pi t / 2500 + phase_k), phases evenly spaced
  plus a per-seed offset.

Dataset size: 3 scenarios x 20 instances x 5000 steps = 300,000 decisions per method,
5 methods. Rewards use common random numbers (K uniforms per step from the instance's
reward_seed, the same for every method); each method's own draws come from the
instance's policy_seed.

Methods: discounted TS (gamma 0.99, all counts decayed each step, prior Beta(1,1));
sliding-window TS (window 300, prior Beta(1,1)). Baselines: stationary TS (Beta(1,1)),
epsilon-greedy 0.1 with sample averages (start 0, random tie-break), greedy on an
exponential recency-weighted average with alpha 0.1 (start 0, random tie-break).

## Output (exact)

```
# nx-bandit benchmark (K=5, T=5000, 20 seeds per scenario)

Mean dynamic regret over seeds (standard deviation across seeds in brackets)

| method | S stationary | A abrupt | D drift |
|---|---|---|---|
| discounted TS (gamma=0.99) | 254.2 (88.9) | 305.0 (49.8) | 312.4 (20.5) |
| sliding-window TS (w=300) | 147.2 (57.2) | 237.0 (49.4) | 248.4 (33.3) |
| stationary TS | 26.5 (17.9) | 698.5 (281.9) | 1074.8 (116.5) |
| epsilon-greedy (0.1) | 194.6 (68.6) | 994.3 (388.2) | 1439.9 (174.3) |
| EWA greedy (alpha=0.1) | 1008.7 (1046.6) | 1506.4 (510.8) | 1871.0 (0.4) |

| criterion | number | verdict |
|---|---|---|
| 1. A: discounted TS (gamma=0.99) <= 0.7 x stationary TS | ratio 0.437 | met |
| 1. A: sliding-window TS (w=300) <= 0.7 x stationary TS | ratio 0.339 | met |
| 2. D: discounted TS (gamma=0.99) <= epsilon-greedy | 312.4 vs 1439.9 (ratio 0.217) | met |
| 2. D: sliding-window TS (w=300) <= epsilon-greedy | 248.4 vs 1439.9 (ratio 0.173) | met |
| 3. S: discounted TS (gamma=0.99) <= 2.0 x stationary TS | ratio 9.599 | lower than expected |
| 3. S: sliding-window TS (w=300) <= 2.0 x stationary TS | ratio 5.558 | lower than expected |

Per-seed wins (method regret < baseline regret, same seed):
- A: discounted TS (gamma=0.99) vs stationary TS: 18/20
- A: sliding-window TS (w=300) vs stationary TS: 19/20
- D: discounted TS (gamma=0.99) vs epsilon-greedy (0.1): 20/20
- D: sliding-window TS (w=300) vs epsilon-greedy (0.1): 20/20
- S: discounted TS (gamma=0.99) vs stationary TS: 0/20
- S: sliding-window TS (w=300) vs stationary TS: 0/20
```

## Verdicts

1. Scenario A, regret <= 0.7 x stationary TS: **met** for both. Discounted TS 0.437,
   sliding-window TS 0.339 of stationary TS's regret (18/20 and 19/20 seeds better).
2. Scenario D, regret <= epsilon-greedy: **met** for both. Discounted TS 312.4 and
   sliding-window TS 248.4 against 1439.9 (20/20 seeds better each).
3. Scenario S, regret <= 2.0 x stationary TS: **lower than expected** for both.
   Discounted TS 9.6x, sliding-window TS 5.6x stationary TS's regret (0/20 seeds better).
   This is the predicted weakness: with gamma 0.99 the effective memory is about 100
   pulls in total and a window holds 300, so the posteriors never narrow and the methods
   keep exploring arms that stationary TS has long since ruled out. Discounted TS in S
   (254.2) is also worse than epsilon-greedy (194.6).

## What limits these numbers

- Only one gamma (0.99) and one window (300), as fixed by the criteria; no other values
  were tried, so this says nothing about whether a larger gamma or window would pass
  criterion 3 while keeping 1 and 2 (inferred: a longer memory would trade A/D regret
  for S regret).
- The scenario shapes beyond the criteria's wording (uniform [0, 1] means, segment
  re-draws of all arms at once, amplitude 0.4 and period 2500 for the drift) are design.
  A and D change fast relative to the methods' memory; slower or smaller changes would
  shrink the gain in 1 and 2 (inferred).
- The EWA-greedy baseline starts all values at 0 and never explores, so it usually locks
  onto the first arm that pays once: in D its regret is almost the same on every seed
  (std 0.4), and spot checks of 5 D seeds show it pulled one arm the whole run in 4 of
  them. It is a weak baseline here, as specified; no criterion uses it.
- 20 seeds; standard deviations across seeds are in the table. In A the stationary-TS
  regret varies widely (std 281.9), so the A ratios rest on 18-19 of 20 per-seed wins
  rather than on the means alone.
- Nothing is wired into `brain/run.py`, the CLI or the role files.
