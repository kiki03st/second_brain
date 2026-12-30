"""New uses for an object: what could it stand in for?

Four ways to come up with one:

    text    what the object, and things like it, served as in earnest: web text says so
    people  what people would turn it, and things like it, into
    traits  things of the same stuff, with the same parts or the same properties
    broad   what people turn anything into: go through the uses there are and see which this object could have

It is one memory: what people would turn things into also comes to mind more easily among what texts say, and the other way
round. And whatever looks somewhat like the object comes to mind more easily, too, along every way: a frisbee makes one think
of a plate.

The judge asks whether the object would work as the thing. People, who have a minute, guess it. Of what works they say what they find most
original, and rather what belongs to this object than what they have for any. The thinker has the time to try things out: how common objects
do it knows by heart. And it weighs. To it an idea is worth the product of three things, as Simonton (2021) defines creativity: the chance that
people find it more original than what they say themselves, how little one knew that it would work before one had looked at the object, for
anything does as a sculpture, and the share of people's own answers that are less sure to work. The brain, too, values an idea by a balance of
how original and how apt it is, and who gives originality the larger share is the more creative (Moreno-Rodriguez et al. 2025).
"""

import math
import random
from collections.abc import Callable, Collection
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import judge
from brain.calc.creative.memory import Memory
from brain.calc.creative.served import carried, known, likest
from brain.calc.creative.think import TASTE, Mind, Task, choosy, soft, strength, think

SHOWN = {"text": ("text", "like"), "people": ("told", "people"), "traits": ("made", "part", "prop")}  # the kinds of reason a way goes by
WIDE = 300  # things a way brings to mind at most
NEVER = {"text": 0.05, "people": 0.02}  # added to every count of texts and of people, so that a thing only one of them knows comes to mind, too
NEWER = 4.0  # how much more an idea is worth the more original it is
LOOKS = 3.0  # how much more easily something comes to mind that looks neither like the object nor altogether different
PULL = 130.0  # one use brings the next to mind, more than one word does the next where all are to differ
OFTEN = {"text": 0.30, "people": 0.14, "traits": 0.10, "broad": 0.46}  # how often people take each way: so the uses of simulated people come by them in the shares that people's do
EASY = 0.15  # and how much less original it counts the more easily anything does as it, on the same scale
ALIKE = 0.35  # from here on a thing is said to look like the object: of a hundred things one does
PEOPLES = 4.0, 0.66  # the odds that an object does as what people themselves say, on the mean, and how steeply the share of their answers rises that are less sure (docs/bench/creativity.md)
FRESH = 0.52, 1.14  # the odds that people find an idea more original than their mean answer if the judge of that says 0, and how steeply they rise with what it says
COUNTS = 3, 2, 1  # what an idea is worth to the thinker: how original it is counts so much, how surprising that it works, and how sure it is to work
FINELY = tuple(n / 100 for n in range(99, 0, -1))  # so finely does whoever is choosy tell what uses are worth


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

    kind: str  # "text": the object served so, "like": the other thing did, "told": people would turn it into that, "people": the other thing, "broad": anything, "looks": the thing looks like the object, or "made", "part", "prop": both have the other
    other: int | None = None
    n: int = 0  # texts, or answers of people, that say so


def text(memory: Memory, object: int) -> dict[int, float]:
    """As a count of texts."""
    return known(memory, object, "text")


def people(memory: Memory, object: int) -> dict[int, float]:
    """As a count of people's answers."""
    return known(memory, object, "people")


def traits(memory: Memory, object: int) -> dict[int, float]:
    out: dict[int, float] = {}
    for kind in ("made", "part", "prop"):
        for trait, w in memory.out(kind, object).items():
            alike = memory.into(kind, trait)
            for thing, x in alike.items():
                out[thing] = out.get(thing, 0.0) + w * x / math.log(2 + len(alike))
    return out


def broad(memory: Memory, object: int) -> dict[int, float]:
    """As a count of people's answers, whatever the object."""
    return memory.turned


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
    """Per way the things it knows the most of, and how strongly they come to mind. What texts and people say and what a thing
    looks like counts whatever the way, and the way's own count, too."""
    counts = {way: find(memory, object) for way, find in FINDERS.items()}
    out = {}
    for way, count in counts.items():
        fit = [t for t in count if t in memory.things and not itself(memory, object, t)]
        out[way] = {
            t: strength([counts[k].get(t, 0.0) + never for k, never in NEVER.items()] + [count[t]] * (way not in NEVER), memory.looks(object, t) or 0.0, LOOKS)
            for t in sorted(fit, key=lambda t: (-count[t], t))[:WIDE]
        }
    return out


@lru_cache(maxsize=1 << 18)
def clues(memory: Memory, object: int, thing: int) -> dict[str, float]:
    """All that speaks for and against the object doing as the thing."""
    return {
        "told": math.log(0.01 + carried(memory, object, "people").get(thing, 0.0)),  # people would turn things like it into that
        "own": math.log1p(memory.served("people", object).get(thing, 0)),  # and the object itself
        "served": math.log1p(memory.served("text", object).get(thing, 0)),  # texts say that it served as that
        "alike": math.log(0.001 + carried(memory, object, "text").get(thing, 0.0)),  # and that things like it did
        "turned": math.log1p(memory.turned.get(thing, 0)),  # people turn all kinds of objects into that
        "fits": memory.fits(object, thing),  # one can do the same with both
        "looks": memory.looks(object, thing) or 0.0,  # they look alike
        "common": memory.freq[thing],  # a common word comes to mind because it is common, not because it would work
    }


def guessed(memory: Memory, object: int, thing: int) -> float:
    """What the judge makes of its clues, as odds."""
    return judge.scored(judge.mark(memory, "works", object), clues(memory, object, thing), memory.whole(thing))


def odds(memory: Memory, object: int, thing: int) -> float:
    """For the object doing as the thing against its not doing so, a natural logarithm: known by heart, or else guessed."""
    known = memory.tried(object)
    return known[thing] if thing in known else guessed(memory, object, thing)


@lru_cache(maxsize=1 << 18)
def works(memory: Memory, object: int, thing: int) -> float:
    """Chance that the object would do as the thing, at a glance: with a minute for an object nobody tries what comes to mind."""
    return soft(guessed(memory, object, thing))


def sure(memory: Memory, object: int, thing: int) -> float:
    """The share of people's own answers that are less sure to work."""
    theirs, steep = PEOPLES
    return soft(steep * (odds(memory, object, thing) - theirs))


def beforehand(memory: Memory, thing: int) -> float:
    """The same of an object one has not looked at: what anything does as one is sure of anyway."""
    (theirs, steep), (middle, wide) = PEOPLES, memory.about["easy"]
    return soft(steep * (middle + wide * memory.easy[thing] - theirs))


def new(memory: Memory, object: int, thing: int) -> float:
    """How original people would find it."""
    return judge.new(memory, object, memory.texts[thing])


def original(memory: Memory, object: int, thing: int) -> float:
    """Chance that people find it more original than their mean answer."""
    start, steep = FRESH
    return soft(start + steep * new(memory, object, thing))


def worth(memory: Memory, object: int, thing: int, noticed: bool = True) -> float:
    """What the thing is worth as a use of the object, 0 to 1: the more original the more, and the less the more easily any
    other object does as it. Where nobody notices that, what works best is worth most."""
    return soft(NEWER * (new(memory, object, thing) - EASY * memory.easy[thing])) if noticed else works(memory, object, thing)


def weighed(memory: Memory, object: int, cut: Collection[str] = ()) -> Callable[[int], float]:
    """The same to whoever has the time to weigh: the mean of three things, each counting as much as `COUNTS` says, and nothing where one of them is
    0. What nobody asks does not count, and it takes both, that it works and that it is new, to be surprised."""
    asks = (original, {"new"}), (lambda m, _, t: 1 - beforehand(m, t), {"new", "works"}), (sure, {"works"})
    parts = [(of, count) for (of, needs), count in zip(asks, COUNTS) if not needs & {*cut}]
    return lambda t: math.prod(of(memory, object, t) ** (count / sum(n for _, n in parts)) for of, count in parts)


def why(memory: Memory, object: int, thing: int, way: str = "", others: bool = True) -> list[Reason]:
    """Everything that speaks for the idea. First what belongs to the way it was found, then texts, people, looks and traits. What is told of
    others that are like the object takes longest to find."""
    out = [Reason("broad", None, n)] if way == "broad" and (n := broad(memory, object).get(thing)) else []
    for own, kind, source in (("text", "like", "text"), ("told", "people", "people")):
        out += [Reason(own, None, n)] if (n := memory.served(source, object).get(thing)) else []
        gave = {x: w * math.log1p(k) for x, w in likest(memory, object, source).items() if (k := memory.served(source, x).get(thing))} if others else {}
        if gave:
            best = max(gave, key=lambda x: (gave[x], -x))
            out.append(Reason(kind, best, memory.served(source, best)[thing]))
    out += [Reason("looks")] if (memory.looks(object, thing) or 0.0) >= ALIKE else []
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


def imagine(memory: Memory, object: int, mind: Mind, time: float = math.inf, rng: random.Random | None = None, enough: int | None = None,
            cut: Collection[str] = (), among: Collection[int] | None = None) -> list[Idea]:
    """Ideas in the order they are said. Besides what `think` knows, "works" can be cut, and "new": that an idea works or is new counts for
    nothing. With `among` only these things come to mind, each as easily as the others."""
    ways = fields(memory, object) if among is None else {"among": dict.fromkeys(among, 1.0)}
    alike = lru_cache(maxsize=None)(lambda a, b: like(memory, a, b))
    if rng is None:  # the thinker
        task = Task(ways, lru_cache(maxsize=None)(weighed(memory, object, cut)), alike)
        found = think(task, mind, time, None, None, cut) if enough is None else choosy(task, mind, enough, time, cut, FINELY)
    else:
        easily = lambda t: 1.0 if "works" in cut else works(memory, object, t)
        task = Task(ways, lambda t: worth(memory, object, t, "new" not in cut), alike, lambda t: memory.out("assoc", t), easily, TASTE, PULL, OFTEN if among is None else None, dry=True)
        found = think(task, mind, time, rng, enough, cut)
    return [Idea(f.time, f.way, memory.texts[f.word], f.worth, new(memory, object, f.word)) for f in found if f.said]
