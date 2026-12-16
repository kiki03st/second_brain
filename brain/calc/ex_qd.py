"""Quality-diversity search (MAP-Elites) against random search and restarted hill climbing.

Experiment for branch ex-qd. Pure functions: no file IO, no global state, no clock; every random
choice comes from a `random.Random` built from an explicit seed.

A solution is a tuple of 0/1 ints of length N. An archive is a dict mapping a cell (a, b) to the
(fitness, solution) of the best solution seen in that cell.
"""

import random

import numpy as np


def nk_fitness(x, tables, k):
    """Mean contribution of an NK landscape. Choice i's table index is built from choices i..i+k
    (cyclic), with choice i as the most significant bit."""
    n = len(x)
    total = 0.0
    for i in range(n):
        idx = 0
        for j in range(k + 1):
            idx = (idx << 1) | x[(i + j) % n]
        total += tables[i][idx]
    return total / n


def descriptor(x):
    """(number of 1s in the first half, number of 1s in the second half)."""
    half = len(x) // 2
    return (sum(x[:half]), sum(x[half:]))


def insert(archive, x, f):
    """Keep x in its cell if the cell is empty or x is strictly better. Returns True if kept."""
    cell = descriptor(x)
    old = archive.get(cell)
    if old is None or f > old[0]:
        archive[cell] = (f, x)
        return True
    return False


def random_solution(rng, n):
    return tuple(rng.randrange(2) for _ in range(n))


def mutate(rng, x, p):
    """Flip each bit with probability p; if none flipped, flip one bit chosen uniformly."""
    y = [b ^ 1 if rng.random() < p else b for b in x]
    if list(y) == list(x):
        i = rng.randrange(len(x))
        y[i] ^= 1
    return tuple(y)


def map_elites(fitness, n, budget, seed, n_init=500, p=None):
    """MAP-Elites: n_init uniform random solutions, then mutate a uniformly chosen elite until
    `budget` evaluations have been spent. Returns (archive, evaluations used)."""
    rng = random.Random(seed)
    p = 1.0 / n if p is None else p
    archive = {}
    evals = 0
    for _ in range(min(n_init, budget)):
        x = random_solution(rng, n)
        insert(archive, x, fitness(x))
        evals += 1
    while evals < budget:
        cells = sorted(archive)
        parent = archive[cells[rng.randrange(len(cells))]][1]
        child = mutate(rng, parent, p)
        insert(archive, child, fitness(child))
        evals += 1
    return archive, evals


def random_search(fitness, n, budget, seed):
    """`budget` uniform random solutions, every one offered to the archive."""
    rng = random.Random(seed)
    archive = {}
    for _ in range(budget):
        x = random_solution(rng, n)
        insert(archive, x, fitness(x))
    return archive, budget


def hill_climb(fitness, n, budget, seed, patience=200):
    """Hill climbing with restarts: from a random start, flip one uniformly chosen bit and accept
    if fitness does not drop; restart from a new random solution after `patience` rejections in a
    row. Every evaluated solution is offered to the archive. Returns (archive, evaluations used)."""
    rng = random.Random(seed)
    archive = {}
    evals = 0
    cur = None
    while evals < budget:
        if cur is None:
            cur = random_solution(rng, n)
            fcur = fitness(cur)
            insert(archive, cur, fcur)
            evals += 1
            rejected = 0
            continue
        i = rng.randrange(n)
        y = list(cur)
        y[i] ^= 1
        y = tuple(y)
        fy = fitness(y)
        insert(archive, y, fy)
        evals += 1
        if fy >= fcur:
            cur, fcur = y, fy
            rejected = 0
        else:
            rejected += 1
            if rejected >= patience:
                cur = None
    return archive, evals


def archive_stats(archive, n_cells):
    """(coverage, QD-score, max fitness) of an archive."""
    fits = [f for f, _ in archive.values()]
    return (len(fits) / n_cells, sum(fits), max(fits) if fits else 0.0)


def exhaustive_cell_optima(tables, n, k):
    """Best fitness per descriptor cell over all 2**n solutions (numpy). Returns a dict cell -> best
    fitness. Used only as a reference for how close each archive gets to the true elites."""
    xs = ((np.arange(2**n, dtype=np.int64)[:, None] >> np.arange(n - 1, -1, -1)) & 1).astype(np.int64)
    t = np.asarray(tables, dtype=np.float64)
    total = np.zeros(2**n)
    for i in range(n):
        idx = np.zeros(2**n, dtype=np.int64)
        for j in range(k + 1):
            idx = (idx << 1) | xs[:, (i + j) % n]
        total += t[i][idx]
    fit = total / n
    half = n // 2
    a = xs[:, :half].sum(axis=1)
    b = xs[:, half:].sum(axis=1)
    cell = a * (n - half + 1) + b
    best = np.full((half + 1) * (n - half + 1), -np.inf)
    np.maximum.at(best, cell, fit)
    return {(c // (n - half + 1), c % (n - half + 1)): float(v) for c, v in enumerate(best) if v > -np.inf}
