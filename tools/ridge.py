"""Weighted ridge regression in plain Python, fast enough for 300 numbers per row."""

import math
from collections.abc import Callable, Sequence


def factor(matrix: list[list[float]]) -> list[list[float]]:
    """Lower Cholesky factor of a symmetric positive matrix."""
    low: list[list[float]] = []
    for i, row in enumerate(matrix):
        line: list[float] = []
        for j in range(i):
            line.append((row[j] - math.sumprod(line, low[j][:j])) / low[j][j])
        line.append(math.sqrt(row[i] - math.sumprod(line, line)))
        low.append(line)
    return low


def solve(low: list[list[float]], right: Sequence[float]) -> list[float]:
    up = list(zip(*[line + [0.0] * (len(low) - len(line)) for line in low]))
    y: list[float] = []
    for line, b in zip(low, right):
        y.append((b - math.sumprod(line[: len(y)], y)) / line[-1])
    x = [0.0] * len(low)
    for i in reversed(range(len(low))):
        x[i] = (y[i] - math.sumprod(up[i][i + 1 :], x[i + 1 :])) / low[i][i]
    return x


def sums(rows: Sequence[Sequence[float]], targets: Sequence[Sequence[float]], weights: Sequence[float]):
    """Everything the fit needs from a set of rows. The sums of two sets add up, so a set can be left out by subtraction."""
    columns = [list(c) for c in zip(*rows)]
    goals = [list(t) for t in targets]
    heavy = [[w * x for w, x in zip(weights, c)] for c in columns]
    return (
        math.fsum(weights),
        [math.fsum(h) for h in heavy],
        [math.sumprod(weights, g) for g in goals],
        [[math.sumprod(h, columns[j]) for j in range(i + 1)] for i, h in enumerate(heavy)],
        [[math.sumprod(h, g) for h in heavy] for g in goals],
    )


def add(a, b, sign: float = 1.0):
    if isinstance(a, list):
        return [add(x, y, sign) for x, y in zip(a, b)]
    return a + sign * b


def total(parts):
    first, *rest = parts
    out = list(first)
    for p in rest:
        out = [add(x, y) for x, y in zip(out, p)]
    return tuple(out)


def less(whole, part):
    return tuple(add(x, y, -1.0) for x, y in zip(whole, part))


Times = Callable[[Sequence[float]], list[float]]


def settle(times: Times, own: Sequence[float], extra: Sequence[float], goal: Sequence[float], x: list[float]) -> tuple[list[float], list[float]]:
    """What the table with `extra` added to its diagonal turns into the goal, by conjugate gradients from `x`, and what the table
    alone turns it into. It is done when a tenth is missing of what was missing at first, a row with more added counting less."""
    ease = [1 / (o + e) for o, e in zip(own, extra)]
    missing = lambda rest: math.fsum((r / e) ** 2 for r, e in zip(rest, extra)) ** 0.5
    came = times(x) if any(x) else [0.0] * len(x)
    rest = [g - c - e * a for g, c, e, a in zip(goal, came, extra, x)]
    step = [s * r for s, r in zip(ease, rest)]
    size, end = math.sumprod(rest, step), missing(rest) / 10
    while missing(rest) > end:
        gone = times(step)
        out = [g + e * s for g, e, s in zip(gone, extra, step)]
        far = size / math.sumprod(step, out)
        x = [a + far * s for a, s in zip(x, step)]
        came = [c + far * g for c, g in zip(came, gone)]
        rest = [r - far * o for r, o in zip(rest, out)]
        eased = [s * r for s, r in zip(ease, rest)]
        size, before = math.sumprod(rest, eased), size
        step = [e + size / before * s for e, s in zip(eased, step)]
    return x, came


def odds(times: Times, own: Sequence[float], shares: Sequence[float], weights: Sequence[float] | None = None) -> list[float]:
    """How much every row speaks for the logarithm of the odds, from how often it came true, 0 to 1. `times` goes through the table
    of how much every two rows have in common, the sum of the products of their signs: from a number for every row to their sum
    for every row, each as much as it has in common with it. `own` is what a row has in common with itself. So there can be more
    signs than rows, and nobody needs to hold the table. Each step is a weighted ridge regression on the step before, not solved
    farther than the next one needs."""
    counts, score = [0.0] * len(shares), [0.0] * len(shares)
    for _ in range(60):
        chance = [1 / (1 + math.exp(-s)) for s in score]
        sure = [max(p * (1 - p), 1e-4) for p in chance]
        extra = [1 / (v * w) for v, w in zip(sure, weights or [1.0] * len(sure))]
        before = counts
        counts, score = settle(times, own, extra, [s + (y - p) / v for s, y, p, v in zip(score, shares, chance, sure)], before)
        if max(abs(a - b) for a, b in zip(counts, before)) < 1e-3:
            break
    return counts


def fit(parts, lam: float) -> tuple[list[list[float]], list[float]]:
    """From `sums`: one list of weights per target, and one constant per target."""
    n, x, y, xx, xy = parts
    k = len(x)
    gram = [[xx[i][j] - x[i] * x[j] / n + (lam if i == j else 0.0) for j in range(i + 1)] for i in range(k)]
    low = factor(gram)
    weights = [solve(low, [c - x[i] * goal / n for i, c in enumerate(cross)]) for cross, goal in zip(xy, y)]
    return weights, [(goal - math.sumprod(w, x)) / n for w, goal in zip(weights, y)]
