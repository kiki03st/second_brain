"""Repair variant of `brain.calc.hs_temporal.parse_window`: Korean calendar expressions.

The original parser only knows run expressions (실행 N, 최근 K번, 지난 실행, ...). This variant
first tries everyday expressions, then falls back to the original rules unchanged:

  오늘 = [now]; 어제 = [now-1]; 그저께 / 그제 / 이틀 전 = [now-2]; N일 전, 사흘/나흘/닷새/엿새 전,
  일주일 전 = [now-N]; 지난주 = Monday..Sunday of the week before now's week; 지난달 = the calendar
  month before now's month; N월 = calendar month N (of now's year, or the year before when N is
  after now's month).

Runs are days: run 1 is `run_1` (the store's calendar; the default is the combination
benchmark's, Monday 2026-03-02). Windows are clipped to runs >= 1. Pure: no clock, no IO.
"""

import datetime
import re

from brain.calc import hs_temporal

RUN_1 = datetime.date(2026, 3, 2)

_NUM_DAYS = {"이틀": 2, "사흘": 3, "나흘": 4, "닷새": 5, "엿새": 6, "이레": 7, "일주일": 7}


def run_date(run, run_1=RUN_1):
    return run_1 + datetime.timedelta(days=run - 1)


def date_run(day, run_1=RUN_1):
    return (day - run_1).days + 1


def _month_window(year, month, run_1):
    first = datetime.date(year, month, 1)
    nxt = datetime.date(year + (month == 12), month % 12 + 1, 1)
    return date_run(first, run_1), date_run(nxt, run_1) - 1


def calendar_window(text, now, run_1=RUN_1):
    """The window of the first calendar expression found in `text`, or None."""
    if "오늘" in text:
        return (now, now)
    if "어제" in text:
        return (now - 1, now - 1)
    if "그저께" in text or "그제" in text:
        return (now - 2, now - 2)
    m = re.search(r"(\d+)\s*일\s*전", text)
    if m:
        n = int(m.group(1))
        return (now - n, now - n)
    m = re.search(r"(이틀|사흘|나흘|닷새|엿새|이레|일주일)\s*전", text)
    if m:
        n = _NUM_DAYS[m.group(1)]
        return (now - n, now - n)
    today = run_date(now, run_1)
    if re.search(r"지난\s*주", text):
        monday = today - datetime.timedelta(days=today.weekday() + 7)
        return (date_run(monday, run_1), date_run(monday, run_1) + 6)
    if re.search(r"지난\s*달", text):
        y, mth = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        return _month_window(y, mth, run_1)
    m = re.search(r"(?<!\d)(1[0-2]|[1-9])\s*월(?!\s*\d)", text)
    if m:
        mth = int(m.group(1))
        y = today.year if mth <= today.month else today.year - 1
        return _month_window(y, mth, run_1)
    return None


def parse_window(text, now_run, run_1=RUN_1):
    """A calendar window if one is named, else the original parser's window; clipped to run 1."""
    w = calendar_window(text, now_run, run_1)
    if w is None:
        return hs_temporal.parse_window(text, now_run)
    a, b = max(1, w[0]), max(1, w[1])
    return (min(a, b), max(a, b))
