"""What a thing is like: "the slow train is a tortoise". Without a topic it is asked what has the quality at all.

Two ways to come up with something:

    quality   it has to do with the quality: texts say so of it, "as slow as a snail", people describe it so, or it makes them
              think of the quality
    topic     it has to do with the topic: texts liken the topic to it, "the train crept along like a snake", or topics like it

Who follows the one still has the other in mind, though it counts less. How much each of these counts was learned from what
people say (docs/bench/creativity.md).

The judge asks whether it makes sense that the thing is so. People who describe it so speak for it, and texts that call it so
oftener than chance and oftener than the opposite, and that it is the kind of thing people see such a quality in. What merely goes
with the quality does not have it: "clean" is close to "dirt" and "toothpaste", and neither is clean. Of what makes sense the
farthest from the topic is said: that a slow train is a slow bus says nothing. Without a topic it is what makes the most sense.
"""

import math
import random
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import judge, served, uses
from brain.calc.creative.memory import ATTRIBUTE, Memory
from brain.calc.creative.think import Mind, Task, soft, strength, think
from brain.calc.creative.words import GRAMMAR, UNSAID

WIDE = 300  # things a way brings to mind at most
COMES = {  # the power of each count that brings a thing to mind along a way
    "quality": {"texts": 0.6, "known": 0.12, "recalls": 0.18, "likened": 0.25, "ease": 0.22, "popular": 0.08},
    "topic": {"likened": 0.67, "texts": 0.09, "known": 0.02, "recalls": 0.03, "ease": 0.16, "popular": 0.3},
}
NEAR = {"quality": 10.5, "topic": 0.0}  # and how much nearness of meaning to the way's word does; what topics like it are likened to does it for the topic
NEVER = {"texts": 0.05, "known": 0.01, "recalls": 0.003, "likened": 0.02, "ease": 0.01, "popular": 1.0}  # added to every count, so that a thing only some of them know comes to mind, too
TASTE = 2.0  # people are farther apart in what they think of a likeness than of a use
ANYWAY = 20  # texts every thing is taken to stand in, so that a rare thing with a single one does not win
HALF = 0.5  # a text more on both sides of a ratio, so that few texts tell little
UNFIT = frozenset(  # "as strong as a man" says what is thought of men, not what a thing is like; the last ones are nouns in the dictionary alone
    "man men male guy gent fellow chap hunk woman women female girl lady maiden hag starlet boy mother father mamma ma dad parent offspring twin granny nanny wife "
    "husband couple family kin kinsfolk folk folks population race tribe clergy priest minister pastor reverend bishop nun rabbi "
    "servant orphan police ghetto dug eats meshed sat shook spat tore wetter".split()
)
CLOSE = 0.4  # nearer to the quality than that is what merely goes with it, or its opposite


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


@lru_cache(maxsize=1 << 17)
def texts(memory: Memory, thing: int, kind: str = "as") -> float:
    """How many texts say of the thing that it is so and so, or of anything that it is like the thing."""
    return math.fsum(memory.into(kind, thing).values())


def rare(memory: Memory, kind: str, counts: Mapping[int, float]) -> dict[int, float]:
    """A thing that stands for everything counts less."""
    return {t: n / math.sqrt(ANYWAY + texts(memory, t, kind)) for t, n in counts.items()}


@lru_cache(maxsize=512)
def told(memory: Memory, quality: int) -> dict[str, Mapping[int, float]]:
    """What people and texts tie to the quality."""
    return {
        "texts": rare(memory, "as", memory.out("as", quality)),  # they say that it is so
        "known": memory.into("prop", quality),  # people describe it so
        "recalls": memory.into("assoc", quality),  # it makes them think of the quality
    }


@lru_cache(maxsize=512)
def likened(memory: Memory, topic: int) -> dict[int, float]:
    """What texts liken the topic to, and topics like it."""
    return rare(memory, "sim", served.likened(memory, topic))


@lru_cache(maxsize=512)
def fields(memory: Memory, quality: int, topic: int | None = None) -> dict[str, dict[int, float]]:
    """Per way the things that come to mind most easily, and how strongly."""
    skip = {memory.texts[i] for i in (quality, topic) if i}
    fits = [t for t in nameable(memory) if not skip & {memory.texts[t], *memory.texts[t].split()} and not (topic and uses.itself(memory, topic, t))]
    cues = told(memory, quality) | {
        "likened": likened(memory, topic) if topic else {},
        "ease": memory.reminders,  # it comes to mind easily, whatever the question
        "popular": memory.popular,  # people liken all kinds of things to it
    }
    out = {}
    for way, word in (("quality", quality), ("topic", topic)):
        if word:
            counts, powers = [(cues[k], NEVER[k]) for k in COMES[way]], tuple(COMES[way].values())
            strong = {t: strength([never + of.get(t, 0.0) for of, never in counts], memory.near(word, t), powers, NEAR[way]) for t in fits}
            out[way] = {t: strong[t] for t in sorted(strong, key=lambda t: (-strong[t], t))[:WIDE]}
    return out


def often(memory: Memory, quality: int, thing: int) -> float:
    """How much oftener than chance texts call the thing so, a natural logarithm."""
    said = memory.out("as", quality)
    chance = math.fsum(said.values()) * texts(memory, thing) / max(1.0, memory.compared)
    return math.log((said.get(thing, 0.0) + HALF) / (chance + HALF))


@lru_cache(maxsize=1 << 18)
def clues(memory: Memory, quality: int, thing: int) -> dict[str, float]:
    """All that speaks for and against the thing having the quality."""
    against = memory.out("anti", quality)
    said, near = often(memory, quality, thing), memory.near(quality, thing)
    return {
        "known": math.log(NEVER["known"] + memory.into("prop", quality).get(thing, 0.0)), "said": said,
        "rather": said - max((often(memory, other, thing) for other in against), default=0.0),  # than the opposite
        "nearer": near - max((memory.near(other, thing) for other in against), default=0.0), "close": max(0.0, near - CLOSE),
    }


def works(memory: Memory, quality: int, thing: int) -> float:
    """Chance that it makes sense to say that the thing is so."""
    return soft(judge.scored(judge.mark(memory, "sense", quality), clues(memory, quality, thing), memory.vector(thing)))


def far(memory: Memory, topic: int | None, thing: int) -> float:
    """Distance of meaning from the topic, 0 to 1. People find a likeness the better the farther it is."""
    return 1.0 - max(0.0, memory.near(topic, thing)) if topic else 1.0


def worth(memory: Memory, quality: int, topic: int | None, thing: int) -> float:
    """With a topic the farther the better, without one the more sense it makes the better."""
    return far(memory, topic, thing) if topic else works(memory, quality, thing)


def why(memory: Memory, quality: int, topic: int | None, thing: int) -> dict[str, float]:
    """What speaks for it: the number of texts that say so, shares of people, how many texts liken the topic to it, and the
    nearness of meaning."""
    out = {
        "texts": memory.out("as", quality).get(thing, 0.0), "known": memory.into("prop", quality).get(thing, 0.0),
        "recalls": memory.into("assoc", quality).get(thing, 0.0), "likened": memory.out("sim", topic).get(thing, 0.0) if topic else 0.0,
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
        ways, lambda t: worth(memory, quality, topic, t), lambda a, b: uses.like(memory, a, b),
        lambda t: memory.out("assoc", t), lambda t: works(memory, quality, t), TASTE,
    )
    return [Likeness(f.time, f.way, memory.texts[f.word], f.worth) for f in think(task, mind, time, rng, enough, cut) if f.said]
