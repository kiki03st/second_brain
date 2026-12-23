"""What a turn and the reply to it say about each other. `held` is terms x turns (does the turn hold the word of the
question), `weight` one weight per word, `before` the position of the turn a reply answers (-1: none)."""

import numpy as np


def repeated(held, weight, before):
    """Per turn: the share of its evidence for the question that the turn before it already held; 0 without
    evidence or without a turn before."""
    got = weight @ held
    b = np.concatenate([held, np.zeros((held.shape[0], 1), dtype=held.dtype)], axis=1)[:, before]
    both = weight @ (held & b if held.dtype == bool else held * b)
    return np.divide(both, got, out=np.zeros(held.shape[1]), where=got > 0)


def hand_back(score, repeat, before, reply, kappa):
    """The echo hands back what it only repeats: the turn before a `reply` gets at least kappa x repeat x the
    reply's score, and the reply keeps 1 - kappa x repeat of it."""
    out = score.copy()
    a = np.nonzero(reply & (before >= 0) & (repeat > 0) & (score > 0))[0]
    share = kappa * repeat[a]
    out[a] = score[a] * (1.0 - share)
    np.maximum.at(out, before[a], share * score[a])
    return out


def outdone(held, speaker):
    """True for a turn when a later turn of the same speaker holds every word of the question that it holds."""
    n = held.shape[1]
    code = (held.T.astype(np.uint64) << np.arange(held.shape[0], dtype=np.uint64)).sum(axis=1).astype(np.uint64) if held.shape[0] else np.zeros(n, np.uint64)
    out = np.zeros(n, dtype=bool)
    for s in np.unique(speaker):
        at = np.nonzero((speaker == s) & (code > 0))[0]
        for c in np.unique(code[at]):
            super_ = at[(code[at] & c) == c]
            mine = at[code[at] == c]
            out[mine] = mine < super_[-1]
    return out


def best_run(gain):
    """(from, to, sum) of the contiguous run with the largest sum (Kadane), the first of equals."""
    best, here, start, out = -np.inf, 0.0, 0, (0, 0)
    for k, g in enumerate(gain):
        if here <= 0:
            here, start = 0.0, k
        here += g
        if here > best:
            best, out = here, (start, k + 1)
    return (*out, float(best))


def segments(score, session, tau=0.6, theta=1.0):
    """D-ACR's evidence segments: scores standardised over the store, `tau` taken off, the best run of every session.
    Per turn the sum of its session's run where the turn lies in it and the sum is at least `theta`, else 0."""
    out, sd = np.zeros(len(score)), score.std()
    if sd <= 0:
        return out
    gain = (score - score.mean()) / sd - tau
    cuts = np.nonzero(np.r_[True, session[1:] != session[:-1], True])[0]
    for a, b in zip(cuts, cuts[1:]):
        i, j, total = best_run(gain[a:b])
        if total >= theta:
            out[a + i:a + j] = total
    return out
