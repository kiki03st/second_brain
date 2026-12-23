"""One process for every kind of creative thinking: search, judge, say, switch, over and over.

    search   some things come to mind along one way, the stronger their link the likelier
    judge    each is weighed; what does not work is dropped for good, the best of the rest is said
    hold     what is like something already said counts less
    switch   the next turn takes another way

The four numbers of `Mind` are all that differs between two people or two moods. Where to look and what an
idea is worth comes from the task (`uses`, `link`, `apart`, `free`).
"""

import math
import random
from collections.abc import Callable, Mapping
from dataclasses import dataclass

Field = Mapping[int, float]  # things and how strongly they come to mind


@dataclass(frozen=True)
class Mind:
    gain: float = 1.0  # how closely search follows the strongest links; 0 is aimless
    patience: int = 5  # how many things come to mind before they are judged
    strict: float = 0.5  # what an idea has to be worth to be said, 0 to 1
    hold: float = 0.5  # how much less something counts when it is just like what was said


@dataclass(frozen=True)
class Find:
    time: int  # how many things had come to mind by then
    way: str
    word: int
    worth: float
    said: bool


def draw(field: Field, n: int, gain: float, rng: random.Random | None) -> list[int]:
    """Up to `n` different things of the field, each by its strength to the power of gain. Without `rng` the strongest."""
    if rng is None:
        return sorted(field, key=lambda w: (-field[w], w))[:n]
    # the n largest of u ** (1 / weight) are a weighted draw without return (Efraimidis and Spirakis 2006)
    keys = {w: math.log(rng.random() or 1e-300) / math.exp(gain * math.log(s)) for w, s in field.items() if s > 0}
    return sorted(keys, key=lambda w: (-keys[w], w))[:n]


def think(
    ways: Mapping[str, Field],
    worth: Callable[[int], float],
    like: Callable[[int, int], float],
    mind: Mind,
    time: float = math.inf,
    rng: random.Random | None = None,
    enough: int | None = None,
    switch: bool = True,
) -> list[Find]:
    """Everything that was judged, in order. `worth` and `like` give 0 to 1, `time` counts things that come to mind."""
    left = {name: dict(field) for name, field in ways.items() if field}
    names = list(left)
    said: list[int] = []
    close: dict[int, float] = {}  # how like something said a thing is, kept up to date for the things judged so far
    weighed: dict[int, float] = {}
    out: list[Find] = []
    spent, turn = 0, 0
    while names and spent < time and (enough is None or len(said) < enough):
        name = names[turn % len(names)]
        batch = draw(left[name], int(min(mind.patience, time - spent)), mind.gain, rng)
        spent += len(batch)
        for w in batch:
            if w not in weighed:
                weighed[w] = worth(w)
                close[w] = max((like(w, s) for s in said), default=0.0)
        value = {w: weighed[w] * (1.0 - mind.hold * close[w]) for w in batch}
        best = max(batch, key=lambda w: (value[w], -w), default=None)
        for w in batch:
            if value[w] < mind.strict:
                out.append(Find(spent, name, w, value[w], False))
                for field in left.values():
                    field.pop(w, None)
        if best is not None and value[best] >= mind.strict:
            out.append(Find(spent, name, best, value[best], True))
            said.append(best)
            for field in left.values():
                field.pop(best, None)
            for w in close:
                close[w] = max(close[w], like(w, best))
        if not left[name]:
            names.remove(name)
        elif switch:
            turn += 1
    return out


def soft(x: float) -> float:
    """Any number squeezed between 0 and 1."""
    return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, x))))
