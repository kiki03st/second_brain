"""A nickname for a thing: "milk" … "moustache maker", "snow" … "mountain blanket", "a bed" … "Sir Creaks-a-lot".

It is made of two words. The first says whose it is, what is in it or on it, what it is made of or how it is, the second what it looks like,
what it is likened to or what somebody may do with what is in it. Both come from memory. Or the thing gets a title, as people give one to a
cat: a captain of what is around it, a sir who does all day what is done with it. What a thing with something in it is to that, a harbor for
soap or a hotel for shoes, and the titles are on the lists `nick_` of `stage.toml` (by hand, source: design).

And a thing is called by what does the same for something else: a glove is to the hand what a helmet is to the head, so it is a hand helmet,
and who brushes the floor with it calls a broom a floor toothbrush. What things are for and what else is for that comes from memory, and by
which deeds things are likened so is told by the list `nick_serves` (source: design).
"""

import math
import random
from collections import Counter
from functools import lru_cache
from itertools import takewhile

from brain.calc.creative import liken
from brain.calc.creative.forms import does, ends
from brain.calc.creative.memory import Memory
from brain.calc.creative.needed import likewise, purposes, told_uses
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import HARM, acts, animals, around, countable, known, livers, lookalikes, named, noun, plain, root, some, tied
from brain.calc.creative.words import GRAMMAR, tokens

FEW, SOME = 10, 30
SOLID = 4.0  # how concrete what it is for has to be: the hand, not the day
OF_ITS_OWN, NOT_ITS, NOT_THE_LIKE = 0.18, 0.5, 0.6  # which share of the uses of the other thing has to be this one; it is not near what the first is for, nor nearly the same thing
NO_NAME = frozenset((("beast", "role"), ("liver", "role"), ("beast", "looks")))  # three small models find next to no sense in them: "fox lid" for a hat
KEPT = {"cold": "chill", "cool": "cool", "warm": "warm", "dry": "dry", "clean": "clean", "safe": "protect", "fresh": "preserve"}
ASIDE = frozenset("from to in on of after off with against for at by into without while and or that so than as under over before during when if out up down away their her his its my your a an the".split())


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


@lru_cache(maxsize=512)
def counterparts(memory: Memory, x: int) -> tuple[tuple[float, float, int, int], ...]:
    """What the thing is there for, and what does the same for something else, the best first: (how much the first is its own, how much the
    second is for that, the one, the other), a glove's hand and the helmet."""
    found: dict[tuple[int, int], tuple[float, float]] = {}
    for p in purposes(memory, x):
        verb, *rest = [w for w in tokens(p.act) if w != "to"]
        if verb == "keep":  # who keeps food cold chills it
            verb, rest = KEPT.get(rest[-1] if rest else "", ""), rest[:-1]
        whom = list(takewhile(lambda w: w not in ASIDE, rest)) or [w for w in rest if w not in ASIDE]
        a = next((i for w in reversed(whom) if (i := noun(memory, w)) is not None and memory.noun[i] > 0.5), None)
        if a is None or a == x or (v := root(memory, verb)) is None or (verb := memory.texts[v]) not in named("nick_serves") or memory.conc[a] < SOLID or memory.texts[a] in HARM:
            continue
        for alike, act in ((1.0, verb), *likewise(memory, verb)):
            for i, n in Counter(i for i, _ in told_uses(memory).get(act, ())).items():
                own = alike * n / (len(memory.uses(i)) + 2)
                if own >= OF_ITS_OWN and i not in (x, a) and plain(memory, i) and countable(memory, i) == "one" and memory.texts[i] not in HARM and memory.near(i, a) <= NOT_ITS and memory.near(i, x) <= NOT_THE_LIKE:
                    if p.near * own > math.prod(found.get((a, i), (0.0, 0.0))):
                        found[a, i] = (p.near, own)
    return tuple(sorted(((*w, a, i) for (a, i), w in found.items()), key=lambda t: (-t[0] * t[1], t[2], t[3])))[:SOME]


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
            if a != b and (how, what) not in NO_NAME:
                put(f"{how} {what}", memory.texts[a], memory.texts[b], (a, b), 0.2 + 0.4 * (w + v), first=w, second=v, far=1.0 - max(0.0, memory.near(x, b)))
        for role in some(rng, named("nick_roles"), 4) if (how, "role") not in NO_NAME else ():
            put(f"{how} role", memory.texts[a], role, (a, *known(memory, (role,))), 0.2 + 0.6 * w, first=w)
    for w, a in near:
        for act in some(rng, named("nick_deeds"), 2):
            put("deed", memory.texts[a], doer(act), (a, *known(memory, (act,))), 0.2 + 0.5 * w, first=w)
    for w, v, a, b in some(rng, counterparts(memory, x), FEW):
        put("does the same", memory.texts[a], memory.texts[b], (a, b), 0.3 + 0.7 * math.sqrt(w * v), first=w, second=v, far=1.0 - max(0.0, memory.near(x, b)))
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

