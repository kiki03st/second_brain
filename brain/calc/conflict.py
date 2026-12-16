"""Conflict monitoring (Botvinick 2001 style) and an EVC-style threshold raise.

Pure functions: no file IO, no global state, no clock.
"""

import math
from typing import Optional, Sequence, Tuple

from brain.calc.ddm import similarity

THRESHOLD = 0.25


def conflict_score(total_a: float, total_b: float) -> float:
    """Product of the two activations after max(0, x) and scaling the larger to 1."""
    a, b = max(0.0, total_a), max(0.0, total_b)
    top = max(a, b)
    if top == 0.0:
        return 0.0
    return (a / top) * (b / top)


def detected(score: float, threshold: float = THRESHOLD) -> bool:
    return score >= threshold


def baseline_detected(human_mark: bool) -> bool:
    """Baseline: only the human's --conflict mark counts; nothing is detected."""
    return bool(human_mark)


def case_activations(runs: Sequence[str], option_a: str, option_b: str) -> Tuple[float, float]:
    return (
        sum(similarity(r, option_a) for r in runs),
        sum(similarity(r, option_b) for r in runs),
    )


def next_theta_fixed(base_theta: float, raise_by: float, was_detected: bool) -> float:
    return base_theta + raise_by if was_detected else base_theta


def analytic_accuracy(v: float, s: float, theta: float) -> float:
    """P(correct) for a diffusion with drift v >= 0, noise s, bounds +-theta from 0."""
    x = 2.0 * v * theta / (s * s)
    if x > 700:
        return 1.0
    return 1.0 / (1.0 + math.exp(-x))


def analytic_steps(v: float, s: float, theta: float) -> float:
    """Mean time to a bound for the same diffusion."""
    if v == 0.0:
        return theta * theta / (s * s)
    return (theta / v) * math.tanh(v * theta / (s * s))


def drift_noise(diffs: Sequence[float], s_floor: float) -> Tuple[float, float]:
    n = len(diffs)
    if n == 0:
        return 0.0, s_floor
    m = sum(diffs) / n
    var = sum((d - m) ** 2 for d in diffs) / n
    return abs(m), max(math.sqrt(var), s_floor)


def evc_raise(
    diffs: Sequence[float],
    stakes: float,
    theta0: float,
    cost: float,
    grid: Sequence[float],
    s_floor: float,
) -> Tuple[float, float]:
    """Return (raise, its value): the grid delta maximising
    stakes * accuracy gain - cost * extra steps. Ties go to the smallest delta."""
    v, s = drift_noise(diffs, s_floor)
    acc0, steps0 = analytic_accuracy(v, s, theta0), analytic_steps(v, s, theta0)
    best_delta, best_value = None, None
    for delta in sorted(grid):
        th = theta0 + delta
        value = stakes * (analytic_accuracy(v, s, th) - acc0) - cost * (analytic_steps(v, s, th) - steps0)
        if best_value is None or value > best_value + 1e-12:
            best_delta, best_value = delta, value
    return best_delta, best_value


def roc_auc(scores: Sequence[float], positive: Sequence[bool]) -> Optional[float]:
    """Probability a random positive outscores a random negative; ties count half."""
    pos = [s for s, p in zip(scores, positive) if p]
    neg = [s for s, p in zip(scores, positive) if not p]
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for q in neg:
            wins += 1.0 if p > q else 0.5 if p == q else 0.0
    return wins / (len(pos) * len(neg))


def _ranks(xs: Sequence[float]):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def spearman(x: Sequence[float], y: Sequence[float]) -> Optional[float]:
    """Spearman rho with average ranks; None when either side is constant."""
    if len(x) != len(y) or len(x) < 2:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)
