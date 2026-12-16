"""Repair variant of `brain.calc.hs_temporal_kr.parse_window`: 이번 주 and 지난 주말.

Motivation (dev): five T3 dev queries name 이번 주 (this week) or 지난 주말 (last weekend). The
calendar parser has no rule for 이번 주 (no window, so the temporal arm is empty) and reads 지난
주말 as the whole of last week (지난 주 matches first). This variant adds the two rules, with the
store's calendar convention (runs are days, run 1 = Monday 2026-03-02):

  이번 주 = Monday of now's week .. now - 1;  지난 주말 = Saturday..Sunday of the week before now's.

Otherwise it is the calendar parser unchanged (which itself falls back to hs_temporal's rules).
Pure: no clock, no IO.
"""

import datetime
import re

from brain.calc import hs_temporal_kr

_THIS_WEEK = re.compile(r"이번\s*주(?!\s*말)")
_LAST_WEEKEND = re.compile(r"지난\s*주말")


def week_window(text, now, run_1=hs_temporal_kr.RUN_1):
    """The window of 이번 주 or 지난 주말 in `text`, or None."""
    today = hs_temporal_kr.run_date(now, run_1)
    monday = hs_temporal_kr.date_run(today - datetime.timedelta(days=today.weekday()), run_1)
    if _LAST_WEEKEND.search(text):
        return (monday - 2, monday - 1)
    if _THIS_WEEK.search(text):
        return (monday, now - 1)
    return None


def parse_window(text, now_run, run_1=hs_temporal_kr.RUN_1):
    """이번 주 / 지난 주말 if named, else the calendar parser's window; clipped to run 1."""
    w = week_window(text, now_run, run_1)
    if w is None:
        return hs_temporal_kr.parse_window(text, now_run, run_1)
    a, b = max(1, w[0]), max(1, w[1])
    return (min(a, b), max(a, b))
