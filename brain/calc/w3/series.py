"""The end of a series: "the last time I ..." asks for the newest of the memories on one topic.

The topic is what is left of a question without its cue ("가장 최근", "마지막"), its predicate and the noun
that names the gap; each word counts as much as it is expected to be in a memory (expect.py). The series
are the memories that hold nearly as much of the topic as any memory does. Its newest member answers."""

import re

import numpy as np

_KO_LAST = frozenset(("마지막",))
_EN_LAST = re.compile(r"\b(?:(?:the\s+)?last\s+time|most\s+recent(?:ly)?|latest|newest)\b", re.IGNORECASE)


def asks_for_last(text, forms):
    """Cues of the end of a series that the harness's present-tense cues leave out."""
    return any(w in _KO_LAST for w in forms) or bool(_EN_LAST.search(text))


def newest(topic, days, score, share):
    """Position of the newest memory whose `topic` coverage is at least `share` of the best one, or None
    without any; of several on that day the one with the higher `score`, then the later one."""
    top = topic.max(initial=0.0)
    if top <= 0:
        return None
    members = np.nonzero(topic >= share * top - 1e-12)[0]
    return int(max(members, key=lambda d: (days[d], score[d], d)))
