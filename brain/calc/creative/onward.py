"""How a sentence goes on: "When I opened my closet" … "a moth was ironing my shirts".

Nine frames by hand (source: design) for what children and grown-ups write who were asked for an unusual ending: somebody who
does not belong there is busy with what is there; something turned into what looks like it, is made of something odd, or begins to
do what only the living do; a crowd is having its party; behind it lies another place; everybody has shrunk; odd things fall from
the sky; somebody wants to borrow what is there. What is there, what one does with it and who could comes from memory.
"""

import random

from brain.calc.creative.forms import an, doing, many
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import (ARTIFACT, FOOD, acts, around, big, cast, clean, countable, far, heads, known, lookalikes, named, numerous, one, ours,
                                       owner, plain, props, root, shape, tied, with_it)
from brain.calc.creative.words import GRAMMAR, tokens

THERE = 32  # so many of the things that are there are thought of
STRANGE = 0.45  # who turns up has at least so little to do with what the sentence is about


def furnished(memory: Memory, text: str) -> tuple[tuple[int, ...], list[tuple[float, int]]]:
    """What the beginning is about, and what is there, the surest first."""
    about = heads(memory, text) or tuple(i for w in tokens(text) if w not in GRAMMAR and (i := root(memory, w)) is not None and memory.conc[i] > 3)
    there: dict[int, float] = {}
    for h in about:
        for part in (h, *known(memory, memory.texts[h].split(" ")[-1:])):
            for i, w in around(memory, part).items():
                there[i] = max(there.get(i, 0.0), w)
    most = max(there.values(), default=1.0)
    return about, sorted(((w / most, i) for i, w in there.items() if i not in about), key=lambda x: (-x[0], x[1]))[:THERE]


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    about, there = furnished(memory, text)
    form = shape(text)
    own = "their" if form == "that" else owner(text)
    outside = any(memory.texts[h] in named("weather") for h in about) or not about
    who = [w for w in cast(memory) if far(memory, w, about) >= STRANGE]
    out: list[Made] = []

    def put(way: str, clause: str, verb: str, parts, strong: float, **clues: float) -> None:
        said = verb if form == "verb" else f"that {clause}" if form == "that" else clause
        out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues))

    for sure, thing in there:
        name = ours(memory, thing, own)
        ties = sorted(((tied(memory, w, thing), w) for w in who), reverse=True)
        for fit, act in acts(memory, thing)[:8]:
            for tie, w in rng.sample(ties[:10], min(3, len(ties))) + rng.sample(ties, min(2, len(ties))):
                busy = with_it(doing(act), name)
                put("intruder", f"{one(memory, w)} was {busy}", f"found {one(memory, w)} {busy}", (w, thing), sure * fit * (0.3 + 0.7 * tie),
                    sure=sure, fit=fit, tie=tie, far=far(memory, w, about))
        if not big(memory, thing) and memory.cat[thing] == ARTIFACT:
            for tie, w in rng.sample(ties[:12], min(3, len(ties))):
                put("loan", f"{one(memory, w)} wanted to borrow {name}", f"lent {name} to {one(memory, w)}", (w, thing), sure * (0.3 + 0.7 * tie) * 0.5,
                    sure=sure, tie=tie, far=far(memory, w, about))
    for sure, thing in [(1.0, h) for h in about if plain(memory, h)] + there[:22]:
        text_, whole = memory.texts[thing], thing in about or big(memory, thing)
        name = f"the {text_}" if whole else ours(memory, thing, own)
        several = countable(memory, thing) == "many" or not whole and numerous(memory, thing)
        was = "were" if several else "was"
        for k, other in enumerate(i for i in lookalikes(memory, thing) if far(memory, i, about) >= 0.6 and countable(memory, i) != "many"):
            if k == 8:
                break
            into = one(memory, other) if not several or countable(memory, other) != "one" else many(memory.texts[other])
            put("turned", f"{name} turned into {into}", f"saw {name} turn into {into}", (thing, other), sure * (1 - 0.08 * k),
                sure=sure, like=memory.looks(thing, other) or 0.0, far=far(memory, thing, (other,)))
        for stuff in rng.sample(named("made_of"), 4):
            if text_ != stuff and (i := memory.ids.get(stuff)) is not None:
                put("made of", f"{name} {was} made of {stuff}", f"noticed that {name} {was} made of {stuff}", (thing, i), sure * 0.6,
                    sure=sure, far=far(memory, thing, (i,)))
        for act in rng.sample(named("alive"), 3):
            if (i := memory.ids.get(act)) is not None:
                put("alive", f"{name} began to {act}", f"{'heard' if act in named('heard') else 'saw'} {name} {act}", (thing, i), sure * 0.6,
                    sure=sure, tie=max(0.0, memory.near(thing, i)))
    for w in who:
        crowd, near = many(memory.texts[w]), 1 - far(memory, w, about)
        for act in rng.sample(named("play"), 2):
            clause = f"a crowd of {crowd} started {doing(act)}" if outside else f"it was full of {crowd} {doing(act)}"
            put("crowd", clause, f"met a group of {crowd} {doing(act)}", (w, *known(memory, act.split(" ")[-1:])), 0.15 + 0.4 * near, far=1 - near)
    for place in known(memory, named("places")):
        text_ = memory.texts[place]
        put("elsewhere", f"the whole street became {an(text_)}" if outside else f"there was a whole {text_} inside", f"found a door that led to {an(text_)}",
            (place,), 0.3, far=far(memory, place, about))
    for small in known(memory, named("tiny")):
        size = f"shrank to the size of {an(memory.texts[small])}"
        put("size", f"everybody {size}", size, (small,), 0.25)
    if outside:
        fit = [i for i in props(memory) if memory.cat[i] in (FOOD, ARTIFACT) and not big(memory, i) and countable(memory, i) != "mass" and memory.conc[i] > 4.7
               and memory.freq[i] > 2 and memory.reminders.get(i, 0.0) > 0.6 and far(memory, i, about) > 0.7]
        for i in rng.sample(fit, min(60, len(fit))):
            things = many(memory.texts[i]) if countable(memory, i) == "one" else memory.texts[i]
            put("fall", f"{things} fell from the sky", f"saw {things} fall from the sky", (i,), 0.4, far=far(memory, i, about), food=float(memory.cat[i] == FOOD))
    return out
