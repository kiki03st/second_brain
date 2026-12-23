"""From the vectors of a question and of the memories it may see to shares of evidence between 0 and 1."""

import numpy as np


def unit(x):
    """Rows scaled to length 1; a row of zeros stays."""
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    return x / np.where(n > 0, n, 1.0)


def pooled(table, ids):
    """One row per text: the mean of its tokens' vectors, zeros for a text without tokens. `ids`: token numbers
    per text."""
    out = np.zeros((len(ids), table.shape[1]), dtype=np.float32)
    for k, i in enumerate(ids):
        if len(i):
            out[k] = np.asarray(table[np.asarray(i)], dtype=np.float32).mean(axis=0)
    return out


def share(cos):
    """How much nearer than the average memory each memory is: 0 for the average one, 1 for the question's own
    direction. A shift of all cosines of a question, which every model has another one of, falls out."""
    if not len(cos):
        return cos
    m = float(np.mean(cos))
    return np.clip((cos - m) / (1.0 - m), 0.0, 1.0) if m < 1.0 else np.zeros(len(cos))


def best_part(cos, starts):
    """The best cosine among the parts of every memory; `starts`: where the parts of each memory begin."""
    return np.maximum.reduceat(cos, starts) if len(starts) else np.zeros(0)


# ---------------------------------------------------------------- neighbour codes (shimmer, Minish 2026)

def told(counts, codes, k1, length_exponent, pool_exponent):
    """The document side: every token also speaks for its near tokens, S = counts x codes. A document's length is
    the sum of its tokens' own code values L, w = S^pool / max(L, 1)^length, value (k1 + 1) / (1 + k1 / w).
    Both arguments and the result are scipy CSR matrices."""
    s = (counts @ codes).tocsr()
    length = np.maximum(counts @ codes.diagonal(), 1.0) ** -length_exponent
    w = s.data ** pool_exponent * np.repeat(length, np.diff(s.indptr))
    s.data = np.where(w > 0, (k1 + 1.0) / (1.0 + k1 / np.where(w > 0, w, 1.0)), 0.0)
    return s


def asked(counts, codes, norm_coefficient):
    """The question side: a token speaks only for itself, sqrt(count) times its own code value to a power."""
    q = counts.astype(np.float64).tocsr(copy=True)
    own = codes.diagonal()
    q.data = np.sqrt(q.data) * np.where(own > 0, own, 0.0)[q.indices] ** norm_coefficient
    return q


# ---------------------------------------------------------------- ideas of our own

def rest(asked_vectors, held, told_sum, shared):
    """How well what else a memory says stands in for the question's words it lacks.

    asked_vectors  words x dim, the vectors of the question's words
    held           memories x words, True where the memory holds the word itself
    told_sum       memories x dim, the sum of the vectors of all words of a memory
    shared         memories x words, how often the memory holds the word

    The cosine between the sum of the question's words that are missing and the sum of the memory's words that
    are not the question's, cut at 0; 0 where nothing is missing or nothing else is said."""
    gone = (~held).astype(np.float64) @ asked_vectors
    else_ = told_sum - shared @ asked_vectors
    a, b = np.linalg.norm(gone, axis=1), np.linalg.norm(else_, axis=1)
    ok = (a > 1e-9) & (b > 1e-9)
    return np.where(ok, np.maximum((gone * else_).sum(axis=1) / np.where(ok, a * b, 1.0), 0.0), 0.0)


def apart(question, memories, pool):
    """Cosines counted from the middle of the candidates `pool`: what all of them share no longer counts. 0 for a
    memory outside the pool and for one on the other side of the middle."""
    out = np.zeros(len(memories))
    if len(pool) < 2:
        return out
    x = memories[pool]
    m = x.mean(axis=0)
    out[pool] = np.maximum(unit(x - m) @ unit(question - m), 0.0)
    return out


def with_neighbours(memories, prev, nxt, weight):
    """Each memory's vector with `weight` of the turn before and after it (-1: none), scaled to length 1."""
    pad = np.concatenate([memories, np.zeros((1, memories.shape[1]), dtype=memories.dtype)])
    return unit(memories + weight * (pad[prev] + pad[nxt]))
