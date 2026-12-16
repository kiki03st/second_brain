# calc-ex-conformal: conformal alarm thresholds for monitoring

Criteria: `docs/bench/ex_criteria.md` (branch ex-conformal). Run: `python bench/ex_conformal.py`.

## What was measured

- Technique (`brain/calc/ex_conformal.py`): split-conformal p-values over a no-change calibration
  set. p_t = (1 + #{calibration scores >= score_t}) / (1 + n_cal); alarm when p_t <= 0.0005, then
  20 steps without alarms (the base's refractory rule).
- Score functions, both from the base implementation (`brain/calc/nx_bocpd.py`) with its constants:
  (s1) |rate(last 30) - rate(previous 100)|, (s2) BOCPD P(r_t < 10), hazard 1/200, max run 500.
- Calibration scores: every score of the same function over all 40 calibration streams after that
  score's warm-up. Warm-ups (design, taken from the base): s1 has no value for the first 129 steps
  (needs 130 steps of history), so n_cal = 40 x 871 = 34840; s2 has none for t < 10 (the base's
  BOCPD warm-up), n_cal = 40 x 990 = 39600. Test steps inside a warm-up get no p-value and no alarm.
- Design: scores are rounded to 12 decimals on both sides before comparison so that two-window
  differences equal in exact arithmetic tie (a/30 - b/100 can differ in the last bit).
- Scoring exactly as the base (`nx_bocpd.score`): an alarm at a detects a change at c if
  c <= a <= c + 50; the first such alarm gives the delay; alarms in no window are false; further
  alarms inside a detected window are "repeat alarms", counted apart.
- Baselines: the base's fixed rules (two-window |diff| >= 0.2; BOCPD P(r<10) > 0.5), rerun here on
  the same data; their numbers equal the base's result file (`docs/bench/nx_bocpd.md`).
- Data: test set `bench/data/streams.json` (base, unchanged: 100 streams x 1000 steps, 20 without a
  change, 159 changes, 82 jumps >= 0.3). Calibration set `bench/data/calib_streams.json` from
  `bench/data/gen_calib_streams.py`, seed 20261218 (the base generator's is 20261217): 40 streams x
  1000 steps, no change, base rates uniform in [0.05, 0.5]. Both committed with the criteria before
  any code.
- Base-rate terciles: the 100 test streams sorted by their initial base rate and cut into 33/33/34
  (design: for streams with changes the rate later moves away from the base rate).

## Output (exact)

```
test: streams=100 steps=100000 no-change streams=20 changes=159 seed=20261217
calibration: streams=40 (no change) seed=20261218; n_cal s1=34840, s2=39600
conformal: p=(1+#{cal>=score})/(1+n_cal), alarm p<=0.0005, refractory=20; detection window=50
equivalent fixed threshold s1: score >= 0.313333333333 (base rule: |diff|>=0.2)
equivalent fixed threshold s2: score >= 0.620299685871 (base rule: P(r<10)>0.5)

| magnitude | n | conformal s1 rate | conformal s1 mean delay | conformal s2 rate | conformal s2 mean delay | base two-window rate | base two-window mean delay | base BOCPD rate | base BOCPD mean delay |
|---|---|---|---|---|---|---|---|---|---|
| 0.1 | 43 | 0.023 (1) | 4.0 | 0.023 (1) | 37.0 | 0.302 (13) | 28.8 | 0.023 (1) | 37.0 |
| 0.2 | 34 | 0.324 (11) | 23.5 | 0.118 (4) | 8.2 | 0.706 (24) | 19.5 | 0.118 (4) | 7.8 |
| 0.3 | 40 | 0.625 (25) | 30.6 | 0.200 (8) | 10.4 | 0.950 (38) | 20.2 | 0.300 (12) | 8.8 |
| 0.5 | 42 | 1.000 (42) | 18.9 | 0.381 (16) | 5.8 | 1.000 (42) | 11.4 | 0.524 (22) | 6.5 |
| >=0.3 | 82 | 0.817 (67) | 23.3 | 0.293 (24) | 7.3 | 0.976 (80) | 15.6 | 0.415 (34) | 7.3 |
| all | 159 | 0.497 (79) | 23.1 | 0.182 (29) | 8.5 | 0.736 (117) | 17.9 | 0.245 (39) | 8.1 |

| method | alarms | false | false per 1000 steps | false in no-change streams (per 1000 steps there) | repeat alarms inside a detection window |
|---|---|---|---|---|---|
| conformal s1 | 207 | 77 | 0.770 | 3 (0.150) | 51 |
| conformal s2 | 55 | 24 | 0.240 | 7 (0.350) | 2 |
| base two-window | 736 | 522 | 5.220 | 78 (3.900) | 97 |
| base BOCPD | 91 | 50 | 0.500 | 12 (0.600) | 2 |

False alarms by base-rate tercile (all test streams; no-change streams in brackets)
| tercile | base rate range | streams (no-change) | conformal s1 false (no-change) | conformal s2 false (no-change) | base two-window false (no-change) | base BOCPD false (no-change) |
|---|---|---|---|---|---|---|
| 1 | 0.050-0.208 | 33 (9) | 22 (0) | 10 (4) | 131 (11) | 24 (8) |
| 2 | 0.213-0.353 | 33 (5) | 26 (0) | 11 (2) | 170 (20) | 17 (2) |
| 3 | 0.354-0.498 | 34 (6) | 29 (3) | 3 (1) | 221 (47) | 9 (2) |

| method | false alarms 51-130 steps after a true change | elsewhere |
|---|---|---|
| conformal s1 | 62 | 15 |
| conformal s2 | 2 | 22 |
| base two-window | 190 | 332 |
| base BOCPD | 7 | 43 |

in-sample check: conformal s1 alarms on the calibration streams themselves: 5 (0.125 per 1000 steps)
in-sample check: conformal s2 alarms on the calibration streams themselves: 11 (0.275 per 1000 steps)

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | conformal s1 detection rate, jumps >= 0.3, >= 0.9 | 0.817 (67/82) | lower than expected |
| 2 | conformal s1 false alarms per 1000 steps (all) <= 0.5 | 0.770 (77/100000) | lower than expected |
| 3 | conformal s1 false alarms per 1000 steps (no-change streams) <= 1.0 | 0.150 (3/20000) | met |
| 4 | conformal s2 detection rate, jumps >= 0.3, >= 0.9 | 0.293 (24/82) | lower than expected |
| (2 for s2) | conformal s2 false alarms per 1000 steps (all) <= 0.5 | 0.240 (24/100000) | met |
| (3 for s2) | conformal s2 false alarms per 1000 steps (no-change) <= 1.0 | 0.350 (7/20000) | met |
| info | mean delay, jumps >= 0.3 detected: conformal s1 / s2 | 23.3 / 7.3 | - |
```

## Verdicts

1. Conformal s1 detection rate for jumps >= 0.3 >= 0.9: **lower than expected**, 0.817 (67 of 82).
   The calibrated threshold is stricter than the base's (equivalent fixed threshold |diff| >= 0.313
   against 0.2), so it detects fewer than the base two-window rule (0.976): all 42 jumps of 0.5,
   but only 25 of 40 jumps of 0.3.
2. Conformal s1 false alarms per 1000 steps (all test streams) <= 0.5: **lower than expected**,
   0.770 (77 in 100000 steps); the base rule has 5.220, so the cut is about 6.8x, but not below the
   bound. 62 of the 77 fall 51-130 steps after a true change: the 30-vs-100 window still spans the
   change after the 50-step detection window has closed. These are not noise alarms but late
   repeats of a real change that the scoring counts as false.
3. Conformal s1 false alarms per 1000 steps in the 20 no-change streams <= 1.0: **met**, 0.150
   (3 in 20000 steps), below the nominal 0.5 per 1000.
4. Conformal s2 detection rate for jumps >= 0.3 >= 0.9: **lower than expected**, 0.293 (24 of 82),
   below even the base BOCPD rule (0.415). Calibration does not loosen BOCPD's rule, it tightens
   it: on no-change streams P(r<10) exceeds 0.5 often enough that the alpha = 0.0005 quantile is
   0.620. The base found the miss lies in the statistic (the posterior dates a Bernoulli change
   more than 10 steps back before it is sure), and a recalibrated threshold on the same statistic
   cannot fix that.

Reported for s2 as well: false alarms per 1000 steps (all) 0.240 (24) - would meet criterion 2's
bound; in no-change streams 0.350 (7) - would meet criterion 3's bound. Mean delay for detected
jumps >= 0.3: s1 23.3 steps (base two-window 15.6), s2 7.3 (base BOCPD 7.3).

Predicted weakness: "criteria 1 and 2 may not both hold" - here neither holds for s1. "False alarms
may concentrate in high-base-rate streams": for s1 the false alarms over all streams rise mildly
with the base-rate tercile (22 / 26 / 29), and all 3 no-change false alarms are in the top
tercile; for s2 the trend is the other way (10 / 11 / 3, and 4 of 7 no-change ones in the bottom
tercile). With 3 and 7 events this is weak evidence either way (inferred). Validity on no-change
streams held for both scores (0.150 and 0.350 per 1000 against the nominal 0.5) despite the
autocorrelation; the in-sample check on the calibration streams (0.125 and 0.275) is also below
nominal, which is expected because the refractory period swallows the correlated runs of low p.

## What limits the numbers

- The nominal 0.5 per 1000 is a per-step guarantee under exchangeability; alarms with a 20-step
  refractory period and autocorrelated scores are not per-step events, so the measured rate is not
  a test of the guarantee itself (inferred).
- Criterion 2's false alarms are mostly an artefact of the scoring window (50 steps) being shorter
  than the s1 window (130 steps); with a 130-step window s1 would have 15 false alarms in 100000
  steps (0.150; measured from the "elsewhere" column, but that is not the criterion's scoring).
- The calibration set is small for alpha = 0.0005: an alarm needs at most 16 (s1) or 18 (s2)
  calibration scores at or above the test score, so the threshold rests on the top ~17 of 35-40
  thousand correlated values, effectively from a handful of streams (inferred).
- One synthetic generator per set, one seed each; 82 jumps >= 0.3 give a binomial standard error
  of about 0.04 on 0.817 and 0.05 on 0.293 (inferred).
