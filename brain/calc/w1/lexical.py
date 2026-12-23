"""Lexical scorers other than BM25. Every function takes a question's term statistics and returns one
score per visible memory: `tf` (terms x memories), `df`, `cf` (per term), `idf` (BM25's), `dl` (memory
lengths), `avgdl`, `n` (memories), `total` (tokens in the store).
"""

import numpy as np


def bm25_part(tf, idf, dl, avgdl, k1=1.2, b=0.5):
    """terms x memories: each term's BM25 contribution (the harness's form)."""
    norm = k1 * (1 - b + b * dl / avgdl) if avgdl else np.full(len(dl), k1)
    return idf[:, None] * tf * (k1 + 1) / (tf + norm)


def bm25_plus(tf, idf, dl, avgdl, k1=1.2, b=0.5, delta=1.0):
    """BM25+ (Lv and Zhai, CIKM 2011): every matched term earns at least idf * delta, so a long memory
    that holds the term never falls below one that lacks it."""
    return np.where(tf > 0, bm25_part(tf, idf, dl, avgdl, k1, b) + idf[:, None] * delta, 0.0).sum(axis=0)


def tf_ldp(tf, df, dl, avgdl, n, b=0.2, delta=1.0):
    """TF_l.d.p x IDF (Rousseau and Vazirgiannis, SIGIR 2013): double-log tf after pivoted length
    normalisation plus delta, times ln((n + 1) / df)."""
    piv = tf / (1 - b + b * dl / avgdl) if avgdl else tf
    g = 1 + np.log(1 + np.log(np.where(tf > 0, piv + delta, 1.0)))
    idf = np.log((n + 1) / np.maximum(df, 1.0))
    return (np.where(tf > 0, g, 0.0) * idf[:, None]).sum(axis=0)


def dph(tf, cf, dl, avgdl, n):
    """DPH (Amati et al., TREC 2007): parameter-free divergence from randomness, hypergeometric model
    with Popper's normalisation. Negative parts are cut to 0."""
    f = np.where(dl > 0, tf / np.maximum(dl, 1.0), 0.0)
    f = np.minimum(f, 1 - 1e-9)
    with np.errstate(divide="ignore", invalid="ignore"):
        norm = (1 - f) ** 2 / (tf + 1)
        v = norm * (tf * np.log2(tf * avgdl / np.maximum(dl, 1.0) * (n / np.maximum(cf, 1.0))[:, None])
                    + 0.5 * np.log2(2 * np.pi * tf * (1 - f)))
    return np.where(tf > 0, np.maximum(np.nan_to_num(v), 0.0), 0.0).sum(axis=0)


def dfree_klim(tf, cf, dl, total):
    """DFReeKLIM (Terrier 5, DFReeKLIM.java; Amati et al., TREC 2011 microblog track): tf times the gain
    of one more occurrence times the divergence of the memory's rate from the store's, base 2. Terms
    rarer in the memory than in the store count 0."""
    with np.errstate(divide="ignore", invalid="ignore"):
        rate = tf / np.maximum(dl, 1.0)
        prior = np.maximum(cf, 1.0)[:, None] / max(total, 1.0)
        post = (tf + 1) / (dl + 1)
        v = tf * np.log2(post / rate) * np.log2(rate / prior)
    return np.where(tf > 0, np.maximum(np.nan_to_num(v), 0.0), 0.0).sum(axis=0)


def dirichlet(tf, cf, dl, total, mu=2500.0):
    """Dirichlet language model as Terrier 5 scores it (DirichletLM.java): over the *matched* terms,
    log2(1 + tf / (mu * cf / total)) + log2(mu / (dl + mu)); negative parts count 0."""
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.log2(1 + tf / (mu * np.maximum(cf, 1.0)[:, None] / max(total, 1.0))) + np.log2(mu / (dl + mu))
    return np.where(tf > 0, np.maximum(v, 0.0), 0.0).sum(axis=0)


def bmx(tf, df, dl, avgdl, n):
    """BMX (Li et al. 2024, arXiv 2408.06643, eq. 2-11): BM25 whose saturation also grows with the mean
    normalised entropy of the question's terms, plus a bonus for the share of the question's terms a
    memory holds, each term weighted by its entropy."""
    p = 1.0 / (1.0 + np.exp(-tf))
    ent = -np.where(tf > 0, p * np.log(p), 0.0).sum(axis=1)
    e = ent / ent.max() if len(ent) and ent.max() > 0 else np.zeros(len(tf))
    alpha = max(min(1.5, avgdl / 100), 0.5)
    beta = 1.0 / np.log(1 + n)
    idf = np.log(1 + (n - df + 0.5) / (df + 0.5))
    share = (tf > 0).sum(axis=0) / max(len(tf), 1)
    mean = e.mean() if len(e) else 0.0
    body = tf * (alpha + 1) / np.maximum(tf + alpha * dl / max(avgdl, 1e-9) + alpha * mean, 1e-9)
    return (idf[:, None] * body).sum(axis=0) + beta * share * (e[:, None] * (tf > 0)).sum(axis=0)
