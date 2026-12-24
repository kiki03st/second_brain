"""What a thing is like: "the slow train is a tortoise". Without a topic it is asked what has the quality at all.

Four ways to come up with something:

    said    the quality makes people think of it, or it makes them think of the quality
    known   people describe it so
    books   books compare with it: "as slow as a snail"
    near    it means nearly the same as the quality

The judge asks whether the thing goes with this quality rather than with another one. Of what does, the one that is worth
most is said, and the farther it is from the topic the more it is worth: that a slow train is a slow bus says nothing.
"""

import math
import random
from collections.abc import Collection
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import uses
from brain.calc.creative.memory import ATTRIBUTE, Memory
from brain.calc.creative.think import Mind, Task, soft, think
from brain.calc.creative.words import GRAMMAR, UNSAID

GROWS = 0.5  # how a share of people or a number of comparisons grows into strength
WIDE = 300  # things that come to mind by meaning alone
CLOSE = 8.0  # how much more easily, the nearer their meaning is
ANYWAY = 20  # comparisons every thing is taken to stand in, so that a rare thing with a single one does not win
UNFIT = frozenset(  # "as strong as a man" says what is thought of men, not what a thing is like; the last ones are nouns in the dictionary alone
    "man men male guy gent fellow chap hunk woman women female girl lady maiden hag starlet boy mother father mamma ma dad parent offspring twin granny nanny wife "
    "husband couple family kin kinsfolk folk folks population race tribe caucasian creole apache eskimo clergy priest minister pastor reverend bishop nun rabbi "
    "servant orphan bum police ghetto dug eats maimed meshed sat shook spat tore wetter".split()
) | {"roman catholic"}
WORKS = {"start": 7.47, "makes": 0.59, "recalls": 0.56, "known": 0.34, "books": 0.22, "near": 4.76}  # learned by bench/creative_settings.py


@dataclass(frozen=True)
class Likeness:
    time: int  # the turn, from 1
    way: str
    thing: str
    worth: float  # 0 to 1


@lru_cache(maxsize=4)
def nameable(memory: Memory) -> tuple[int, ...]:
    """What can be named: things, but no colour or size, and nothing that is never said."""
    never = GRAMMAR | UNSAID | UNFIT
    return tuple(t for t in sorted(memory.things) if memory.cat[t] != ATTRIBUTE and memory.noun[t] >= 0.3 and memory.texts[t] not in never)


@lru_cache(maxsize=512)
def compared(memory: Memory, quality: int) -> dict[int, float]:
    """How much books compare with each thing when it is about the quality. A thing that stands for everything counts less."""
    return {t: n / math.sqrt(ANYWAY + sum(memory.into("as", t).values())) for t, n in memory.out("as", quality).items()}


def told(memory: Memory, quality: int) -> dict[str, dict[int, float]]:
    """Per way but the last what people and books tie to the quality."""
    ahead, back = memory.out("assoc", quality), memory.into("assoc", quality)
    return {
        "said": {t: ahead.get(t, 0.0) + back.get(t, 0.0) for t in ahead.keys() | back.keys()},
        "known": memory.into("prop", quality),
        "books": compared(memory, quality),
    }


@lru_cache(maxsize=512)
def fields(memory: Memory, quality: int, topic: int | None = None) -> dict[str, dict[int, float]]:
    """Per way the things that come to mind, and how strongly."""
    skip = {memory.texts[i] for i in (quality, topic) if i}
    fits = [t for t in nameable(memory) if not skip & {memory.texts[t], *memory.texts[t].split()} and not (topic and uses.itself(memory, topic, t))]
    out = {way: {t: found[t] ** GROWS for t in fits if found.get(t)} for way, found in told(memory, quality).items()}
    # the meaning of a name of two words is the mean of both, which is near to every quality
    near = {t: memory.near(quality, t) for t in fits if " " not in memory.texts[t]} if memory.vector(quality) else {}
    return out | {"near": {t: math.exp(CLOSE * near[t]) for t in sorted(near, key=lambda t: (-near[t], t))[:WIDE]}}


@lru_cache(maxsize=1 << 18)
def clues(memory: Memory, quality: int, thing: int) -> dict[str, float]:
    """All that speaks for and against the thing having the quality."""
    return {
        "makes": math.log(0.003 + memory.out("assoc", quality).get(thing, 0.0)),  # the quality makes people think of it
        "recalls": math.log(0.003 + memory.into("assoc", quality).get(thing, 0.0)),  # it makes them think of the quality
        "known": math.log(0.01 + memory.into("prop", quality).get(thing, 0.0)),  # they describe it so
        "books": math.log(0.05 + compared(memory, quality).get(thing, 0.0)),
        "near": memory.near(quality, thing),
    }


def works(memory: Memory, quality: int, thing: int) -> float:
    """Chance that the thing was said of this quality and not of another one."""
    return soft(WORKS["start"] + sum(WORKS[k] * x for k, x in clues(memory, quality, thing).items()))


def far(memory: Memory, topic: int | None, thing: int) -> float:
    """Distance of meaning from the topic, 0 to 1. People find a likeness the better the farther it is."""
    return 1.0 - max(0.0, memory.near(topic, thing)) if topic else 1.0


def why(memory: Memory, quality: int, thing: int) -> dict[str, float]:
    """What speaks for it: the number of comparisons in books, shares of people, the nearness of meaning."""
    out = {
        "books": memory.out("as", quality).get(thing, 0.0), "known": memory.into("prop", quality).get(thing, 0.0),
        "recalls": memory.into("assoc", quality).get(thing, 0.0), "makes": memory.out("assoc", quality).get(thing, 0.0),
        "near": memory.near(quality, thing),
    }
    return {k: x for k, x in out.items() if x > 0}


def imagine(memory: Memory, quality: int, topic: int | None, mind: Mind, time: float = math.inf, rng: random.Random | None = None,
            enough: int | None = None, cut: Collection[str] = ()) -> list[Likeness]:
    """Likenesses in the order they are said. Where somebody starts to look is chance."""
    ways = fields(memory, quality, topic)
    if rng:
        ways = dict(rng.sample(list(ways.items()), len(ways)))
    task = Task(
        ways, lambda t: works(memory, quality, t) * far(memory, topic, t), lambda a, b: uses.like(memory, a, b),
        lambda t: memory.out("assoc", t), lambda t: works(memory, quality, t),
    )
    return [Likeness(f.time, f.way, memory.texts[f.word], f.worth) for f in think(task, mind, time, rng, enough, cut) if f.said]
