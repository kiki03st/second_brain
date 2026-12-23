# Sentence vectors: criteria (fixed before any of them is measured)

## Why

Stages 1 to 3 (`docs/bench/w1.md`, `w2.md`, `w3.md`) had to do without the free sentence vectors that turned up in the
searches: their files lie on huggingface.co, which this environment could not reach. It can now. What the harness still
misses most is a question that says the same in other words, and that is what such vectors are made for. In combo2 the
baseline has none of the 17 paraphrase questions right: it finds the right memory for 7 of them and then refuses to answer. This is the missing part of the technique list, measured like the rest.

## Models

All free, all run on the CPU, none is a language model that writes text. Files are checked against the official sha256 and
read as data; no code of a model repository is run (`bench/w_embed.py`).

| name | model | kind | what its card says |
|---|---|---|---|
| bekko | hotchpotch/bekko-static-embedding-v1, MIT | table of 200,000 token vectors, 1024 numbers | MNanoBEIR 43.8, BM25 46.5 there |
| blink | minishlab/blink-multilingual-64M, MIT | table, 250,000 x 256 | best static model on MMTEB |
| amgix | amgix/static-retrieval-multilingual-69m-v1, Apache-2.0 | table, 179,936 x 384 | Korean NanoBEIR 0.30, a neural 97M model 0.49 |
| shimmer | minishlab/shimmer-multilingual, MIT | a token also speaks for its near tokens, scored like BM25 | MIRACL Korean 46.1, BM25 22.0 (with a crude Korean tokenizer) |
| a8m | hotchpotch/bekko-embedding-v1-a8m, MIT | small encoder, 4 layers, 384 numbers | MMTEB retrieval 56.2 |
| a25m | hotchpotch/bekko-embedding-v1-a25m, MIT | small encoder, 384 numbers | MMTEB retrieval 57.5 |

**Were they trained on the test data?** The public pair data behind bekko, blink, a8m and a25m lists 2,452 parts. The Korean
ones are news, translations, and made-up questions about Wikipedia articles; MIRACL is there too. KorQuAD, KLUE and
Ko-RealtimeQA are not. KorQuAD's paragraphs come from Korean Wikipedia, so a model may have met a passage, not its question.
For amgix and the teachers of blink and amgix this is not known.

Not tested: bekko-system-one (English only, no licence, weak generalisation by its own card).

## How they enter

`bench/w_dense.py`, formulas in `brain/calc/w5/vectors.py`. A cosine becomes a share between 0 and 1:
(cosine - mean over the memories the question may see) / (1 - that mean), cut at 0. The memory's cosine is that of its whole
text (`whole`) or the larger one of it and of its best sentence (`near`).

1. **list**: mixed into the lexical score, so a memory without a common word can be found.
2. **trees**: read by the learned re-ranking for each of the 20 best candidates.
3. **gate**: four signs for the refusal model: the cosine of the first memory, the best cosine in the store, the share of the first
   memory, one over its rank by cosine.

Three more ways, looked up before measuring:

| arm | in one line | closest known work |
|---|---|---|
| rest | the part of the question a memory lacks, times how near the memory's *other* words come to exactly these missing words | CLEAR (Gao et al., ECIR 2021) trains an encoder on what BM25 misses. Without training, on token vectors: not found |
| apart | cosines counted from the middle of the ten best candidates, so what all of them share no longer counts (pattern separation) | vector feedback (VPRF, Li et al. 2023; arXiv 2605.11374) adds that middle to the question; here it is taken away. Not found as such |
| talk | a turn is read with half of the turn before and after it | windows around a chunk are common practice; the weight is ours |

## Measured

**Alone, on the baseline** (`STAGE5` in `bench/w_techniques.py`, 15 techniques with 52 settings). Baseline, five selection sets, five
folds, nested choice and verdicts are those of `docs/bench/w1_criteria.md`. The gates hold the base signs too; the gate with base
signs alone had +0.0024.

**On top of the final harness of stage 3** (`bench/w_top.py`): nine groups (each model, the four static ones, the two encoders, all
six) in one to three places, with and without the ideas of our own where a group holds several models. 34 learned
rankings, 76 combinations, the first is the final harness itself. Weight in the list 0.4 for all vectors together, not
tuned. Nested choice `best` and `simple` (the fewest models and places within 0.002) as in stage 3.

**Fresh questions**: KorQuAD articles 841 to 900 (`t5_kq`) and KLUE documents 3601 to 4600 (`t5_kl`), never read before. The
configurations are committed first and the sets are read once.

**LongMemEval** (`docs/bench/w4_criteria.md`): report only, nothing is chosen on it. Static models only: with about 3 million
sentences the encoders would take many hours here.

## Verdicts

- Alone: as in stage 1. *Pass*: the 95% interval of the mean difference lies above 0 and no set loses more than 0.005.
  *Candidate*: at least +0.001 with the same floor. Else *fail*.
- **Vectors earn their place on top of the final harness** if the nested choice passes against the final harness (same rule, floor
  against the final harness) and the fresh questions show a gain with p < 0.05 over both sets together. Earlier rounds showed that
  two refits of the same tree harness differ by up to about 0.005, so a gain below that is called no gain.

## Expected

M5 is the mean accuracy over the five selection sets; the baseline has 0.7182, the final harness 0.7651.

| technique alone | guess |
|---|---|
| vec_bekko, vec_blink, vec_amgix | +0.008, +0.007, +0.005 |
| vec_shimmer | +0.008 |
| vec_a8m, vec_a25m | +0.015, +0.018 |
| talk | +0.006 |
| gate_bekko, gate_blink, gate_amgix, gate_shimmer | +0.006 each, shimmer +0.005 |
| gate_a8m, gate_a25m | +0.010, +0.012 |
| rest, apart | +0.006, +0.006 |

| on top of the final harness | guess |
|---|---|
| best static group | +0.004 |
| best encoder group | +0.010 |
| nested best | +0.010 |
| fresh questions, nested best against the final harness | +0.010 |
| paraphrase questions of combo2 (17), a25m in the list, on the baseline | 4 right instead of 0 |
| LongMemEval, `first`, best static model in the list, on the baseline | +0.03 |

## What had been seen

The mistakes of stages 1 to 3 on the selection sets, all numbers of `w1.md` to `w3.md`, and LongMemEval's result without
vectors. No vector of these models has been compared with a gold label. The readers were checked against the numbers printed in
the model cards (bekko 0.0577, 0.0743, 0.0914, 0.1738 here, 0.0578, 0.0743, 0.0913, 0.1738 there) and against the official
package on 600 texts (largest difference 3e-8 for blink, 0 for amgix, 1.3e-6 of 9.08 for shimmer).
