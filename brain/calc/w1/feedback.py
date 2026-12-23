"""Pseudo-relevance feedback: words of the first results join the question."""

import numpy as np


def rm3(tf_top, dl_top, score_top, query, terms=10, original=0.5):
    """RM3 (Abdul-Jaleel et al., TREC 2004): {term: weight}. P(w | R) is the sum over the first
    memories of tf / dl times the memory's share of the score; the strongest `terms` words are kept,
    normalised and mixed with the question's own distribution, `original` on the question.
    `tf_top`: one {term: count} per memory; `query`: the question's terms."""
    total = sum(score_top)
    rel = {}
    for tf, dl, s in zip(tf_top, dl_top, score_top):
        for t, f in tf.items():
            rel[t] = rel.get(t, 0.0) + f / dl * s / total
    top = sorted(rel.items(), key=lambda x: (-x[1], x[0]))[:terms]
    mass = sum(v for _, v in top)
    out = {t: (1 - original) * v / mass for t, v in top} if mass > 0 else {}
    q = list(dict.fromkeys(query))
    for t in q:
        out[t] = out.get(t, 0.0) + original / len(q)
    return out


def entropy_weight(tf):
    """Per term, 1 - normalised entropy of its spread over the memories (terms x memories): 1 for a term
    in one memory, near 0 for one spread evenly over all."""
    tot = tf.sum(axis=1, keepdims=True)
    p = np.divide(tf, tot, out=np.zeros_like(tf), where=tot > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = -np.where(p > 0, p * np.log(p), 0.0).sum(axis=1)
    n = tf.shape[1]
    return 1.0 - h / np.log(n) if n > 1 else np.ones(len(tf))
