# ex-causal: causal Bayesian networks for decisions — result

Criteria: `docs/bench/ex_criteria.md`, section "Branch ex-causal" (fixed before the code; first commit).
Code: `brain/calc/ex_causal.py`. Benchmark: `python bench/ex_causal.py`. Tests: `tests/test_calc_ex_causal.py`.

## What was measured

Four structural causal models over binary variables (`bench/data/causal.json`, generator
`bench/data/gen_causal.py`, seed 20261216), each with n = 5000 observational samples. The true effect
ATE = P(실수=1|do(수면=1)) - P(실수=1|do(수면=0)) is computed exactly from the CPTs (the benchmark re-checks
it by enumeration). For each case the method takes the true DAG (latent U marked), finds a back-door set,
else a front-door set, else reports "not identifiable" with no number, and estimates the ATE from the
samples by the adjustment formula. The baseline is the naive P(Y=1|X=1) - P(Y=1|X=0) from the same
samples. Case A is repeated on a DAG learned from its samples by PC (chi-square, significance 0.01).
Errors are |estimate - exact ATE|. The SE columns are bootstrap standard deviations (200 resamples,
seed 7); they show how much of an error is sampling noise. No timing is reported (none was asked).

## Output (exact)

```
ex-causal: n = 5000 samples per case; ATE exact from the CPTs; SE = bootstrap (200 resamples, seed 7)

| case | graph | identification | set | ATE | method | method err | method SE | naive | naive err | naive SE |
|---|---|---|---|---|---|---|---|---|---|---|
| A | true | backdoor | {스트레스} | +0.1086 | +0.1047 | 0.0039 | 0.0153 | -0.0242 | 0.1328 | 0.0142 |
| B | true | not identifiable | - | +0.3949 | - | - | - | +0.4136 | 0.0187 | 0.0146 |
| C | true | frontdoor | {피로} | +0.0086 | +0.0089 | 0.0003 | 0.0018 | -0.0375 | 0.0461 | 0.0144 |
| D | true | backdoor | {} | +0.0335 | +0.0383 | 0.0048 | 0.0149 | +0.0383 | 0.0048 | 0.0149 |
| A | PC-learned | backdoor | {} | +0.1086 | -0.0242 | 0.1328 | 0.0142 | -0.0242 | 0.1328 | 0.0142 |

PC on case A (chi-square, significance 0.01, variant orig):
  skeleton:          [('수면', '스트레스'), ('수면', '카페인'), ('수면', '피로'), ('스트레스', '실수'), ('실수', '피로')]
  PDAG directed:     [('수면', '피로'), ('카페인', '수면')]
  PDAG undirected:   []
  DAG used:          [('수면', '피로'), ('카페인', '수면')]
  vs true DAG (5 edges): correct 2, reversed 0, missing 3, extra 0
  missing: [('스트레스', '수면'), ('스트레스', '실수'), ('피로', '실수')]

| criterion | number | verdict |
|---|---|---|
| 1. A true DAG: err <= 0.03 and <= naive err / 2 | err 0.0039, naive err / 2 0.0664 | met |
| 2. C: err <= 0.04 | err 0.0003 | met |
| 3. B: reports not identifiable | reported: not identifiable | met |
| 4. D: method and naive err <= 0.03 | method 0.0048, naive 0.0048 | met |
| 5. A PC-learned DAG: err <= 0.05 | err 0.1328 | lower than expected |
```

## Verdicts

1. **A, true DAG — met.** Error 0.0039 (back door {스트레스}); naive error 0.1328, so the bound is
   min(0.03, 0.0664) = 0.03. The confounding in A is strong in the "wrong" direction: the naive
   difference (-0.024) has the opposite sign of the true effect (+0.109).
2. **C, front door — met.** Error 0.0003 (front door {피로}). Limit: the drawn CPTs give a true ATE of
   only +0.0086 (the 피로 -> 실수 step is weak), so the front-door estimate is near 0 with a small SE
   (0.0018); the case does test that the method removes the hidden-confounder bias (naive error 0.0461,
   which would fail the 0.04 bound) but not that it recovers a large effect.
3. **B, hidden confounder — met.** pgmpy finds no back-door set (U is latent) and no front-door set;
   the method returns "not identifiable" and no number. Note that in this draw the naive estimate
   happens to be close (error 0.0187) because U's confounding is weak (exact naive - ATE = +0.0049);
   the refusal is correct from the graph regardless of that.
4. **D, control — met.** The empty set is a valid back-door set, so the method's estimate equals the
   naive one (error 0.0048 for both), as it should.
5. **A, PC-learned DAG — lower than expected.** Error 0.1328 (> 0.05). PC's skeleton is exactly the
   true one (5/5 adjacencies), but the orientation step loses three of the five edges, leaving 실수
   with no edges; the learned graph then says there is no back-door path, so the estimate is the naive
   difference. Cause (measured): 수면 and 실수 are marginally almost independent in the samples
   (chi-square p = 0.11, exact naive difference -0.023) because the confounding through 스트레스
   nearly cancels the causal path — an unfaithful-looking distribution at n = 5000. PC takes the empty
   set as their separating set, so both 스트레스 (수면 - 스트레스 - 실수) and 피로 (수면 - 피로 - 실수)
   become colliders; this conflicts with 스트레스 -> 수면 <- 카페인, and pgmpy's `orient_colliders`
   removes both directions of a conflicting edge, so 스트레스-수면, 스트레스-실수 and 피로-실수 vanish.
   This is the predicted weakness, sharpened by the dataset rule itself: requiring the confounder to
   move the naive estimate by >= 0.08 (here by 0.13, past zero) is exactly what makes X and Y look
   independent.

## Design choices (where the criteria left details open)

- Library: `pgmpy` 1.1.2 installed from PyPI without torch (torch is only an optional extra). It is
  used for identification (`CausalInference.is_valid_backdoor_adjustment_set`,
  `get_all_backdoor_adjustment_sets`, `get_all_frontdoor_adjustment_sets`; the last two are
  deprecated in pgmpy and print a FutureWarning, which the module silences) and for PC. The adjustment
  formulas, naive baseline and bootstrap are numpy.
- Order: the empty back-door set is checked first; otherwise the smallest valid back-door set, then the
  smallest valid front-door set (ties by sorted names). In case A a front-door set {피로} also exists;
  the back door is used because the criteria order is back door first.
- Empty cells: a stratum z with no X=x sample (back door) or an (m, x') cell with no sample (front door)
  is dropped and the remaining weights renormalised. No cell was empty in this benchmark.
- PC: pgmpy `PC.estimate(variant="orig", ci_test="chi_square", significance_level=0.01)`, then
  `PDAG.to_dag()` for one consistent DAG (here the PDAG had no undirected edges, so the extension is
  the PDAG). The learned graph goes through exactly the same identification and estimation as the
  true one; nothing special-cases an outcome left without edges. pgmpy's conflict handling (drop both
  directions) was used as shipped; no alternative orientation rule was tried, to avoid tuning after
  seeing the result.
- Dataset: CPT entries uniform in [0.1, 0.9]; case A needed 4 draws (seeds 20261216..20261219,
  exact naive-minus-ATE -0.050, +0.007, +0.062, -0.132; recorded in the file). The "change by >= 0.08"
  rule was checked on the exact population quantities, not on the samples. "Not the complete ID
  algorithm": a graph identifiable only by full do-calculus would be reported not identifiable; none of
  the four cases is of that kind.

## What limits the numbers

- One draw of CPTs and one sample of 5000 per case. Errors of 0.004 / 0.005 in A and D are within one
  bootstrap SE (~0.015); criteria 1 and 4 have margins of about 1.7 and 1.7 SE respectively, so another
  sample could land closer to the bounds. Criterion 2's margin is large only because C's effect is tiny.
- Criterion 5's failure depends on this particular CPT draw (near-cancellation) and on pgmpy's conflict
  rule; it shows that PC + adjustment is fragile when confounding masks the dependence, not that PC
  fails on case-A-shaped graphs in general (inferred; not measured over other draws).
- Dataset items: no item was found mislabelled.
