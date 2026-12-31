"""The good side of something bad: "you missed the last bus" … "finally a walk under the stars".

What it gives time for comes from what people do in their free time, what one needs then from what they told of it (`needs.tsv`). Whom one
gets to know is whose trade is near to it. The frames are by hand (source: design), in the table `bright` of `stage.toml`: a story to tell,
something new to buy, what one need not do any more, who is glad of it, that it could have been worse, and what one learns by it. Where it
is no matter for a joke, an illness or an accident, there are others, in `bright_grave`.
"""

import random
import re
from functools import lru_cache

from brain.calc.creative import uses
from brain.calc.creative.forms import doing
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import GRAVE, grave, read, unknown
from brain.calc.creative.slots import Fill, filled, frames, listed, meant
from brain.calc.creative.solve import MISHAPS, able
from brain.calc.creative.stage import ARTIFACT, FOOD, PLANT, acts, animals, big, clean, countable, far, known, more, named, noun, one, plain, some, tied, with_it
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import PERSONS, UNSAID

FRAMES, GENTLE = frames("bright"), frames("bright_grave")
CHORES = frozenset(named("bright_chores"))
TIED = 0.2  # who has less to do with it is not glad of it
FELT = frozenset("love like enjoy want need hate prefer appreciate have be".split())
OFTEN, FEW = 12, 5  # so many tell of doing such a thing for fun, and nobody doubts it
MINE = {"their": "my", "them": "me", "themselves": "myself", "your": "my", "you": "me", "yourself": "myself", "somebody's": "a friend's"}


@lru_cache(maxsize=1)
def fun(memory: Memory) -> tuple[tuple[str, float], ...]:
    """What people do for fun, and how surely: what is of a kind with much else that they do for it, as all that one can play."""
    told, kinds = memory.deeds("leisure", ""), {}
    for act, n in told.items():
        if act.split()[0] not in FELT:  # that they love books is nothing they go and do
            kinds[act.split()[0]] = kinds.get(act.split()[0], 0.0) + n
    least = min(FEW, max(kinds.values(), default=0.0))
    return tuple((act, min(1.0, kinds[act.split()[0]] / OFTEN) * min(1.0, 0.4 + 0.2 * n)) for act, n in sorted(told.items()) if kinds.get(act.split()[0], 0.0) >= least)


def mine(act: str) -> str:
    """Said of oneself: "walk their dog" is "walk my dog"."""
    return " ".join(MINE.get(w, w) for w in act.split())


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    scene, out = read(memory, text), []
    if unknown(memory, text):
        return out
    about = tuple(i for i in (*scene.missing, *scene.things) if memory.conc[i] > 3.5 and memory.texts[i] not in PERSONS | UNSAID)
    gone = {*scene.missing, *(d.what for d in scene.deeds if d.verb in MISHAPS)}
    owned = [i for i in about if i in gone and plain(memory, i) and memory.cat[i] == ARTIFACT]
    free = fun(memory)
    ties = {b: max((tied(memory, b, a) for a in about), default=0.0) for b in animals(memory)}
    deeds = [mine(d.said) for d in scene.deeds if d.what is not None and d.you]
    seen = [i for i in about if plain(memory, i) and countable(memory, i) == "one" and memory.cat[i] in (ARTIFACT, PLANT, FOOD)][:3]
    folk = [who for who, _ in scene.people if who.split()[0] in ("the", "your") or who[:1].isupper()][:2]
    pools = {
        "leisure": [Fill(mine(act), meant(memory, act), {"sure": n}) for act, n in free], "a_leisure": [Fill(f"{doing(act.split()[0])} {mine(act).partition(' ')[2]}".strip(), meant(memory, act), {"sure": n}) for act, n in free],
        "new": [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in owned], "a_new": [Fill(one(memory, i), (i,), {"told": 1.0}) for i in owned if not big(memory, i)],
        "more_new": [Fill(more(memory, i), (i,), {"told": 1.0}) for i in owned],
        "trade": [Fill(one(memory, w), (w,), {"able": s}) for s, w in able(memory, about)[:6]],
        "chore": [Fill(with_it(act, more(memory, i)), (i,), {"sure": w}) for i in about for w, act in acts(memory, i) if act in CHORES and memory.find(f"{act} {memory.texts[i]}") is None],
        "glad": [Fill(more(memory, b), (b,), {"tie": ties[b]}) for b in sorted(ties, key=lambda b: (-ties[b], b))[:10] if ties[b] > TIED],
        "treat": listed(memory, "solve_treats"), "worse": listed(memory, "bright_worse"), "virtue": listed(memory, "bright_virtues"), "who": listed(memory, "bright_who"),
        "being": [Fill(one(memory, i), (i,), {"far": far(memory, i, about)}) for i in some(rng, known(memory, named("beings")), 8)],
        "again": [Fill(act, meant(memory, act)) for act in deeds], "strength": listed(memory, "bright_strengths"),
        "thing": [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in seen], "gone": [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in owned if countable(memory, i) == "one"], "broken": [Fill(more(memory, i), (i,), {"told": 1.0}) for i in owned],
        "a_use": [Fill(one(memory, memory.ids[idea.thing]), (memory.ids[idea.thing],), {"works": uses.sure(memory, x, memory.ids[idea.thing])}) for x in owned[:1] if x in memory.things for idea in uses.imagine(memory, x, IDEAL["uses"], enough=6)],
        "folk": [Fill(re.sub(r"^your\b", "my", who), (), {"told": 1.0}) for who in folk if who[:1].isupper() or (i := noun(memory, who.split()[-1])) is not None and memory.texts[i] == who.split()[-1]],
        "folks": [Fill(re.sub(r"^your\b", "my", who), (), {"told": 1.0}) for who in folk],
        "gentle": listed(memory, "bright_gentle") if grave(text, GRAVE) else [], "ill": [Fill("them")] if grave(text, GRAVE) else [],  # whose house burned down has no time for it
    }
    filled(GENTLE if grave(text) else FRAMES, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), strong, clues)), 5)
    return out
