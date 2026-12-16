"""Repair variant of `brain.calc.om_recency.recency`: a half-life of 25 runs instead of 50.

Motivation (dev): update queries where an older version of a fact outscores the newer one.
Only the constant changes; floor, weight and the score are the original's.
"""

from brain.calc import om_recency

HALF_LIFE = 25


def recency(now_run, last_run, half_life=HALF_LIFE, floor=om_recency.RECENCY_FLOOR):
    """0.5 ** (age / half_life), never below `floor`."""
    return om_recency.recency(now_run, last_run, half_life, floor)
