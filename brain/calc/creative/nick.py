"""A nickname for a thing: "milk" … "moustache maker", "a meadow" … "cow buffet", "a bed" … "Sir Creaks-a-lot".

It is made of two words. The first says whose it is, what is in it or on it, what it is made of or how it is, the second what it looks like,
what it is likened to or what somebody may do with what is in it. Both come from memory. Or the thing gets a title, as people give one to a
cat: a captain of what is around it, a sir who does all day what is done with it. What a thing with something in it is to that, a harbor for
soap or a hotel for shoes, and the titles are on the lists `nick_` of `stage.toml` (by hand, source: design).
"""

import random

from brain.calc.creative import liken
from brain.calc.creative.forms import does, ends
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import HARM, acts, animals, around, countable, known, livers, lookalikes, named, noun, plain, some, tied
from brain.calc.creative.words import GRAMMAR, tokens

FEW = 10


def doer(act: str) -> str:
    """Who does it: "make" is a maker, "drink" a drinker, "carry" a carrier, "collect" a collector."""
    if act.endswith("ct"):
        return act + "or"
    return act[:-1] + "ier" if act.endswith("y") and act[-2] not in "aeiou" else ends(act, "er")


def begins(word: str) -> str:
    """The sound a word begins with, as far as its letters tell it: "cat" and "king" begin alike, "city" with "sun"."""
    word = word.lower()
    for letters, sound in (("ph", "f"), ("kn", "n"), ("wr", "r"), ("wh", "w"), ("ce", "s"), ("ci", "s"), ("cy", "s"), ("ch", "ch"), ("sh", "sh"), ("th", "th"), ("ge", "j"), ("c", "k"), ("q", "k")):
        if word.startswith(letters):
            return sound
    return word[:1]


def rings(a: str, b: str) -> float:
    """Do both begin with the same consonant?"""
    return float(begins(a) == begins(b) and begins(a) not in "aeiou")


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    x = memory.find(text)
    x = x if x is not None else noun(memory, tokens(text)[-1]) if tokens(text) else None
    if x is None:
        return []
    name, out = memory.texts[x], []

    def put(way: str, a: str, b: str, parts, strong: float, **clues: float) -> None:
        words = f"{a} {b}".split()
        if name not in words and len(set(words)) == len(words):
            out.append(Made(f"{a} {b}", way, tuple(parts), max(1e-6, strong), {**clues, "rings": rings(a, b)} if rings(a, b) else clues))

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
    for w, a in near:
        for act in some(rng, named("nick_deeds"), 2):
            put("deed", memory.texts[a], doer(act), (a, *known(memory, (act,))), 0.2 + 0.5 * w, first=w)
    said = sorted(((w, i) for i, w in memory.out("prop", x).items() if w >= 0.1 and memory.noun[i] < 0.5 and memory.out("as", i) and memory.texts[i] not in HARM | GRAMMAR and not memory.texts[i].endswith("ing")), key=lambda t: (-t[0], t[1]))[:FEW]
    for w, a in said:
        for v, b, what in some(rng, [t for t in like if countable(memory, t[1]) == "one"], 3):
            put(f"so {what}", memory.texts[a], memory.texts[b], (a, b), 0.2 + 0.4 * (w + v), first=w, second=v, far=1.0 - max(0.0, memory.near(x, b)))
    for w, a in near:
        for title in some(rng, named("nick_titles"), 2):
            put("captain", title, memory.texts[a].title(), (a,), 0.2 + 0.5 * w, first=w)
    deeds = {act.split(" ")[0]: w for w, act in sorted(acts(memory, x))}
    deeds |= {verb: min(1.0, w / 5) for verb, w in memory.deeds("does", name).items() if verb in memory.ids and " " not in verb and memory.noun[memory.ids[verb]] < 0.5 and memory.conc[memory.ids[verb]] >= 2.5 and verb not in HARM}
    for verb, w in some(rng, sorted(deeds.items()), FEW):
        put("a lot", rng.choice(named("nick_sirs")), f"{does(verb).capitalize()}-a-lot", known(memory, (verb,)), 0.2 + 0.5 * w, first=w)
    return out

