"""New uses for an object: what could it stand in for?

Four ways to come up with one:

    text    what the object, and things like it, served as in earnest: web text says so
    people  what people turned things like it into when they were asked for unusual uses
    traits  things of the same stuff, with the same parts or the same properties
    broad   what people turn anything into: go through the uses there are and see which this object could have

Two things are alike when they mean much the same or did the same jobs. What one served as, the other may serve as too:
the more alike they are, the more this counts, and what an object served as itself counts most. It is one memory: what
people turned things into also comes to mind more easily among what texts say, and the other way round.

The judge asks whether the object would work as the thing. Of what works, the idea that is worth most is said: it is new,
and it belongs to this object more than to any other.
"""

import math
import random
from collections.abc import Collection
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import judge
from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind, Task, soft, think

WAYS = ("text", "people", "traits", "broad")
SHOWN = {"text": ("text", "like"), "people": ("people",), "traits": ("made", "part", "prop"), "broad": ("broad",)}  # the kinds of reason each way goes by
WIDE = 300  # things a way brings to mind at most
LIKE = 8  # how much more another object counts the more it is like the one asked about
NEAREST = 400  # other objects that count at most
OFTEN, OTHER, FAN, ANY = 0.35, 0.2, 0.15, 0.5  # how a count grows into strength: of the way itself, of the other way, of all texts (these weaken), of all people
NEVER = {"text": 0.05, "people": 0.02}  # what counts as the other way's strength for a thing it does not know
WORKS = {"start": 5.02, "told": 0.32, "served": 0.44, "alike": 0.44, "able": 0.4, "usual": 0.0, "common": -0.88, "solid": -0.48, "larger": -0.14, "new": 0.16}
WORTH = {"start": 0.5, "told": 0.19, "served": -0.09, "alike": 0.45, "able": 0.2, "usual": -0.27, "common": -0.37, "solid": 0.52, "larger": -0.25, "new": 1.23}


@dataclass(frozen=True)
class Idea:
    time: int  # the turn, from 1
    way: str
    thing: str
    worth: float  # 0 to 1
    new: float  # judge's scale, 0 is an average answer of people


@dataclass(frozen=True)
class Reason:
    """What brings the idea to mind."""

    kind: str  # "text": the object served so, "like": the other thing did, "people": it was turned into that, "broad": anything was, or "made", "part", "prop": both have the other
    other: int | None = None
    n: int = 0  # texts or answers of people that say so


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


def text(memory: Memory, object: int) -> dict[int, float]:
    """As a count of texts."""
    mine, lent = memory.served("text", object), carried(memory, object, "text")
    return {t: math.expm1(lent.get(t, 0.0) + math.log1p(mine.get(t, 0))) for t in lent.keys() | mine.keys()}


def people(memory: Memory, object: int) -> dict[int, float]:
    """As a count of people."""
    return {t: math.expm1(s) for t, s in carried(memory, object, "people").items()}


def traits(memory: Memory, object: int) -> dict[int, float]:
    out: dict[int, float] = {}
    for kind in ("made", "part", "prop"):
        for trait, w in memory.out(kind, object).items():
            alike = memory.into(kind, trait)
            for thing, x in alike.items():
                out[thing] = out.get(thing, 0.0) + w * x / math.log(2 + len(alike))
    return out


def broad(memory: Memory, object: int) -> dict[int, float]:
    """As a count of people. What they said of the object itself is left out."""
    own = memory.served("people", object)
    return {t: more for t, n in memory.turned.items() if (more := n - own.get(t, 0)) > 0}


FINDERS = {"text": text, "people": people, "traits": traits, "broad": broad}


def itself(memory: Memory, object: int, thing: int) -> bool:
    """The object or a kind of it, as far as the spelling tells: "bulb" for "lightbulb", "cowboy hat" for "hat"."""
    name, other = (memory.texts[i].replace(" ", "") for i in (object, thing))
    if name.endswith(other) or other == name + "s":
        return True
    first = other.removesuffix(name)
    return first != other and (" " in memory.texts[thing] or len(first) > 2 and first in memory.ids)


@lru_cache(maxsize=512)
def fields(memory: Memory, object: int) -> dict[str, dict[int, float]]:
    """Per way the things that come to mind, and how strongly. A count grows into strength less and less, and what texts
    say of everything comes to mind less for this object (how the exponents were chosen: docs/bench/creativity_criteria.md)."""
    counts = {way: find(memory, object) for way, find in FINDERS.items()}
    out = {}
    for way, count in counts.items():
        known = {t: s for t, s in count.items() if t in memory.things and not itself(memory, object, t)}
        out[way] = dict(sorted(known.items(), key=lambda x: (-x[1], x[0]))[:WIDE])
    for way, other in (("text", "people"), ("people", "text")):
        out[way] = {
            t: s**OFTEN * (counts[other].get(t, 0.0) + NEVER[other]) ** OTHER / (1 + memory.usual[t]) ** FAN for t, s in out[way].items()
        }
    return out | {"broad": {t: s**ANY for t, s in out["broad"].items()}}


@lru_cache(maxsize=1 << 18)
def clues(memory: Memory, object: int, thing: int) -> dict[str, float]:
    """All that speaks for and against the thing as a use of the object."""
    return {
        "told": math.log(0.01 + carried(memory, object, "people").get(thing, 0.0)),  # people turned things like it into that
        "served": math.log1p(memory.served("text", object).get(thing, 0)),  # texts say that it served as that
        "alike": math.log(0.001 + carried(memory, object, "text").get(thing, 0.0)),  # and that things like it did
        "able": memory.able(object, thing),  # it has what it takes, judged by everything that did
        "usual": math.log1p(memory.usual[thing]),  # texts in which anything at all served as that
        "common": memory.freq[thing],  # a common word comes to mind because it is common, not because it would work
        "solid": memory.conc[thing],  # one can see and touch it
        "larger": max(0.0, memory.body(thing)[0] - memory.body(object)[0]),  # than the object
        "new": judge.new(memory, object, memory.texts[thing]),
    }


def works(memory: Memory, object: int, thing: int) -> float:
    """Chance that the object would do as the thing."""
    return soft(WORKS["start"] + sum(WORKS[k] * x for k, x in clues(memory, object, thing).items()))


def worth(memory: Memory, object: int, thing: int, new: bool = True) -> float:
    """What the thing is worth as a use of the object, 0 to 1: it works, it is new, and it is this object's. Without `new`
    nobody notices that it is."""
    return soft(WORTH["start"] + sum(WORTH[k] * x for k, x in clues(memory, object, thing).items() if new or k != "new"))


def why(memory: Memory, object: int, thing: int, way: str = "") -> list[Reason]:
    """Everything that speaks for the idea. First what belongs to the way it was found, then texts, people and traits."""
    out = [Reason("broad", None, n)] if way == "broad" and (n := broad(memory, object).get(thing)) else []
    out += [Reason("text", None, n)] if (n := memory.served("text", object).get(thing)) else []
    for kind, source in (("like", "text"), ("people", "people")):
        gave = {x: w * math.log1p(k) for x, w in likest(memory, object, source).items() if (k := memory.served(source, x).get(thing))}
        if gave:
            best = max(gave, key=lambda x: (gave[x], -x))
            out.append(Reason(kind, best, memory.served(source, best)[thing]))
    traits = {}
    for kind in SHOWN["traits"]:
        theirs = memory.out(kind, thing)
        both = {t: w * theirs[t] / math.log(2 + len(memory.into(kind, t))) for t, w in memory.out(kind, object).items() if t in theirs}
        if both:
            best = max(both, key=lambda t: (both[t], -t))
            traits[Reason(kind, best)] = both[best]
    out += sorted(traits, key=lambda r: -traits[r])
    return sorted(out, key=lambda r: r.kind not in SHOWN.get(way, ()))


def like(memory: Memory, a: int, b: int) -> float:
    """1 for two words for one thing, 0 for things that are merely related."""
    return max(0.0, (memory.near(a, b) - 0.6) / 0.4)


def imagine(memory: Memory, object: int, mind: Mind, time: float = math.inf, rng: random.Random | None = None,
            enough: int | None = None, cut: Collection[str] = (), blank: float = 0.0) -> list[Idea]:
    """Ideas in the order they are said. Besides what `think` knows, "new" can be cut: that an idea is new counts for nothing."""
    task = Task(
        fields(memory, object), lambda t: worth(memory, object, t, "new" not in cut), lambda a, b: like(memory, a, b),
        lambda t: memory.out("assoc", t), lambda t: works(memory, object, t),
    )
    found = think(task, mind, time, rng, enough, cut, blank=blank)
    return [Idea(f.time, f.way, memory.texts[f.word], f.worth, clues(memory, object, f.word)["new"]) for f in found if f.said]
