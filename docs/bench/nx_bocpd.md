# calc-nx-bocpd: Bayesian online change-point detection against a two-window rate test

Criteria: `docs/bench/nx_criteria.md` (branch nx-bocpd). Run: `python bench/nx_bocpd.py`.

## What was measured

- Technique (`brain/calc/nx_bocpd.py`): BOCPD as in Adams & MacKay 2007, Beta(1,1)-Bernoulli
  predictive, constant hazard 1/200. The paper's recursion: the predictive of x_t is evaluated under
  each r_{t-1}; growth to r_{t-1}+1 with weight 1-H; change to r_t = 0 with weight H over all
  r_{t-1}; r_t = 0 keeps the prior statistics; P(r_0 = 0) = 1. Run lengths above 500 are dropped and
  the posterior renormalised (truncation at 500; design). Alarm when P(r_t < 10) > 0.5, then 20
  steps without alarms. No alarm is raised for t < 10, where the run length is below 10 by
  construction (warm-up; design: without it every stream would get one alarm at step 0).
- Baseline (same module): failure rate of the last 30 steps against the 100 before them, alarm
  when |diff| >= 0.2, refractory 20. It checks from the first step that has 130 steps of history.
- Scoring: an alarm at step a detects a change at c if c <= a <= c + 50; the delay is a - c of the
  first such alarm. Alarms in no change's window are false. Further alarms inside an already
  detected window are counted separately ("repeat alarms") and are neither detections nor false.
  Criterion 3 compares each method's mean delay over the jumps >= 0.3 it detected itself; the
  delay over the jumps both detected is printed as well.
- Dataset: `bench/data/streams.json`, made by `bench/data/gen_streams.py` (seed 20261217), committed
  with the criteria before any code. 100 streams x 1000 steps = 100000 steps; 20 streams without a
  change, 80 with 1-3 changes (159 changes: magnitude 0.1: 43, 0.2: 34, 0.3: 40, 0.5: 42; 82 jumps
  >= 0.3, 59 up and 23 down). Changes lie in [150, 950], >= 100 apart; base rates in [0.05, 0.5];
  new rates kept in [0.01, 0.99] (design choices of the generator, stated in its docstring).

## Output (exact)

```
streams=100 steps=100000 no-change streams=20 changes=159 seed=20261217
BOCPD: Beta(1,1)-Bernoulli, hazard=1/200, max_run=500, alarm P(r<10)>0.5, refractory=20
two-window: last 30 vs previous 100, |diff|>=0.2, refractory=20; detection window=50

| magnitude | n | BOCPD detected | BOCPD rate | BOCPD mean delay | two-window detected | two-window rate | two-window mean delay |
|---|---|---|---|---|---|---|---|
| 0.1 | 43 | 1 | 0.023 | 37.0 | 13 | 0.302 | 28.8 |
| 0.2 | 34 | 4 | 0.118 | 7.8 | 24 | 0.706 | 19.5 |
| 0.3 | 40 | 12 | 0.300 | 8.8 | 38 | 0.950 | 20.2 |
| 0.5 | 42 | 22 | 0.524 | 6.5 | 42 | 1.000 | 11.4 |
| >=0.3 | 82 | 34 | 0.415 | 7.3 | 80 | 0.976 | 15.6 |
| all | 159 | 39 | 0.245 | 8.1 | 117 | 0.736 | 17.9 |

| method | alarms | false | false per 1000 steps | false in no-change streams (per 1000 steps there) | repeat alarms inside a detection window |
|---|---|---|---|---|---|
| BOCPD | 91 | 50 | 0.500 | 12 (0.600) | 2 |
| two-window | 736 | 522 | 5.220 | 78 (3.900) | 97 |

jumps >=0.3 detected by both: 33; mean delay BOCPD 7.5, two-window 12.9; median delay (own detections) BOCPD 6.5, two-window 14.5
BOCPD misses of jumps >=0.3: 48; of these, at step c+50 the posterior put > 0.5 on a run that began within the last 60 steps: 41

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | BOCPD detection rate, jumps >= 0.3, >= 0.9 | 0.415 (34/82) | lower than expected |
| 2 | BOCPD false alarms per 1000 steps <= 0.5 | 0.500 (50/100000 steps) | met |
| 3 | BOCPD mean delay, jumps >= 0.3 detected, <= baseline's | 7.3 vs 15.6 | met |
```

## Verdicts

1. Detection rate for jumps >= 0.3 >= 0.9: **lower than expected**, 0.415 (34 of 82). The baseline
   detects 0.976 (80 of 82). By magnitude BOCPD detects 0.300 of the 0.3 jumps and 0.524 of the 0.5
   jumps.
2. False alarms per 1000 steps <= 0.5: **met**, 0.500 (50 false alarms in 100000 steps), exactly at
   the bound: one more false alarm would have failed it. In the 20 no-change streams alone the rate
   is 0.600. The baseline has 5.220.
3. Mean delay for detected jumps >= 0.3 <= baseline's: **met**, 7.3 against 15.6 steps (on the 33
   jumps both detected: 7.5 against 12.9). This compares delays over very different detected sets
   (34 against 80); BOCPD's set is the easy jumps it caught at all.

Predicted weakness ("jumps of 0.1 mostly missed by both"): confirmed for BOCPD (1 of 43); the
baseline catches 13 of 43 (0.302), so "mostly missed" holds for both.

## What limits the numbers

- The miss is in the alarm rule, not in the posterior (measured, printed above): of the 48 jumps
  >= 0.3 BOCPD did not alarm on, 41 had, at step c + 50, more than half the posterior mass on a run
  that began within the last 60 steps. A Bernoulli stream gives little evidence per step, so by the
  time the posterior is sure of a change it already dates it more than 10 steps back, and
  P(r < 10) never passes 0.5. An alarm rule on the posterior's change in MAP run length, or on
  P(r < k) with a larger k, would likely detect more (inferred; not measured, and the constants are
  fixed by the criteria).
- The low false-alarm rate comes with the low detection rate: the same rule that rarely fires on
  noise rarely fires on real jumps.
- The baseline's false-alarm rate is inflated by its window: after a real jump its 30-vs-100
  difference stays above 0.2 for up to ~100 steps, and with refractory 20 it fires again after the
  50-step detection window; those alarms count as false (97 repeat alarms inside windows as well).
- One synthetic generator, one seed, 159 changes (82 jumps >= 0.3): a detection rate of 0.415 has
  a binomial standard error of about 0.05 (inferred).
