"""One process for every kind of creative thinking: search, judge, say, switch, over and over.

    search   some things come to mind along one way, the stronger their link the likelier
    judge    each is weighed; what does not work is dropped for good, the best of the rest is said
    switch   the next turn takes another way

Two things carry over from one turn to the next. What is like something already said counts less, and what just
came to mind pulls what goes with it: in people's lists a word brings the very next one eight times as often as
chance and has no hold on the one after (4,286 people naming ten words).

The four numbers of `Mind` are all that differs between two people or two moods. Where to look and what an
idea is worth comes from the task (`uses`, `link`, `apart`, `free`).
"""

import math
import random
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass

Field = Mapping[int, float]  # things and how strongly they come to mind
PULL = 20.0  # how much more easily something comes to mind when everyone says it after the thing before


@dataclass(frozen=True)
class Mind:
    gain: float = 1.0  # how closely search follows the strongest links; 0 is aimless
    patience: int = 5  # how many things come to mind before they are judged
    strict: float = 0.5  # what an idea has to be worth to be said, 0 to 1
    hold: float = 0.5  # how much less something counts when it is just like what was said


@dataclass(frozen=True)
class Task:
    ways: Mapping[str, Field]  # where to look
    worth: Callable[[int], float]  # how well a thing does, 0 to 1
    like: Callable[[int, int], float]  # how much two things are one idea, 0 to 1
    leads: Callable[[int], Field] = lambda thing: {}  # what a thing makes people think of, shares of people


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
    keys = {w: math.log(rng.random() or 1e-300) / math.exp(gain * math.log(s)) for w, s in field.items()}
    return sorted(keys, key=lambda w: (-keys[w], w))[:n]


def think(
    task: Task,
    mind: Mind,
    time: float = math.inf,
    rng: random.Random | None = None,
    enough: int | None = None,
    cut: Collection[str] = (),
    held: Collection[int] = (),
    rest: float = math.inf,
) -> list[Find]:
    """Everything that was judged, in order. `time` counts things that come to mind.

    `cut` names what is missing: "judge", "switch" or a way. `held` are things somebody put in one's head: they pull
    at every turn, until a break at the time `rest` clears them.
    """
    left = {name: {w: s for w, s in field.items() if s > 0} for name, field in task.ways.items() if name not in cut}
    names = list(left)
    said: list[int] = []
    close: dict[int, float] = {}  # how like something said a thing is, kept up to date for the things judged so far
    weighed: dict[int, float] = {}
    out: list[Find] = []
    last: int | None = None
    spent, turn = 0, 0
    while names and spent < time and (enough is None or len(said) < enough):
        name = names[turn % len(names)]
        field = left[name]
        if not field:
            names.remove(name)
            continue
        if rng is not None:
            pull: dict[int, float] = {}
            for thing in ((last,) if last else ()) + (tuple(held) if spent < rest else ()):
                for w, share in task.leads(thing).items():
                    pull[w] = pull.get(w, 0.0) + share
            field = field | {w: field[w] * (1.0 + PULL * p) for w, p in pull.items() if w in field}
        batch = draw(field, int(min(mind.patience, time - spent)), mind.gain, rng)
        spent += len(batch)
        for w in batch:
            if w not in weighed:
                weighed[w] = 1.0 if "judge" in cut else task.worth(w)
                close[w] = max((task.like(w, s) for s in said), default=0.0)
        value = {w: weighed[w] * (1.0 - mind.hold * close[w]) for w in batch}
        last = max(batch, key=value.__getitem__)  # of equals the one that came first
        for w in batch:
            keep = w == last and value[w] >= mind.strict
            if keep or value[w] < mind.strict:
                out.append(Find(spent, name, w, value[w], keep))
                for other in left.values():
                    other.pop(w, None)
        if value[last] >= mind.strict:
            said.append(last)
            for w in close:
                close[w] = max(close[w], task.like(w, last))
        if "switch" not in cut:
            turn += 1
    return out


def soft(x: float) -> float:
    """Any number squeezed between 0 and 1."""
    return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, x))))
