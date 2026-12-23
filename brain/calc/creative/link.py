"""Remote associates: one word that goes with every cue ("cottage, swiss, cake" gives "cheese").

People guess from one cue at a time and then check the others (Smith, Huber and Vul 2013). A cue's field
is every word that goes with it; a guess works when it goes with all cues.
"""

import math
import random
from collections.abc import Mapping, Sequence

from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Find, Mind, think

GOES = {"comp": (1.0, 1.0), "assoc": (5.0, 3.0), "pair": (0.5, 0.5)}  # kind: weight from the cue, weight to the cue
SLACK = 0.3  # what a cue without any link still counts


def goes_with(memory: Memory, cue: str, weights: Mapping[str, tuple[float, float]] = GOES) -> dict[int, float]:
    """How well each word goes with the cue. Two-word entries are left out: the answer is one word."""
    i = memory.find(cue)
    if i is None:
        return {}
    out: dict[int, float] = {}
    for kind, (ahead, back) in weights.items():
        one, other = memory.out(kind, i), memory.into(kind, i)
        for w in one.keys() | other.keys():
            a, b = ahead * one.get(w, 0.0), back * other.get(w, 0.0)
            out[w] = out.get(w, 0.0) + (a + b if kind == "assoc" else max(a, b))
    return {w: s for w, s in out.items() if w != i and " " not in memory.texts[w]}


def fit(fields: Sequence[Mapping[int, float]], word: int, slack: float = SLACK) -> float:
    """How well the word goes with all cues together, as a sum of logs."""
    return sum(math.log(slack + f.get(word, 0.0)) for f in fields)


def answers(memory: Memory, cues: Sequence[str], n: int = 10) -> list[tuple[str, float]]:
    """The words that go best with all cues, best first."""
    fields = [goes_with(memory, c) for c in cues]
    skip = {memory.find(c) for c in cues}
    scored = {w: fit(fields, w) for w in set().union(*fields) - skip}
    best = sorted(scored, key=lambda w: (-scored[w], w))[:n]
    return [(memory.texts[w], scored[w]) for w in best]


def guess(memory: Memory, cues: Sequence[str], mind: Mind, steps: int, rng: random.Random) -> list[Find]:
    """Guesses in the order they come to mind, up to the first one that is good enough."""
    fields = {c: goes_with(memory, c) for c in cues}
    known = list(fields.values())
    skip = {memory.find(c) for c in cues}
    best = max((fit(known, w) for w in set().union(*known) - skip), default=0.0)

    def works(word: int, said: Sequence[int]) -> float:
        return 0.0 if word in skip else math.exp(fit(known, word) - best)

    return think(fields, works, memory.near, mind, steps, rng, enough=1)
