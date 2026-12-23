"""An explicit calendar date in a question, read as a window of days.

A memory carries the day it was written; a question often names the day it asks about ("on 9 November,
2022", "in July 2023", "2026년 6월 3일"). `find(text, epoch, last)` returns (start day, end day, spans):
days are numbered from the store's first day (epoch = day 1), `spans` are the character ranges the
date expression covers, so its words can leave the lexical query. None when the text names no date,
when the date misses the store's days [1, last], or when the window holds every day of the store.
"""

import calendar
import datetime
import re

_MONTHS = {m.lower(): k for k, m in enumerate(calendar.month_name) if m}
_MONTHS.update({m.lower(): k for k, m in enumerate(calendar.month_abbr) if m and m != "May"})
_MONTHS["sept"] = 9
_M = "(?P<m>" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\.?"
_D = r"(?P<d>\d{1,2})(?:st|nd|rd|th)?"
_Y = r"(?P<y>(?:19|20)\d\d)"
_PART = r"(?:(?P<part>early|mid|middle of|late|the beginning of|the end of)[\s-]+)?"
_I = re.IGNORECASE
_FORMS = [
    re.compile(rf"\b{_D}\s+(?:of\s+)?{_M},?\s+{_Y}\b", _I),
    re.compile(rf"\b{_M}\s+{_D},?\s+{_Y}\b", _I),
    re.compile(rf"\b{_PART}{_M},?\s+(?:of\s+)?{_Y}\b", _I),
    re.compile(rf"\b{_D}\s+(?:of\s+)?{_M}\b", _I),
    re.compile(rf"\b{_M}\s+{_D}\b(?!\s*(?:am|pm|:))", _I),
    re.compile(rf"\b(?:in|during|of|since|until|by)\s+{_PART}{_M}\b", _I),
    re.compile(rf"\b(?:in|during|of|since|until|by)\s+(?:the\s+year\s+)?{_Y}\b", _I),
    re.compile(r"(?P<y>(?:19|20)\d\d)\s*년\s*(?P<m>\d{1,2})\s*월\s*(?P<d>\d{1,2})\s*일"),
    re.compile(r"(?P<y>(?:19|20)\d\d)\s*년\s*(?P<m>\d{1,2})\s*월"),
    re.compile(r"(?<!\d)(?P<m>\d{1,2})\s*월\s*(?P<d>\d{1,2})\s*일"),
]
_BEFORE = re.compile(r"\b(?:before|by|until|till|as of|prior to)\s+(?:the\s+)?$", _I)
_AFTER = re.compile(r"\b(?:after|since|from)\s+(?:the\s+)?$", _I)
_WEEK_BEFORE = re.compile(r"\bthe\s+week(?:end)?\s+(?:before|prior to)\s+(?:the\s+)?$", _I)
_WEEK_OF = re.compile(r"\b(?:the\s+)?week(?:end)?\s+of\s+(?:the\s+)?$", _I)
_PARTS = {"early": (1, 10), "the beginning of": (1, 10), "mid": (11, 20), "middle of": (11, 20),
          "late": (21, 31), "the end of": (21, 31)}


def _span_days(groups, year):
    """(first date, last date) of a parsed expression in `year`, or None for an impossible date."""
    m = groups.get("m")
    if m is None:
        return datetime.date(year, 1, 1), datetime.date(year, 12, 31)
    m = int(m) if m.isdigit() else _MONTHS[m.lower()]
    if not 1 <= m <= 12:
        return None
    end = calendar.monthrange(year, m)[1]
    if groups.get("d"):
        d = int(groups["d"])
        return (datetime.date(year, m, d),) * 2 if 1 <= d <= end else None
    lo, hi = _PARTS.get((groups.get("part") or "").lower(), (1, end))
    return datetime.date(year, m, lo), datetime.date(year, m, min(hi, end))


def find(text, epoch, last):
    """(start day, end day, [(from, to) character spans]) or None; see the module docstring."""
    base = datetime.date.fromisoformat(epoch)
    final = base + datetime.timedelta(days=last - 1)
    for form in _FORMS:
        m = form.search(text)
        if not m:
            continue
        g = m.groupdict()
        years = [int(g["y"])] if g.get("y") else range(base.year, final.year + 1)
        for year in years:
            days = _span_days(g, year)
            if days is None:
                continue
            a, b = ((d - base).days + 1 for d in days)
            head = text[:m.start()]
            start = m.start()
            for rule, make in ((_WEEK_BEFORE, lambda: (a - 7, a - 1)), (_WEEK_OF, lambda: (a, b + 6)),
                               (_BEFORE, lambda: (-10 ** 6, b)), (_AFTER, lambda: (a, 10 ** 6))):
                k = rule.search(head)
                if k:
                    a, b = make()
                    start = k.start()
                    break
            a, b = max(a, 1), min(b, last)
            if a <= b and (a > 1 or b < last):
                return a, b, [(start, m.end())]
        return None
    return None


def strip(text, spans):
    """`text` with the spans blanked out (same length)."""
    for a, b in spans:
        text = text[:a] + " " * (b - a) + text[b:]
    return text


def nearness(runs, window, lag=7.0, fade=7.0):
    """Per memory: 1 when its day falls in the window or up to `lag` days after it (people talk about
    an event soon after it happened), then falling linearly to 0 over `fade` more days; before the
    window it falls over `fade` days. A memory without a day scores 0."""
    a, b = window
    out = []
    for r in runs:
        if r is None:
            out.append(0.0)
        elif r < a:
            out.append(max(0.0, 1.0 - (a - r) / fade))
        else:
            out.append(max(0.0, min(1.0, 1.0 - (r - b - lag) / fade)))
    return out
