"""People: many minds that differ in nothing but the four settings.

How far apart they are is fitted to one thing only, the scores of 4,286 people who named ten words as different as
possible (`bench/run_creative.py choose apart`). Everything else such a population shows follows from that.
"""

import math
import random

from brain.calc.creative.think import Mind

GAIN = 1.65  # the middle person's
PATIENCE = 3.0
SPREAD = 0.5  # of the logarithm of both
MOST = 20  # nobody weighs more things at once


def person(rng: random.Random) -> Mind:
    gain, patience = (middle * math.exp(SPREAD * rng.gauss(0, 1)) for middle in (GAIN, PATIENCE))
    return Mind(gain, min(MOST, max(1, round(patience))), min(0.9, max(0.1, rng.gauss(0.5, 0.1))), rng.random())
