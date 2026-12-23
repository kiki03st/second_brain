"""Free association: the first word that comes to mind.

Asked for a common, any or an uncommon word, people look through the same links. Only how closely they follow the
strongest ones differs, and that is the gain. A flat gain is what Mednick (1962) took to be the creative mind.
"""

import math
import random

from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind, Task, think

BACK = 0.5  # a link counts half when it runs the other way


def links(memory: Memory, cue: int) -> dict[int, float]:
    out = dict(memory.out("assoc", cue))
    for w, s in memory.into("assoc", cue).items():
        out[w] = out.get(w, 0.0) + BACK * s
    return {w: s for w, s in out.items() if w != cue and s > 0 and memory.vector(w)}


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
