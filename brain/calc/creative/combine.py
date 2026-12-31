"""Two things that serve a purpose when they are put together: "catch butterflies" … "a curtain tied to a broomstick".

What serves the purpose at all is what people need for it or say is there for it (`needed.serving`), and where they have told too little of it
what is near to it in meaning. One of the two is that, or what could do
as it by the judge of uses. Where something is to be made, a stretcher, it is what could do as one: a door, and a blanket on two poles. The other gives what the purpose calls for besides (`calls_`, `gives_`: something long where it is
high, something with wheels where it is heavy) or holds it, lengthens it, moves it or lights it (`joints_`; all lists of `stage.toml`, by hand, source: design),
or serves the same purpose in another way, as a towel and a hair dryer do.
"""

import random
import re
from functools import lru_cache

from brain.calc.creative import improve, needed, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.slots import Fill, filled, frames, meant
from brain.calc.creative.stage import ARTIFACT, BUILT, FOOD, PLANT, STUFF, big, clean, countable, known, named, noun, one, plain, root, some
from brain.calc.creative.words import GRAMMAR, tokens

FRAMES = frames("combine")
KEPT = dict(pair.split(" ") for pair in named("kept"))  # "keep the soup warm" is to warm it
JOINED = frozenset(("with", "tied", "taped", "stuck"))
CALLS = ("reach", "float", "roll", "hold", "see", "cover", "noise", "dry", "please", "heat", "cool", "clean", "crack", "pour", "tell")
PARTICLES = frozenset("up down out off away on in back together".split())
CARRIED = (ARTIFACT, FOOD, PLANT, STUFF)
MAKES = frozenset("make build craft construct create improvise replace assemble invent".split())
MAKER = re.compile(r"(?:er|or)$")  # a bird feeder is there to feed birds
TOLD = 0.5  # so much counts what serves the purpose of a thing beside what could do as the thing
TOOLS, STANDS = 8, 6  # so many tools are thought of, and so many things for each
FEWEST, DOES, NEXT_TO = 6, 0.2, 0.35  # what serves it as little as that, by itself or beside the best, is thought of only where there is hardly anything else
ALIKE = 0.62  # two things so near in meaning are one thing twice
SAME, LOOSE = "both", "with"
FIXED, BULKY = frozenset(named("fixed")), frozenset(named("bulky"))
LARGE = frozenset((LOOSE, "tied"))  # nobody hangs a stove from a kite or puts a sofa into a box


def handy(memory: Memory, thing: int) -> bool:
    """Something one can take in one's hands."""
    return plain(memory, thing) and memory.cat[thing] in CARRIED and memory.texts[thing].split(" ")[-1] not in BUILT and FIXED.isdisjoint((memory.texts[thing], memory.texts[thing].split(" ")[-1]))


@lru_cache(maxsize=1024)
def serving(memory: Memory, verb: str, what: str, about: tuple[int, ...] = ()) -> tuple[tuple[float, int, int], ...]:
    """What could serve it, how surely, and as what: a net, or a curtain as a net."""
    out: dict[int, tuple[float, int]] = {}
    for sure, tool in [x for x in needed.serving(memory, verb, what, about) if handy(memory, x[1])][:TOOLS]:
        out[tool] = max(out.get(tool, (0.0, tool)), (sure, tool))
        for w, i in [x for x in needed.stand_ins(memory, tool) if handy(memory, x[1])][:STANDS]:
            out[i] = max(out.get(i, (0.0, tool)), (sure * w, tool))
    if len(out) < TOOLS:  # nobody has told what it takes: what comes to mind at the words
        for near, i in minded(memory, verb, what):
            out.setdefault(i, (0.5 * near, i))
    return tuple(sorted(((s, i, t) for i, (s, t) in out.items()), key=lambda x: (-x[0], x[1])))


@lru_cache(maxsize=256)
def minded(memory: Memory, verb: str, what: str) -> tuple[tuple[float, int], ...]:
    """Things one can take in one's hands that are near in meaning to the deed first of all, and to what it is done to."""
    act, to = memory.ids.get(verb), memory.find(what) if what else None
    if act is None or memory.vector(act) is None:
        return ()
    near = lambda i: max(0.0, memory.near(i, act)) + (0.4 * max(0.0, memory.near(i, to)) if to is not None and memory.vector(to) is not None else 0.0)
    return tuple(sorted(((near(i), i) for i in memory.things if i != to and memory.vector(i) is not None and handy(memory, i) and not big(memory, i)), key=lambda x: (-x[0], x[1]))[:TOOLS])


def instead(memory: Memory, thing: int) -> list[tuple[float, int, int]]:
    """What could do as the thing that is to be made, or serve what people say it is there for."""
    out = {i: (w, i, thing) for w, i in needed.stand_ins(memory, thing) if handy(memory, i)}
    for use in memory.uses(thing)[:3]:
        words = [w for w in tokens(use) if w not in GRAMMAR]
        if len(words) > 1 and (verb := root(memory, words[0])) is not None and memory.texts[verb] not in MAKES:
            for w, i in needed.serving(memory, memory.texts[verb], words[1])[:TOOLS]:
                if i != thing and handy(memory, i) and TOLD * w > out.get(i, (0.0,))[0]:
                    out[i] = TOLD * w, i, i
    return sorted(out.values(), key=lambda x: (-x[0], x[1]))[: 2 * TOOLS]


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    words = tokens(text)
    if not words:
        return []
    if words[0] == "keep" and (so := next((KEPT[w] for w in words[1:] if w in KEPT), None)) is not None:
        words = [so, *(w for w in words[1:] if w not in KEPT)]
    if words[1:2] and words[1] in PARTICLES:  # "hang up a picture"
        words = [words[0], *words[2:]]
    making, pair = words[0] in MAKES, memory.find(" ".join(words[-2:])) if len(words) > 2 else None
    if making and pair is None and len(words) > 2 and noun(memory, words[-1]) is None and (verb := next((v for v in (words[-1][:-2], words[-1][:-1], words[-1][:-3]) if MAKER.search(words[-1]) and memory.find(v) is not None and root(memory, v) is not None), None)):
        words, making = [verb, *(w for w in words[1:-1] if w not in GRAMMAR)], False  # to make a bird feeder is to feed birds
    x = pair if making and pair is not None else improve.first_named(memory, words[1:])[1]
    making = making and x is not None and x in memory.things
    about = meant(memory, text)
    other = tuple(i for w in words[1:] if w not in GRAMMAR and (i := noun(memory, w)) is not None and i != x and memory.noun[i] > 0.6)
    own = [(s, i, t) for s, i, t in (instead(memory, x) if making else serving(memory, words[0], memory.texts[x] if x is not None else "", other)) if i not in about]
    own = [x for n, x in enumerate(own) if n < FEWEST or x[0] >= max(DOES, NEXT_TO * own[0][0])]
    joints = {way: [i for i in known(memory, named("joints_" + way)) if i not in about] for way, _ in FRAMES}
    asks = {*words[1:], *(words[:1] if words[0] != "water" or making else ()), *(("pour",) if words[0] == "water" else ())}  # to water a plant is not to be on the water
    called = {i for key in CALLS if not asks.isdisjoint(named("calls_" + key)) for i in known(memory, named("gives_" + key)) if i not in about}
    if making:  # a kite has a tail
        called |= {i for i in (*(i for kind in ("part", "made") for i in memory.out(kind, x)), *known(memory, named("gives_hold"))) if handy(memory, i) and i not in about}
    out: list[Made] = []

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        said = said.replace(" that hangs ", " that hang ") if countable(memory, parts[0]) == "many" else said
        out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues))

    near = lambda i: max((max(0.0, memory.near(i, a)) for a in about), default=0.0)
    for sure, i, tool in own:
        new = uses.worth(memory, i, tool) if i != tool and i in memory.things else 0.0
        a = Fill(one(memory, i), (i,), {"sure": sure, "stands": float(i != tool), "new": new, "near": near(i)})
        large = big(memory, i) or memory.texts[i] in BULKY or memory.texts[i].split(" ")[-1] in BULKY
        for way, frame in some(rng, [f for f in FRAMES if f[0] in LARGE or not large], 5):
            with_it = [j for j in dict.fromkeys((*(() if making else joints[way]), *(called if way == LOOSE or way in JOINED and not making else ()))) if j != i and memory.near(i, j) < ALIKE]
            fits = sorted(with_it, key=lambda j: (-near(j), j))[: (len(with_it) + 1) // 2]  # what has something to do with the purpose
            for j in dict.fromkeys((*some(rng, [j for j in with_it if j in called], 2), *some(rng, fits, 1))):
                b = Fill(one(memory, j), (j,), {"other": near(j), "tie": max(0.0, memory.near(i, j)), "helps": float(j in called)})
                filled([(way, frame)], rng, {"a": [a], "b": [b]}, put, 1, 0.2 + 0.8 * sure)
    for n, (sure, i, tool) in enumerate(own):
        for other, j, tool_ in some(rng, own[n + 1 :], 5 if making else 3):
            if memory.near(i, j) < ALIKE:
                way, frame = next(iter(some(rng, [f for f in FRAMES if f[0] != LOOSE and j in joints[f[0]]], 1)), (SAME, "{a} and {b}")) if making and rng.random() < 0.5 else (SAME, "{a} and {b}")
                put(way, frame.format(a=one(memory, i), b=one(memory, j)), (i, j), 0.2 + 0.8 * (sure * other) ** 0.5, sure=(sure * other) ** 0.5, stands=(float(i != tool) + float(j != tool_)) / 2, near=near(i), other=near(j),
                    tie=max(0.0, memory.near(i, j)))
    return out

