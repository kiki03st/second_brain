"""Free association: the first word that comes to mind.

Asked for a common, any or an uncommon word, people look through the same links. Only how closely they follow the
strongest ones differs, and that is the gain. A flat gain is what Mednick (1962) took to be the creative mind. Benedek
and Neubauer (2013, 10.1002/jocb.35) found no such difference between more and less creative people.
"""

import math
import random
from functools import lru_cache

from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind, Task, think

BACK = 0.5  # a link counts half when it runs the other way
CLOSE = 12.0  # how much more easily a word comes to mind the nearer its meaning is
FEW = 200  # words that come to mind by meaning alone


def told(memory: Memory, cue: int) -> dict[int, float]:
    """What people say when they hear the word, and what makes them say it."""
    out = dict(memory.out("assoc", cue))
    for w, s in memory.into("assoc", cue).items():
        out[w] = out.get(w, 0.0) + BACK * s
    return {w: s for w, s in out.items() if w != cue and s > 0 and memory.vector(w)}


@lru_cache(maxsize=4096)
def by_meaning(memory: Memory, cue: int) -> dict[int, float]:
    """What comes to mind where nobody was asked: words near in meaning, those first that come to mind easily anyway. All
    together 1, as the answers of all people are."""
    weight = {w: s * math.exp(CLOSE * memory.near(cue, w)) for w, s in memory.reminders.items() if w != cue and memory.vector(w)}
    top = sorted(weight, key=lambda w: (-weight[w], w))[:FEW] if memory.vector(cue) else []
    whole = sum(weight[w] for w in top)
    return {w: weight[w] / whole for w in top}


def links(memory: Memory, cue: int) -> dict[int, float]:
    out = told(memory, cue)
    if not memory.out("assoc", cue):  # the norms never asked about it
        for w, s in by_meaning(memory, cue).items():
            out[w] = out.get(w, 0.0) + s
    return out


def say(memory: Memory, cue: int, mind: Mind, rng: random.Random) -> str:
    """One answer."""
    task = Task({"links": links(memory, cue)}, lambda w: 1.0, lambda a, b: 0.0)
    return memory.texts[think(task, mind, rng=rng, enough=1)[0].word]


def farness(memory: Memory, cue: int, gain: float) -> float:
    """Mean distance of meaning between the cue and what comes to mind at this gain."""
    field = links(memory, cue)
    top = max(field.values())
    weight = {w: (s / top) ** gain for w, s in field.items()}
    return 1.0 - sum(x * memory.near(cue, w) for w, x in weight.items()) / sum(weight.values())
