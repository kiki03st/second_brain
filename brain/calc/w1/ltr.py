"""A small linear ranker: which signs, in which proportion, put the right memory first.

Pairwise logistic loss (RankNet with a linear scorer): for every question whose right memory is among
the candidates, each (right, wrong) pair adds log(1 + exp(-(w . (x_right - x_wrong)))), every question
weighing 1 in total. The result is one weight per sign.
"""

import numpy as np


def pairs(x, gold):
    """Rows x[right] - x[wrong] of one question and their weights (summing to 1); empty without a
    right or a wrong candidate."""
    r, w = np.nonzero(gold)[0], np.nonzero(~gold)[0]
    if not len(r) or not len(w):
        return np.zeros((0, x.shape[1])), np.zeros(0)
    d = (x[r][:, None, :] - x[w][None, :, :]).reshape(-1, x.shape[1])
    return d, np.full(len(d), 1.0 / len(d))


def fit(diffs, weights, l2=1.0, steps=60):
    """Weights minimising the pairwise loss plus l2 / 2 * |w|^2, by Newton steps."""
    w = np.zeros(diffs.shape[1])
    for _ in range(steps):
        p = 1.0 / (1.0 + np.exp(np.clip(diffs @ w, -35, 35)))      # 1 - P(right above wrong)
        grad = -(diffs * (weights * p)[:, None]).sum(axis=0) + l2 * w
        hess = (diffs * (weights * p * (1 - p))[:, None]).T @ diffs + l2 * np.eye(len(w))
        step = np.linalg.solve(hess, grad)
        w -= step
        if np.abs(step).max() < 1e-9:
            break
    return w
