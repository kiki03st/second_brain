"""IBM Model 1 as a retrieval signal: how well the words of a memory explain each word of the question.

T(q | d), the chance that memory word d "translates" into question word q, is learned by EM from pairs
(question, sentence holding its answer). Settings follow Boytsov and Kolter 2021 (arXiv 2102.06815)
and FlexNeuART: the pairs are used in both directions, five epochs, entries under 1e-3 dropped, and
the self-translation T(t | t) is a constant `own`, with the learned translations into *other* words
scaled to share the rest. The table holds only that rest: for every d its entries sum to at most 1.

EM gives a rare memory word large shares for whatever question words it once met. Such entries are
dropped by the significance filter of Johnson et al. 2007 (EMNLP, "Improving Translation Quality by
Discarding Most of the Phrasetable"): a translation stays when the two words meet in more source
texts than chance allows, p < 0.1 / n for n texts, which rules out every pair seen in one text only.
"""

import numpy as np

NULL = "\0"


def unlikely(joint, left, right, n):
    """True where two words that occur in `left` and `right` of n texts share `joint` of them by chance
    with probability below 0.1 / n (hypergeometric tail, Fisher's exact test). One shared text never
    is: its probability is at least 1 / n."""
    from scipy.stats import hypergeom
    joint, left, right = np.asarray(joint), np.asarray(left), np.asarray(right)
    out = joint > 1
    out[out] = hypergeom.sf(joint[out] - 1, n, left[out], right[out]) < 0.1 / n
    return out


def train(pairs, texts, epochs=5, floor=1e-3):
    """(q, d, share, significant) lists of the learned table from pairs of token lists; `texts` names
    the source text of every pair (for the significance filter)."""
    vocab = {NULL: 0}
    qs, ds, group, unit = [], [], [], []
    g = 0
    for k_pair, (a, b) in enumerate(pairs):
        for left, right in ((a, b), (b, a)):
            r = [vocab.setdefault(t, len(vocab)) for t in dict.fromkeys(right)] + [0]
            for t in left:
                k = vocab.setdefault(t, len(vocab))
                qs.extend([k] * len(r))
                ds.extend(r)
                group.extend([g] * len(r))
                unit.append(k_pair)
                g += 1
    if not g:
        return [], [], np.zeros(0), np.zeros(0, dtype=bool)
    qs, ds, group = np.array(qs, np.int64), np.array(ds, np.int64), np.array(group, np.int32)
    n = len(vocab)
    key, cell = np.unique(ds * n + qs, return_inverse=True)
    del qs, ds
    kd, kq = key // n, key % n
    t = np.full(len(key), 1.0 / n)
    for _ in range(epochs):
        p = t[cell]
        p /= np.bincount(group, p, minlength=g)[group]
        count = np.bincount(cell, p, minlength=len(key))
        t = count / np.bincount(kd, count, minlength=n)[kd]
    other = (t >= floor) & (kd != 0) & (kd != kq)
    t = np.where(other, t, 0.0)
    t = t / np.maximum(np.bincount(kd, t, minlength=n)[kd], 1e-300)
    _, text_of = np.unique(np.asarray(texts), return_inverse=True)
    m = int(text_of.max()) + 1
    met = np.unique(cell.astype(np.int64) * m + text_of[np.array(unit)][group])
    joint = np.bincount(met // m, minlength=len(key))
    seen = np.unique(np.concatenate([kd[met // m] * m + met % m, kq[met // m] * m + met % m]))
    alone = np.bincount(seen // m, minlength=n)
    kd, kq, t = kd[other], kq[other], t[other]
    names = np.array(list(vocab), dtype=object)
    return list(names[kq]), list(names[kd]), t, unlikely(joint[other], alone[kq], alone[kd], m)


def explain(row, term, own, postings, length):
    """Per memory: sum over its words d of T(term | d) * tf(d) / length. `row` {d: share} of the term;
    `postings` {word: (positions, counts)}."""
    s = np.zeros(len(length))
    hit = postings.get(term)
    if hit is not None:
        s[hit[0]] += own * hit[1]
    small = row if len(row) <= len(postings) else postings
    for d in small:
        if d != term and d in row and d in postings:
            pos, tf = postings[d]
            s[pos] += (1 - own) * row[d] * tf
    return s / np.maximum(length, 1.0)


def score(parts, background, lam=0.3):
    """(score per memory, the most a memory could score). `parts`: terms x memories from `explain`;
    `background`: P(term | store). Mean over the terms of ln(1 + (1 - lam) * p / (lam * background)),
    which is ln P(q | D) - ln(lam * P(q | C)) of the mixture model."""
    if not len(parts):
        return np.zeros(parts.shape[1]), 1.0
    k = (1 - lam) / (lam * np.asarray(background, dtype=float))
    return np.log1p(parts * k[:, None]).mean(axis=0), float(np.log1p(k).mean())
