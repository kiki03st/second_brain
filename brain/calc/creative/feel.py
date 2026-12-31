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
import re
from functools import lru_cache
from itertools import combinations

from brain.calc.creative import liken
from brain.calc.creative.forms import did, does, doing, done
from brain.calc.creative.memory import Memory
from brain.calc.creative.needed import full, of_sort
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import Deed, grave, read, spoken
from brain.calc.creative.slots import Fill, filled, frames, listed, meant
from brain.calc.creative.stage import BODY, FEELING, HARM, NAMES, animals, cast, clean, countable, known, more, named, noun, one, plain, root, some, tales
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

SENTENCES, EVOKED = frames("feel_like"), frames("feel_evoke")
GENTLE = ("in me", "is an image", "carry")  # the sentences for what is no matter for a joke
NOUN_OF = dict(pair.split(" ") for pair in named("feel_nouns"))
KINDS_OF = {name: adjective for adjective, name in reversed(NOUN_OF.items())} | {"laughter": "amused", "envy": "jealous", "astonishment": "surprised", "delight": "happy", "tears": "sad", "aggression": "angry"}
FEW = 8  # so many images of a feeling are thought of
SAME = {name.replace("_", " "): of for name, of in (pair.split(" ") for pair in named("feel_same"))}
LIKENED = 0.3  # likened to it so often, it is half an image that everybody knows
SHOWN = dict(pair.rsplit(" ", 1) for pair in named("feel_shown"))  # what people do who feel so: to marvel is to be amazed
NOT_SHOWN = HARM | frozenset(named("feel_not_shown"))
SICK = frozenset(named("feel_sick"))
FEW_TOLD = 8.0  # what this many tell of a thing counts as much as what is told of everything
WIDE = 40.0  # and this many of a verb, for one verb is said of many things
SAID = 10.0  # a feeling that is named counts as if so many had told of it
TAKING = frozenset(named("feel_taking"))  # who does that to what is yours takes it away
FAULTS = frozenset(("forget", "break", "spill"))
LEAST = 0.15  # a feeling is named that is at least so likely beside the likeliest
FIRST = 10  # or that is one of so many likeliest
SEEN = 4.3  # a thing so concrete can be seen
ENOUGH = 8  # with so many deeds that can be shown the others are left out
JUST = 12  # so many deeds after which one feels so are thought of
RARE = 0.02  # how often a feeling is named at least, so that one that hardly anybody names is not taken for a sign of everything
DEEDS = frozenset(named("feel_deeds"))
UNCOUNTED = frozenset("school lunch breakfast dinner traffic sweat college".split())  # "finish school"
APART = 0.62  # two feelings nearer to each other than that are one twice


@lru_cache(maxsize=512)
def images(memory: Memory, feeling: int) -> tuple[tuple[float, int], ...]:
    """What the feeling is likened to in texts, and what a hand has put on a list of images."""
    said: dict[int, float] = {}
    for x, share in ((feeling, 1.0), *((i, 0.5) for i in akin(memory, feeling))):  # hardly anybody likens euphoria to anything, but joy
        for i, w in liken.likened(memory, x).items():
            if (plain(memory, i) or memory.conc[i] > 4 and memory.texts[i] not in UNSAID | PERSONS) and memory.texts[i] not in SICK and not (memory.texts[i].endswith("ing") and root(memory, memory.texts[i]) not in (None, i)):  # no "drinking"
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


@lru_cache(maxsize=1)
def reactions(memory: Memory) -> dict[str, dict[str, float]]:
    """How others feel when somebody does it, by verb and by deed: grateful when somebody gives, angry when somebody takes the seat."""
    out: dict[str, dict[str, float]] = {}
    for said, act, n in memory.db.execute("select a, b, w from deed where kind = 'moves'"):
        name = SAME.get(said, said)
        if name in NOUN_OF and memory.ids.get(name) is not None:
            for of in {act, act.split()[0]}:
                out.setdefault(of, {})[name] = out.get(of, {}).get(name, 0.0) + n
    return out


@lru_cache(maxsize=1)
def after(memory: Memory) -> dict[str, tuple[tuple[float, str], ...]]:
    """What somebody has just done who feels so, by feeling: "miss a bus", disappointed. First what goes with this feeling more often than with others."""
    told: dict[str, float] = {}
    of: dict[str, dict[str, float]] = {}
    for act, said, n in memory.db.execute("select a, b, w from deed where kind = 'feels'"):
        if act.split()[0] in DEEDS and " " in act and "#" not in act:
            name = SAME.get(said, said)
            told[act] = told.get(act, 0.0) + n
            if name in NOUN_OF and memory.ids.get(name) is not None:
                of.setdefault(name, {})[act] = of.get(name, {}).get(act, 0.0) + n
    out = {}
    for name, acts in of.items():
        most = [(n / (told[act] + FEW_TOLD / 2) / (common(memory)[name] + RARE), of_one(memory, full(memory, act))) for act, n in acts.items()]
        out[name] = tuple(sorted(((w, act) for w, act in most if to_be_seen(memory, act)), key=lambda x: (-x[0], x[1]))[:JUST])
    return out


def of_one(memory: Memory, act: str) -> str:
    """One egg is found, not egg. What is done to one's own body stays out: that is hurt."""
    verb, _, what = act.partition(" ")
    i = noun(memory, what) if " " not in what else None
    if i is None or memory.texts[i] != what:
        return act
    return "" if memory.cat[i] == BODY else f"{verb} {one(memory, i)}" if countable(memory, i) == "one" and what not in UNCOUNTED else act


def told_in(memory: Memory, text: str) -> dict[str, float]:
    """The feelings that are named in so many words: a stressful day, an exciting trip."""
    out: dict[str, float] = {}
    for w in tokens(text):
        forms = (w, w.removesuffix("ful"), w.removesuffix("ous"), *((w[:-3] + "ed", w[:-3] + "d") if w.endswith("ing") else ()))
        name = next((n for form in forms if (n := KINDS_OF.get(form, SAME.get(form, form))) in NOUN_OF and memory.ids.get(n) is not None), None)
        if name is not None:
            out[name] = out.get(name, 0.0) + SAID
    return out


def apiece(memory: Memory, sort: str) -> dict[str, float]:
    """The feelings that go with what happens, each as much likelier than usual as the others."""
    of = {name: p for name in NAMES["feel_of"][sort].split() if (p := common(memory).get(name))}
    return {name: 5 * SAID * p / sum(of.values()) for name, p in of.items()}


def signs(memory: Memory, text: str, mine: bool = True) -> list[dict[str, float]]:
    """What sort of thing happens, whatever it happens to: something is lost, won, over, new, in the way, a danger, one's own fault. The signs of
    each and what one feels then are lists by hand (`feel_signs` and `feel_of`). Where the fault is not `mine` somebody else is to blame."""
    words = " ".join(memory.texts[v] if (v := root(memory, w)) is not None and memory.noun[v] < 0.7 else w for w in spoken(text))
    plain_ = " ".join(spoken(text))
    return [apiece(memory, "taken" if sort == "fault" and not mine else sort) for sort, told in NAMES["feel_signs"].items() if any(f" {cue.replace('_', ' ')} " in f" {said} " for cue in told.split() for said in (words, plain_))]


@lru_cache(maxsize=64)
def at_deed(memory: Memory, d: Deed) -> dict[str, float]:
    """How likely each feeling is there, by what people told of doing just that, of doing it to such a thing, of doing it at all, and of any deed.
    Where few told of the nearer, the wider counts more."""
    p, of = common(memory), [(d.verb, WIDE)]
    if d.what is not None:
        of += [(of_sort(d.verb, memory.cat[d.what]), WIDE), (f"{d.verb} {memory.texts[d.what]}", FEW_TOLD)]
    for deed, lean in of:
        told = shares(memory, "feels", deed) if d.you else reactions(memory).get(deed, {})
        every = sum(told.values()) + lean
        p = {name: (told.get(name, 0.0) + lean * w) / every for name, w in p.items()}
    return p


NO_FEELING = frozenset("hungry generous greedy stubborn exhausted tired".split())  # told of people after a deed, yet these are needs and ways to be


def felt(memory: Memory, text: str) -> dict[str, float]:
    """What one may feel there, the likeliest 1. What one does counts most, and what others do as others felt about it, most of all what comes last;
    then what it is done to and what else is named: how much oftener than anywhere else people told of the feeling with each of them, few of
    whom prove little. What sort of thing happens (`signs`) counts as if many had told of it."""
    scene, usual, found, deeds = read(memory, text), common(memory), [], []
    low, last = text.lower(), max(text.rstrip(" .!?").rfind(". "), 0)
    aside = next((m.span() for m in re.finditer(r"\b(?:while|as|just as) (?:you|we|i|they|he|she) [^,.]*", low)), (0, 0))  # the train leaves while you are buying a coffee: it is not the coffee
    for d in scene.deeds:
        at = low.rfind(d.word)
        deeds.append(((0.2 if aside[0] < at < aside[1] else 1.0) if at >= last else 0.5, at_deed(memory, d)))
        if not d.you and d.verb in TAKING and "your" in d.said.split():
            found.append((1.0, apiece(memory, "taken")))
    if grave(text):
        found.append((1.5, apiece(memory, "grave")))
    elif scene.missing:
        found.append((1.0, apiece(memory, "lost")))
    mine = any(d.you for d in scene.deeds if d.verb in FAULTS) or all(d.you or d.verb not in FAULTS for d in scene.deeds)
    found += [(1.0, of) for of in signs(memory, text[last:], mine)] + [(0.4, of) for of in signs(memory, text[:last], mine)]
    found.append((0.6, told_in(memory, text[last:])))
    done_to = {d.what for d in scene.deeds}
    found += [(0.2 if i in done_to else 0.3, shares(memory, "felt", memory.texts[i])) for i in dict.fromkeys((*scene.things, *scene.missing))]
    found = [(share, told, sum(told.values())) for share, told in found if told]
    if not found and all(at == usual for _, at in deeds):
        return {}
    sure = {name: math.log(p) + sum(share * math.log(at[name] / p) for share, at in deeds)
            + sum(share * math.log((told.get(name, 0.0) + FEW_TOLD * p) / ((every + FEW_TOLD) * p)) for share, told, every in found) for name, p in usual.items()}
    sure = {name: w for name, w in sure.items() if name not in NO_FEELING}
    top = max(sure.values())
    first = set(sorted(sure, key=lambda n: (-sure[n], n))[:FIRST])
    return {name: math.exp(w - top) for name, w in sure.items() if w > top + math.log(LEAST) or name in first}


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
    out: list[Made] = []
    near = lambda a, b: memory.near(memory.ids[a], memory.ids[b])
    for a, b, c in some(rng, list(combinations(ranked, 3)), 60):
        if max(near(a, b), near(a, c), near(b, c)) < APART:
            w = (got[a] + got[b] + got[c]) / 3
            out.append(Made(f"{NOUN_OF[a]}, {NOUN_OF[b]} and {NOUN_OF[c]}", "trio", tuple(memory.ids[n] for n in (a, b, c)), min(1.0, w), {"sure": min(1.0, w), "apart": 1.0 - (near(a, b) + near(a, c) + near(b, c)) / 3}))
    return out


def sentence(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """What it is like, said in an image, or by who has just done what one feels so after."""
    got = felt(memory, text)
    somebody = [*some(rng, cast(memory), 16), *some(rng, animals(memory), 12), *some(rng, tales(memory), 8)]
    out: list[Made] = []
    for name in sorted(got, key=lambda n: (-got[n], n))[:5]:
        x = memory.ids.get(NOUN_OF[name], memory.ids[name])
        fills = [Fill(one(memory, i), (i,), {"image": w}) for w, i in images(memory, x)[:FEW]]
        sure = {"sure": min(1.0, got[name])}
        pools = {"feeling": [Fill(NOUN_OF[name], (x,), sure)], "felt": [Fill(name, (x,), sure)], "image": fills, "body": listed(memory, "feel_body"),
                 "who": [Fill(one_, meant(memory, one_), sure) for one_, of in NAMES["feel_as"].items() if name in of.split()],
                 "a_who": [Fill(one(memory, i), (i,)) for i in somebody], "done": [Fill(done(act), meant(memory, act), sure) for _, act in after(memory).get(name, ())]}
        filled([f for f in SENTENCES if f[0] in GENTLE] if grave(text) else SENTENCES, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), strong, clues)), 3)
    return out


def moving(memory: Memory, feeling: str) -> dict[str, float]:
    """What somebody does that others feel so about, with what means the same."""
    told: dict[str, float] = {}
    for name in {feeling, *(like for like, of in SAME.items() if of == feeling)}:
        for act, n in memory.deeds("moves", name).items():
            if NOT_SHOWN.isdisjoint(act.split()):
                told[act] = told.get(act, 0.0) + n
    return told


OF_NOTHING = re.compile(r"^(?:send|put|take|throw|give|bring|place|hand|drop|lay|set|push|pull|show|tell|carry|lead) (?:to|into|on|onto|in|from|forth|with|at)\b")  # it is not told what


def to_be_seen(memory: Memory, act: str) -> bool:
    """A deed a camera could show: to knit a blanket, and not to improve the situation or to meet their needs."""
    words = act.split()
    return 1 < len(words) < 6 and not OF_NOTHING.match(act) and "their" not in words and "somebody" not in act and NOT_SHOWN.isdisjoint(words) and any(w not in GRAMMAR and (i := noun(memory, w)) is not None and memory.noun[i] > 0.6 and memory.conc[i] > SEEN for w in words[1:])


def evoke(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """What somebody who makes television could show to make people feel so."""
    said = tokens(text)
    name = next((KINDS_OF.get(w, w) for w in reversed(said) if w in KINDS_OF or memory.deeds("moves", w)), "")
    shown = f" {' '.join(memory.texts[v] if (v := root(memory, w)) is not None else w for w in said)} "
    name = next((of for doing_, of in SHOWN.items() if f" {doing_} " in shown), SAME.get(name, name))
    told = moving(memory, name)
    if len(told) < ENOUGH and (x := memory.ids.get(name)) is not None and memory.vector(x) is not None:  # few told of it: what moves people nearly so
        near = max((n for n in NOUN_OF if n != name and memory.ids.get(n) is not None and len(moving(memory, n)) >= 2 * ENOUGH), key=lambda n: (memory.near(x, memory.ids[n]), n), default="")
        told = moving(memory, near) | told
    out: list[Made] = []
    if not told:
        return out
    top = max(told.values())
    seen = {act: n for act, n in told.items() if to_be_seen(memory, act)}
    deeds = [Fill(act, meant(memory, act), {"sure": n / top}) for act, n in (seen if len(seen) >= ENOUGH else told).items() if "somebody" not in act and " " in act]
    who = [*some(rng, cast(memory), 20), *some(rng, animals(memory), 10), *some(rng, tales(memory), 6)]
    pools = {"do": deeds, "does": [Fill(does(f.said), f.parts, f.clues) for f in deeds], "doing": [Fill(f"{doing(f.said.split()[0])} {f.said.partition(' ')[2]}", f.parts, f.clues) for f in deeds],
             "did": [Fill(did(f.said), f.parts, f.clues) for f in deeds], "a_who": [Fill(one(memory, i), (i,)) for i in who], "another": [Fill(one(memory, i), (i,)) for i in who], "whos": [Fill(more(memory, i), (i,)) for i in who], "where": listed(memory, "feel_where")}
    filled(EVOKED, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), strong, clues)), 8)
    return out
