"""Answer or refuse, from several signs at once.

Only two kinds of question decide between the two actions: those whose top memory is right (answering
scores 1) and those with no answer in the store (refusing scores 1). A question whose top memory is
wrong scores 0 either way. So the model is a logistic regression of "right top" against "no answer"
on standardised signs, and it answers when the odds are at least even.
"""

import math

import numpy as np


def fit_logistic(x, y, l2=1.0, steps=50):
    """(weights, intercept, mean, scale) of an L2-regularised logistic regression by Newton steps; the
    penalty is l2 / 2 * |w|^2 on standardised columns, the intercept is free."""
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale = np.where(scale > 1e-12, scale, 1.0)
    z = np.column_stack([(x - mean) / scale, np.ones(len(x))])
    pen = np.diag([l2] * x.shape[1] + [1e-9])
    w = np.zeros(z.shape[1])
    for _ in range(steps):
        p = 1.0 / (1.0 + np.exp(-np.clip(z @ w, -35, 35)))
        grad = z.T @ (p - y) + pen @ w
        hess = (z * (p * (1 - p))[:, None]).T @ z + pen
        step = np.linalg.solve(hess, grad)
        w -= step
        if np.abs(step).max() < 1e-9:
            break
    return w[:-1], float(w[-1]), mean, scale


def log_odds(model, x):
    w, b, mean, scale = model
    return (x - mean) / scale @ w + b


def fit(x, hit, no_answer, retrieved, l2=1.0):
    """The refusal model of the calibration questions, or None when they hold only one of the two
    kinds (then every retrieved question is answered)."""
    use = retrieved & (hit | no_answer)
    y = hit[use].astype(float)
    if not use.any() or y.min() == y.max():
        return None
    return fit_logistic(x[use], y, l2)


def answers(model, x, retrieved):
    if model is None:
        return retrieved.copy()
    return retrieved & (log_odds(model, x) >= 0)


# ---------------------------------------------------------------- signs read off a score list

def nqc(scores, k, background):
    """NQC (Shtok et al., TOIS 2012): the standard deviation of the top-k scores over the score of the
    whole store taken as one document."""
    top = np.sort(scores)[::-1][:k]
    return float(top.std() / abs(background)) if background else 0.0


def wig(scores, k, background, n_terms):
    """WIG (Zhou and Croft, SIGIR 2007): mean excess of the top-k scores over the store's, per root of
    the question's length."""
    top = np.sort(scores)[::-1][:k]
    return float((top.mean() - background) / math.sqrt(max(n_terms, 1)))


def gumbel_tail(scores):
    """-log10 P(max of n background scores >= top) with the background of a question fitted by a Gumbel
    law on every score but the top one (moments: scale = sd * sqrt(6) / pi)."""
    s = np.sort(np.asarray(scores, dtype=float))[::-1]
    if len(s) < 3 or s[0] <= 0:
        return 0.0
    rest = s[1:]
    sd = rest.std()
    if sd <= 0:
        return 0.0
    beta = sd * math.sqrt(6) / math.pi
    mu = rest.mean() - 0.5772156649 * beta
    t = (s[0] - mu) / beta
    tail = -math.expm1(-math.exp(-t))
    return -math.log10(max(min(len(s) * tail, 1.0), 1e-300))
