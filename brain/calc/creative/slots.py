"""Frames with open places, filled from memory.

A frame is a sentence written by hand (source: design) with places such as {who} or {thing}. A maker says what may stand in each place and
what that has to do with the question. A frame with a place for which there is nothing is not said at all.
"""

import random
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import NamedTuple

from brain.calc.creative.memory import Memory
from brain.calc.creative.stage import known, named
from brain.calc.creative.words import GRAMMAR, tokens

SLOT = re.compile(r"\{(\w+)\}")


class Fill(NamedTuple):
    """What stands in a place: how it is said, the ideas it is made of, and what tells how well it fits."""

    said: str
    parts: tuple[int, ...] = ()
    clues: Mapping[str, float] = {}


Pools = Mapping[str, Sequence[Fill]]


def frames(key: str) -> tuple[tuple[str, str], ...]:
    """A table of `stage.toml` as pairs of a frame's name and the frame."""
    return tuple(tuple(x.split(": ", 1)) for x in named(key))


def slots(frame: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(SLOT.findall(frame)))


def listed(memory: Memory, key: str) -> tuple[Fill, ...]:
    """The phrases of a list by hand, each with the ideas it names."""
    return tuple(Fill(text, meant(memory, text)) for text in named(key))


def meant(memory: Memory, text: str) -> tuple[int, ...]:
    return known(memory, [w for w in tokens(text) if w not in GRAMMAR])


def filled(table: Iterable[tuple[str, str]], rng: random.Random, pools: Pools, put: Callable[..., None], n: int = 3, strong: float = 0.5) -> None:
    """Every frame with what may stand in its places, `n` times where there is a choice."""
    for way, frame in table:
        places = slots(frame)
        if any(not pools.get(p) for p in places):
            continue
        seen = set()
        for _ in range(n if any(len(pools[p]) > 1 for p in places) else 1):
            got = {p: rng.choice(pools[p]) for p in places}
            said = frame.format(**{p: fill.said for p, fill in got.items()})
            if said in seen or len({fill.said for fill in got.values()}) < len(places):  # nobody meets themselves
                continue
            seen.add(said)
            clues: dict[str, float] = {}
            for fill in got.values():
                clues |= fill.clues
            put(way, said, tuple(dict.fromkeys(i for fill in got.values() for i in fill.parts)), strong, **clues)
