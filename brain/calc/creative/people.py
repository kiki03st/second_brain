"""People: many minds that differ in the four settings, in what comes to mind easily and, where it is a matter of taste, in what
they think of a thing.

How they search and how far they are apart is fitted to one thing only, the lists of 4,286 people who named ten words as
different as possible: how likely two of them say the same word first, second and so on, how often a word reminds of the
next one, and how the scores are spread. Two more numbers of the search belong to it, `think.WIDER` and `think.PULL`
(`bench/creative_settings.py people`). How far their memories are apart is `OWN`. It was taken from lists of uses: many
people have the same first idea and few the same second one, so not everybody follows the same links
(docs/bench/creativity.md). How far their opinions are apart is `think.TASTE`. Everything else such a population shows
follows from that.

Somebody good at one kind of creative thinking is only a little better than others at the next. So most of what sets a
person apart belongs to the task and only `SHARED` of it goes with them (fitted to the ties between three tasks in the
same people, `bench/creative_settings.py shared`). Their memory goes with them as it is.
"""

import math
import random
from dataclasses import dataclass
from statistics import NormalDist

from brain.calc.creative.think import Mind

GAIN, GAIN_SPREAD = 1.6, 0.2  # the middle person's, and how far people are apart in its logarithm
REACH, REACH_SPREAD = 1.1, 1.25
OWN = 1.0  # how far people are apart in how easily a thing comes to mind, in the logarithm of its strength
MOST = 20  # nobody has more in mind at once
SHARED = 0.3  # of the variance between people, what is the same in every task
EVEN = NormalDist()


class Own(dict[int, float]):
    """How much more easily each thing comes to one person's mind than to others, made up when it is first asked for."""

    def __init__(self, rng: random.Random) -> None:
        super().__init__()
        self.rng = random.Random(rng.random())

    def __missing__(self, thing: int) -> float:
        self[thing] = much = math.exp(self.rng.gauss(0.0, OWN))
        return much


class Kept(Own):
    """The memory of somebody who is met more than once. It is the same in whatever order the things are asked for."""

    def __init__(self, who: str) -> None:
        super().__init__(random.Random(who))
        self.who = who

    def __missing__(self, thing: int) -> float:
        self[thing] = much = math.exp(random.Random(f"{self.who} {thing}").gauss(0.0, OWN))
        return much


@dataclass(frozen=True)
class Nature:
    """What goes with a person into every task."""

    stands: tuple[float, ...]  # in each of the four settings: 0 is the middle, 1 one spread above
    own: Own


def nature(rng: random.Random) -> Nature:
    return Nature(tuple(rng.gauss(0, 1) for _ in range(4)), Own(rng))


def person(rng: random.Random, known: Nature | None = None) -> Mind:
    """Somebody at one task. `known` is their nature when they are met at more than one."""
    z = [rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1), EVEN.inv_cdf(rng.random() or 1e-300)]
    if known:
        z = [math.sqrt(SHARED) * a + math.sqrt(1 - SHARED) * b for a, b in zip(known.stands, z)]
    gain = GAIN * math.exp(GAIN_SPREAD * z[0])
    reach = REACH * math.exp(REACH_SPREAD * z[1])
    return Mind(gain, min(MOST, max(1, round(reach))), min(0.9, max(0.1, 0.5 + 0.1 * z[2])), EVEN.cdf(z[3]), known.own if known else Own(rng))
