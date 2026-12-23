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
from brain.calc.creative.think import Mind, soft, think

WAYS = ("seen", "does", "comes", "shares")
WIDE = 300  # things a way brings to mind at most
WEIGHTS = {"start": 3.3, "often": 1.0, "share": 0.5, "alike": 3.0, "plain": 0.0, "new": 0.5}  # `clues` says what they are


@dataclass(frozen=True)
class Idea:
    time: int  # how many things had come to mind by then
    way: str
    thing: str
    worth: float  # 0 to 1, what the judge made of it
    new: float  # judge's scale, 0 is an average answer of people


def widest(field: Mapping[int, float]) -> dict[int, float]:
    return dict(sorted(field.items(), key=lambda x: (-x[1], x[0]))[:WIDE])


@lru_cache(maxsize=4096)
def turned_into(memory: Memory, object: str) -> dict[int, tuple[float, float]]:
    """For every thing the share of other objects people turned into it, and its mean share of their answers.
    What people said about the object itself is left out."""
    others = [o for o in memory.objects if o != object]
    size = dict.fromkeys(others, 0.0)
    for seen in memory.turned.values():
        for o, (n, _) in seen.items():
            if o in size:
                size[o] += math.log1p(n)
    out = {}
    for thing, seen in memory.turned.items():
        told = [o for o in seen if o in size]
        if told and thing in memory.things:
            out[thing] = len(told) / len(others), sum(math.log1p(seen[o][0]) / size[o] for o in told) / len(others)
    return out


def seen(memory: Memory, object: int) -> dict[int, float]:
    return {t: often * share**0.5 for t, (often, share) in turned_into(memory, memory.texts[object]).items() if t != object}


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
    """All that speaks for the thing as a use of the object."""
    often, share = turned_into(memory, memory.texts[object]).get(thing, (0.0, 0.0))
    v = memory.vector(thing)
    return {
        "often": math.log(often + 0.02),  # how many other objects people turned into it
        "share": math.log(share + 1e-4),  # how much of their answers it was
        "alike": memory.doing(object)(v, memory.things[thing]) if v else 0.0,  # one can do much the same with both
        "plain": memory.freq[thing],  # how common its name is; "tool" says less than "crowbar"
        "new": judge.new(memory, object, memory.texts[thing]),
    }


def like(memory: Memory, a: int, b: int) -> float:
    """1 for two words for one thing, 0 for things that are merely related."""
    return max(0.0, (memory.near(a, b) - 0.6) / 0.4)


def imagine(memory: Memory, object: int, mind: Mind, time: float = math.inf, rng: random.Random | None = None,
            enough: int | None = None, cut: Collection[str] = (), weights: Mapping[str, float] = WEIGHTS) -> list[Idea]:
    """Ideas in the order they are said. `cut` names stages that are missing: "judge", "switch" or a way."""
    ways = {way: field for way, field in fields(memory, object).items() if way not in cut}

    def worth(thing: int) -> float:
        if "judge" in cut:
            return 1.0
        c = clues(memory, object, thing)
        return soft(2 * (weights["start"] + sum(weights[k] * x for k, x in c.items())))

    found = think(ways, worth, lambda a, b: like(memory, a, b), mind, time, rng, enough, "switch" not in cut)
    return [Idea(f.time, f.way, memory.texts[f.word], f.worth, clues(memory, object, f.word)["new"]) for f in found if f.said]
