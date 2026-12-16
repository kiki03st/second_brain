"""Repair variant of `brain.calc.hs_entity.entity_rank`: expand from the top hit only.

Motivation (dev, multihop): the 2nd and 3rd BM25 seeds are often weak matches whose entities
crowd the expansion, so the episode linked to the real bridge ranks 2nd or 3rd in the arm.
Only the constant changes (n_seeds 3 -> 1); the expansion and ranking are the original's.
"""

from brain.calc import hs_entity

N_SEEDS = 1


def entity_rank(bm25_scores, ents, index, ids, n_seeds=N_SEEDS):
    return hs_entity.entity_rank(bm25_scores, ents, index, ids, n_seeds)
