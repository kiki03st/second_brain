"""Words for what one feels, and what makes others feel so.

    word      a word made of the feeling and an image of it: "joy" … "joy fountain", "anger" … "anger volcano"
    trio      three feelings a situation stirs up at once: "you leave your old school for the last time" … "relief, sadness and curiosity"
    sentence  what it is like: "I feel like a snowman in spring"
    evoke     what could make others feel so: "amused" … "an elephant that breaks the fourth wall"

What a feeling is like comes from what texts liken it to, what one feels at a deed or a thing and what makes others feel so from what people
told of it (`needs.tsv`, the lists `feels`, `felt` and `moves`). Images by hand and all frames (source: design) are in `stage.toml`, in the tables `feel_`.
"""

import math
import random
from functools import lru_cache

from brain.calc.creative import liken
from brain.calc.creative.forms import does, doing
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import grave, read
from brain.calc.creative.slots import Fill, filled, frames, listed, meant
from brain.calc.creative.stage import FEELING, animals, cast, clean, known, more, named, one, plain, some, tales
from brain.calc.creative.words import PERSONS, UNSAID, tokens

SENTENCES, EVOKED = frames("feel_like"), frames("feel_evoke")
GENTLE = ("in me", "is an image", "carry")  # the sentences for what is no matter for a joke
NOUN_OF = dict(pair.split(" ") for pair in named("feel_nouns"))
KINDS_OF = {name: adjective for adjective, name in reversed(NOUN_OF.items())} | {"laughter": "amused", "envy": "jealous", "astonishment": "surprised", "delight": "happy", "tears": "sad", "aggression": "angry"}
FEW = 8  # so many images of a feeling are thought of
SAME = {name.replace("_", " "): of for name, of in (pair.split(" ") for pair in named("feel_same"))}
LIKENED = 0.3  # likened to it so often, it is half an image that everybody knows
SICK = frozenset(named("feel_sick"))
FEW_TOLD = 8.0  # what this many tell of a thing counts as much as what is told of everything
LEAST = 0.15  # a feeling is named that is at least so likely beside the likeliest
APART = 0.62  # two feelings nearer to each other than that are one twice


@lru_cache(maxsize=512)
def images(memory: Memory, feeling: int) -> tuple[tuple[float, int], ...]:
    """What the feeling is likened to in texts, and what a hand has put on a list of images."""
    said: dict[int, float] = {}
    for x, share in ((feeling, 1.0), *((i, 0.5) for i in akin(memory, feeling))):  # hardly anybody likens euphoria to anything, but joy
        for i, w in liken.likened(memory, x).items():
            if (plain(memory, i) or memory.conc[i] > 4 and memory.texts[i] not in UNSAID | PERSONS) and memory.texts[i] not in SICK:
                said[i] = said.get(i, 0.0) + share * w
    out = {i: w / (w + LIKENED) for i, w in sorted(said.items(), key=lambda x: (-x[1], x[0]))[: 2 * FEW]}
    for i in known(memory, named("feel_images")):
        out[i] = max(out.get(i, 0.0), 0.4 + 0.6 * max(0.0, memory.near(feeling, i)))
    return tuple(sorted(((w, i) for i, w in out.items() if i != feeling), key=lambda x: (-x[0], x[1])))


def akin(memory: Memory, feeling: int) -> tuple[int, ...]:
    """Other feelings that are nearly the same, by their names: joy for euphoria."""
    name = memory.texts[feeling]
    of = {n: SAME.get(n, n) for n in NOUN_OF}
    mine = {of[n] for n, noun_ in NOUN_OF.items() if noun_ == name}
    return tuple(dict.fromkeys(i for n, noun_ in NOUN_OF.items() if of[n] in mine and noun_ != name and (i := memory.ids.get(noun_)) is not None))


def shares(memory: Memory, kind: str, of: str) -> dict[str, float]:
    """How many told of each feeling there, what means the same as one."""
    out: dict[str, float] = {}
    for said, n in memory.deeds(kind, of).items():
        name = SAME.get(said, said)
        if name in NOUN_OF and memory.ids.get(name) is not None:
            out[name] = out.get(name, 0.0) + n
    return out


@lru_cache(maxsize=1)
def common(memory: Memory) -> dict[str, float]:
    """How often each feeling is named over all."""
    out: dict[str, float] = {}
    for said, n in memory.db.execute("select b, sum(w) from deed where kind in ('feels', 'felt') group by b"):
        name = SAME.get(said, said)
        if name in NOUN_OF and memory.ids.get(name) is not None:
            out[name] = out.get(name, 0.0) + n
    every = sum(out.values()) or 1.0
    return {name: n / every for name, n in out.items()}


@lru_cache(maxsize=64)
def felt(memory: Memory, text: str) -> dict[str, float]:
    """What one may feel there, the likeliest 1. What is done counts most, then what it is done to and what else is named: how much oftener than
    anywhere else people told of the feeling with each of them, few of whom prove little."""
    scene, usual, found = read(memory, text), common(memory), []
    for d in scene.deeds:
        found.append((0.6, shares(memory, "feels", d.verb)))
        if d.what is not None:
            found.append((0.6, shares(memory, "feels", f"{d.verb} {memory.texts[d.what]}")))
    done_to = {d.what for d in scene.deeds}
    found += [(0.4 if i in done_to else 0.3, shares(memory, "felt", memory.texts[i])) for i in dict.fromkeys((*scene.things, *scene.missing))]
    found = [(share, told, sum(told.values())) for share, told in found if told]
    if not found:
        return {}
    sure = {name: 0.6 * math.log(p) + sum(share * math.log((told.get(name, 0.0) + FEW_TOLD * p) / ((every + FEW_TOLD) * p)) for share, told, every in found) for name, p in usual.items()}
    top = max(sure.values())
    return {name: math.exp(w - top) for name, w in sure.items() if w > top + math.log(LEAST)}


def word(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """One word for it made of two."""
    x = next((i for w in reversed(tokens(text)) if (i := memory.find(w)) is not None and memory.cat[i] == FEELING), None) or memory.find(text)
    if x is None:
        return []
    name, out = memory.texts[x], []
    for w, i in images(memory, x):
        clues = {"image": w, "near": max(0.0, memory.near(x, i))}
        out.append(Made(f"{name} {memory.texts[i]}", "image", (i,), w, clues))
    for ending in some(rng, named("feel_endings"), 12):
        out.append(Made(f"{name}{ending}" if ending.startswith("-") else f"{name} {ending}", "ending", meant(memory, ending), 0.4))
    return out


def trio(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """Three feelings that go with it and not with each other."""
    got = felt(memory, text)
    ranked = sorted(got, key=lambda n: (-got[n], n))[:14]
    out = []
    near = lambda a, b: memory.near(memory.ids[a], memory.ids[b])
    for _ in range(60 if len(ranked) > 2 else 0):
        a, b, c = rng.sample(ranked, 3)
        if max(near(a, b), near(a, c), near(b, c)) < APART:
            w = (got[a] + got[b] + got[c]) / 3
            out.append(Made(f"{NOUN_OF[a]}, {NOUN_OF[b]} and {NOUN_OF[c]}", "trio", tuple(memory.ids[n] for n in (a, b, c)), min(1.0, w), {"sure": min(1.0, w), "apart": 1.0 - (near(a, b) + near(a, c) + near(b, c)) / 3}))
    return out


def sentence(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """What it is like, said in an image."""
    got = felt(memory, text)
    out: list[Made] = []
    for name in sorted(got, key=lambda n: (-got[n], n))[:5]:
        x = memory.ids.get(NOUN_OF[name], memory.ids[name])
        fills = [Fill(one(memory, i), (i,), {"image": w}) for w, i in images(memory, x)[:FEW]]
        pools = {"feeling": [Fill(NOUN_OF[name], (x,), {"sure": min(1.0, got[name])})], "felt": [Fill(name, (x,), {"sure": min(1.0, got[name])})], "image": fills, "body": listed(memory, "feel_body"), "who": listed(memory, "feel_who")}
        filled([f for f in SENTENCES if f[0] in GENTLE] if grave(text) else SENTENCES, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), strong, clues)), 3)
    return out


def evoke(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """What somebody who makes television could show to make people feel so."""
    said = tokens(text)
    name = next((KINDS_OF.get(w, w) for w in reversed(said) if w in KINDS_OF or memory.deeds("moves", w)), "")
    told = memory.deeds("moves", name)
    out: list[Made] = []
    if not told:
        return out
    top = max(told.values())
    deeds = [Fill(act, meant(memory, act), {"sure": n / top}) for act, n in told.items() if "somebody" not in act and " " in act]
    who = [*some(rng, cast(memory), 20), *some(rng, animals(memory), 10), *some(rng, tales(memory), 6)]
    pools = {"do": deeds, "does": [Fill(does(f.said), f.parts, f.clues) for f in deeds], "doing": [Fill(f"{doing(f.said.split()[0])} {f.said.partition(' ')[2]}", f.parts, f.clues) for f in deeds],
             "a_who": [Fill(one(memory, i), (i,)) for i in who], "another": [Fill(one(memory, i), (i,)) for i in who], "whos": [Fill(more(memory, i), (i,)) for i in who], "where": listed(memory, "feel_where")}
    filled(EVOKED, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), strong, clues)), 8)
    return out
