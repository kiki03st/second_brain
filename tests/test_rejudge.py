"""Tests for bench/rejudge.py: the split, the grids and the fit rule."""

import pytest

from bench import rejudge


def test_split_is_deterministic_and_disjoint():
    ids = [f"x{i:02d}" for i in range(25)]
    a1, b1 = rejudge.split_half(ids)
    a2, b2 = rejudge.split_half(list(reversed(ids)))
    assert (a1, b1) == (a2, b2)
    assert not set(a1) & set(b1)
    assert sorted(a1 + b1) == sorted(ids)
    assert len(a1) == 12 and len(b1) == 13


def test_split_depends_on_seed():
    ids = list(range(40))
    assert rejudge.split_half(ids, seed=7) != rejudge.split_half(ids, seed=8)


def test_split_by_group_is_disjoint_and_stratified():
    items = [{"id": f"q{i:02d}", "c": "ab"[i % 2]} for i in range(20)]
    fit, judge = rejudge.split_by_group(items, lambda q: q["id"], lambda q: q["c"])
    assert not fit & judge
    assert fit | judge == {q["id"] for q in items}
    for c in "ab":
        assert sum(1 for q in items if q["c"] == c and q["id"] in fit) == 5


@pytest.mark.parametrize("grid, original", rejudge.GRIDS)
def test_every_grid_holds_the_original_and_has_at_most_9_values(grid, original):
    assert original in grid
    assert len(grid) <= 9
    rejudge.check_grid(grid, original)


def test_check_grid_rejects_missing_original_and_long_grids():
    with pytest.raises(ValueError):
        rejudge.check_grid([1, 2, 3], 4)
    with pytest.raises(ValueError):
        rejudge.check_grid(list(range(10)), 3)


def test_fit_picks_best_and_breaks_ties_towards_the_original():
    grid = [1, 2, 3, 4, 5]
    value, _ = rejudge.fit(grid, 3, lambda v: {1: 0.5, 2: 0.9, 3: 0.7, 4: 0.9, 5: 0.1}[v])
    assert value == 2  # 2 and 4 tie, both one away from 3: the smaller wins
    value, _ = rejudge.fit(grid, 3, lambda v: 1.0)
    assert value == 3


def test_fit_respects_the_constraint_and_falls_back_to_slack():
    grid = [1, 2, 3]
    value, _ = rejudge.fit(grid, 2, lambda v: v, lambda v: (v < 3, 3 - v))
    assert value == 2
    value, _ = rejudge.fit(grid, 2, lambda v: v, lambda v: (False, -abs(v - 1)))
    assert value == 1


def test_fit_treats_undefined_objective_as_worst():
    value, _ = rejudge.fit([1, 2, 3], 2, lambda v: None if v == 2 else -5.0)
    assert value in (1, 3)


def test_verdict_rules():
    assert rejudge.verdict(True, False) == "masked"
    assert rejudge.verdict(False, False) == "intrinsic"
    assert rejudge.verdict(False, True) == "intrinsic"
    assert rejudge.verdict(True, False, computable=False) == "inconclusive"
