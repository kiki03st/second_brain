# r2 analyst digest (incumbent r1/A, evolve)

Probe: a single-CPU re-run of the incumbent's search. It reproduces every rank (220, 319) [measured].

## Failure modes

**1. The coverage gate turns away LoCoMo hits (decision): 83 lost.**
- Gate 0.6 rejects 551/987 [measured]:
  - 148 noanswer (correct);
  - 320 answerable with a wrong top 1 (no loss);
  - 83 with a correct top 1: single 55, temporal 14, multihop 10, open 4.
- 15 of the 83 have top ≥ 0.9.
- Of the 436 that pass, 75 are noanswer queries that get answered.
- A combined rule barely helps [measured]. `calibrate` already chooses threshold −inf. Alternatives score:
  - finer cov-only: 324
  - top·cov: 306
  - cov + 0.5·margin: 321
- Coverage does not separate the classes. Median coverage is 0.72 for hits, 0.48 for noanswer and 0.48 for answerable misses [measured].

**2. The wrong speaker is the strongest unused signal (rescoring, decision).**
- 970/987 LoCoMo queries name a speaker [measured].
- When the top turn's speaker is not the named person:
  - answerable: 211/764 such queries, only 8 of them hits;
  - noanswer: 119/223, including 49 of the 75 answered.
- Coverage misses this, because the name also appears as the addressee ("Hi Maria").

**3. Question turns win (rescoring).** The top turn is a question in 301 of 764 answerable queries; 59 of those are hits [measured].

**4. Ranking misses (new_arm, tokenizer, graph).**
- LoCoMo answerable ranks [measured]:
  - rank 1: 254
  - rank 2: 100
  - rank 3: 40
  - rank >3: 370
- combo2 has 60 misses, only 13 of them at rank 2–3 [measured]:
  - multihop 17, combined 14, recent 11, paraphrase 11, update 5, temporal 2.
  - The causes are vocabulary gaps and missing second hops [inferred].

**5. The temporal arm is dead on LoCoMo.** 0/987 queries get a window [measured].

**6. combo2 decision.**
- 15 hits abstain, all with coverage ≤ 0.56 and top ≤ 0.82: 11 plain, 4 window [measured].
- 5 noanswer queries are answered, all plain [measured].

## Combining r1B

Port the question discount (0.5, exact terms). On the incumbent it leaves combo2 at 220 and raises LoCoMo 319→334 and hit@1 254→286 [measured].

B's combo2 loss came from soft matching plus its single pooled threshold of 0.94, which muted windowed queries [inferred]. B scored temporal 1/17 and noanswer 32/45, where A scores 14/17 and 40/45 [measured].

Re-try soft matching only under the per-stratum thresholds [inferred; not probed].

## Probed variants

combo2 stays at 220 in every row [measured].

| ranking | LoCoMo, incumbent decision | LoCoMo, decision cov × (spk ok ? 1 : 0.5) |
|---|---|---|
| incumbent | 319 | 378 (S 0.558) |
| Q: question discount | 334 | 402 |
| S: other speaker ×0.8 | 346 | 389 |
| QS: both | 350 (S 0.544, R@3 0.554) | 402 (S 0.570) |

The QS oracle is 525 [measured].

## Hypotheses

1. **Agent attribution (rescoring, decision).**
   - A memory whose author header ("X: …") is not the person the query names is weak evidence: down-weight it, and discount coverage by it.
   - It is a no-op without headers (combo2 unchanged).
   - Frame it as attribution, not as a LoCoMo rule.
2. **Question-only evidence discount (rescoring).** Port B's E2 unchanged.
3. **Decide on joint weak signals (decision).** Combine coverage × attribution × question-ness, keeping gate × threshold per stratum. Re-tuning coverage alone is worth ≤ +5 [measured].
4. **English dates to windows (temporal).** Parse "first weekend of August 2023" into the existing window path [inferred].
5. **Soft matching for unmatched Hangul terms only, under stratum thresholds (new_arm)** [inferred].
6. **Second-hop expansion (graph, untried)** [inferred].
