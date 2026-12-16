# ex-qd: quality-diversity search (MAP-Elites) for decision alternatives

Criteria: `docs/bench/ex_criteria.md`, section "Branch ex-qd" (committed before the code).
Code: `brain/calc/ex_qd.py`. Benchmark: `bench/ex_qd.py`. Data: `bench/data/nk.json` (generator
`bench/data/gen_nk.py`, seed 20261216). Tests: `tests/test_calc_ex_qd.py`.

## What was measured

One NK landscape, N = 20 binary choices, K = 3, cyclic neighbourhood, 20 tables of 16 values drawn
uniformly in [0, 1). Fitness = mean contribution. Behaviour descriptor = (1s in choices 0-9, 1s in
choices 10-19), 121 cells. Each of the three methods gets 20000 fitness evaluations on each of the 10
run seeds stored in the file; coverage, QD-score and max fitness are computed per seed and averaged.
All numbers below are measured. The benchmark is deterministic (two runs gave byte-identical output).

Because 2^20 is small, the benchmark also evaluates every solution once (numpy) to get the true best
fitness per cell. This is a reference only, not part of any criterion.

## Design choices where the criteria left details open

- Every evaluation counts against the 20000 budget, including MAP-Elites' 500 initial solutions and
  every hill-climbing restart point.
- An archive cell is replaced only by a strictly better fitness (ties keep the first solution).
- MAP-Elites picks the parent uniformly over the filled cells (cells sorted, so the choice is
  deterministic for a seed). Mutation: each bit flips with probability 1/20; if none flipped, one bit
  chosen uniformly is flipped.
- Hill climbing proposes one uniformly chosen bit flip, accepts if fitness >= current, counts rejections
  in a row and restarts from a new uniform random solution after 200. Every proposal is offered to the
  archive, accepted or not.
- Each method uses `random.Random(run_seed)` (the same seed number for each method, separate streams).
- Table index: choice i is the most significant bit (recorded in nk.json).
- The data have no text items, so the "Korean where an item is text" rule does not apply.

## Output of `python bench/ex_qd.py`

```
NK landscape N=20 K=3, budget 20000 evaluations per method per seed, 10 seeds
exhaustive reference (all 2^20 solutions): 121 feasible cells, optimal QD-score 80.705, global max 0.7876

per seed: coverage / QD-score / max fitness
       seed |         MAP-Elites         |           random           |         hill-climb        
  724760364 |    1.000  80.653 0.7876    |    0.860  64.619 0.7601    |    0.620  51.161 0.7876   
 1336254826 |    1.000  80.676 0.7876    |    0.893  66.724 0.7503    |    0.628  52.293 0.7876   
 1644344762 |    1.000  80.653 0.7876    |    0.868  65.795 0.7408    |    0.612  51.573 0.7663   
 1323665153 |    1.000  80.641 0.7876    |    0.860  64.813 0.7743    |    0.686  56.561 0.7663   
 1723787809 |    1.000  80.644 0.7876    |    0.860  64.909 0.7435    |    0.603  50.155 0.7876   
 1626248440 |    1.000  80.628 0.7876    |    0.868  64.746 0.7446    |    0.612  51.302 0.7876   
  492172320 |    1.000  80.680 0.7876    |    0.884  65.693 0.7398    |    0.678  55.110 0.7876   
  461176298 |    1.000  80.609 0.7876    |    0.860  64.173 0.7625    |    0.612  50.409 0.7663   
  947706826 |    1.000  80.661 0.7876    |    0.876  65.852 0.7446    |    0.661  53.114 0.7663   
  419966633 |    1.000  80.623 0.7876    |    0.868  64.629 0.7400    |    0.653  53.848 0.7876   

method       coverage  QD-score  max fit  QD/opt  gap to cell opt  hits global max
MAP-Elites      1.000    80.647   0.7876   0.999           0.0005            10/10
random          0.869    65.195   0.7500   0.808           0.0656             0/10
hill-climb      0.636    52.552   0.7791   0.651           0.0299             6/10

QD-score over cells filled by both MAP-Elites and the baseline (mean over seeds):
  vs random    : shared cells  105.2, MAP-Elites  72.039, random  65.195, ratio 1.105
  vs hill-climb: shared cells   77.0, MAP-Elites  54.813, hill-climb  52.552, ratio 1.043

#  criterion                                   measured   target  verdict
1  MAP-Elites QD >= 1.2 x random QD              1.2370   >= 1.2  met
2  MAP-Elites QD >= 1.2 x hill-climb QD          1.5346   >= 1.2  met
3  MAP-Elites max >= hill-climb max - 0.02       0.0085 >= -0.02  met
```

## Verdicts

1. MAP-Elites QD-score / random QD-score = 80.647 / 65.195 = 1.237 (target >= 1.2): **met**, with a
   small margin.
2. MAP-Elites QD-score / hill-climbing QD-score = 80.647 / 52.552 = 1.535 (target >= 1.2): **met**.
3. MAP-Elites max - hill-climbing max = 0.7876 - 0.7791 = +0.0085 (target >= -0.02): **met**. The
   predicted weakness did not appear: MAP-Elites found the global optimum (0.7876, from the exhaustive
   reference) on 10/10 seeds; hill climbing on 6/10 and random search on 0/10.

## What limits these numbers

- Most of the QD advantage is coverage. Restricted to cells both archives filled, MAP-Elites' QD-score is
  only 1.105 x random's and 1.043 x hill climbing's (measured, table above). Random search fills 86.9%
  of cells and cannot reliably reach the corners; hill climbing fills 63.6% because it gathers near the
  local optima it climbs. Criterion 1 passes because of the cells the baselines leave empty, as the
  criteria predicted.
- The landscape is easy for this budget. 20000 evaluations are about 1.9% of the 2^20 solutions, the
  descriptor splits them into only 121 cells, and K = 3 is a low ruggedness. MAP-Elites' archive is
  within 0.0005 of the true per-cell optimum on average (QD/opt 0.999). On a larger or more rugged
  space (larger N or K, finer grid) the gaps could be different; that is not measured here (inferred).
- One landscape only (one table draw); the 10 seeds vary the search, not the problem. The spread of
  results across landscapes is not measured.
- The hill-climbing baseline's single best depends on the restart patience (200, fixed by the criteria);
  a different patience was not tried.
- No timing criterion; the benchmark takes about 7 s on this machine (machine-dependent, single run,
  not a median, not a claim).
