"""A thought spun out: "borrow three eggs from the neighbors" … ", and if that does not help, bake it out of clay".

To elaborate is one of the things that Torrance's tests count, beside how many ideas somebody has, how different and how original they are. Where
people answer with whole sentences those who say more are found more original: within the questions length and people's marks go together
by 0.43 to 0.51 for what to do, for the good side of something, for feelings, for what moves people and for how to test something (measured on
the questions the engine was built by), and people wrote up to twice as many words there as the engine did.

So some of its thoughts get a tail: what one does if it does not help, who judges it, how it ends. A tail may hold another thought on the same
question, one of those that are likeliest to make sense. The tails are by hand (source: design), in the tables `spin_` of `stage.toml`. What each of
them does to the sense and to the originality of a thought is learned like that of any clue, so one that does not help is not said.
"""

import random
from collections.abc import Callable
from dataclasses import replace

from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import TAIL, Made, shared, weighed, words_of
from brain.calc.creative.scene import grave
from brain.calc.creative.slots import Fill, frames, listed, slots
from brain.calc.creative.stage import animals, known, more, named, one, some

TAILS = {sort: frames(f"spin_{sort}") for sort in ("solve", "design", "bright", "feels", "evoke", "experiment", "title")}
ACTS = frozenset(way for key in ("missing", "goal", "people", "comfort", "lost", "mishap", "any") for way, _ in frames(f"solve_{key}")) | {"people do", "instead", "serves", "do first", "use it as"}
NO_SENTENCE = frozenset(named("spin_no_sentence"))  # of the good side: "a free lesson in patience" and "at least …" do not stand after an "and besides"
LONG = 16  # who has said so many words already lets it be
APART = 0.34  # another thought has less of its words from the first
BEST = 3  # and is of the likeliest third


def sort_of(kind: str, made: Made) -> str | None:
    """Which tails can follow: what one does goes on otherwise than what one has made."""
    if kind == "solve":
        first, *_ = made.text.split(" ")
        return "solve" if made.way in ACTS else "design" if first in ("a", "an") and " that " in made.text else None
    return kind


def spun(memory: Memory, kind: str, text: str, thoughts: list[Made], rng: random.Random) -> list[Made]:
    """Some of the thoughts once more, each with a tail. Where it is no matter for a joke only with another thought, for these are gentle there."""
    if not thoughts:
        return []
    asked, sad = words_of(text), grave(text)
    plain = [m for m in thoughts if "," not in m.text and "?" not in m.text and len(m.text.split()) <= LONG]
    others = [m for m in plain if (m.way in ACTS if kind == "solve" else m.way not in NO_SENTENCE)]
    others = sorted(others, key=lambda m: (-weighed(memory, kind, "sense", m, asked), m.text))[: max(BEST, len(others) // BEST)]
    pools = {
        "treat": listed(memory, "solve_treats"), "beasts": [Fill(more(memory, b), (b,)) for b in some(rng, animals(memory), 12)],
        "being": [Fill(one(memory, i), (i,)) for i in known(memory, named("beings"))],
    }
    out = []
    for m in thoughts:
        sort = sort_of(kind, m)
        if sort is None or len(m.text.split()) > LONG:
            continue
        both, alone = ([x for x in TAILS[sort] if ("{other}" in x[1]) is with_other and x[0] != m.way] for with_other in (True, False))
        way, frame = rng.choice(both if both and (sad or not alone or rng.random() < 0.5) else alone)
        places = [p for p in slots(frame) if p != "a"]
        if sad and "other" not in places or "," in m.text and (sort != "experiment" or "other" in places) or "?" in m.text or any(p != "other" and not pools[p] for p in places):
            continue
        got = {p: rng.choice(pools[p]) for p in places if p != "other"}
        if "other" in places:
            apart = [o for o in others if o.way != m.way and shared(m.text, o.text, asked) < APART]
            if not apart:
                continue
            other = rng.choice(apart)
            got["other"] = Fill(other.text, other.parts)
        said = frame.format(a=m.text, **{p: fill.said for p, fill in got.items()})
        out.append(replace(m, text=said, parts=tuple(dict.fromkeys((*m.parts, *(i for fill in got.values() for i in fill.parts)))), clues={**m.clues, "spun": 1.0, TAIL + way: 1.0}))
    return out


def spinning(kind: str, maker: Callable[[Memory, str, random.Random], list[Made]]) -> Callable[[Memory, str, random.Random], list[Made]]:
    """The maker of a kind that also spins some of its thoughts out."""
    def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
        thoughts = maker(memory, text, rng)
        return thoughts + spun(memory, kind, text, thoughts, rng)

    return made
