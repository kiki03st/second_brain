"""What if there were no more of something: "no sleep" … "beds would be used as trampolines", "comforters would drop out of the shops".

First comes what hangs on it. That has a direction: a nightmare needs sleep, sleep needs no nightmare. What one does with a thing,
what a thing is for, what it brings about, what makes people think of it and who works with it tell that. Then, in frames by hand
(source: design), what becomes of all that: there is no more of it, it serves as something else, stands in a museum, nobody does any
more what one did with it, who worked with it looks for other work, its places become other places, its words are forgotten, and who
was robbed for it keeps what they have. Some of it takes two steps: no sugar, no cavities, no work for dentists.
"""

import math
import random
from functools import lru_cache

from brain.calc.creative import uses
from brain.calc.creative.forms import an, doing, many
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import (BUILT, NAMES, acts, animals, big, cast, countable, counted, far, known, lookalikes, more, named, noun, one, plain, props, several, some,
                                       tales, with_it, workers)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

SURE = 0.75  # how far one source alone makes sure that something hangs on it
SERVE = 10  # of so many things it is asked what else they could be used as
SMALL = 0.25  # what is only written together with it has to be so near in meaning
STANDING = 14  # so many things are thought of that could stand in for what is gone
COMMON = 130  # a word that stands before so many others means too much to be forgotten
ROOMS = BUILT | frozenset(named("rooms"))


def deeds_of(memory: Memory, thing: int) -> tuple[int, ...]:
    """The verbs one thinks of: without sleep nobody sleeps, dreams or naps."""
    return known(memory, NAMES["deeds"].get(memory.texts[thing], "").split())


@lru_cache(maxsize=256)
def hangs(memory: Memory, thing: int) -> dict[int, tuple[float, float]]:
    """What hangs on the thing: how surely, 0 to 1, and how near it is in meaning."""
    sides, left = (thing, *deeds_of(memory, thing)), {}

    def add(i: int, w: float) -> None:
        text = memory.texts[i]
        if i not in sides and memory.noun[i] >= 0.5 and memory.freq[i] >= 1 and text not in UNSAID and text not in PERSONS and text not in GRAMMAR:
            left.setdefault(i, []).append(w)

    for side in sides:
        text = memory.texts[side]
        for i, w in memory.into("act", side).items():
            add(i, min(1.0, w / 0.4))
        for i, w in memory.into("assoc", side).items():
            add(i, min(1.0, w / 0.12))
        for field in (memory.into("comp", side), memory.out("comp", side)):
            for i in field:
                if memory.near(thing, i) > SMALL:
                    add(i, 0.6)
        for name, w in memory.deeds("brings", text).items():
            add(memory.ids[name], min(1.0, w / 0.25))
        for kind, share in (("served", 1.0), ("doer", 0.7), ("maker", 0.8)):
            for name, w in memory.deeds(kind, text).items():
                i = memory.ids.get(name)
                if i is not None and (kind == "served" or i in workers(memory)):
                    add(i, share * min(1.0, w / 4))
    out = {}
    for i, got in left.items():
        near = max(max(0.0, memory.near(side, i)) for side in sides)
        out[i] = (1.0 - math.prod(1.0 - SURE * w for w in got)) * min(1.0, 0.35 + 1.3 * near), near
    return out


@lru_cache(maxsize=4096)
def livers(memory: Memory, thing: int) -> tuple[tuple[float, int], ...]:
    """Who lives on it: persons one is by trade who come to mind with it, or do it, the surest first."""
    trades, out = frozenset(workers(memory)), {}
    for field in (memory.out("assoc", thing), memory.into("assoc", thing)):
        for i, w in field.items():
            out[i] = max(out.get(i, 0.0), min(1.0, w / 0.1))
    for name, w in memory.deeds("doer", memory.texts[thing]).items():
        if (i := memory.ids.get(name)) is not None:
            out[i] = max(out.get(i, 0.0), min(1.0, w / 6))
    got = ((w * min(1.0, max(0.0, memory.near(i, thing)) / 0.4), i) for i, w in out.items() if i in trades)
    return tuple(sorted((x for x in got if x[0] > 0.2), key=lambda x: (-x[0], x[1])))


def stand_ins(memory: Memory, thing: int) -> list[tuple[float, int]]:
    """What could do as the thing when there is no more of it, the surest first: what did so before, and what is near in meaning."""
    if thing not in memory.things:
        return []
    near = {i: max(0.0, memory.near(thing, i)) + 0.3 * math.log1p(memory.served("text", i).get(thing, 0) + memory.served("people", i).get(thing, 0)) for i in props(memory) if i != thing}
    best = sorted((i for i in near if near[i] > SMALL and memory.near(thing, i) < 0.7), key=lambda i: (-near[i], i))[:STANDING]
    return sorted(((uses.sure(memory, i, thing), i) for i in best), key=lambda x: (-x[0], x[1]))


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    x = topic(memory, text)
    if x is None:
        return []
    hang, out, weak = hangs(memory, x), [], frozenset(named("weak"))
    rank = sorted(hang, key=lambda i: (-hang[i][0], i))

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(said, way, tuple(parts), max(1e-6, strong), clues))

    trades, beasts = workers(memory), animals(memory)
    for name, share in list(memory.deeds("brings", memory.texts[x]).items())[:12]:
        i = memory.ids[name]
        if name in weak or memory.near(x, i) > 0.8:
            continue
        near, end = max(0.0, memory.near(x, i)), f"there would be no more {more(memory, i) if counted(memory, i) else name}"
        put("no effect", end, (i,), share, sure=share, near=near)
        for tie, who in livers(memory, i)[:3]:
            put("no effect, no work", f"{more(memory, who)} would have to look for other work, because {end}", (i, who), share * tie, sure=share, near=near, fit=tie)
    for sure, i in stand_ins(memory, x):
        put("stands in", f"people would use {more(memory, i)} as {more(memory, x)}", (i,), sure, works=sure, far=far(memory, i, (x,)))
    gone = [(1.0, memory.texts[d]) for d in deeds_of(memory, x)] or [(fit, with_it(act, more(memory, x))) for fit, act in acts(memory, x)[:3]]
    for fit, act in gone:
        for other in some(rng, named("play"), 6):
            put("instead", f"people would {other} instead of {doing(act)}", known(memory, [other.split(" ")[-1], act.split(" ")[0]]), 0.4 * fit, fit=fit)
    for i in [i for i in rank if i in beasts][:10]:
        sure, near = hang[i]
        put("die out", f"{many(memory.texts[i])} would die out", (i,), sure, sure=sure, near=near)
    things = [i for i in rank if i in memory.things and plain(memory, i) and i not in trades][:32]
    for k, i in enumerate(things):
        sure, near = hang[i]
        them = more(memory, i)
        for idea in uses.imagine(memory, i, IDEAL["uses"], enough=4) if k < SERVE else ():
            other = memory.ids[idea.thing]
            to = more(memory, other) if countable(memory, i) != "mass" else one(memory, other)
            put("serves", f"{them} would be used as {to}", (i, other), sure, sure=sure, near=near, works=uses.sure(memory, i, other), new=idea.worth)
        if not big(memory, i):
            put("museum", f"people would go to a museum to see {one(memory, i)}", (i,), 0.5 * sure, sure=sure, near=near)
        for fit, act in acts(memory, i)[:4]:
            put("no more", f"nobody would {with_it(act, them)} any more", (i, *known(memory, act.split(" ")[:1])), sure * fit, sure=sure, near=near, fit=fit)
        for stuff in memory.out("made", i):
            for beast in memory.into("part", stuff):
                if beast in beasts and memory.conc[stuff] > 4:
                    keep = more(memory, noun(memory, memory.texts[stuff]) or stuff)
                    put("saved", f"{many(memory.texts[beast])} would keep their {keep}", (beast, stuff), 0.5 * sure, sure=sure, near=near)
    for i in [i for i in rank if i in trades][:16]:
        sure, near = hang[i]
        put("out of work", f"{more(memory, i)} would have to look for other work", (i,), sure, sure=sure, near=near)
        for other in some(rng, [w for w in tales(memory) if memory.near(i, w) < 0.45], 3):
            put("new work", f"{more(memory, i)} would become {more(memory, other)}", (i, other), 0.5 * sure, sure=sure, near=near, far=far(memory, i, (other,)))
    for i in [i for i in rank if memory.texts[i] in ROOMS][:12]:
        sure, near = hang[i]
        for k, other in enumerate(o for o in lookalikes(memory, i) if memory.texts[o] in ROOMS):
            if k < 5:
                put("new place", f"{many(memory.texts[i])} would be turned into {many(memory.texts[other])}", (i, other), sure * (1 - 0.1 * k), sure=sure, near=near,
                    far=far(memory, i, (other,)))
    for i in [i for i in rank if i not in memory.things and i not in trades and memory.noun[i] > 0.7 and memory.conc[i] > 0 and hang[i][1] < 0.8 and i not in cast(memory)
              and memory.texts[i] not in weak and not several(memory, i) and len(memory.out("pair", i)) < COMMON][:24]:
        sure, near = hang[i]
        put("lost word", f'nobody would know what the word "{memory.texts[i]}" means', (i,), sure, sure=sure, near=near)
        put("lost word", f"children would ask what {an(memory.texts[i]) if counted(memory, i) else memory.texts[i]} was", (i,), 0.7 * sure,
            sure=sure, near=near)
    return out


GONE = frozenset("no without nobody none longer lost lose gone stopped vanished disappeared ran".split())  # what is missing comes after it
VAGUE = frozenset("sense ability need use result end world people everyone everybody society kind sort lack idea half".split())


def topic(memory: Memory, text: str) -> int | None:
    """What is gone: the word itself, or in a sentence the first noun after "no", "lost" and the like, else the first one. What one can do no
    more goes by the noun of it: "to read" by "reading"."""
    whole = memory.ids.get(" ".join(text.lower().split()))
    if whole is not None:
        return whole
    words = tokens(text.lower().partition(" if ")[2] or text)
    after = next((k for k, w in enumerate(words) if w in GONE), -1)
    for rest in (words[after + 1:], words):
        for before, w in zip([""] + rest, rest):
            if w in GRAMMAR or w in VAGUE:
                continue
            deed = next((i for form in (f"{w}ing", f"{w[:-1]}ing") if (i := memory.ids.get(form)) is not None), None)
            if before == "to" and deed is not None:
                return deed
            i = noun(memory, w)
            if i is not None and memory.noun[i] > 0.3 and w not in ("needed", "wanted", "used"):
                return i
    return None
