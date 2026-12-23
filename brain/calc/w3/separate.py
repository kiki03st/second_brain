"""Two ways to look at a word that a store-wide count cannot see.

`among` weighs a word by how well it tells the candidates apart (pattern separation): a word that all ten
candidates share is worth nothing for choosing between them, however rare it is in the store. `first`
gives a word to the memory that brought it up (novelty at encoding): later ones only take it up."""

import numpy as np


def among(part, order, k):
    """Share in [0, 1] of the separating evidence each memory holds: `part` is terms x memories (what a match
    adds, idf left out, at most 1), `order` the memories best first; only the first `k` get a share."""
    top = np.asarray(order[:k], dtype=np.int64)
    out = np.zeros(part.shape[1])
    if len(top) < 2 or not len(part):
        return out
    n = (part[:, top] > 0).sum(axis=1)
    w = np.log((len(top) - n + 0.5) / (n + 0.5) + 1.0)
    out[top] = w @ part[:, top] / w.sum()
    return out


def first(match, idf, age):
    """Share of the question's idf that a memory was the first to bring up. `match`: terms x memories (bool),
    `age`: the rank of each memory in time, 0 the oldest."""
    out = np.zeros(match.shape[1])
    for row, w in zip(match, idf):
        at = np.nonzero(row)[0]
        if len(at):
            out[at[np.argmin(age[at])]] += w
    return out / idf.sum() if len(idf) and idf.sum() > 0 else out
