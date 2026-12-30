"""A little story with words that were given: "ladder honey sleep" … "A butler kept honey in a teapot. …".

A story is a chain of what the other questions bring up: somebody who has to do with the words, something odd that befalls a thing, what
one could use it as, what one could ask about it, what would be if it were gone. How it goes is told by one of nine plots by hand
(`plots.py`, source: design), and a plot is the frame of a story, so that one story after the other goes another way.
"""

import random

from brain.calc.creative import ask, phrases, uses, whatif
from brain.calc.creative.forms import capital
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.plots import PLOTS, Scene, Stock
from brain.calc.creative.stage import around, big, far, known, more, named, one, plain, root, tales, tied
from brain.calc.creative.think import IDEAL

STORIES = 40  # so many are made up of every plot, and the best are told
TOOLS, IDEAS = 6, 5  # things at hand, and what each of them could be used as
FEARS = 10  # so much is said of what would be without the thing
CAST = 20  # who has most to do with the words
TROUBLES = ("nobody dares", "everybody must", "offers")  # what comes of a deed the plot has no place for


def role(memory: Memory, word: str) -> tuple[str, int] | None:
    """How a given word is used: as a "thing", as what one can "do", or as how things may be ("so")."""
    i = memory.find(word)
    if i is None:
        return None
    verb = root(memory, word)
    if memory.noun[i] < 0.55 and verb is not None:
        name = memory.texts[verb]
        if name in memory.deeds("alone", "") or memory.deeds("taker", name) or memory.deeds("doer", name):
            return "do", verb
    return ("thing" if memory.noun[i] >= 0.45 else "so"), i


def chore(memory: Memory, verb: int, given: list[int]) -> str:
    """What one does, with something it is done to where the verb wants one: "sleep", but "send letters", and best with what was given: "pump
    petrol"."""
    name = memory.texts[verb]
    if name in memory.deeds("alone", "") or name in named("moves") or name in named("unaided"):
        return name
    for i in given:
        if memory.texts[i] in memory.deeds("taker", name) or name in memory.deeds("done", memory.texts[i]):
            return f"{name} {more(memory, i)}"
    for text in memory.deeds("taker", name):
        i = memory.ids.get(text)
        if i is not None and plain(memory, i) and memory.freq[i] > 2:
            return f"{name} {more(memory, i)}"
    return name


def made(memory: Memory, words: list[str], rng: random.Random) -> list[Made]:
    given = [r for w in words if (r := role(memory, w)) is not None]
    if not given:
        return []
    things, deeds, so = ([i for what, i in given if what == kind] for kind in ("thing", "do", "so"))
    everybody = tales(memory)
    ties = {w: max(tied(memory, w, i) for _, i in given) for w in everybody}
    heroes = sorted(everybody, key=lambda w: (-ties[w], w))[:CAST]
    near: dict[int, float] = {}
    for _, i in given:
        for t, w in around(memory, i).items():
            if t in memory.things and plain(memory, t) and not big(memory, t) and memory.texts[t] not in words:
                near[t] = max(near.get(t, 0.0), w)
    tools = sorted(near, key=lambda t: (-near[t], t))[:TOOLS] or [i for i in things if i in memory.things]
    if not heroes or not known(memory, named("hideouts")) or not known(memory, named("hosts")):
        return []
    works = {t: [(i, uses.sure(memory, t, i), uses.worth(memory, t, i)) for idea in uses.imagine(memory, t, IDEAL["uses"], enough=IDEAS) for i in [memory.ids[idea.thing]]]
             for t in dict.fromkeys((*tools, *things)) if t in memory.things}
    dear = max(things, key=lambda i: memory.conc[i], default=None)  # what one can see is missed most
    missed = [] if dear is None else phrases.imagine(memory, "whatif", whatif.made(memory, memory.texts[dear], rng), IDEAL["whatif"], enough=FEARS)
    stock = Stock(memory, [i for _, i in given], ties, [t for t in tools if works[t]], works, {i: ask.minds(memory, i) for i in things},
                  {dear: [a.made for a in missed if " the last " not in a.text]} if missed else {})
    out = []
    for plot in PLOTS:
        for _ in range(STORIES):
            hero, other = rng.choice(heroes), rng.choice(everybody)
            if hero == other:
                continue
            order = rng.sample(things, len(things))
            first = order.pop() if order else rng.choice(tools or heroes)
            chores = [chore(memory, deed, order) for deed in rng.sample(deeds, len(deeds))]
            scene = Scene(stock, rng, first, " ".join(memory.texts[i] for i in so), order, chores, hero, other, rng.choice(named("places")), rng.choice(named("heard")))
            if (told := plot(scene)) is None:
                continue
            text = told.before + [f"The {who} blamed the {memory.texts[i]}." for who, i in zip(("neighbors", *(memory.texts[i] for i in scene.rest)), scene.rest)]
            clues = {"tie": ties[hero], "far": far(memory, hero, stock.given)} | told.clues
            troubles = [t for t in TROUBLES if t != "everybody must" or plot.__name__ == "befalls"]  # there is something to be heard
            for deed, how in zip(scene.deeds, rng.sample(troubles, len(troubles)) * len(deeds)):
                text.append({
                    "nobody dares": f"After that nobody dared to {deed} any more.", "everybody must": f"Whoever heard it had to {deed} until the morning.",
                    "offers": f"{capital(one(memory, rng.choice(everybody)))} came by and offered to {deed} for a cookie.",
                }[how])
                clues[how] = 1.0
            out.append(Made(" ".join(text + told.after), plot.__name__, (hero, *told.parts), 0.3 + 0.7 * ties[hero], clues))
    return out
