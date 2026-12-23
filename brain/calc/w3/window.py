"""A time is a cue like any other, and a cue is worth what it leaves out.

"그저께" leaves eleven of 377 memories: that alone says more than most words. "In 2026" leaves all of them and
says nothing. `power` measures it on the scale of a word's idf (cue overload: a cue loses its force with
the number of memories it is tied to). `spans` finds the words a parsed window has used up, so that "4월" does
not go on to look for a "4"."""

import math
import re

_KO = [re.compile(p) for p in (
    r"오늘|어제|엊그제|그저께|그제",
    r"\d+\s*일\s*전|(?:이틀|사흘|나흘|닷새|엿새|이레|일주일)\s*전",
    r"(?:지난|이번|저번)\s*(?:주말|주|달)",
    r"(?<!\d)(?:1[0-2]|[1-9])\s*월(?:\s*(?:초|중순|말))?(?!\s*\d)",
)]


def spans(text):
    """[(from, to)] of the Korean time expressions the harness reads as a window."""
    out = []
    for p in _KO:
        out.extend((m.start(), m.end()) for m in p.finditer(text))
    return out


def power(n, inside):
    """The idf of a cue that `inside` of `n` memories share."""
    return math.log((n - inside + 0.5) / (inside + 0.5) + 1.0) if n else 0.0
