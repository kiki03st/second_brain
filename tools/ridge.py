"""Weighted ridge regression in plain Python, fast enough for 300 numbers per row."""

import math
from collections.abc import Sequence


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


def fit(parts, lam: float) -> tuple[list[list[float]], list[float]]:
    """From `sums`: one list of weights per target, and one constant per target."""
    n, x, y, xx, xy = parts
    k = len(x)
    gram = [[xx[i][j] - x[i] * x[j] / n + (lam if i == j else 0.0) for j in range(i + 1)] for i in range(k)]
    low = factor(gram)
    weights = [solve(low, [c - x[i] * goal / n for i, c in enumerate(cross)]) for cross, goal in zip(xy, y)]
    return weights, [(goal - math.sumprod(w, x)) / n for w, goal in zip(weights, y)]
