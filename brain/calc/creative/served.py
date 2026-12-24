"""What an object served as, and what things like it did.

Texts say what served as what in earnest, people say what they would turn a thing into. Two things are alike when they mean
much the same or did the same jobs. What one served as, the other may serve as too: the more alike they are, the more this
counts, and what the object served as itself counts most.
"""

import math
from functools import lru_cache

from brain.calc.creative.memory import Memory

LIKE = 16  # how much more another object counts the more it is like the one asked about
NEAREST = 400  # other objects that count at most


@lru_cache(maxsize=512)
def likest(memory: Memory, object: int, source: str) -> dict[int, float]:
    """The other objects the source knows a use of that are most like this one, with what each counts, all together 1."""
    jobs = memory.jobs(object)
    alike = {x: memory.near(object, x) + jobs.get(x, 0.0) for x in memory.served_by[source] if x != object}
    top = sorted(alike, key=lambda x: (-alike[x], x))[:NEAREST]
    weight = {x: math.exp(LIKE * alike[x]) for x in top}
    whole = sum(weight.values())
    return {x: w / whole for x, w in weight.items()}


@lru_cache(maxsize=512)
def carried(memory: Memory, object: int, source: str) -> dict[int, float]:
    """How much objects like this one served as each thing. What is known of the object itself is left out."""
    out: dict[int, float] = {}
    for x, weight in likest(memory, object, source).items():
        for thing, n in memory.served(source, x).items():
            out[thing] = out.get(thing, 0.0) + weight * math.log1p(n)
    return out


def known(memory: Memory, object: int, source: str) -> dict[int, float]:
    """Both together, as a count of texts or of people."""
    mine, lent = memory.served(source, object), carried(memory, object, source)
    return {t: math.expm1(lent.get(t, 0.0) + math.log1p(mine.get(t, 0))) for t in lent.keys() | mine.keys()}
