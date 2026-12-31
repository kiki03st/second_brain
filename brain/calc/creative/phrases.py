"""Answers that are more than one word: a frame, and words from memory that fill it.

What a pillow could be used as is one word, and so is what is as soft as a pillow. "What if nobody had to sleep any more" wants a sentence.
Each kind of question makes its own candidates (`Made`); how they are searched, judged, valued and left is for all of them the one way of
`think`. A way is a frame here, and two answers are alike when they are about like things, say it in the same words or form, or mean much
the same as a whole. What is like something said is worth less and comes later. What says it again in nearly all the same words, "nobody
would lick stamps any more" after "nobody would lick spoons any more", is the same idea. What an answer only says again of the question
tells nothing: every design for less litter speaks of less litter. And what would be said to any other question just as well, that a wizard
has put a spell on it, is nothing new for this one, however original it sounds (`common.tsv`): so it is with the uses that come for any
object. It is an answer all the same, so it is said where nothing better comes. How well a candidate makes sense and how original it is
comes from its clues and from what its words mean, by weights learned from marks (`tools/learn_frames.py`).
"""

import math
import random
import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
from functools import lru_cache

from brain.calc.creative.forms import did, does, doing, done
from brain.calc.creative.memory import Memory, Vector
from brain.calc.creative.stage import named, verbs
from brain.calc.creative.think import TASTE, Mind, Task, choosy, soft, think
from brain.calc.creative.words import GRAMMAR, LISTS, singulars, tokens

AGAIN = 0.8  # what has so many of its words from another is the same idea said again
FORM = 0.7  # what is said in the same form is alike by at least so much, whatever it is about
TIRED = 0.5  # what goes on in the very same way is heard sooner (source: design)
SURER = 0.25  # and has to make the more sense for it, as if it were by this much the same idea again, each time anew (source: design)
APART = 0.3  # answers that mean no more alike than this are two ideas, from here on they are one more and more (source: design)
TAIL = "+"  # how the clue begins that names a tail
LEAST, LOWER = 3, (0.35, 0.2)  # who finds hardly anything good enough says the best few there are, and how sure it is of them (source: design)
PLAIN = 0.5  # what an answer is worth that makes sense and is no more original than people's; who is more original is worth all
INTIMATE = re.compile(r"\b(?:" + "|".join(rf"(?:{'|'.join(dict.fromkeys(form(verb) for form in (str, does, doing, did, done)))})" + "".join(rf" (?:\w+ ){{0,2}}{word}s?" for word in rest)
                                          for verb, *rest in (act.split(" ") for act in named("intimate"))) + r")\b", re.IGNORECASE)


@dataclass(frozen=True)
class Made:
    text: str
    way: str  # the frame
    parts: tuple[int, ...]  # the words that fill it
    strong: float  # how easily it comes to mind, more than 0
    clues: Mapping[str, float] = field(default_factory=dict)  # what tells whether it makes sense and how original it is, each 0 to 1

    @property
    def tail(self) -> str:
        """The clue that names what it goes on with, where it is spun out (`spin.py`)."""
        return next((clue for clue in self.clues if clue.startswith(TAIL)), "")


@dataclass(frozen=True)
class Answer:
    time: int  # the turn, from 1
    made: Made
    sure: float  # the chance that it makes sense
    original: float  # the chance that it is more original than what people say on the mean
    worth: float  # nothing if it makes no sense, `PLAIN` if it does, all if it is original too and no answer to every question, and less if it is like something said before

    @property
    def text(self) -> str:
        return self.made.text


def learned(path=LISTS / "frames.tsv") -> dict[tuple[str, str], dict[str, float]]:
    """(kind, "sense" or "worth") -> the weight of every clue, in all frames and in one, and of every frame."""
    out: dict[tuple[str, str], dict[str, float]] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                kind, what, clue, weight = line.split("\t")
                out.setdefault((kind, what), {})[clue] = float(weight)
    return out


def tasted(path=LISTS / "tastes.tsv") -> dict[tuple[str, str], Vector]:
    """(kind, "sense" or "worth") -> how much every direction of meaning speaks for an answer whose words lie in it. And what tells one purpose
    from another (`improve.placed`)."""
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                kind, what, numbers = line.split("\t")
                out[kind, what] = [float(x) for x in numbers.split(" ")]
    return out


def anywhere(path=LISTS / "common.tsv") -> dict[tuple[str, str], float]:
    """(kind, frame) -> how far what is said in it would be said to any other question of the kind, 0 to 1."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return {(kind, way): float(share) for kind, way, share in (line.split("\t") for line in lines if line and not line.startswith("#"))}


WEIGHTS, TASTES, COMMON = learned(), tasted(), anywhere()
LENT = {("solve", "goal "): "improve"}  # what a kind takes over from another is judged as it is there, by how its ways begin


def weighed(memory: Memory, kind: str, what: str, made: Made, asked: frozenset[str] = frozenset()) -> float:
    """How well it makes sense, or how original it is, 0 to 1. Bubblegum and pirates do better in what goes on after "I opened my closet and"
    than habits do, whatever the frame."""
    kind = next((of for (into, way), of in LENT.items() if into == kind and made.way.startswith(way)), kind)
    weights, taste = WEIGHTS.get((kind, what), {}), TASTES.get((kind, what))
    clues = sum((weights.get(c, 0.0) + weights.get(f"{made.way}/{c}", 0.0)) * x for c, x in made.clues.items())
    words = meanings(memory, made.text, asked) if taste else []
    return soft(weights.get("", 0.0) + weights.get(f"={made.way}", 0.0) + clues + (math.fsum(math.sumprod(taste, v) for v in words) / len(words) if words else 0.0))


@lru_cache(maxsize=65536)
def forms(word: str) -> frozenset[str]:
    """The word and whatever it could be a form of: "improves" and "improving" are of "improve"."""
    return frozenset((word, *singulars(word), *verbs(word)))


def seemly(text: str, question: str = "") -> bool:
    """Nobody tells of what is done in bed, unless the question does."""
    return not INTIMATE.search(text) or INTIMATE.search(question) is not None


def words_of(question: str) -> frozenset[str]:
    """The words of the question in all their forms, which tell nothing where an answer says them again."""
    return frozenset().union(*map(forms, tokens(question)))


@lru_cache(maxsize=65536)
def said_in(text: str, asked: frozenset[str] = frozenset()) -> Counter[str]:
    """Its words but for the articles and those that were in the question, in whatever form."""
    return Counter(w for w in tokens(text) if w not in ("a", "an", "the") and asked.isdisjoint(forms(w)))


def meanings(memory: Memory, text: str, asked: frozenset[str] = frozenset()) -> list[Vector]:
    """What its words mean, but for those of grammar and of the question."""
    known = (memory.find(w) for w in said_in(text, asked) if w not in GRAMMAR)
    return [v for i in known if i is not None and (v := memory.vector(i)) is not None]


def shared(a: str, b: str, asked: frozenset[str] = frozenset()) -> float:
    """The share of the shorter one's words that the other has too."""
    x, y = said_in(a, asked), said_in(b, asked)
    return (x & y).total() / max(1, min(x.total(), y.total()))


def same_form(a: Made, b: Made) -> bool:
    """Do they begin or end in the same frame?"""
    return a.way == b.way or a.tail == b.tail != ""


def alike(memory: Memory, a: Made, b: Made, asked: frozenset[str] = frozenset()) -> float:
    """How much two answers to a question with these words are one idea, 0 to 1."""
    if a.text == b.text:
        return 1.0
    near = max((max(0.0, (memory.near(x, y) - 0.4) / 0.6) if x != y else 1.0 for x in a.parts for y in b.parts), default=0.0)
    return max(near, shared(a.text, b.text, asked), FORM * same_form(a, b))


def imagine(memory: Memory, kind: str, made: Iterable[Made], mind: Mind, time: float = math.inf, rng: random.Random | None = None,
            enough: int | None = None, cut: Collection[str] = (), question: str = "") -> list[Answer]:
    """Answers in the order they are said. Which way one begins with is by chance, but the same for the same question where nobody gives `rng`."""
    every = {n: m for n, m in enumerate(sorted({m.text: m for m in made if seemly(m.text, question)}.values(), key=lambda m: m.text), 1)}
    ways: dict[str, dict[int, float]] = {}
    for n, m in every.items():
        ways.setdefault(m.way, {})[n] = m.strong
    if mind.own is not None:  # what comes easily to this mind makes the phrases about it come easily
        own = {n: math.prod(mind.own.get(p, 1.0) for p in m.parts) ** (1 / max(1, len(m.parts))) for n, m in every.items()}
        mind = replace(mind, own=own)
    ways = dict((rng or random.Random(question)).sample(list(ways.items()), len(ways)))
    asked = words_of(question)
    again = lambda a, b: 1.0 if shared(every[a].text, every[b].text, asked) >= AGAIN else TIRED if every[a].tail == every[b].tail != "" else SURER * (every[a].way == every[b].way)
    sure, original = (lru_cache(maxsize=None)(lambda n, what=what: weighed(memory, kind, what, every[n], asked)) for what in ("sense", "worth"))
    gist = lru_cache(maxsize=None)(lambda n: memory.phrase(said_in(every[n].text, asked)))
    meant = lambda a, b: max(0.0, math.sumprod(gist(a), gist(b)) - APART) / (1.0 - APART) if gist(a) and gist(b) else 0.0
    value = lambda n, fits_any=0.0: sure(n) * (PLAIN + (1.0 - PLAIN) * original(n) * (1.0 - fits_any))
    task = Task(ways, lambda n: value(n, COMMON.get((kind, every[n].way), 0.0)), again, works=value, taste=TASTE, worn=lambda a, b: max(alike(memory, every[a], every[b], asked), meant(a, b)),
                adds=True)
    found = think(task, mind, time, rng, enough, cut) if rng or enough is None else choosy(task, mind, enough, time, cut)
    for strict in LOWER if enough is not None and not rng and not cut else ():
        if strict < mind.strict and sum(f.said for f in found) < min(LEAST, enough):
            found = choosy(task, replace(mind, strict=strict), min(LEAST, enough), time)
    return [Answer(f.time, every[f.word], sure(f.word), original(f.word), f.worth) for f in found if f.said]
