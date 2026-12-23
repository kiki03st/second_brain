"""What was said before a turn belongs to what the turn says.

An answer in a talk leaves out what its question has just said: "Some fun ones like charades" answers "What
games did you all play?", which follows "I had a picnic with some friends from church". `carried` gives a
turn the words of the turns before it, fading with distance (never of the turns after it). `echo` uses
the talk's own question: when the other speaker asked, one turn before, what is being asked now, the reply
holds the answer, and what stood before that question did not."""

import re

import numpy as np

_KO = {"언제": "when", "며칠": "when", "몇": "count", "얼마": "count", "누구": "who", "누": "who", "어디": "where",
       "무엇": "what", "뭐": "what", "무슨": "what", "어느": "what", "어떤": "what", "어떻": "how", "어떠": "how",
       "왜": "why"}
_EN = re.compile(r"\b(?:(how\s+(?:many|much|long|often|old))|(what\s+(?:time|day|date|month|year)|when)|(where)|(why)|"
                 r"(who|whom|whose)|(what|which)|(how))\b", re.IGNORECASE)
_GROUP = (None, "count", "when", "where", "why", "who", "what", "how")


def kinds(text, forms=()):
    """The kinds of question words in a text: when, count, who, where, what, how, why."""
    out = {_KO[w] for w in forms if w in _KO}
    for m in _EN.finditer(text):
        out.add(_GROUP[m.lastindex])
    return frozenset(out)


def carried(own, before, fade):
    """terms x turns: 1 where a turn holds the term, else fade ** j when the turn j steps before it does.
    `own`: terms x turns (bool); `before`: one array per step, the position of the turn j steps back or -1."""
    out = own.astype(float)
    pad = np.concatenate([out, np.zeros((len(out), 1))], axis=1)
    for j, back in enumerate(before, 1):
        out = np.maximum(out, fade ** j * pad[:, back])
    return out


def fresh(new, half):
    """Share in [0, 1) of a turn's new information, `half` where it equals the store's typical amount."""
    return new / (new + half) if half > 0 else np.zeros_like(new)
