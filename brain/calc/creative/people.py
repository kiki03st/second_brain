"""People: many minds that differ in nothing but the four settings.

How far apart they are is fitted to one thing only, the scores of 4,286 people who named ten words as different as
possible (`bench/creative_settings.py people`). Everything else such a population shows follows from that.
"""

import math
import random

from brain.calc.creative.think import Mind

GAIN, GAIN_SPREAD = 1.4, 0.3  # the middle person's, and how far people are apart in its logarithm
REACH, REACH_SPREAD = 2.0, 1.0
MOST = 20  # nobody has more in mind at once


def person(rng: random.Random) -> Mind:
    gain = GAIN * math.exp(GAIN_SPREAD * rng.gauss(0, 1))
    reach = REACH * math.exp(REACH_SPREAD * rng.gauss(0, 1))
    return Mind(gain, min(MOST, max(1, round(reach))), min(0.9, max(0.1, rng.gauss(0.5, 0.1))), rng.random())
