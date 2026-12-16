import pytest

from brain.calc.conflict import (
    analytic_accuracy,
    analytic_steps,
    baseline_detected,
    case_activations,
    conflict_score,
    detected,
    evc_raise,
    next_theta_fixed,
    roc_auc,
    spearman,
)


def test_conflict_score_product_of_scaled_activations():
    assert conflict_score(1.0, 1.0) == 1.0
    assert conflict_score(2.0, 1.0) == pytest.approx(0.5)
    assert conflict_score(1.0, -3.0) == 0.0
    assert conflict_score(0.0, 0.0) == 0.0
    assert detected(0.25) and not detected(0.2499)


def test_baseline_only_human_mark():
    assert not baseline_detected(False)
    assert baseline_detected(True)


def test_case_activations_sum_similarity():
    a, b = case_activations(["캐시", "캐시"], "캐시", "서버")
    assert (a, b) == (2.0, 0.0)


def test_next_theta_fixed():
    assert next_theta_fixed(2, 2, True) == 4
    assert next_theta_fixed(2, 2, False) == 2


def test_analytic_diffusion():
    assert analytic_accuracy(0.0, 1.0, 5) == 0.5
    assert analytic_accuracy(0.05, 1.0, 8) == pytest.approx(0.6900, abs=1e-4)
    assert analytic_steps(0.0, 1.0, 2) == 4.0
    assert analytic_steps(1.0, 1.0, 2) < 2.0


def test_evc_raise_zero_when_cost_dominates_and_grows_with_stakes():
    diffs = [0.05, -0.02, 0.04, 0.01]
    grid = [k * 0.05 for k in range(61)]
    low, _ = evc_raise(diffs, 0.0, 0.3, 0.01, grid, 0.01)
    assert low == 0.0
    raises = [evc_raise(diffs, s, 0.3, 0.01, grid, 0.01)[0] for s in (1, 3, 10, 30)]
    assert raises == sorted(raises)


def test_roc_auc_and_ties():
    assert roc_auc([0.9, 0.8, 0.1, 0.2], [True, True, False, False]) == 1.0
    assert roc_auc([0.5, 0.5], [True, False]) == 0.5
    assert roc_auc([0.5], [True]) is None


def test_spearman():
    assert spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)
    assert spearman([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    assert spearman([1, 2, 3], [5, 5, 5]) is None
