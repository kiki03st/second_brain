"""Ten words as different from each other as possible (the divergent association task, Olson et al. 2021).

Any thing may come to mind; the ones many other words remind of, and the ones one can see and touch, come first.
A word that is like one already said counts less.
"""

import math
import random
from collections.abc import Collection, Sequence
from functools import lru_cache

from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind, Task, think

COUNTED = 7  # the published score takes the first seven valid words


@lru_cache(maxsize=4)
def nouns(memory: Memory) -> dict[int, float]:
    """Single nouns with a meaning, by how easily they come to mind when nothing is asked for."""
    return {
        i: s * math.exp(memory.conc[i] - 5)
        for i, s in memory.reminders.items()
        if memory.noun[i] >= 0.5 and " " not in memory.texts[i] and memory.vector(i)
    }


def name(memory: Memory, mind: Mind, n: int = 10, time: float = math.inf, rng: random.Random | None = None,
         cut: Collection[str] = ()) -> list[str]:
    """`n` words in the order they are said."""
    task = Task({"any": nouns(memory)}, lambda w: 1.0, lambda a, b: max(0.0, memory.near(a, b)), lambda w: memory.out("assoc", w))
    return [memory.texts[f.word] for f in think(task, mind, time, rng, n, cut) if f.said]


def score(memory: Memory, words: Sequence[str]) -> float | None:
    """Mean distance between the first seven words that have a meaning, times 100."""
    known = [v for w in words if (i := memory.find(w)) and (v := memory.vector(i))][:COUNTED]
    if len(known) < COUNTED:
        return None
    gaps = [1.0 - math.sumprod(a, b) for k, a in enumerate(known) for b in known[:k]]
    return 100 * sum(gaps) / len(gaps)
