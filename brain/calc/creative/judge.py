"""What an idea for an object is worth: is it new, and has it to do with the object at all?

`new` is on the scale of people's ratings (0 is their average, 1 a standard deviation above). Its weights come from
the rated answers of people for sixteen objects. `suits` is a chance, learned by telling the answers for an object from
answers for the fifteen others (`bench/creative_settings.py` learns both again).
"""

import math
from collections.abc import Sequence
from functools import lru_cache

from brain.calc.creative.memory import Memory, Vector
from brain.calc.creative.think import soft
from brain.calc.creative.words import GRAMMAR, tokens

WEIGHTS = {  # signal: weight
    "far": 0.84,  # distance of meaning between object and idea
    "known": -0.52,  # likeness to what the object is known to be for
    "much": 0.61,  # how much is said, log of the words with a meaning of their own
    "solid": 0.20,  # how concrete the words are
    "fits": -0.81,  # how much the idea asks of the object what it is good for anyway
    "taste": 0.47,  # meaning of the kind that people rate as original
}
START = -2.22
SUITS = {  # signal: weight
    "near": 3.70,  # the meanings are near
    "body": 0.14,  # of a size and of a stuff
    "act": 1.72,  # root of the share of people who name the idea's words when asked what one can do with the object
    "assoc": 2.41,  # root of the share of people who think of one when they hear the other
}
SUITS_START = -0.93


@lru_cache(maxsize=256)
def known(memory: Memory, object: int) -> tuple[Vector, ...]:
    """What the object is known to be for: its uses in the word sources and the actions people name first."""
    name = memory.texts[object]
    out = [memory.phrase(tokens(use), {name}) for use in memory.uses(object)]
    actions = sorted(memory.out("act", object).items(), key=lambda x: (-x[1], x[0]))[:8]
    return tuple(v for v in out + [memory.vector(a) for a, _ in actions] if v)


def signals(memory: Memory, object: int, words: Sequence[str], taste: Sequence[float] | None = None) -> dict[str, float]:
    """`taste` replaces the learned direction, for checks that leave an object out."""
    own = [w for w in words if w not in GRAMMAR]
    solid = [c for w in own if (i := memory.find(w)) and (c := memory.conc[i]) > 0]
    v = memory.phrase(words, {memory.texts[object]})
    out = {"far": 1.0, "known": 0.0, "much": math.log1p(len(own)), "solid": sum(solid) / len(solid) if solid else 3.0, "fits": 0.0, "taste": 0.0}
    if v:
        mine = memory.vector(object)
        out["far"] = 1.0 - (math.sumprod(v, mine) if mine else 0.0)
        out["known"] = max((math.sumprod(v, k) for k in known(memory, object)), default=0.0)
        out["fits"] = memory.alike(object, v)
        out["taste"] = math.sumprod(v, taste or memory.about["taste"])
    return out


@lru_cache(maxsize=1 << 18)
def new(memory: Memory, object: int, idea: str) -> float:
    """How original people would find this use of the object."""
    s = signals(memory, object, tokens(idea))
    return START + sum(WEIGHTS[k] * x for k, x in s.items())


def belongs(memory: Memory, object: int, idea: str) -> dict[str, float]:
    """The signals of `suits`, none when the idea has no word with a meaning."""
    name = memory.texts[object]
    words = [i for w in tokens(idea) if w not in GRAMMAR and w != name and (i := memory.find(w))]
    v = memory.phrase(tokens(idea), {name})
    if not v:
        return {}
    body = [math.sumprod(axis, v) - middle for axis, middle in memory.about["body"].values()]
    does, ahead, back = memory.out("act", object), memory.out("assoc", object), memory.into("assoc", object)
    return {
        "near": math.sumprod(v, memory.vector(object) or [0.0] * len(v)),
        "body": -math.dist(memory.body(object), body),
        "act": max((does.get(i, 0.0) for i in words), default=0.0) ** 0.5,
        "assoc": max((ahead.get(i, 0.0) + back.get(i, 0.0) for i in words), default=0.0) ** 0.5,
    }


def suits(memory: Memory, object: int, idea: str) -> float:
    """Chance that the idea was meant for this object and not for another one."""
    s = belongs(memory, object, idea)
    return soft(SUITS_START + sum(SUITS[k] * x for k, x in s.items())) if s else 0.0
