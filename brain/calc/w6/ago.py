"""Days counted back from the question: "two weeks ago", "last Friday", "in the past month".

Days are run numbers, 1 is the first day of the store; `now` is the day of the question, `weekday` what day of the week it
is (0 = Monday), None when unknown. "How many days ago" asks for the number and names no day.
"""

import re

_I = re.IGNORECASE
_NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "couple": 2, "few": 3, "한": 1, "두": 2, "세": 3, "네": 4, "일": 7, "이": 14}
_DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
_LONG = {"day": 1, "week": 7, "month": 30, "year": 365, "일": 1, "주": 7, "개월": 30, "달": 30, "년": 365}
_SLACK = {"day": 1, "week": 3, "month": 9, "year": 45, "일": 1, "주": 3, "개월": 9, "달": 9, "년": 45}
_AGO = re.compile(r"(?<!many\s)(?<!much\s)\b(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|a\s+couple\s+of|a\s+few)\s+(day|week|month|year)s?\s+ago\b", _I)
_KO_AGO = re.compile(r"(?<!몇\s)(\d+|한|두|세|네)\s*(일|주|개월|달|년)(?:일)?\s*전")
_SINCE = re.compile(r"\b(?:in|over|during|within|for)?\s*(?:the\s+)?(?:past|last)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten|few|couple\s+of)?\s*(day|week|month|year)s?\b", _I)
_LAST_DAY = re.compile(r"\b(?:last|this\s+past)\s+(" + "|".join(_DAYS) + r")\b", _I)
_LAST_END = re.compile(r"\b(?:last|this\s+past)\s+weekend\b", _I)
_YESTERDAY = re.compile(r"\byesterday\b|어제", _I)


def number(word):
    w = word.lower().split()
    w = [x for x in w if x != "of"]
    w = w[-1] if w else "one"
    return int(w) if w.isdigit() else _NUM.get(w, 1)


def window(text, now, weekday=None):
    """(first day, last day) the question points to, or None."""
    m = _AGO.search(text) or _KO_AGO.search(text)
    if m:
        unit = m.group(2).lower()
        back, slack = number(m.group(1)) * _LONG[unit], _SLACK[unit]
        since = re.search(r"\bsince\b", text[:m.start()], _I)
        return now - back - slack, now if since else now - back + slack
    if _YESTERDAY.search(text):
        return now - 1, now - 1
    m = _LAST_DAY.search(text)
    if m and weekday is not None:
        back = (weekday - _DAYS.index(m.group(1).lower())) % 7 or 7
        return now - back, now - back
    if _LAST_END.search(text):
        back = (weekday - 5) % 7 or 7 if weekday is not None else 5
        return now - back, now - back + 1
    m = _SINCE.search(text)
    if m:
        return now - number(m.group(1) or "one") * _LONG[m.group(2).lower()] - _SLACK[m.group(2).lower()], now
    return None


def nearness(days, span, fade=4.0):
    """1 inside the span, falling to 0 over `fade` days on both sides."""
    a, b = span
    off = [max(a - d, d - b, 0) for d in days]
    return [max(0.0, 1.0 - o / fade) for o in off]
