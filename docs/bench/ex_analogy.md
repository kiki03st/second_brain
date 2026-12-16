# ex-analogy: structure-mapping analogy vs surface matching

Criteria: `docs/bench/ex_criteria.md`, section "Branch ex-analogy" (committed before the code).
Code: `brain/calc/ex_analogy.py` (pure functions, standard library only), benchmark
`bench/ex_analogy.py`, tests `tests/test_calc_ex_analogy.py`. Nothing is wired into the model.

## What was measured

- Data: `bench/data/analogy.json`, written by hand in Korean, 44 cases. 10 R pairs (35 gold entity
  pairs), 4 Y pairs (13 gold entity pairs, synonym relation names), 10 retrieval probes with 6
  candidates each.
- Correspondence accuracy: gold entity pairs reproduced / all gold pairs, pooled over the pairs.
- Retrieval top-1: per probe, credit 1/k if the gold candidate is among the k candidates tied at the
  top score, else 0; mean over the probes.
- All numbers below are measured. Runtime was not a criterion and is not reported. The output is
  deterministic (two runs compared byte for byte).

## Design choices (the criteria leave these open)

1. Fact format: `fact id -> [predicate, args...]`; an argument naming a fact id of the same case is
   a fact reference, anything else is an entity.
2. Local matches need an identical predicate and equal arity; a fact argument must face a fact
   argument that itself matches (parallel connectivity); entity arguments give entity matches.
3. Attributes (one-argument facts on entities) are matched like any fact (`match_attributes=True`).
   This is stricter for SME than its classic analogy rules, because a shared attribute such as
   액체이다 pulls toward the surface mapping. The classic rule (attributes matched only inside a
   higher-order match) is reported as a variant, not used for verdicts.
4. Scores: self score 0.5 per fact match, trickle-down 0.8 of a parent's score to each child,
   clipped at 1.0; entity matches start at 0. Trickle runs over all valid matches. The structural
   evaluation score is the sum over the distinct matches in the merged mapping.
5. Kernels: consistent fact matches without a consistent parent, with all descendants; greedy merge
   from the highest kernel score. Ties are broken by the root match's names, which is arbitrary. Because
   the dataset was written with base and target facts in parallel order, this name order can
   favour the gold mapping, so the verdict uses a tie-aware number: one greedy merge per kernel tied
   for the top score, hits averaged (expected value if the first kernel were chosen at random among
   the tied ones; later ties are not expanded).
6. Baseline correspondence: similarity = shared attribute predicates + character-bigram Jaccard of
   the names; greedy one-to-one over pairs with similarity > 0 ("strict"). Because that leaves
   entities with no surface evidence unmapped, the verdict compares against the more generous
   "random-fill" number: the expected hits if the unmapped entities were paired uniformly at random
   (a gold pair with both sides free counts 1 / max(free base, free target)).
7. Baseline retrieval: shared entity names + shared attribute predicates between probe and candidate.
8. Retrieval probes are the R targets; the analogous candidate is the matching R base; the three
   unrelated candidates are other R bases (R(k+3), R(k+5), R(k+7), wrapping); the two surface
   candidates per probe are written by hand. SME retrieval uses the candidate as base and the probe
   as target, with the deterministic `sme` score.

## Benchmark output (`python bench/ex_analogy.py`)

```
# ex-analogy benchmark (structure-mapping vs surface matching)

dataset: 10 R pairs, 4 Y pairs, 10 retrieval probes x 6 candidates, 44 cases
SME constants: self score 0.5, trickle-down 0.8, clamp 1.0

## R pairs: entity correspondence (gold pairs reproduced)

| pair | gold | SME | SME tie-aware | top-tied kernels | surface strict | surface random-fill | SME score |
|---|---|---|---|---|---|---|---|
| R1 | 2 | 2 | 2.00 | 1 | 0 | 1.00 | 6.30 |
| R2 | 4 | 4 | 4.00 | 1 | 0 | 0.67 | 7.82 |
| R3 | 4 | 4 | 4.00 | 1 | 3 | 4.00 | 9.02 |
| R4 | 4 | 4 | 4.00 | 2 | 1 | 2.00 | 7.54 |
| R5 | 4 | 4 | 4.00 | 1 | 0 | 1.00 | 8.60 |
| R6 | 3 | 3 | 3.00 | 1 | 1 | 2.00 | 7.30 |
| R7 | 3 | 3 | 2.00 | 8 | 1 | 2.00 | 5.50 |
| R8 | 3 | 3 | 3.00 | 2 | 1 | 1.00 | 7.80 |
| R9 | 4 | 4 | 4.00 | 1 | 0 | 1.00 | 6.70 |
| R10 | 4 | 4 | 4.00 | 1 | 0 | 0.67 | 6.70 |
| all | 35 | 1.000 | 0.971 | | 0.200 | 0.438 | |

## Y pairs: entity correspondence (gold pairs reproduced)

| pair | gold | SME | SME tie-aware | top-tied kernels | surface strict | surface random-fill | SME score |
|---|---|---|---|---|---|---|---|
| Y1 | 2 | 0 | 0.00 | 1 | 0 | 1.00 | 0.00 |
| Y2 | 4 | 0 | 0.00 | 1 | 0 | 0.67 | 0.90 |
| Y3 | 4 | 0 | 0.78 | 9 | 3 | 4.00 | 2.70 |
| Y4 | 3 | 0 | 0.00 | 1 | 0 | 1.00 | 0.00 |
| all | 13 | 0.000 | 0.060 | | 0.231 | 0.513 | |

## Retrieval: top-1 (credit 1/k when the gold is among k tied at the top)

| probe | gold | SME top | SME credit | surface top | surface credit |
|---|---|---|---|---|---|
| Q1 | R1.base | R1.base | 1.00 | S1a | 0.00 |
| Q2 | R2.base | R2.base | 1.00 | S2b | 0.00 |
| Q3 | R3.base | R3.base | 1.00 | S3a | 0.00 |
| Q4 | R4.base | R4.base | 1.00 | S4b | 0.00 |
| Q5 | R5.base | R5.base | 1.00 | S5b | 0.00 |
| Q6 | R6.base | R6.base | 1.00 | S6b | 0.00 |
| Q7 | R7.base | R7.base | 1.00 | S7b | 0.00 |
| Q8 | R8.base | R8.base | 1.00 | S8b | 0.00 |
| Q9 | R9.base | R9.base | 1.00 | S9a | 0.00 |
| Q10 | R10.base | R10.base | 1.00 | S10b | 0.00 |
| all | | | 1.000 | | 0.000 |

Retrieval scores per candidate (SME score / surface score):

- Q1: S1a 1.80/4, R4.base 0.00/0, R1.base 6.30/0, S1b 0.90/2, R6.base 0.00/0, R8.base 0.00/0
- Q2: R5.base 0.00/0, S2a 2.70/5, R7.base 0.00/0, S2b 1.80/5, R2.base 7.82/1, R9.base 0.00/0
- Q3: R3.base 9.02/1, R6.base 0.00/0, S3a 2.70/5, R8.base 0.00/0, S3b 1.80/3, R10.base 0.00/0
- Q4: S4a 1.80/3, R7.base 0.00/0, R9.base 0.00/0, S4b 0.90/3, R1.base 0.00/0, R4.base 7.54/1
- Q5: S5a 1.80/4, R5.base 8.60/1, R8.base 0.00/0, R10.base 0.00/0, S5b 2.70/4, R2.base 0.00/0
- Q6: R9.base 1.80/1, S6a 0.90/2, R1.base 0.00/0, R6.base 7.30/1, R3.base 1.80/1, S6b 1.80/3
- Q7: S7a 1.80/4, R10.base 2.20/1, R7.base 5.50/1, R2.base 0.00/0, S7b 1.80/4, R4.base 0.00/0
- Q8: R8.base 7.80/1, S8a 0.90/3, R1.base 0.00/0, S8b 1.80/4, R3.base 0.00/0, R5.base 0.00/0
- Q9: R2.base 0.00/0, S9a 2.70/4, R4.base 0.00/0, R6.base 0.00/0, R9.base 6.70/0, S9b 0.90/2
- Q10: S10a 2.70/4, R3.base 2.70/1, R5.base 2.70/1, S10b 2.70/4, R7.base 1.30/0, R10.base 6.70/0

## Variant (report only): SME analogy rules, attributes matched only inside higher-order facts

R correspondence 1.000, Y correspondence 0.000, retrieval top-1 1.000

## Criteria

| # | criterion | measured | verdict |
|---|---|---|---|
| 1 | R: SME accuracy >= 0.8 and >= baseline + 0.3 | SME 0.971 tie-aware (1.000 name-order ties); baseline 0.438 (random-fill), 0.200 (strict) | met |
| 2 | retrieval: SME top-1 >= 0.7 and >= baseline + 0.3 | SME 1.000; baseline 0.000 | met |
| 3 | Y: report only (predicted low) | SME 0.060; baseline 0.513 (random-fill), 0.231 (strict) | reported |
```

## Verdicts

1. R pairs: **met**. SME 0.971 tie-aware (1.000 with name-order tie-breaking), baseline 0.438
   random-fill (0.200 strict). Margin over the baseline +0.533.
2. Retrieval: **met**. SME top-1 1.000, baseline 0.000. Margin +1.000.
3. Y pairs: reported. SME 0.000 deterministic, 0.060 tie-aware; the baseline does better here
   (0.513 random-fill, 0.231 strict). As predicted: with no identical relation names SME has only
   attribute matches left (Y2, Y3) or nothing at all (Y1, Y4).

## What limits these numbers

- Small, hand-written dataset by the same author as the code, though the data was committed first.
  Each R pair has 2 to 4 entities, so one error moves the accuracy by about 0.03.
- By the task's construction, every R target and every analogous retrieval candidate uses exactly
  the base's relation names. That is the condition SME needs, so criteria 1 and 2 test SME where its
  key assumption holds; Y shows what happens when it does not. Real memories written by different
  people would mostly look like Y unless relation names are normalised first (inferred).
- The surface retrieval baseline scores 0 partly by construction: the surface candidates were
  written to share names and attributes with the probe, and the analogue by definition shares no
  entity names. The 1.000 / 0.000 gap measures the dataset design as much as the methods.
- R7 (symmetric parents) is an exact tie: 8 kernels share the top score; half lead to the gold
  mapping, half swap the parents (1 of 3 gold pairs). The deterministic run gets 3/3 only because
  of name-order tie-breaking; the tie-aware 2.00 is the honest value. R4 and R8 also have tied top
  kernels, but every one of them leads to the full gold mapping.
- The baseline's strict 3/4 on R3 (and Y3) comes from name-order tie-breaking among three entities
  that all share 사람이다; it happens to align with gold. This favours the baseline.
- Retrieval scores are raw (not normalised by case size), so a larger candidate gains score; in this
  data the analogue had the top score in every probe with a margin of at least 3.3 (Q7: 5.50 vs
  2.20; Q10: 6.70 vs 2.70).
- No dataset item was found to be mislabelled.
