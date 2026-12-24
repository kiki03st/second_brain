"""People: many minds that differ in the four settings and, where it is a matter of taste, in what they think of a thing.

How they search and how far they are apart is fitted to one thing only, the lists of 4,286 people who named ten words as
different as possible: how likely two of them say the same word first, second and so on, how often a word reminds of the
next one, and how the scores are spread. Two more numbers of the search belong to it, `think.WIDER` and `think.PULL`
(`bench/creative_settings.py people`). How far their opinions are apart is `think.TASTE`. Everything else such a
population shows follows from that.

Somebody good at one kind of creative thinking is only a little better than others at the next. So most of what sets a
person apart belongs to the task and only `SHARED` of it goes with them (fitted to the ties between three tasks in the
same people, `bench/creative_settings.py shared`).
"""

import math
import random
from collections.abc import Sequence
from statistics import NormalDist

from brain.calc.creative.think import Mind

GAIN, GAIN_SPREAD = 1.5, 0.2  # the middle person's, and how far people are apart in its logarithm
REACH, REACH_SPREAD = 0.9, 1.25
MOST = 20  # nobody has more in mind at once
SHARED = 0.3  # of the variance between people, what is the same in every task
EVEN = NormalDist()


def nature(rng: random.Random) -> tuple[float, ...]:
    """Where a person stands in each of the four settings, whatever the task: 0 is the middle, 1 one spread above."""
    return tuple(rng.gauss(0, 1) for _ in range(4))


def person(rng: random.Random, known: Sequence[float] = ()) -> Mind:
    """Somebody at one task. `known` is their nature when they are met at more than one."""
    z = [rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1), EVEN.inv_cdf(rng.random() or 1e-300)]
    if known:
        z = [math.sqrt(SHARED) * a + math.sqrt(1 - SHARED) * b for a, b in zip(known, z)]
    gain = GAIN * math.exp(GAIN_SPREAD * z[0])
    reach = REACH * math.exp(REACH_SPREAD * z[1])
    return Mind(gain, min(MOST, max(1, round(reach))), min(0.9, max(0.1, 0.5 + 0.1 * z[2])), EVEN.cdf(z[3]))
