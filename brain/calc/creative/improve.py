"""A thing made better, and inventions for a purpose: "umbrella" … "an umbrella with a parachute", "reduce the litter in parks" …
"train crows to collect it", "bins that hand out candy whenever somebody feeds them".

A thing is changed in ways inventors change things (source: design): it gets a part of something else, does a second job, is made of
another stuff, becomes as big or as small as something else, does something when one uses it, runs on something odd, is made for somebody
else, or is crossed with what looks like it. For a purpose the same is done to the things that have to do with it, and the work is
given to an animal, a game, or whoever gets something for it.
"""

import random

from brain.calc.creative import uses
from brain.calc.creative.forms import an, does, doing, many
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import (ARTIFACT, FOOD, acts, around, big, cast, clean, countable, far, heads, known, lookalikes, more, named, noun, one, plain, root,
                                       tied, with_it)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, tokens

OPENING = frozenset("a the some develop find think design invent create make suggest ways way ideas idea how help".split())  # before the "to" of a purpose
MENDED = 10  # so many things that have to do with a purpose are changed
VAGUE = frozenset("way idea amount number system use improve reduce increase help make develop people person space place city help public design risk source efficiency many can".split())


def changed(memory: Memory, x: int, rng: random.Random, sure: float, kinds: str, name: str = "") -> list[Made]:
    """The thing in new forms. `sure` says how surely it is the right thing to change, `kinds` begins the names of the frames, `name` is what
    it was called."""
    it, out = an(name) if name and countable(memory, x) == "one" else name or one(memory, x), []
    several = countable(memory, x) == "many"
    who = cast(memory)

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said), kinds + way, tuple(parts), max(1e-6, sure * strong), {"sure": sure, **clues}))

    for part in named("added"):
        i = noun(memory, part.split(" ")[-1])
        if i is not None and i != x and i not in memory.out("part", x):
            put("with", f"{it} with {part}", (i,), 0.4 + 0.5 * max(0.0, memory.near(x, i)), near=max(0.0, memory.near(x, i)))
    for idea in uses.imagine(memory, x, IDEAL["uses"], enough=12):
        other = memory.ids[idea.thing]
        works = uses.sure(memory, x, other)
        put("second job", f"{it} that can also be used as {one(memory, other)}", (other,), works, works=works, new=idea.worth)
        if countable(memory, other) == "one" and countable(memory, x) == "one":
            put("folds out", f"{it} that folds out into {one(memory, other)}", (other,), 0.7 * works, works=works, new=idea.worth)
    for stuff in rng.sample(named("made_of"), 10):
        i = memory.ids.get(stuff)
        if i is not None and i not in memory.out("made", x):
            put("made of", f"{it} made of {stuff}", (i,), 0.3 + 0.3 * max(0.0, memory.near(x, i)), far=far(memory, i, (x,)))
    for fit, act in acts(memory, x)[:8]:
        for voice in rng.sample(named("voices"), 3):
            when = f"when you {with_it(act, 'them' if several else 'it')}"
            put("does", f"{it} that {plural_verb(voice) if several else voice} {when}", known(memory, act.split(" ")[:1]), 0.8 * fit, fit=fit)
    for fuel in rng.sample(named("fuels"), 5):
        put("runs on", f"{it} that {'run' if several else 'runs'} on {fuel}", known(memory, fuel.split(" ")[-1:]), 0.3)
    for w in rng.sample(who, 12):
        put("for", f"{it} for {more(memory, w)}", (w,), 0.3 + 0.3 * tied(memory, w, x), tie=tied(memory, w, x), far=far(memory, w, (x,)))
    for w in known(memory, named("vast")):
        put("big", f"{it} as big as {one(memory, w)}", (w,), 0.25, far=far(memory, w, (x,)))
    for w in known(memory, named("tiny")):
        if not memory.texts[w] == memory.texts[x]:
            put("small", f"{it} as small as {an(memory.texts[w])}", (w,), 0.2, far=far(memory, w, (x,)))
    for k, other in enumerate(lookalikes(memory, x)[:8]):
        put("crossed", f"{'a mix of ' + it} and {one(memory, other)}", (other,), 0.4 - 0.03 * k, look=memory.looks(x, other) or 0.0, far=far(memory, other, (x,)))
    return out


def plural_verb(voice: str) -> str:
    """ "sings" of one is "sing" of many."""
    verb, *rest = voice.split(" ")
    return " ".join([verb[:-1] if verb.endswith("s") and not verb.endswith("ss") else verb, *rest])


def purpose(memory: Memory, text: str) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """The things a purpose is about, and what is to be done."""
    things = tuple(i for i in heads(memory, text) if memory.texts[i] not in VAGUE)
    happens = [root(memory, w) for w in tokens(text) if w not in GRAMMAR and w not in VAGUE]
    return things, tuple(dict.fromkeys(i for i in happens if i is not None and memory.noun[i] < 0.6 and i not in things))


def harmful(memory: Memory, text: str) -> bool:
    """Is the purpose itself to do harm? "stop thieves from stealing" is not, "ways to steal a car" is."""
    words = tokens(text)
    if words[:1] and words[0] in OPENING and "to" in words:
        words = words[words.index("to") + 1:]
    return not {*words[:1], *(memory.texts[i] for w in words[:1] if (i := root(memory, w)) is not None), " ".join(words[:2])}.isdisjoint(named("harm"))


def invented(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    things, happens = purpose(memory, text)
    near: dict[int, float] = {}
    for h in things:
        if plain(memory, h):
            near[h] = 1.0
        for i, w in around(memory, h).items():
            if memory.cat[i] in (ARTIFACT, FOOD) and memory.near(h, i) > 0.3:
                near[i] = max(near.get(i, 0.0), w * min(1.0, memory.near(h, i) / 0.6))
        for i, w in memory.into("assoc", h).items() | memory.out("assoc", h).items():
            if plain(memory, i) and memory.cat[i] == ARTIFACT:
                near[i] = max(near.get(i, 0.0), min(1.0, w / 0.08))
    out: list[Made] = []
    for i in sorted(near, key=lambda i: (-near[i], i))[:MENDED]:
        out += changed(memory, i, rng, near[i], "goal ")

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said), "goal " + way, tuple(parts), max(1e-6, strong), clues))

    for h in things:
        deeds = [(w, a) for w, a in acts(memory, h) if a.split(" ")[0] in named("chores") or a in named("chores")][:6]
        name = more(memory, h)
        for w, act in deeds:
            for beast in rng.sample(known(memory, named("helpers")), 5):
                put("trained", f"train {many(memory.texts[beast])} to {with_it(act, name)}", (beast, h), 0.6 * w + 0.2, fit=w, tie=tied(memory, beast, h), far=far(memory, beast, things))
            for prize in rng.sample(named("rewards"), 3):
                put("reward", f"everybody who {does(with_it(act, name))} gets {prize}", known(memory, prize.split(" ")[-1:]), 0.6 * w + 0.2, fit=w)
            put("contest", f"a contest for {doing(with_it(act, name))}, with a prize every week", (h,), 0.4 * w + 0.1, fit=w)
            for beast in rng.sample(known(memory, named("helpers")), 2):
                put("robot", f"a robot {memory.texts[beast]} that {does(with_it(act, name))}", (beast, h), 0.5 * w + 0.2, fit=w, tie=tied(memory, beast, h))
        if plain(memory, h) or countable(memory, h) == "mass":
            for idea in uses.imagine(memory, h, IDEAL["uses"], enough=8) if h in memory.things else ():
                other = memory.ids[idea.thing]
                works = uses.sure(memory, h, other)
                put("turned into", f"a machine that turns {name} into {more(memory, other)}", (h, other), works, works=works, new=idea.worth)
    for i in [i for i in sorted(near, key=lambda i: (-near[i], i)) if memory.cat[i] == ARTIFACT and not big(memory, i)][:6]:
        for food in rng.sample(named("eaten"), 2):
            put("eaten", f"{more(memory, i)} made of {food} that one can eat afterwards", (i, *known(memory, [food])), 0.5 * near[i], sure=near[i])
    return out


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """Of a thing its better forms, of a purpose what serves it."""
    words = tokens(text)
    x = memory.find(text)
    if x is None and words and words[0] not in named("purposes") and len(words) < 5:  # "stuffed toy elephant" is an elephant
        x = noun(memory, words[-1])
    if x is None or memory.noun[x] <= 0.5 or words[0] in named("purposes") and len(words) > 1:
        return invented(memory, text, rng)
    return changed(memory, x, rng, 1.0, "", " ".join(words) if words[-1] != memory.texts[x] or len(words) > 1 else "")
