"""Remote associates: one word that goes with every cue ("cottage, swiss, cake" gives "cheese").

People take one cue at a time, let words that go with it come to mind and check them with the other cues
(Smith, Huber and Vul 2013). So every cue is a way to search, and a word is worth as much as it goes with
all cues.
"""

import math
import random
from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache

from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Find, Mind, soft, think

GOES = {"comp": (1.0, 1.0), "assoc": (5.0, 3.0), "pair": (0.5, 0.5)}  # kind of link: weight from the cue, weight to the cue
SLACK = 0.3  # what a cue still counts when nothing ties it to the word
WIDE = 300  # words a cue brings to mind at most


@lru_cache(maxsize=4096)
def goes_with(memory: Memory, cue: str) -> dict[int, float]:
    """How well each word goes with the cue. The answer is one word, so two-word entries are left out."""
    i = memory.find(cue)
    if i is None:
        return {}
    out: dict[int, float] = {}
    for kind, (ahead, back) in GOES.items():
        one, other = memory.out(kind, i), memory.into(kind, i)
        for w in one.keys() | other.keys():
            a, b = ahead * one.get(w, 0.0), back * other.get(w, 0.0)
            out[w] = out.get(w, 0.0) + (a + b if kind == "assoc" else max(a, b))
    return {w: s for w, s in out.items() if w != i and " " not in memory.texts[w]}


def fit(known: Sequence[Mapping[int, float]], word: int) -> float:
    """How well the word goes with all cues: 1 when it goes with every cue as a compound of the two does."""
    return math.exp(sum(math.log((SLACK + k.get(word, 0.0)) / (SLACK + 1.0)) for k in known) / len(known))


def guess(memory: Memory, cues: Sequence[str], mind: Mind, time: float = math.inf, rng: random.Random | None = None,
          enough: int | None = None, cut: Collection[str] = (), wide: int = WIDE) -> list[Find]:
    """Words in the order they come to mind and are judged. `cut` names missing stages, "judge" or "switch"."""
    known = [goes_with(memory, c) for c in cues]
    skip = {memory.find(c) for c in cues}
    ways = {
        c: dict(sorted(((w, s) for w, s in k.items() if w not in skip), key=lambda x: (-x[1], x[0]))[:wide])
        for c, k in zip(cues, known)
    }

    def worth(word: int) -> float:
        return 1.0 if "judge" in cut else soft(6 * (fit(known, word) - 0.5))

    return think(ways, worth, lambda a, b: 0.0, mind, time, rng, enough, "switch" not in cut)


def answers(memory: Memory, cues: Sequence[str], n: int = 10) -> list[tuple[str, float]]:
    """The words that go best with all cues, best first: what is left after all the time in the world."""
    found = guess(memory, cues, Mind(patience=10**9, strict=0.0, hold=0.0), wide=10**9)
    best = sorted((f for f in found if f.said), key=lambda f: (-f.worth, f.word))[:n]
    return [(memory.texts[f.word], round(f.worth, 3)) for f in best]
