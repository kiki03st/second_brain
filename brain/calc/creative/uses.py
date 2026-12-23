"""New uses for an object: what could it stand in for?

Four ways to come up with one, after the strategies people report (Gilhooly 2007):

    seen    what people turned other objects into
    does    things one can do much the same with
    comes   what the object makes people think of
    shares  things of the same stuff, with the same parts or the same properties

Every way gives things with a strength. What is said has to work: many other objects served as it, one can do
much the same with the object, and it is new.
"""

import math
import random
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import judge
from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind, Task, soft, think

WAYS = ("seen", "does", "comes", "shares")
WIDE = 300  # things a way brings to mind at most
LIKE = 8  # how much more an object counts the more it is like the one asked about
WEIGHTS = {  # `clues` says what they are
    "start": 0.9, "told": 1.0, "alike": 1.0, "body": 0.1, "larger": -0.2, "common": -0.2, "new": 1.25,
}


@dataclass(frozen=True)
class Idea:
    time: int  # the turn, from 1
    way: str
    thing: str
    worth: float  # 0 to 1, what the judge made of it
    new: float  # judge's scale, 0 is an average answer of people


def widest(field: Mapping[int, float]) -> dict[int, float]:
    return dict(sorted(field.items(), key=lambda x: (-x[1], x[0]))[:WIDE])


@lru_cache(maxsize=512)
def turned_into(memory: Memory, object: str) -> dict[int, float]:
    """For every thing how much people turned other objects into it. An object that is like this one counts more; what
    people said about the object itself is left out."""
    me = memory.find(object)
    like = {o: math.exp(LIKE * memory.near(me, memory.find(o))) for o in memory.objects if o != object}
    whole = sum(like.values())
    out = {}
    for thing, seen in memory.turned.items():
        told = sum(like[o] * math.log1p(n) for o, (n, _) in seen.items() if o in like)
        if told and thing in memory.things:
            out[thing] = told / whole
    return out


def seen(memory: Memory, object: int) -> dict[int, float]:
    return {t: told for t, told in turned_into(memory, memory.texts[object]).items() if t != object}


def does(memory: Memory, object: int) -> dict[int, float]:
    doing = memory.doing(object)
    return {t: math.exp(5 * (doing(memory.vector(t), size) - 1)) for t, size in memory.things.items() if t != object}


def comes(memory: Memory, object: int) -> dict[int, float]:
    out: dict[int, float] = {}
    for kind, weight in (("assoc", 5.0), ("comp", 0.3), ("rel", 0.1)):
        for links in (memory.out(kind, object), memory.into(kind, object)):
            for t, w in links.items():
                if t in memory.things and t != object:
                    out[t] = out.get(t, 0.0) + weight * w
    return out


def shares(memory: Memory, object: int) -> dict[int, float]:
    out: dict[int, float] = {}
    for kind in ("made", "part", "prop"):
        for trait, w in memory.out(kind, object).items():
            alike = memory.into(kind, trait)
            for t, x in alike.items():
                if t in memory.things and t != object:
                    out[t] = out.get(t, 0.0) + w * x / math.log(2 + len(alike))
    return out


FINDERS = {"seen": seen, "does": does, "comes": comes, "shares": shares}


def itself(memory: Memory, object: int, thing: int) -> bool:
    """The object under another name ("bulb" for "lightbulb"): no new use."""
    name, other = (memory.texts[i].replace(" ", "") for i in (object, thing))
    return name.endswith(other) or other == name + "s"


@lru_cache(maxsize=512)
def fields(memory: Memory, object: int) -> dict[str, dict[int, float]]:
    return {way: widest({t: s for t, s in find(memory, object).items() if not itself(memory, object, t)}) for way, find in FINDERS.items()}


@lru_cache(maxsize=1 << 18)
def clues(memory: Memory, object: int, thing: int) -> dict[str, float]:
    """All that speaks for and against the thing as a use of the object."""
    v, mine, its = memory.vector(thing), memory.body(object), memory.body(thing)
    return {
        "told": math.log(turned_into(memory, memory.texts[object]).get(thing, 0.0) + 0.01),  # people turned others into it
        "alike": memory.doing(object)(v, memory.things[thing]) if v else 0.0,  # one can do much the same with both
        "body": -math.dist(mine, its),  # of a size and of a stuff
        "larger": max(0.0, its[0] - mine[0]),  # than the object
        "common": memory.freq[thing],  # a common word comes to mind because it is common, not because it would work
        "new": judge.new(memory, object, memory.texts[thing]),
    }


def worth(memory: Memory, object: int, thing: int, weights: Mapping[str, float] = WEIGHTS) -> float:
    """What the thing is worth as a use of the object, 0 to 1: does it work, is it new."""
    return soft(2 * (weights["start"] + sum(weights[k] * x for k, x in clues(memory, object, thing).items())))


def like(memory: Memory, a: int, b: int) -> float:
    """1 for two words for one thing, 0 for things that are merely related."""
    return max(0.0, (memory.near(a, b) - 0.6) / 0.4)


def imagine(memory: Memory, object: int, mind: Mind, time: float = math.inf, rng: random.Random | None = None,
            enough: int | None = None, cut: Collection[str] = (), weights: Mapping[str, float] = WEIGHTS) -> list[Idea]:
    """Ideas in the order they are said."""
    task = Task(
        fields(memory, object), lambda t: worth(memory, object, t, weights),
        lambda a, b: like(memory, a, b), lambda t: memory.out("assoc", t),
    )
    found = think(task, mind, time, rng, enough, cut)
    return [Idea(f.time, f.way, memory.texts[f.word], f.worth, clues(memory, object, f.word)["new"]) for f in found if f.said]
