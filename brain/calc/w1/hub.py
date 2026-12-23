"""Hubs: memories that come up for almost any question.

Symmetric score normalisation (speaker verification) and CSLS (Conneau et al., "Word Translation
Without Parallel Data", ICLR 2018: 2 * s(x, y) - r(x) - r(y)) both subtract how well an item matches in
general from how well it matches now. The question's own r is the same for every memory and cannot
change their order, so only the memory's is kept."""

import numpy as np


def radius(share, k=10):
    """r of every column: the mean of its `k` largest values over the rows, the diagonal left out.
    `share`: memories as questions x memories."""
    n = len(share)
    if n < 2:
        return np.zeros(n)
    s = share.astype(float).copy()
    np.fill_diagonal(s, -np.inf)
    k = min(k, n - 1)
    return np.sort(s, axis=0)[-k:].mean(axis=0)
