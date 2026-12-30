"""Two things that serve a purpose when they are put together: "catch butterflies" … "a curtain tied to a broomstick".

What serves the purpose at all is what people need for it or say is there for it (`needed.serving`). One of the two is that, or what could do
as it by the judge of uses. The other holds it, lengthens it, moves it or lights it (the list `joints` of `stage.toml`, by hand, source: design),
or serves the same purpose in another way, as a towel and a hair dryer do.
"""

import random
from functools import lru_cache

from brain.calc.creative import improve, needed, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.slots import Fill, filled, frames, meant
from brain.calc.creative.stage import ARTIFACT, BUILT, FOOD, PLANT, STUFF, clean, known, named, one, plain, some
from brain.calc.creative.words import tokens

FRAMES = frames("combine")
CARRIED = (ARTIFACT, FOOD, PLANT, STUFF)
TOOLS, STANDS = 8, 6  # so many tools are thought of, and so many things for each
ALIKE = 0.62  # two things so near in meaning are one thing twice
SAME = "both"


def handy(memory: Memory, thing: int) -> bool:
    """Something one can take in one's hands."""
    return plain(memory, thing) and memory.cat[thing] in CARRIED and memory.texts[thing].split(" ")[-1] not in BUILT


@lru_cache(maxsize=1024)
def serving(memory: Memory, verb: str, what: str) -> tuple[tuple[float, int, int], ...]:
    """What could serve it, how surely, and as what: a net, or a curtain as a net."""
    out: dict[int, tuple[float, int]] = {}
    for sure, tool in [x for x in needed.serving(memory, verb, what) if handy(memory, x[1])][:TOOLS]:
        out[tool] = max(out.get(tool, (0.0, tool)), (sure, tool))
        for w, i in [x for x in needed.stand_ins(memory, tool) if handy(memory, x[1])][:STANDS]:
            out[i] = max(out.get(i, (0.0, tool)), (sure * w, tool))
    return tuple(sorted(((s, i, t) for i, (s, t) in out.items()), key=lambda x: (-x[0], x[1])))


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    words = tokens(text)
    if not words:
        return []
    _, x = improve.first_named(memory, words[1:])
    about = meant(memory, text)
    own = [(s, i, t) for s, i, t in serving(memory, words[0], memory.texts[x] if x is not None else "") if i not in about]
    joints = [i for i in known(memory, named("joints")) if i not in about]
    out: list[Made] = []

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues))

    near = lambda i: max((max(0.0, memory.near(i, a)) for a in about), default=0.0)
    for sure, i, tool in own:
        new = uses.worth(memory, i, tool) if i != tool and i in memory.things else 0.0
        a = Fill(one(memory, i), (i,), {"sure": sure, "stands": float(i != tool), "new": new, "near": near(i)})
        for j in some(rng, [j for j in joints if j != i and memory.near(i, j) < ALIKE], 4):
            pools = {"a": [a], "b": [Fill(one(memory, j), (j,), {"other": near(j), "tie": max(0.0, memory.near(i, j))})]}
            filled(some(rng, FRAMES, 2), rng, pools, put, 1, 0.2 + 0.8 * sure)
    for n, (sure, i, tool) in enumerate(own):
        for other, j, tool_ in some(rng, own[n + 1 :], 3):
            if memory.near(i, j) < ALIKE:
                put(SAME, f"{one(memory, i)} and {one(memory, j)}", (i, j), 0.2 + 0.8 * (sure * other) ** 0.5, sure=(sure * other) ** 0.5, stands=(float(i != tool) + float(j != tool_)) / 2, near=near(i), other=near(j),
                    tie=max(0.0, memory.near(i, j)))
    return out

