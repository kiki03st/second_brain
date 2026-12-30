"""A nickname for a thing: "milk" … "moustache maker", "a meadow" … "cow buffet".

It is made of two words. The first says whose it is, what is in it or on it, or what it is made of, the second what it looks like, what it is
likened to or what it does. Both come from memory. What a thing with something in it is to that, a harbor for soap or a hotel for shoes, is on
the lists `nick_` of `stage.toml` (by hand, source: design).
"""

import random

from brain.calc.creative import liken
from brain.calc.creative.forms import ends
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import acts, animals, around, countable, known, livers, lookalikes, named, noun, plain, some, tied
from brain.calc.creative.words import tokens

FEW = 10


def doer(act: str) -> str:
    """Who does it: "make" is a maker, "drink" a drinker, "carry" a carrier."""
    return act[:-1] + "ier" if act.endswith("y") and act[-2] not in "aeiou" else ends(act, "er")


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    x = memory.find(text)
    x = x if x is not None else noun(memory, tokens(text)[-1]) if tokens(text) else None
    if x is None:
        return []
    name, out = memory.texts[x], []

    def put(way: str, a: str, b: str, parts, strong: float, **clues: float) -> None:
        words = f"{a} {b}".split()
        if name not in words and len(set(words)) == len(words):
            out.append(Made(f"{a} {b}", way, tuple(parts), max(1e-6, strong), clues))

    near = sorted(((w, i) for i, w in around(memory, x).items() if plain(memory, i) and i != x), key=lambda t: (-t[0], t[1]))[:FEW]
    ties = {b: tied(memory, b, x) for b in animals(memory)}
    beasts = [(ties[b], b) for b in sorted(ties, key=lambda b: (-ties[b], b))[:6]]
    like = [(memory.looks(x, i), i, "looks") for i in lookalikes(memory, x)[:FEW]] + [(min(1.0, w), i, "likened") for i, w in sorted(liken.likened(memory, x).items(), key=lambda t: (-t[1], t[0]))[:FEW] if plain(memory, i)]
    firsts = [(w, i, "around") for w, i in near] + [(w, b, "beast") for w, b in beasts] + [(w, i, "liver") for w, i in livers(memory, x)[:4]] + [(0.5, i, "stuff") for i in memory.out("made", x) if countable(memory, i) == "mass"]
    for w, a, how in firsts:
        for v, b, what in some(rng, like, 5):
            if a != b:
                put(f"{how} {what}", memory.texts[a], memory.texts[b], (a, b), 0.2 + 0.4 * (w + v), first=w, second=v, far=1.0 - max(0.0, memory.near(x, b)))
        for role in some(rng, named("nick_roles"), 4):
            put(f"{how} role", memory.texts[a], role, (a, *known(memory, (role,))), 0.2 + 0.6 * w, first=w)
    for w, act in acts(memory, x)[:4]:
        for v, b, what in some(rng, like, 2):
            put("act", act.split()[0], memory.texts[b], (b,), 0.2 + 0.4 * (w + v), first=w, second=v)
    for w, a in near:
        for act in some(rng, named("nick_deeds"), 2):
            put("deed", memory.texts[a], doer(act), (a, *known(memory, (act,))), 0.2 + 0.5 * w, first=w)
    return out

