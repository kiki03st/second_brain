"""Similarity from a table of static word vectors: no network runs, a vector is a table lookup.

`sim` is terms x memories: the best cosine of each query term over the memory's words. `exact` is
terms x memories: the BM25 contribution of each exactly matched term.
"""

import numpy as np


def soft_lexical(exact, sim, idf, weight, floor, tf_one=1.0):
    """BM25 in which a term the memory lacks may be stood in for by its nearest word: the missing term
    earns weight * idf * tf_one * (sim - floor) / (1 - floor) when its best cosine passes `floor`."""
    near = np.clip((sim - floor) / (1.0 - floor), 0.0, 1.0)
    return np.where(exact > 0, exact, weight * idf[:, None] * tf_one * near).sum(axis=0)


def maxsim(sim, idf):
    """Late interaction (ColBERT's MaxSim) over static vectors, each query term weighted by its idf;
    in [0, 1]: the idf-weighted mean of the best cosines."""
    total = idf.sum()
    return (idf[:, None] * np.maximum(sim, 0.0)).sum(axis=0) / total if total > 0 else np.zeros(sim.shape[1])


def sif_weights(freq, total, a=1e-3):
    """a / (a + p(w)) (Arora, Liang and Ma, ICLR 2017)."""
    return a / (a + np.asarray(freq, dtype=float) / max(total, 1.0))


def first_direction(x):
    """The first singular direction of the rows of `x` (the common component SIF removes)."""
    if not len(x):
        return np.zeros(x.shape[1])
    _, _, vt = np.linalg.svd(x, full_matrices=False)
    return vt[0]


def without(x, u):
    """Rows of `x` minus their projection on `u`, scaled to unit length."""
    y = x - np.outer(x @ u, u)
    n = np.linalg.norm(y, axis=1, keepdims=True)
    return np.where(n > 0, y / np.where(n > 0, n, 1.0), 0.0)


def z(scores):
    """Scores in standard deviations from their mean; all 0 when they do not vary."""
    s = np.asarray(scores, dtype=float)
    sd = s.std()
    return (s - s.mean()) / sd if sd > 0 else np.zeros(len(s))
