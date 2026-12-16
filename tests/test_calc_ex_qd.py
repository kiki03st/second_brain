import itertools
import random

from brain.calc.ex_qd import (
    archive_stats,
    descriptor,
    exhaustive_cell_optima,
    hill_climb,
    insert,
    map_elites,
    mutate,
    nk_fitness,
    random_search,
)


def small_landscape(n=6, k=2, seed=1):
    rng = random.Random(seed)
    return [[rng.random() for _ in range(2 ** (k + 1))] for _ in range(n)]


def test_nk_fitness_uses_cyclic_neighbours_with_own_bit_most_significant():
    # N=3, K=1: choice i reads (x[i], x[i+1 mod 3]); index = 2*x[i] + x[i+1].
    tables = [[0.0, 0.1, 0.2, 0.3], [0.0, 0.4, 0.5, 0.6], [0.0, 0.7, 0.8, 0.9]]
    # x = (1, 0, 0): choice 0 -> idx 2 -> 0.2; choice 1 -> idx 0 -> 0.0; choice 2 -> (0, 1) -> idx 1 -> 0.7.
    assert abs(nk_fitness((1, 0, 0), tables, 1) - (0.2 + 0.0 + 0.7) / 3) < 1e-12


def test_descriptor_counts_ones_per_half():
    assert descriptor((1, 1, 0, 0, 1, 0)) == (2, 1)


def test_insert_keeps_only_strictly_better():
    archive = {}
    assert insert(archive, (1, 0), 0.5)
    assert not insert(archive, (1, 0), 0.5)
    assert insert(archive, (1, 0), 0.6)
    assert not insert(archive, (1, 0), 0.1)
    assert archive == {(1, 0): (0.6, (1, 0))}


def test_mutate_always_changes_at_least_one_bit():
    rng = random.Random(0)
    x = (0,) * 8
    for _ in range(200):
        assert mutate(rng, x, 0.0) != x


def test_exhaustive_optima_match_brute_force():
    n, k = 6, 2
    tables = small_landscape(n, k)
    best = {}
    for x in itertools.product((0, 1), repeat=n):
        c = descriptor(x)
        best[c] = max(best.get(c, -1.0), nk_fitness(x, tables, k))
    got = exhaustive_cell_optima(tables, n, k)
    assert set(got) == set(best)
    assert all(abs(got[c] - best[c]) < 1e-12 for c in best)


def test_methods_spend_exactly_the_budget_and_are_deterministic():
    n, k = 8, 2
    tables = small_landscape(n, k, seed=3)

    def f(x):
        return nk_fitness(x, tables, k)

    for method in (map_elites, random_search, hill_climb):
        a1, e1 = method(f, n, 300, 7) if method is not map_elites else method(f, n, 300, 7, n_init=50)
        a2, e2 = method(f, n, 300, 7) if method is not map_elites else method(f, n, 300, 7, n_init=50)
        assert e1 == e2 == 300
        assert a1 == a2
        for cell, (fit, x) in a1.items():
            assert descriptor(x) == cell and abs(f(x) - fit) < 1e-12


def test_map_elites_fills_every_cell_of_a_small_space():
    n, k = 6, 1
    tables = small_landscape(n, k, seed=5)
    archive, _ = map_elites(lambda x: nk_fitness(x, tables, k), n, 2000, 11, n_init=20)
    optima = exhaustive_cell_optima(tables, n, k)
    assert set(archive) == set(optima)
    assert all(abs(archive[c][0] - optima[c]) < 1e-12 for c in optima)


def test_archive_stats():
    archive = {(0, 0): (0.5, (0, 0)), (1, 0): (0.25, (1, 0))}
    assert archive_stats(archive, 4) == (0.5, 0.75, 0.5)
    assert archive_stats({}, 4) == (0.0, 0, 0.0)
