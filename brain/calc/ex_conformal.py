"""Conformal alarm thresholds for monitoring Bernoulli streams (ex-conformal, docs/bench/ex_criteria.md).

Pure functions, standard library only, no state between calls. The score functions reuse the base
implementation in `brain.calc.nx_bocpd` with its constants unchanged.

- `s1_scores`: the two-window statistic |rate(last 30) - rate(previous 100)| per step; None during
  its warm-up (the first 129 steps, which lack 130 steps of history).
- `s2_scores`: BOCPD's P(r_t < 10) per step (hazard 1/200, max run 500); None for t < 10, where the
  run length is below 10 by construction (the base's warm-up).
- `calibration_scores`: all non-None scores of one score function over the calibration streams,
  sorted ascending.
- `conformal_pvalues`: p_t = (1 + #{calibration scores >= score_t}) / (1 + n_cal); None where the
  score is None.
- `conformal_alarms`: alarm when p_t <= alpha, then a refractory period (the base's rule).

Design: scores are rounded to `DECIMALS` decimals before they are compared, on both the calibration
and the test side, so that two-window differences that are equal in exact arithmetic (multiples of
1/30 minus multiples of 1/100) tie instead of differing in the last bit. BOCPD masses are also
rounded the same way; at 12 decimals this only merges values that differ by float noise.
"""

from bisect import bisect_left

from brain.calc import nx_bocpd as base

ALPHA = 0.0005
REFRACTORY = base.REFRACTORY
DECIMALS = 12


def _round(values, decimals=DECIMALS):
    return [None if v is None else round(v, decimals) for v in values]


def s1_scores(flags, recent=base.RECENT, previous=base.PREVIOUS):
    """Two-window statistic per step (None during warm-up)."""
    return _round(base.two_window_diffs(flags, recent=recent, previous=previous))


def s2_scores(flags, short=base.SHORT, hazard=base.HAZARD, max_run=base.MAX_RUN):
    """BOCPD P(r_t < short) per step (None for t < short)."""
    mass = base.bocpd_short_mass(flags, short=short, hazard=hazard, max_run=max_run)
    return _round([None if t < short else v for t, v in enumerate(mass)])


def calibration_scores(score_lists):
    """All non-None scores from a list of per-stream score lists, sorted ascending."""
    return sorted(v for scores in score_lists for v in scores if v is not None)


def conformal_pvalue(score, calib_sorted):
    """(1 + #{calibration scores >= score}) / (1 + n_cal)."""
    n = len(calib_sorted)
    at_least = n - bisect_left(calib_sorted, score)
    return (1 + at_least) / (1 + n)


def conformal_pvalues(scores, calib_sorted):
    return [None if s is None else conformal_pvalue(s, calib_sorted) for s in scores]


def conformal_alarms(pvalues, alpha=ALPHA, refractory=REFRACTORY):
    """Steps with p <= alpha, each alarm suppressing the next `refractory` steps."""
    alarms = []
    next_ok = 0
    for t, p in enumerate(pvalues):
        if p is not None and p <= alpha and t >= next_ok:
            alarms.append(t)
            next_ok = t + refractory + 1
    return alarms


def score_threshold(calib_sorted, alpha=ALPHA):
    """Smallest calibration-score value whose p-value is <= alpha (the equivalent fixed threshold),
    or None if no observed value reaches it. Information only."""
    for v in sorted(set(calib_sorted)):
        if conformal_pvalue(v, calib_sorted) <= alpha:
            return v
    return None
