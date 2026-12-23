"""One process for every kind of creative thinking: search a field, judge the find, say it, switch.

    search   a word is drawn from the current field, the stronger its link the likelier
    judge    it is said only when it works well enough
    hold     what was said, and what is like it, is held down
    switch   a field that brings nothing for a while is left for the next one

The four numbers of `Mind` are all that differs between two people or two moods. What is searched and
what counts as working comes from the task (`link`, `uses`, `apart`, `free`).
"""

import math
import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Mind:
    gain: float = 1.0  # how closely search follows the strongest links; 0 is aimless
    hold: float = 0.9  # how far a word like the last ones is held down; 0 lets one theme run on
    strict: float = 0.5  # how well an idea has to work to be said
    patience: int = 5  # misses in a row before another field is tried


@dataclass(frozen=True)
class Find:
    step: int
    field: str
    word: int
    works: float
    said: bool


Field = Mapping[int, float]


def draw(field: Field, down: Mapping[int, float], gain: float, rng: random.Random | None) -> int | None:
    """A word of the field, by strength to the power of gain. Without `rng` the strongest one."""
    words = [w for w, s in field.items() if s > 0 and down.get(w, 1.0) > 0]
    if not words:
        return None
    if rng is None:
        return max(words, key=lambda w: (field[w] * down.get(w, 1.0), -w))
    top = max(field[w] for w in words)
    weights = [(field[w] / top) ** gain * down.get(w, 1.0) for w in words]
    return rng.choices(words, weights)[0] if sum(weights) > 0 else None


def think(
    fields: Mapping[str, Field],
    works: Callable[[int, Sequence[int]], float],
    like: Callable[[int, int], float],
    mind: Mind,
    steps: int,
    rng: random.Random | None = None,
    enough: int | None = None,
) -> list[Find]:
    """Up to `steps` finds, the ones said marked. `works(word, said)` judges, `like(a, b)` is 0 to 1."""
    names = [n for n in fields if fields[n]]
    down: dict[int, float] = {}
    said: list[int] = []
    out: list[Find] = []
    at = missed = 0
    for step in range(steps):
        while names and (word := draw(fields[names[at]], down, mind.gain, rng)) is None:
            names.pop(at)
            at, missed = at % len(names) if names else 0, 0
        if not names:
            break
        value = works(word, said)
        ok = value >= mind.strict
        out.append(Find(step, names[at], word, value, ok))
        down[word] = 0.0
        if ok:
            said.append(word)
            missed = 0
            if enough is not None and len(said) >= enough:
                break
            for name in names:
                for other in fields[name]:
                    if down.get(other, 1.0) > 0 and (near := like(word, other)) > 0:
                        down[other] = down.get(other, 1.0) * (1.0 - mind.hold * near)
        else:
            missed += 1
        if missed >= mind.patience:
            at, missed = (at + 1) % len(names), 0
    return out


def soft(x: float) -> float:
    """Any number squeezed between 0 and 1."""
    return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, x))))
