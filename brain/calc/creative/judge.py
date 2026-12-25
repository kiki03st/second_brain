"""How original would people find an idea for an object, and does it work?

How original it is, is told on the scale of people's marks: 0 is an average answer to the object, 1 a standard deviation above
it. What the signs are worth and the kind of meaning people find original belong together. `tools/build_creative.py` learns
both at once from people's marks and puts them into the memory.

Whether an object does as a thing (`uses.works`) and whether it makes sense that a thing is so (`liken.works`) is told by clues
and by what is asked about and the thing together: something small and hard does as a paperweight and not as a tent. That is a
table of which side of the one meaning goes with which side of the other. The tool learns it from blind raters.
"""

import math
from functools import lru_cache

from brain.calc.creative.memory import Memory, Vector
from brain.calc.creative.words import GRAMMAR, tokens


@lru_cache(maxsize=256)
def known(memory: Memory, object: int) -> tuple[Vector, ...]:
    """What the object is known to be for: its uses in the word sources and the actions people name first."""
    name = memory.texts[object]
    out = [memory.phrase(tokens(use), {name}) for use in memory.uses(object)]
    actions = sorted(memory.out("act", object).items(), key=lambda x: (-x[1], x[0]))[:8]
    return tuple(v for v in out + [memory.vector(a) for a, _ in actions] if v)


def named(memory: Memory, object: int, idea: str) -> tuple[list[int], int, Vector | None]:
    """The words of an idea the memory knows, how many it is made of, and what it means. An entry of the memory is one word."""
    if idea in memory.ids:
        return [memory.ids[idea]], 1, memory.vector(memory.ids[idea])
    own = [w for w in tokens(idea) if w not in GRAMMAR]
    pairs = [memory.ids[p] for a, b in zip(own, own[1:]) for p in (f"{a} {b}", a + b) if p in memory.ids]
    words = [i for w in own if (i := memory.find(w)) and i != object]
    return words + pairs, len(own), memory.phrase(own, {memory.texts[object]})


def signs(memory: Memory, object: int, idea: str) -> tuple[dict[str, float], Vector | None]:
    """All that speaks for and against an idea being original, and its meaning, itself a sign."""
    words, size, v = named(memory, object, idea)
    goes, mine = memory.out("assoc", object), memory.vector(object)
    middle = lambda values: math.fsum(values) / len(values) if values else 3.0
    return {
        "goes": math.log(0.003 + max((goes.get(w, 0.0) for w in words), default=0.0)),  # the object makes people think of it
        "common": middle([memory.freq[w] for w in words]),  # how common its words are
        "solid": middle([memory.conc[w] or 3.0 for w in words]),  # how concrete they are
        "near": math.sumprod(v, mine) if v and mine else 0.0,  # the meanings are near
        "known": max((math.sumprod(v, k) for k in known(memory, object)), default=0.0) if v else 0.0,  # it is like what the object is for
        "fits": memory.alike(object, v) if v else 0.0,  # it asks of the object what it is good for anyway
        "much": math.log1p(size),  # how much is said
    }, v


def scored(mark: dict, found: dict[str, float], v: Vector | None) -> float:
    """What the signs and the meaning are worth by the marks that were learned from."""
    return mark["start"] + math.fsum(mark["signs"][k] * x for k, x in found.items()) + (math.sumprod(mark["meaning"], v) if v else 0.0)


@lru_cache(maxsize=1024)
def mark(memory: Memory, key: str, asked: int) -> dict:
    """What was learned under the key, for one object or quality: which meanings of a thing go with its own."""
    learned, v = memory.about[key], memory.vector(asked)
    return learned | {"meaning": [math.sumprod(side, v) for side in learned["pairs"]] if v else [0.0] * len(learned["pairs"])}


@lru_cache(maxsize=1 << 18)
def new(memory: Memory, object: int, idea: str) -> float:
    """How original people would find this use of the object."""
    return scored(memory.about["new"], *signs(memory, object, idea))
