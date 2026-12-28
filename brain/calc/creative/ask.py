"""Questions about a thing: "a pencil" … "how many pencils would it take to build a bridge?", "could an octopus learn to sharpen a pencil?".

Eleven frames by hand (source: design), filled with what one does with the thing, what else it could serve as, who could have to do
with it, what it is made of, what it looks like and what goes with it. One frame, "does it mind", asks what one asks of the living.
"""

import random

from brain.calc.creative import uses
from brain.calc.creative.forms import an
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import acts, cast, countable, far, known, lookalikes, more, named, one, plain, some, tales, tied, with_it
from brain.calc.creative.think import IDEAL


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    x = memory.find(text)
    if x is None:
        return []
    it, them, out = one(memory, x), more(memory, x), []
    be, do = ("are", "do") if countable(memory, x) == "many" else ("is", "does")

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(said, way, tuple(parts), max(1e-6, strong), clues))

    who = cast(memory)
    ties = {w: tied(memory, w, x) for w in who}
    near = sorted(who, key=lambda w: (-ties[w], w))[:24]
    for fit, act in acts(memory, x)[:12]:
        verb = known(memory, act.split(" ")[:1])
        put("first", f"who was the first person to {with_it(act, it)}?", verb, fit, fit=fit)
        for how in some(rng, named("how"), 3):
            put("how", f"can you {with_it(act, it)} {how}?", (*verb, *known(memory, how.split(" ")[-1:])), 0.7 * fit, fit=fit)
        for w in some(rng, near, 3) + some(rng, who, 1):
            put("who", f"could {one(memory, w)} learn to {with_it(act, it)}?", (*verb, w), fit * (0.3 + 0.7 * ties[w]), fit=fit, tie=ties[w], far=far(memory, w, (x,)))
    little = known(memory, named("little"))
    for idea in uses.imagine(memory, x, IDEAL["uses"], enough=16):
        other = memory.ids[idea.thing]
        sure, name = uses.sure(memory, x, other), one(memory, other)
        put("serves", f"would {it} make a good {memory.texts[other]}?" if countable(memory, other) == "one" else f"could one use {it} as {name}?", (other,), sure,
            works=sure, new=idea.worth)
        for w in some(rng, little, 1):
            put("serves who", f"could {one(memory, w)} use {it} as {name}?", (other, w), 0.8 * sure, works=sure, new=idea.worth)
    if countable(memory, x) == "one":
        for b in known(memory, named("built")):
            if b != x:
                put("how many", f"how many {them} would it take to build {one(memory, b)}?", (b,), 0.3 + 0.5 * uses.sure(memory, x, b), works=uses.sure(memory, x, b),
                    far=far(memory, b, (x,)))
    for w in tales(memory):
        put("what would", f"what would {one(memory, w)} do with {it}?", (w,), 0.2 + 0.6 * ties[w], tie=ties[w], far=far(memory, w, (x,)))
    for stuff in some(rng, named("made_of"), 10):
        i = memory.ids.get(stuff)
        if i is not None and i not in memory.out("made", x):
            put("made of", f"what if {them} were made of {stuff}?", (i,), 0.3, far=far(memory, i, (x,)))
    for stuff in memory.out("made", x):
        if plain(memory, stuff) and countable(memory, stuff) == "mass":
            put("remembers", f"{do} {it} still remember being {memory.texts[stuff]}?", (stuff,), 0.4)
    for k, other in enumerate(lookalikes(memory, x)[:10] if countable(memory, x) != "mass" else ()):
        if countable(memory, other) == "one":
            put("really", f"{be} {it} just {an(memory.texts[other])} in disguise?", (other,), 0.5 - 0.03 * k, like=memory.looks(x, other) or 0.0, far=far(memory, x, (other,)))
    for doing in named("minds"):
        put("does it mind", f"{do} {it} {doing}?", known(memory, doing.split(" ")[-1:]), 0.3)
    return out
