"""Term proximity: do the question's words stand together in the memory?

`positions` is, per query term (question order), the sorted array of its token positions in one memory.
"""

import math

import numpy as np


def ordered_count(a, b):
    """How often term b directly follows term a (#1(a b))."""
    return int(np.isin(np.asarray(a) + 1, b).sum()) if len(a) and len(b) else 0


def unordered_count(a, b, window=8):
    """How often a and b fall in one window of `window` tokens, each position of `a` counted once
    (#uw8(a b))."""
    if not len(a) or not len(b):
        return 0
    a, b = np.asarray(a), np.asarray(b)
    i = np.searchsorted(b, a)
    left = np.abs(a - b[np.clip(i - 1, 0, len(b) - 1)])
    right = np.abs(a - b[np.clip(i, 0, len(b) - 1)])
    return int((np.minimum(left, right) < window).sum())


def min_distance(positions):
    """Smallest distance between occurrences of two different matched terms; inf below two terms."""
    ps = [np.asarray(p) for p in positions if len(p)]
    if len(ps) < 2:
        return math.inf
    pos = np.concatenate(ps)
    lab = np.concatenate([np.full(len(p), k) for k, p in enumerate(ps)])
    o = np.argsort(pos, kind="stable")
    pos, lab = pos[o], lab[o]
    d = np.diff(pos)[np.diff(lab) != 0]
    return float(d.min()) if len(d) else math.inf


def tao_zhai(distance, alpha=0.3):
    """pi = ln(alpha + exp(-distance)) (Tao and Zhai, SIGIR 2007): a bonus when two query terms stand
    side by side, falling to ln(alpha) when they do not."""
    return math.log(alpha + math.exp(-distance)) if distance < math.inf else math.log(alpha)
