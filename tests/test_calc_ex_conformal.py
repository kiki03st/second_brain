"""Tests for brain/calc/ex_conformal.py (conformal alarm thresholds)."""

from brain.calc import ex_conformal as cf
from brain.calc import nx_bocpd as base


def test_pvalue_counts_ties_and_includes_plus_one():
    cal = sorted([0.1, 0.2, 0.2, 0.3])
    assert cf.conformal_pvalue(0.2, cal) == (1 + 3) / 5
    assert cf.conformal_pvalue(0.35, cal) == 1 / 5
    assert cf.conformal_pvalue(0.0, cal) == 1.0


def test_pvalues_keep_none_for_warmup():
    assert cf.conformal_pvalues([None, 0.5], [0.1]) == [None, 0.5]


def test_alarms_threshold_and_refractory():
    p = [None, 0.9, 0.0001, 0.0001, 0.0001] + [1.0] * 18 + [0.0002, 0.0005, 0.0006]
    # first alarm at 2; steps 3..22 suppressed; 23 is the next eligible step
    assert cf.conformal_alarms(p, alpha=0.0005, refractory=20) == [2, 23]
    assert cf.conformal_alarms([0.0006, 0.0005], alpha=0.0005, refractory=0) == [1]


def test_s1_matches_base_two_window_with_warmup():
    flags = "0" * 130 + "1" * 30
    s = cf.s1_scores(flags)
    assert s[:129] == [None] * 129
    assert s[129] == 0.0
    assert s[-1] == 1.0
    assert len(s) == len(flags)


def test_s1_rounding_makes_equal_differences_tie():
    # |a/30 - b/100| equal in exact arithmetic must give equal scores
    assert round(abs(9 / 30 - 0 / 100), 12) == round(abs(12 / 30 - 10 / 100), 12)


def test_s2_matches_base_bocpd_mass_after_warmup():
    flags = "0101001000" * 3 + "1" * 20
    s = cf.s2_scores(flags)
    mass = base.bocpd_short_mass(flags)
    assert s[:10] == [None] * 10
    for t in range(10, len(flags)):
        assert abs(s[t] - mass[t]) < 1e-11


def test_calibration_scores_sorted_without_none():
    assert cf.calibration_scores([[None, 0.3, 0.1], [0.2, None]]) == [0.1, 0.2, 0.3]


def test_score_threshold():
    cal = sorted([i / 100 for i in range(100)])
    # p <= 0.05 needs 1 + #(>= v) <= 5.05, i.e. at most 4 scores >= v: v = 0.96
    assert cf.score_threshold(cal, alpha=0.05) == 0.96
    assert cf.score_threshold([0.1], alpha=0.0005) is None


def test_deterministic_on_a_stream():
    flags = "0" * 200 + "1" * 100
    cal = cf.calibration_scores([cf.s1_scores("01" * 3000)])
    a = cf.conformal_alarms(cf.conformal_pvalues(cf.s1_scores(flags), cal))
    b = cf.conformal_alarms(cf.conformal_pvalues(cf.s1_scores(flags), cal))
    assert a == b and a and a[0] >= 200
