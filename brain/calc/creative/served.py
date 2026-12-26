"""What an object served as, and what things like it did. What texts liken a topic to, and what they liken topics like it to.

Texts say what served as what in earnest, people say what they would turn a thing into. Two things are alike when they mean
much the same, look much the same or did the same jobs. What one served as, the other may serve as too: the more alike they
are, the more this counts, and what the object served as itself counts most. It is the same with likenesses, where topics are
alike when they mean much the same.
"""

import math
from collections.abc import Callable, Mapping
from functools import lru_cache

from brain.calc.creative.memory import Memory

LIKE = 10  # how much more another object counts the more it is like the one asked about
NEAREST = 400  # other objects that count at most
LIKE_TOPIC, NEAREST_TOPICS = 30, 100  # the same for topics, of which many more are nearly the same
Counts = Mapping[int, float]


def most_alike(alike: Mapping[int, float], like: float, nearest: int) -> dict[int, float]:
    """The nearest of them with what each counts, all together 1."""
    top = sorted(alike, key=lambda x: (-alike[x], x))[:nearest]
    weight = {x: math.exp(like * alike[x]) for x in top}
    whole = sum(weight.values())
    return {x: w / whole for x, w in weight.items()}


def lent(others: Mapping[int, float], told: Callable[[int], Counts]) -> dict[int, float]:
    """The logarithms of what is told of others, each for what it counts."""
    out: dict[int, float] = {}
    for x, weight in others.items():
        for thing, n in told(x).items():
            out[thing] = out.get(thing, 0.0) + weight * math.log1p(n)
    return out


def together(mine: Counts, others: Mapping[int, float]) -> dict[int, float]:
    """What is told of the one itself and of others, as a count of texts or of people."""
    return {t: math.expm1(others.get(t, 0.0) + math.log1p(mine.get(t, 0))) for t in others.keys() | mine.keys()}


def likeness(memory: Memory, a: int, b: int) -> float:
    """How much two things mean the same and look the same, half and half. Where no looks are known it goes by the meaning."""
    near, looks = memory.near(a, b), memory.looks(a, b)
    return near if looks is None else (near + looks) / 2


@lru_cache(maxsize=512)
def likest(memory: Memory, object: int, source: str) -> dict[int, float]:
    """The other objects the source knows a use of that are most like this one, with what each counts, all together 1."""
    jobs = memory.jobs(object)
    return most_alike({x: likeness(memory, object, x) + jobs.get(x, 0.0) for x in memory.served_by[source] if x != object}, LIKE, NEAREST)


@lru_cache(maxsize=512)
def carried(memory: Memory, object: int, source: str) -> dict[int, float]:
    """How much objects like this one served as each thing. What is known of the object itself is left out."""
    return lent(likest(memory, object, source), lambda x: memory.served(source, x))


def known(memory: Memory, object: int, source: str) -> dict[int, float]:
    """Both together, as a count of texts or of people."""
    return together(memory.served(source, object), carried(memory, object, source))


@lru_cache(maxsize=512)
def likened(memory: Memory, topic: int) -> dict[int, float]:
    """In how many texts the topic is likened to each thing, and what these texts say of topics that mean much the same."""
    others = most_alike({x: memory.near(topic, x) for x in memory.topics if x != topic}, LIKE_TOPIC, NEAREST_TOPICS)
    return together(memory.out("sim", topic), lent(others, lambda x: memory.out("sim", x)))
