# Why the RRSI harness collapses on KLUE-MRC

This is diagnosis only. The harness is not changed.

Each number is labelled **[M]** (measured by `bench/rrsi_ood_diag.py`, with results in `runs/rrsi/ood_diag/`) or **[I]** (inferred from measured numbers).

## Answer

The accepted edit that breaks KLUE is **r3A, ce7feee: the graph second hop** (`graph.py`, ported from r2B-E2). Accuracy on the 1000-document sample falls from 0.6221 at r2 to 0.3553 at r3 [M]. On the full set it falls from 0.5936 to 0.3462 [M]. Turning the hop off is the one ablation that brings accuracy back [M].

The mechanism:

1. KLUE gold paragraphs are long news and wiki text, so they hold many proper nouns (Kiwi NNP). When the top paragraph (the "bridge") holds a rare NNP (df ≤ 3) that the query does not name, and some paragraph with no query term at all holds the same NNP, the hop puts that other paragraph first at the bridge's score. The bridge moves to second place.
2. On the full set this fires on **3208 of 5841 queries** (r7) [M]. That covers 2185 of the 4008 answerable queries [M].
3. The hop target is **never** gold: 0 of 2185 [M]. In **1726 of 2185** the displaced bridge was gold, so gold sat at rank 2 [M]. This is why R@3 stays high (0.8865) while MRR falls (0.876 → 0.633) [M].
4. hit@1 on answerable queries falls from 0.827 (r2) to 0.383 (r3) and 0.368 (r7) [M]. Answering is now right only about 37% of the time, while abstaining is right on every no-answer query (31.4% of queries). So the accuracy-maximising threshold abstains on almost everything [I]. The calibration does this correctly: the fitted params are the dev optimum of their own grid in every round [M]. A plain top-score threshold reaches no more than the fit (r7 full: plain 928/2919 vs fitted 936/2919 on dev) [M].
5. The calibration grid, coverage gate, attribution factor and Q_DISCOUNT are **not** the cause. Turning each off changes nothing, or less than 0.004, on r3 and r7 [M]. On KLUE no ranking is ever "other author" (0 dev queries), so the attribution factor never applies [M].

There is a second, smaller loss: **r6B, 41a0f83: the coord factor** (cov^0.5). With the hop off, r7 scores 0.5986 on the sample and 0.5554 on the full set. With hop and coord both off, it scores 0.6169 on the sample (equal to r3–r5 with the hop off) and 0.5867 on the full set [M]. The coord factor lowers hit@1 (0.8159 → 0.7984 full) and rescales top scores. The fitted threshold drops to 0.64, and no-answer accuracy drops from 0.215 to 0.061 (full) [M]. With the hop on, coord_off changes r6 and r7 only slightly (0.3432 → 0.3553 sample), because the hop already dominates [M].

Even with both off, the full set stays about 0.007 below r2 (0.5867 vs 0.5936) [M]. The remaining r3–r7 edits account for that [I]. One example is the Korean stop-morphemes, which have a small effect: −0.009 to +0.004 on the sample, depending on the round [M].

Why the evolve sets did not catch this [I]: on combo2 the hop recovered multihop queries (+0.028 evolve S at r3, from runs/rrsi/history.jsonl). LoCoMo's English names are tagged SL, not NNP, so the hop never fires there. KLUE is the first Korean store of many unrelated proper-noun-heavy documents, and every KLUE gold is single-hop.

## Per-round sweep: 1000-document sample (1151 queries, dev 571) [M]

All queries are scored (dev and test) as `--set ood` does. Identity roots are used throughout. hit@1 is the share of answerable queries whose top group holds gold. "dev" is dev acc@1 under the fitted params. "plain" is dev acc@1 of the best plain top-score threshold.

| round | commit | acc@1 | lexical | paraphrase | noanswer | R@3 | MRR | hit@1 | fitted params | dev | plain | hop fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H_0 | 44eb003 | 0.6125 (705) | 0.882 | 0.880 | 0.063 | 0.9560 | 0.9268 | 0.8926 | threshold 0.4478 | 0.6305 | 0.6305 | - |
| r0 | cc1b132 | 0.6229 (717) | 0.846 | 0.839 | 0.172 | 0.9547 | 0.9262 | 0.8926 | threshold 0.9751 | 0.6322 | 0.6322 | - |
| r1 | 3cd68a1 | 0.6229 (717) | 0.844 | 0.843 | 0.172 | 0.9534 | 0.9261 | 0.8926 | gate 0, thr 0.9751, thr_w 0.9751 | 0.6305 | 0.6305 | - |
| r2 | 31759a0 | 0.6221 (716) | 0.844 | 0.839 | 0.172 | 0.9534 | 0.9261 | 0.8926 | attr 1.0, gate 0, thr 0.9751, thr_w 0.9751 | 0.6305 | 0.6305 | - |
| **r3** | **ce7feee** | **0.3553 (409)** | 0.053 | 0.064 | 0.966 | 0.9431 | 0.6747 | 0.4049 | attr 1.0, gate 0, thr 1.0000, thr_w 1.0000 | 0.3555 | 0.3555 | 672 |
| r4 | cdfd485 | 0.3553 (409) | 0.053 | 0.064 | 0.966 | 0.9431 | 0.6747 | 0.4049 | same as r3 | 0.3555 | 0.3555 | 672 |
| r5 | 1f9cca8 | 0.3553 (409) | 0.053 | 0.064 | 0.966 | 0.9431 | 0.6747 | 0.4049 | same as r3 | 0.3555 | 0.3555 | 672 |
| r6 | 41a0f83 | 0.3432 (395) | 0.093 | 0.161 | 0.802 | 0.9444 | 0.6707 | 0.4023 | attr 1.0, gate 0, thr 0.9215, thr_w 0.9710 | 0.3415 | 0.3415 | 674 |
| r7 | d716534 | 0.3432 (395) | 0.093 | 0.161 | 0.802 | 0.9444 | 0.6707 | 0.4023 | same as r6 | 0.3415 | 0.3415 | 674 |

## Full set: 5841 queries, dev 2919 [M]

| run | acc@1 | lexical | paraphrase | noanswer | R@3 | MRR | hit@1 | fitted params | dev | plain | hop fired |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H_0 44eb003 (no dedup) | 0.5934 (3466) | 0.754 | 0.803 | 0.200 | 0.9147 | 0.8764 | 0.8278 | threshold 0.4967 | 0.5975 | 0.5975 | - |
| r2 31759a0 (before drop) | 0.5936 (3467) | 0.752 | 0.801 | 0.205 | 0.9144 | 0.8759 | 0.8271 | attr 1.0, gate 0, thr 0.9935, thr_w 0.9962 | 0.5982 | 0.5982 | - |
| **r3 ce7feee (drop)** | **0.3462 (2022)** | 0.240 | 0.260 | 0.562 | 0.9017 | 0.6458 | 0.3830 | attr 1.0, gate 0, thr 0.9999, thr_w 0.9962 | 0.3426 | 0.3419 | 3108 |
| r7 d716534 (final) | 0.3256 (1902) | 0.103 | 0.199 | 0.730 | 0.8865 | 0.6329 | 0.3678 | attr 1.0, gate 0.6, thr 0.9141, thr_w -inf | 0.3207 | 0.3179 | 3208 |
| r7, hop off | 0.5554 (3244) | 0.746 | 0.836 | 0.061 | 0.9039 | 0.8575 | 0.7984 | attr 1.0, gate 0.4, thr 0.6442, thr_w 0.7819 | 0.5618 | 0.5605 | 0 |
| r7, hop and coord off | 0.5867 (3427) | 0.737 | 0.787 | 0.215 | 0.9144 | 0.8701 | 0.8159 | attr 1.0, gate 0, thr 0.9942, thr_w 0.9962 | 0.5923 | 0.5923 | 0 |

The r7 row reproduces the recorded OOD result exactly (1902/5841, R@3 0.8865, params attr 1.0 / gate 0.6 / thr 0.914) [M]. H_0 without dedup scores 0.5934, which matches baseline B's 0.594 in docs/bench/klue_full.tsv [M].

Where gold sits when the hop fired (answerable queries only) [M]:

| run | fired | answerable | gold = hop | gold = bridge (rank 2) | gold lower or absent |
|---|---|---|---|---|---|
| r3 full | 3108 | 2123 | 0 | 1735 | 388 |
| r7 full | 3208 | 2185 | 0 | 1726 | 459 |
| r3 sample | 672 | 428 | 0 | 372 | 56 |
| r7 sample | 674 | 427 | 0 | 362 | 65 |

## One ablation per candidate, on the sample [M]

| round | ablation | acc@1 | lexical | paraphrase | noanswer | hit@1 | MRR | dev |
|---|---|---|---|---|---|---|---|---|
| r3 | none | 0.3553 | 0.053 | 0.064 | 0.966 | 0.4049 | 0.6747 | 0.3555 |
| r3 | **hop_off** | **0.6169** | 0.833 | 0.836 | 0.172 | 0.8862 | 0.9226 | 0.6305 |
| r3 | qdisc_off (Q_DISCOUNT 0) | 0.3553 | 0.053 | 0.064 | 0.966 | 0.4049 | 0.6747 | 0.3555 |
| r3 | attr_off (ATTR_WEIGHT 1, grid (1.0,)) | 0.3553 | 0.053 | 0.064 | 0.966 | 0.4049 | 0.6747 | 0.3555 |
| r3 | gate_off (COVERAGE_GRID (0.0,)) | 0.3553 | 0.053 | 0.064 | 0.966 | 0.4049 | 0.6747 | 0.3555 |
| r3 | kstop_off (no Korean stop-morphemes) | 0.3588 | 0.063 | 0.080 | 0.950 | 0.4127 | 0.6787 | 0.3555 |
| r3 | recency_off | 0.3553 | 0.053 | 0.064 | 0.966 | 0.4075 | 0.6766 | 0.3555 |
| r7 | none | 0.3432 | 0.093 | 0.161 | 0.802 | 0.4023 | 0.6707 | 0.3415 |
| r7 | **hop_off** | **0.5986** | 0.831 | 0.866 | 0.095 | 0.8706 | 0.9138 | 0.6112 |
| r7 | coord_off (COORD_POWER 0) | 0.3553 | 0.053 | 0.064 | 0.966 | 0.4036 | 0.6740 | 0.3555 |
| r7 | qdisc_off | 0.3432 | 0.093 | 0.161 | 0.802 | 0.4023 | 0.6707 | 0.3415 |
| r7 | attr_off | 0.3432 | 0.093 | 0.161 | 0.802 | 0.4023 | 0.6707 | 0.3415 |
| r7 | gate_off | 0.3432 | 0.093 | 0.161 | 0.802 | 0.4023 | 0.6707 | 0.3415 |
| r7 | kstop_off | 0.3345 | 0.046 | 0.077 | 0.899 | 0.4101 | 0.6747 | 0.3433 |
| r7 | recency_off | 0.3440 | 0.095 | 0.161 | 0.802 | 0.4049 | 0.6726 | 0.3415 |
| r7 | hop_off+coord_off | 0.6169 | 0.833 | 0.836 | 0.172 | 0.8849 | 0.9220 | 0.6305 |

The ablations for every round are in runs/rrsi/ood_diag/sample.json.

Calibration check [M]: in every run, the fitted params reach the best dev hits over all (attribution, gate) cells of the commit's own grid (`grid_best_dev_hits == dev_hits`). In no run is the fit far below a plain top-score threshold: the largest gap is +8 dev queries in favour of the fit (r7 full). On r7 full, every gate from 0 to 0.6 gives 935–936 dev hits, so the 0.6 gate is a one-query tie-break, not a mechanism.

## Method

- Each incumbent's `brain/calc/harness/` is extracted with `git archive` into a temporary directory. It is loaded through `bench.rrsi_eval.load_harness` and searched with `bench.rrsi_eval.search_store`, against this checkout's technique modules, which are unchanged since 44eb003.
- Dedup patch, the only source edit: in `pipeline.py` the line `"root": dedup_roots(texts, analyser),` becomes `"root": list(range(len(texts))),` (identity roots). d716534 has no dedup and is used as is. The script aborts if the line is not found exactly once where dedup exists.
- Ablations are set on the loaded modules (for example `pipeline.second_hop = lambda *a: []`, `pipeline.COORD_POWER = 0`). Each run is a fresh process.
- Calibration uses dev queries only, and all queries are scored, as in `--set ood`. The sample is meta.json `sample` (1000 documents, seed 7). The runs are deterministic: the sweep was run twice with identical hits for every (round, ablation).

Reproduce (at most 2 processes; the sample sweep takes about 40 min with `--jobs 1` and each full run about 25–30 min):

    python -m bench.rrsi_ood_diag --data sample \
      --ablations base,hop_off,coord_off,qdisc_off,attr_off,gate_off,kstop_off,recency_off,hop_off+coord_off \
      --jobs 2 --json runs/rrsi/ood_diag/sample.json
    python -m bench.rrsi_ood_diag --data full --commits H_0,r2,r3 --ablations base --jobs 1 --json full_a.json
    python -m bench.rrsi_ood_diag --data full --commits r7 --ablations base,hop_off --jobs 1 --json full_b.json
    python -m bench.rrsi_ood_diag --data full --commits r7 --ablations hop_off+coord_off --jobs 1 --json full_c.json

runs/rrsi/ood_diag/full.json merges the three full runs.
