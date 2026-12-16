"""Trace recall by a modern Hopfield network and by hyperdimensional computing (HDC).

Experiment only (docs/bench/nx_criteria.md, branch nx-hopfield); nothing on the run path uses it.
A trace is a tuple of field values, one per field; a cue is a dict field -> value that may lack
fields. All functions are pure: no file IO, no global state, randomness only from an explicit seed.

Standard library only. HDC vectors are bipolar of dimension D, stored as Python ints of D bits:
bit 1 stands for -1 and bit 0 for +1, so binding (elementwise product) is XOR and the dot product
of two vectors is D - 2 * popcount(a ^ b).
"""

import math
import random

# --- baseline: count matching fields -------------------------------------------------------------


def match_count(cue, trace, fields):
    return sum(1 for f, v in zip(fields, trace) if f in cue and cue[f] == v)


def baseline_recall(stored, cue, fields):
    """Index of the stored trace matching the most cue fields; ties go to the lowest index."""
    best, best_i = -1, 0
    for i, trace in enumerate(stored):
        c = match_count(cue, trace, fields)
        if c > best:
            best, best_i = c, i
    return best_i


# --- modern Hopfield network (Ramsauer et al. 2020 update rule) ----------------------------------


def onehot_offsets(vocab, fields):
    """Start offset of each field's one-hot block and the total dimension."""
    offsets, at = {}, 0
    for f in fields:
        offsets[f] = at
        at += len(vocab[f])
    return offsets, at


def hopfield_encode(cue, vocab, fields):
    """Concatenated one-hot codes of the present fields, L2-normalised; a missing field is zero."""
    offsets, dim = onehot_offsets(vocab, fields)
    x = [0.0] * dim
    for f in fields:
        if f in cue:
            x[offsets[f] + vocab[f].index(cue[f])] = 1.0
    norm = math.sqrt(sum(v * v for v in x))
    return [v / norm for v in x] if norm else x


def dots(patterns, xi):
    return [sum(p * q for p, q in zip(row, xi)) for row in patterns]


def softmax(values, beta):
    top = max(values)
    exps = [math.exp(beta * (v - top)) for v in values]
    total = sum(exps)
    return [e / total for e in exps]


def hopfield_update(patterns, xi, beta):
    """One step xi <- X^T softmax(beta X xi), with the stored patterns as the rows of X."""
    weights = softmax(dots(patterns, xi), beta)
    dim = len(xi)
    out = [0.0] * dim
    for w, row in zip(weights, patterns):
        if w:
            for j in range(dim):
                out[j] += w * row[j]
    return out


def hopfield_recall(patterns, xi, beta, iterations=3):
    """Run the update `iterations` times; return (index of the pattern with the highest dot product
    with the final state, ties to the lowest index; the final state)."""
    for _ in range(iterations):
        xi = hopfield_update(patterns, xi, beta)
    d = dots(patterns, xi)
    return d.index(max(d)), xi


def top2_gap(patterns, xi):
    """Difference between the two highest dot products of the state with the stored patterns."""
    d = sorted(dots(patterns, xi), reverse=True)
    return d[0] - d[1]


# --- hyperdimensional computing -------------------------------------------------------------------


def hdc_codebook(vocab, fields, dim, seed):
    """Random bipolar vectors per field name and per (field, value), plus a tie-break vector used
    when a bundle sums to zero in a dimension. Drawn in a fixed order from one seeded stream."""
    rng = random.Random(seed)
    book = {"dim": dim, "field": {}, "value": {}}
    for f in fields:
        book["field"][f] = rng.getrandbits(dim)
    for f in fields:
        for v in vocab[f]:
            book["value"][(f, v)] = rng.getrandbits(dim)
    book["tiebreak"] = rng.getrandbits(dim)
    return book


def bit_count_planes(vectors):
    """Per-dimension count of 1 bits over `vectors`, as binary bit planes (least significant first)."""
    planes = []
    for v in vectors:
        carry, j = v, 0
        while carry:
            if j == len(planes):
                planes.append(0)
            planes[j], carry = planes[j] ^ carry, planes[j] & carry
            j += 1
    return planes


def compare_planes(planes, constant, mask):
    """Masks of the dimensions whose count is less than, and equal to, `constant`."""
    lt, eq = 0, mask
    for j in range(max(len(planes), constant.bit_length()) - 1, -1, -1):
        p = planes[j] if j < len(planes) else 0
        if constant >> j & 1:
            lt |= eq & ~p & mask
            eq &= p
        else:
            eq &= ~p & mask
    return lt, eq


def bundle(vectors, dim, tiebreak):
    """Sign of the elementwise sum; a zero sum takes the tie-break vector's sign."""
    mask = (1 << dim) - 1
    k = len(vectors)
    planes = bit_count_planes(vectors)
    # sum = k - 2 * count; negative (bit 1) when count > k / 2, zero when count == k / 2.
    if k % 2:
        lt, eq = compare_planes(planes, k // 2 + 1, mask)
        return ~lt & mask
    lt, eq = compare_planes(planes, k // 2, mask)
    gt = ~(lt | eq) & mask
    return gt | (eq & tiebreak)


def hdc_encode(cue, book, fields):
    """Bundle of bind(field, value) over the present fields."""
    bound = [book["field"][f] ^ book["value"][(f, cue[f])] for f in fields if f in cue]
    return bundle(bound, book["dim"], book["tiebreak"])


def cosine(a, b, dim):
    return (dim - 2 * (a ^ b).bit_count()) / dim


def hdc_recall(memory, cue_vector, dim):
    """Index of the memory vector with the highest cosine to the cue; ties to the lowest index."""
    sims = [cosine(m, cue_vector, dim) for m in memory]
    return sims.index(max(sims))


def hdc_trace_ids(n, dim, seed):
    rng = random.Random(seed)
    return [rng.getrandbits(dim) for _ in range(n)]


def hdc_superpose(traces, ids):
    """Single-vector store M = sum_n bind(id_n, trace_n), kept as integers (not thresholded),
    returned as (bit planes of the per-dimension count of -1 entries, number of terms)."""
    return bit_count_planes([i ^ t for i, t in zip(ids, traces)]), len(traces)


def store_dot(store, w, dim):
    """Dot product of the integer store M with the bipolar vector whose bits are `w`.

    M_i = n - 2 k_i and w_i = 1 - 2 b_i, so the sum is
    n D - 2 n |b| - 2 sum k + 4 sum_i k_i b_i, with k held as bit planes."""
    planes, n = store
    sum_k = sum(p.bit_count() << j for j, p in enumerate(planes))
    sum_kb = sum((p & w).bit_count() << j for j, p in enumerate(planes))
    return n * dim - 2 * n * w.bit_count() - 2 * sum_k + 4 * sum_kb


def hdc_store_recover(store, trace_id, field, book, vocab):
    """Unbind the trace id and the field from the store and clean up against the field's value
    codebook; returns the value with the highest dot product (ties to the first in `vocab`)."""
    key = trace_id ^ book["field"][field]
    best, best_v = None, None
    for v in vocab[field]:
        d = store_dot(store, key ^ book["value"][(field, v)], book["dim"])
        if best is None or d > best:
            best, best_v = d, v
    return best_v
