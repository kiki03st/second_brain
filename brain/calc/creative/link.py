"""Remote associates: one word that goes with every cue ("cottage, swiss, cake" gives "cheese").

People take one cue at a time, let words that go with it come to mind and check them with the other cues
(Smith, Huber and Vul 2013). So every cue is a way to search, and a word is worth the chance that it is the
answer, which grows with how well it goes with all cues.
"""

import math
import random
from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache

from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Find, Mind, Task, soft, think

GOES = {"comp": (1.0, 1.0), "assoc": (5.0, 3.0), "pair": (0.5, 0.5)}  # kind of link: weight from the cue, weight to the cue
SLACK = 0.3  # what a cue still counts when nothing ties it to the word
WIDE = 300  # words a cue brings to mind at most
EASE = 0.25  # how much the words that come to mind easily on their own are ahead
SURE = (8.14, -3.32)  # from the logarithm of the fit to the chance that the word is right, learned on 304 problems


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


def known(memory: Memory, cues: Sequence[str]) -> tuple[list[dict[int, float]], set[int]]:
    """What goes with each cue, and the words that may not be the answer, the cues themselves."""
    return [goes_with(memory, c) for c in cues], {i for c in cues if (i := memory.find(c))}


def chance(goes: Sequence[Mapping[int, float]], word: int) -> float:
    """How likely the word is the answer."""
    return soft(SURE[0] * math.log(fit(goes, word)) + SURE[1])


@lru_cache(maxsize=512)
def problem(memory: Memory, cues: tuple[str, ...]) -> Task:
    goes, skip = known(memory, cues)
    ways = {}
    for cue, words in zip(cues, goes):
        ease = {w: s * (0.05 + memory.reminders.get(w, 0.0)) ** EASE for w, s in words.items() if w not in skip}
        ways[f"with {cue}"] = dict(sorted(ease.items(), key=lambda x: (-x[1], x[0]))[:WIDE])  # "judge" may be a cue, too, and is no stage
    worth = lru_cache(maxsize=None)(lambda word: chance(goes, word))
    return Task(ways, worth, lambda a, b: 0.0, lambda w: memory.out("assoc", w))


def guess(memory: Memory, cues: Sequence[str], mind: Mind, time: float = math.inf, rng: random.Random | None = None,
          enough: int | None = None, cut: Collection[str] = (), held: Collection[int] = (), rest: float = math.inf) -> list[Find]:
    """Words in the order they come to mind and are judged."""
    return think(problem(memory, tuple(cues)), mind, time, rng, enough, cut, held, rest)


def typed(memory: Memory, found: Sequence[Find]) -> str | None:
    """What a person puts down when the time is up: what they said, else the best that came to mind."""
    said = next((f for f in found if f.said), None) or max(found, key=lambda f: f.worth, default=None)
    return memory.texts[said.word] if said else None


def answers(memory: Memory, cues: Sequence[str], n: int = 10) -> list[tuple[str, float]]:
    """The words that go best with all cues, best first, with the chance that each is the answer. This is what
    somebody finds who has all the time in the world and weighs everything."""
    goes, skip = known(memory, cues)
    good = {w: fit(goes, w) for w in set().union(*goes) - skip}
    best = sorted(good, key=lambda w: (-good[w], w))[:n]
    return [(memory.texts[w], chance(goes, w)) for w in best]
