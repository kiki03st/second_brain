"""Things that are so: "huge" … "an elephant's bathtub", "a kid's imagination".

What is so comes from the norms, from what people think of when they hear the word, from what texts liken to it and from the
words it stands before in books. Frames by hand (source: design): the thing itself, what belongs to somebody who is so or who has much of
it, something full of such things or made of such stuff, and somebody's feeling or doing that is so: "a king's mistake".
"""

import random

from brain.calc.creative.forms import an
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import (ACT, ANIMAL, ARTIFACT, BODY, FOOD, HAPPENING, NO_PROPS, PLANT, STUFF, UNSEEABLE, UTTERED, big, cast, countable, far, known, more,
                                       named, one, props, several, some, tied)
from brain.calc.creative.words import LANDS, PERSONS, UNSAID

OWNED = {ACT, UTTERED, HAPPENING, *UNSEEABLE}  # what somebody does, says, thinks, feels or goes through: no place, no time, no number and nobody
# how far each source makes sure that a thing is so when it says it with all its weight, and the weight that is all
TOLD = (("as", True, 0.0, 90.0, 0.8), ("prop", False, 0.0, 0.4, 0.8), ("assoc", False, 0.0, 0.12, 0.6), ("pair", True, 1.4, 2.2, 0.6), ("pair", False, 2.0, 2.5, 0.4))


def bearers(memory: Memory, quality: int) -> dict[int, float]:
    """What is so, with how sure that is, 0 to 1. Each source adds to what the others leave open. Of persons only those are named that
    may turn up in a sentence, an ogre, but nobody real and no kind of people that somebody belongs to."""
    left, figures = {}, set(cast(memory))
    for kind, out, start, full, most in TOLD:
        for i, w in (memory.out if out else memory.into)(kind, quality).items():
            text = memory.texts[i]
            if memory.noun[i] >= 0.5 and memory.freq[i] >= 1.4 and len(text) > 2 and text not in UNSAID | PERSONS | LANDS and (memory.cat[i] != PERSON or i in figures):
                left[i] = left.get(i, 1.0) * (1.0 - most * min(1.0, max(0.0, w - start) / full))
    return {i: 1.0 - w for i, w in left.items() if w < 1.0}


def made(memory: Memory, quality: str, rng: random.Random) -> list[Made]:
    q = memory.find(quality)
    if q is None:
        return []
    sure, out = bearers(memory, q), []
    told = lambda i: {"meaning": max(0.0, memory.near(q, i)), "common": min(1.0, memory.freq[i] / 6)}  # of what is said to be so
    for i, s in sure.items():
        if not memory.conc[i]:
            continue  # nearly all that the norms do not know is a name: Tokyo
        said = min(1.0, (memory.into("assoc", q).get(i, 0.0) + memory.out("assoc", q).get(i, 0.0)) / 0.08)
        solid = memory.conc[i] >= 3.4
        out.append(Made(one(memory, i) if solid else memory.texts[i], "thing" if solid else "idea", (i,), s * min(1.0, memory.freq[i] / 3) + 1e-6,
                        {"sure": s, "new": 1.0 - said, "far": far(memory, i, (q,)), "solid": memory.conc[i] / 5, **told(i)}))
    who = cast(memory)
    top = [w for w in sorted(who, key=lambda w: (-sure.get(w, 0.0), w))[:14] if sure.get(w, 0.0) > 0.05]
    has = known(memory, named("has"))
    fit = {p: sure.get(p, 0.0) + 0.5 * max(0.0, memory.near(q, p)) for p in has}
    grown = known(memory, named("grown"))
    for p in sorted(has, key=lambda p: (-fit[p], p))[:12]:
        for w in dict.fromkeys(top + some(rng, who, 10)):
            tie = tied(memory, w, p)
            if (p in grown and tie < 0.4) or (memory.cat[p] == BODY and tie < 0.15 and memory.cat[w] != ANIMAL):  # no cobra has a feather
                continue
            out.append(Made(f"{an(memory.texts[w])}'s {memory.texts[p]}", "belonging", (w, p), (fit[p] + 0.6 * sure.get(w, 0.0)) * (0.4 + 0.6 * tie) * 0.5 + 1e-6,
                            {"sure": min(1.0, fit[p]), "who": sure.get(w, 0.0), "tie": tie, "far": far(memory, w, (q,)), **told(p)}))
    seen = [i for i in sorted(sure, key=lambda i: (-sure[i], i)) if sure[i] > 0.15 and memory.conc[i] > 4 and memory.texts[i] not in NO_PROPS and not several(memory, i)]
    for i in [i for i in seen if memory.cat[i] in (ANIMAL, ARTIFACT, BODY, FOOD, PLANT, STUFF)][:16]:
        for v in some(rng, known(memory, named("filled")), 2):
            if v != i:
                out.append(Made(f"{one(memory, v)} full of {more(memory, i)}", "full of", (v, i), 0.5 * sure[i], {"sure": sure[i], "far": far(memory, v, (i,)), **told(i)}))
    things = [i for i in props(memory) if memory.cat[i] == ARTIFACT and not big(memory, i)]
    for i in [i for i in seen if memory.cat[i] in (FOOD, STUFF) and countable(memory, i) == "mass"][:8]:
        for v in some(rng, things, 3):
            out.append(Made(f"{one(memory, v)} made of {memory.texts[i]}", "made of", (v, i), 0.4 * sure[i], {"sure": sure[i], "far": far(memory, v, (i,)), **told(i)}))
    opposite = [*memory.out("anti", q), *memory.into("anti", q)]
    ideas = [i for i in sorted(sure, key=lambda i: (-sure[i], i)) if memory.conc[i] < 3.4 and memory.freq[i] > 2.4 and memory.cat[i] in OWNED and not memory.texts[i].endswith("ing")
             and all(memory.near(i, o) <= memory.near(i, q) for o in opposite)][:12]  # silence is no loud thing
    for i in ideas:
        for w in some(rng, who, 3):
            out.append(Made(f"{an(memory.texts[w])}'s {memory.texts[i]}", "somebody's", (w, i), 0.4 * sure[i], {"sure": sure[i], "tie": tied(memory, w, i), "far": far(memory, w, (q,)), **told(i)}))
    return out
