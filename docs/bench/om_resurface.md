# calc-om-resurface: nocturne_memory stale-item review and version chains

## What was measured

`brain/calc/om_resurface.py` re-implements two nocturne_memory mechanisms from the description in
`docs/bench/om_criteria.md` (no code copied, nothing installed, no LLM):

- Resurfacing. Priority p (0..20, missing = 2), threshold T(p) = 3 if p == 0 else int(3.5 * 2**p)
  runs (design: days -> runs). An item is stale when runs since its last access >= T(p). Each run one
  session draws R = 5 stale items without replacement, weight w = max(stale_runs, 0.5) * 0.5**p,
  where stale_runs = (runs since last access) - T(p), i.e. 0 on the run the item turns stale
  (interpretation: the criteria do not say whether stale_runs counts from the last access or from the
  threshold; the 0.5 floor only makes sense for the latter). A drawn item's last access becomes now.
- Versioning. Edit deprecates the active version with migrated_to = the new id; rollback reactivates
  the target (migrated_to cleared) and deprecates the current version with migrated_to = target;
  delete removes a deprecated version and relinks every migrated_to that pointed at it to the deleted
  version's own migrated_to. Deleting the active version is refused.

Baseline (`simulate_uniform`): each run, 5 items drawn uniformly without replacement from all 300,
from `random.Random` with the same seed as the technique.

Data: `bench/data/items.json`, from `bench/data/gen_items.py` (seed 20261216), committed before the
code in c35dd6c. 300 items, 50 at each priority 0..5, initial last access uniform in -60..0; 200 runs,
one session per run, no other accesses; simulation seed 20261217. Versioning script: 12 keys created,
then 120 operations (71 edit, 27 rollback, 22 delete), 132 steps with an expected active version after
each, kept by plain bookkeeping in the generator.

How the criterion-1 numbers are counted:
- technique: for every priority 0-1 item, each stale spell runs from the run it became stale (not
  before run 1) to the run it was reviewed. Spells still open at run 200 are shown separately and,
  in the "incl. open" number, counted at their observed length (a lower bound). The verdict uses the
  larger of the two means.
- baseline: gaps between consecutive reviews of the same priority 0-1 item under the uniform draw.

## Output of `python bench/om_resurface.py`

```
dataset: 300 items, 200 runs, R = 5, sim seed 20261217, 132 versioning steps

| priority | T(p) | items | tech reviews | tech covered | tech wait (closed) | open spells | tech wait (incl. open) | tech gap | base reviews | base covered | base gap |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 50 | 398 | 50 | 20.41 | 42 | 19.93 | 24.89 | 173 | 48 | 40.97 |
| 1 | 7 | 50 | 245 | 50 | 29.69 | 39 | 29.08 | 38.58 | 161 | 48 | 36.06 |
| 2 | 14 | 50 | 177 | 50 | 37.70 | 36 | 35.25 | 54.52 | 142 | 49 | 37.80 |
| 3 | 28 | 50 | 102 | 50 | 53.75 | 36 | 50.09 | 79.38 | 163 | 50 | 42.78 |
| 4 | 56 | 50 | 56 | 48 | 73.86 | 33 | 67.33 | 120.75 | 184 | 50 | 36.26 |
| 5 | 112 | 50 | 22 | 22 | 72.05 | 28 | 95.08 | nan | 177 | 50 | 35.63 |

| measure | value |
|---|---|
| p0-1 stale-to-review wait, closed spells only | 23.94 |
| p0-1 stale-to-review wait, open spells counted to run 200 | 23.52 |
| baseline p0-1 mean runs between reviews | 38.64 |
| 0.5 x baseline | 19.32 |
| coverage, technique | 0.900 |
| coverage, uniform baseline | 0.983 |
| versioning: active correct | 132/132 = 1.000 |
| versioning: every key has exactly one active | 132/132 |
| versioning: every version's chain ends at its key's active | 132/132 |
| versioning: operations refused | 0 |

| criterion | number | verdict |
|---|---|---|
| 1. p0-1 wait <= 0.5 x baseline gap | 23.52 (closed 23.94) vs 19.32 | lower than expected |
| 2. coverage >= 0.9 | 0.900 | met |
| 3. versioning active correct = 1.0 | 1.000 | met |

seed sweep (not a criterion; same items, sim seeds seed+1 .. seed+10):

| sim seed | p0-1 wait (incl. open) | 0.5 x baseline gap | coverage |
|---|---|---|---|
| 20261218 | 22.91 | 19.06 | 0.877 |
| 20261219 | 22.84 | 19.64 | 0.903 |
| 20261220 | 23.15 | 18.68 | 0.880 |
| 20261221 | 23.42 | 20.24 | 0.893 |
| 20261222 | 23.04 | 19.89 | 0.897 |
| 20261223 | 22.96 | 19.66 | 0.893 |
| 20261224 | 22.92 | 18.94 | 0.897 |
| 20261225 | 23.02 | 20.20 | 0.903 |
| 20261226 | 23.01 | 19.84 | 0.887 |
| 20261227 | 22.73 | 19.40 | 0.893 |
```

## Verdicts

| criterion | number | verdict |
|---|---|---|
| 1. p0-1 mean runs stale -> reviewed <= 0.5 x baseline mean runs between reviews | 23.52 incl. open spells (23.94 closed only) vs 0.5 x 38.64 = 19.32 | lower than expected |
| 2. coverage >= 0.9 of items reviewed at least once in 200 runs | 0.900 (270/300) | met, on the boundary |
| 3. versioning: active version correct after every operation | 132/132 = 1.000 | met |

## What limits these numbers

- Criterion 1 compares two different quantities, as the criteria define it: the technique's wait
  from turning stale to review, against the baseline's interval between reviews. The technique's own
  interval between reviews of p0-1 items is longer (24.89 for p0, 38.58 for p1), because it adds T(p)
  to the wait.
- The capacity is far below demand: 50 p0 items with T = 3 alone would need about 17 reviews per run;
  R = 5 serves all 300 items. Nearly every p0-1 item is stale all the time, so waits are set by the
  queue, not by T(p). The priority weighting does work in the expected direction (p0 reviewed 398
  times, p5 22 times), but not enough to halve the wait.
- The baseline gap is truncated by the 200-run window: a uniform draw of 5 from 300 has an expected
  gap of 60 runs (inferred), but gaps longer than the window cannot be observed, so the measured mean
  is 38.64. Against the untruncated 60 the technique's 23.52 would be under 30 (inferred, not the
  fixed criterion). The verdict uses the measured number as the criteria require.
- Coverage is exactly 0.900 on the dataset's simulation seed. Over the next 10 seeds (seed sweep
  above, not a criterion) it is 0.877 to 0.903, at or above 0.9 in 2 of 10. The "met" is therefore
  not robust; the predicted weakness is real: only 22 of 50 priority-5 items (T = 112, weight
  1/32) were ever reviewed, while the uniform baseline covers 0.983. Criterion 1 is lower than
  expected on all 10 seeds (22.73 to 23.42 vs 18.68 to 20.24).
- Versioning is checked only on operations that are valid by construction (deletes name inactive
  versions, rollbacks name existing ones). Refusals of invalid operations are covered by tests, not by
  the benchmark. Beyond the criterion, after every step each key has exactly one active version and
  every version's migrated_to chain ends at its key's active version (132/132 both).
- No item text is used; the Korean strings in the data are labels only.
- Nothing is wired into `brain/run.py`, the CLI or the role files.
