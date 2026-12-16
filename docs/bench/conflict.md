# calc-conflict: results

Criteria: [criteria.md](criteria.md), section calc-conflict (fixed before the code). Base branch:
`claude/calc-ddm` (its accumulator and 2-gram similarity are reused).
Code: `brain/calc/conflict.py`. Benchmark: `python bench/conflict.py`. Tests: `tests/test_calc_conflict.py`.

## What was measured

- `bench/data/conflict_cases.json`: 24 Korean decision cases, 12 close and 12 clear, each with a stakes
  value 1..10, labelled before the code. c21-c24 were written to fail (close in meaning but one-sided
  in characters, or clear in meaning but balanced in characters). All rules and parameters (conflict
  rule, simulation settings, EVC grid and cost) are in that file and were committed before the code.
- Conflict score: summed 2-gram similarity of the runs to each option, max(0, x), larger scaled to 1,
  product (so it equals min/max). Detected iff >= 0.25.
- Baseline: the human `--conflict` mark only. No mark is given on these cases, so it detects nothing
  and its score is constant (AUC 0.5).
- Criterion 2: 4000 simulated probe/follow pairs, drift 0.05 (hard) or 0.4 (easy) alternating, each
  option given base input 0.5, sigma 1, theta 2; after a detected conflict on the probe, the follow
  trial runs at theta 2 (no adjustment) and at theta 4 (fixed raise 2) on the same seed.
- Criterion 3: EVC raise per case from the analytic diffusion with drift and noise estimated from the
  case's per-run differences, theta0 = 0.3, c = 0.01 per step, grid 0..3 step 0.05.

## Benchmark output (exact)

```
## Cases
24 cases (12 close)

| id | label | stakes | act A | act B | conflict | detected | v | EVC raise |
|---|---|---|---|---|---|---|---|---|
| c01 | close | 8 | 1.129 | 0.760 | 0.673 | True | 0.092 | 1.95 |
| c02 | close | 6 | 0.605 | 0.637 | 0.950 | True | 0.008 | 0.85 |
| c03 | close | 5 | 0.389 | 0.204 | 0.524 | True | 0.046 | 0.60 |
| c04 | close | 4 | 0.226 | 0.302 | 0.748 | True | 0.019 | 0.95 |
| c05 | close | 9 | 0.308 | 0.297 | 0.964 | True | 0.003 | 0.30 |
| c06 | close | 3 | 0.388 | 0.325 | 0.838 | True | 0.016 | 0.75 |
| c07 | close | 2 | 0.712 | 0.523 | 0.735 | True | 0.047 | 1.55 |
| c08 | close | 7 | 0.441 | 0.517 | 0.853 | True | 0.019 | 2.55 |
| c09 | close | 5 | 0.174 | 0.309 | 0.564 | True | 0.034 | 0.80 |
| c10 | close | 1 | 0.404 | 0.183 | 0.454 | True | 0.055 | 0.30 |
| c11 | clear | 3 | 0.327 | 0.000 | 0.000 | False | 0.109 | 0.00 |
| c12 | clear | 1 | 0.171 | 0.000 | 0.000 | False | 0.057 | 0.00 |
| c13 | clear | 10 | 0.527 | 0.141 | 0.267 | True | 0.129 | 0.00 |
| c14 | clear | 4 | 0.473 | 0.000 | 0.000 | False | 0.158 | 0.00 |
| c15 | clear | 2 | 0.487 | 0.000 | 0.000 | False | 0.162 | 0.05 |
| c16 | clear | 3 | 0.503 | 0.000 | 0.000 | False | 0.168 | 0.00 |
| c17 | clear | 9 | 0.545 | 0.000 | 0.000 | False | 0.182 | 0.50 |
| c18 | clear | 1 | 0.510 | 0.000 | 0.000 | False | 0.170 | 0.00 |
| c19 | clear | 8 | 0.426 | 0.000 | 0.000 | False | 0.142 | 0.00 |
| c20 | clear | 6 | 0.453 | 0.000 | 0.000 | False | 0.151 | 0.00 |
| c21 | close | 7 | 0.714 | 0.000 | 0.000 | False | 0.179 | 0.35 |
| c22 | close | 9 | 0.573 | 0.160 | 0.280 | True | 0.103 | 0.10 |
| c23 | clear | 4 | 0.818 | 0.643 | 0.786 | True | 0.058 | 0.00 |
| c24 | clear | 5 | 0.144 | 0.223 | 0.644 | True | 0.026 | 0.20 |

ROC AUC conflict score: 0.872; baseline (human mark only, none given): 0.500
At threshold 0.25: 11/12 close detected, 3/12 clear detected

## Simulated pairs

| drift | pairs | mean probe conflict | detected | follow acc no adj | follow acc adj | steps no adj | steps adj |
|---|---|---|---|---|---|---|---|
| 0.05 | 2000 | 0.343 | 1195 | 0.5498 | 0.6201 | 6.87 | 21.23 |
| 0.4 | 2000 | 0.257 | 927 | 0.8824 | 0.9795 | 5.22 | 10.83 |
| all detected | | | 2122 | 0.6951 | 0.7771 | 6.15 | 16.69 |

## EVC
Spearman rho(stakes, EVC raise), all 24 cases: 0.178
Spearman rho, detected cases only (14): -0.166
Spearman rho, fixed raise: undefined (constant raise; 0 by construction)

## Criteria

| # | criterion | number | verdict |
|---|---|---|---|
| 1 | ROC AUC close vs clear >= 0.8 | 0.872 (baseline 0.500) | met |
| 2 | after detected conflict: accuracy +0.05 vs no adjustment, more steps | 0.7771 - 0.6951 = +0.0820; steps 6.15 -> 16.69 | met |
| 3 | EVC: Spearman rho(stakes, raise) > 0.5 | 0.178 | lower than expected |
```

## Verdicts

1. Detection: **met**, ROC AUC 0.872 (bar 0.8; baseline 0.500). At 0.25: 11/12 close detected,
   3/12 clear detected (c13, c23, c24).
2. Adjustment: **met**, accuracy on follow trials after a detected conflict 0.6951 -> 0.7771 (+0.082,
   bar +0.05), at the cost of steps 6.15 -> 16.69.
3. EVC: **lower than expected**, Spearman rho(stakes, raise) = 0.178 over 24 cases (bar > 0.5);
   -0.166 over the 14 detected cases.

## What limits these numbers

- Criterion 1: in 9 of 12 clear cases the runs share no 2-gram with the losing option, so its
  activation is exactly 0 and the score is 0. The AUC therefore measures mostly whether a case's text
  mentions both options, which is how the cases happened to be written, not a deeper reading of
  hesitation (inferred). Of the 4 cases written to fail, 3 failed as predicted (c21 missed; c23, c24
  false alarms) and c22 was detected anyway because "출시" appears in both options.
- Criterion 2: the score separates difficulty only weakly in simulation. Mean probe conflict was 0.343
  on hard pairs and 0.257 on easy ones, and 927 of 2000 easy probes were flagged against 1195 of 2000
  hard ones. Much of the +0.082 comes from easy pairs (0.882 -> 0.980), where any higher theta helps.
  The raise works; the detector does not target it well. The score also depends on the base input
  (0.5, a design choice fixed in the data file): with a larger base both totals grow and min/max tends
  to 1 for every trial (inferred from the formula, not measured).
- Criterion 3: for one case, the EVC raise does not fall as stakes rise (tested), but across cases the
  estimated difficulty dominates. Near-balanced cases (v about 0, e.g. c05, stakes 9) gain little
  accuracy from a higher theta, so the raise stays small; clear cases (v about 0.15, accuracy already
  near 1) get 0 whatever the stakes. Stakes alone explain little of the raise across these 24 cases.
  The drift and noise are estimated from 3 or 4 runs each, so they are rough.
- The fixed-raise rho is undefined (constant), reported as 0 by construction as the criteria say.
- 24 cases: one case moves the AUC by up to about 0.007 per close/clear pair. No case was found
  mislabelled.
