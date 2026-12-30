"""The judge of new uses asked the other way round: what else would do as a chair, and would a sock do as a bag?

What would do as a chair is known by heart of the common objects. Of others texts tell or people say that they served as one, and some are near
to it in meaning. Whether one would do, and how original that is, says the judge of `uses.py`. Nothing here is learned for itself. Who asks for a
stand-in wants one that does, so both count alike (source: design), and how surprising it is does not count: that is told of the thing looked for,
and here it is one and the same.

An idea that somebody else has had is weighed in the same way. Something that is to be done with a thing is judged by what is there for it:
who keeps clothes in a refrigerator uses it as a closet.
"""

import math
from collections.abc import Callable, Collection
from functools import lru_cache

from brain.calc.creative import needed, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.stage import FOOD, countable, named, plain
from brain.calc.creative.think import Mind, Task, choosy

LOOKED = 8  # objects not known by heart that are looked at for what texts tell of them, and as many for what people say: to judge one takes long
DOES = 0.15  # what does as the thing at least as surely as so many of people's own answers do. For an umbrella there is little that would
KIN = 0.75  # what means nearly the same is no other thing: a couch for a sofa
THERE = 0.8  # of the things there for a deed those as good as this against the best
ANY = frozenset(named("any_tool"))  # what is there for anything tells nothing of the deed


@lru_cache(maxsize=256)
def ways(memory: Memory, thing: int) -> dict[str, dict[int, float]]:
    """What would do as the thing, by where one knows it from, and how strongly it comes to mind."""
    spread = lambda i: memory.cat[i] == FOOD and countable(memory, i) == "mass"  # a spoon of honey is none made of it
    fit = lambda i: plain(memory, i) and not spread(i) and not uses.itself(memory, i, thing) and not uses.itself(memory, thing, i) and memory.near(i, thing) < KIN
    does = lambda i: uses.sure(memory, i, thing) >= DOES
    by_heart = [i for i, in memory.db.execute("select thing from tried where use = ? order by thing", (thing,))]
    out = {"heart": {i: uses.sure(memory, i, thing) for i in by_heart if fit(i) and does(i)}, "near": {i: sure for sure, i in needed.stand_ins(memory, thing) if sure >= DOES and fit(i)}}
    for source in ("text", "people"):
        rows = memory.db.execute("select thing, n from served where source = ? and use = ? order by n desc, thing", (source, thing)).fetchall()
        told = [(i, n) for i, n in rows if fit(i)]
        new = {i for i, n in [(i, n) for i, n in told if i not in by_heart and n > 1][:LOOKED] if does(i)}
        out[source] = {i: math.log1p(n) for i, n in told if i in out["heart"] or i in out["near"] or i in new}
    return out


def weighed(memory: Memory, thing: int, cut: Collection[str] = ()) -> Callable[[int], float]:
    """What one is worth in the place of the thing: how original it is and how sure it is to do."""
    asks = [of for of, needs in ((uses.original, "new"), (uses.sure, "works")) if needs not in cut]
    return lambda i: math.prod(of(memory, i, thing) for of in asks) ** (1 / max(1, len(asks)))


def imagine(memory: Memory, thing: int, mind: Mind, enough: int, cut: Collection[str] = ()) -> list[uses.Idea]:
    """What else would do as the thing, in the order it is said."""
    alike = lru_cache(maxsize=None)(lambda a, b: uses.like(memory, a, b))
    found = choosy(Task(ways(memory, thing), lru_cache(maxsize=None)(weighed(memory, thing, cut)), alike), mind, enough, cut=cut, bars=uses.FINELY)
    return [uses.Idea(f.time, f.way, memory.texts[f.word], f.worth, uses.new(memory, f.word, thing)) for f in found if f.said]


def doing(memory: Memory, object: int, act: str) -> int | None:
    """What a thing is used as with which one does something: a refrigerator in which one keeps clothes is a closet."""
    verb, _, what = act.partition(" ")
    there = [(w, i) for w, i in needed.serving(memory, verb, what) if i in memory.things and i != object and memory.texts[i] not in ANY]
    return max((i for w, i in there if w >= THERE * there[0][0]), key=lambda i: (uses.sure(memory, object, i), -i), default=None)
