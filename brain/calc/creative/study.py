"""Questions one could study, and how to find out whether a guess is true.

"You have come to an island where nobody has ever lived" … "which of the birds there has never been afraid?". "You think that cows give more
milk when they hear music" … "play the cows a recording of a vacuum cleaner and compare". What there is comes from what is named and from
what the memory finds around it, what the living do there from texts. The frames are by hand (source: design), in the tables `research` and
`experiment` of `stage.toml`: what somebody who studies something asks, and what they do to find out, compare two groups, take something
away, swap it, let choose, watch at night, ask somebody who knows nothing of it.
"""

import random
import re
from functools import lru_cache

from brain.calc.creative.forms import an, doing
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import Scene, deeds, read, spoken
from brain.calc.creative.slots import Fill, filled, frames, listed
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, FOOD, NATURE, PLACE, PLANT, animals, around, big, clean, countable, far, heads, known, more, named, noun, one, plain, some, tales,
                                       tied, workers)
from brain.calc.creative.words import PERSONS, UNSAID

RESEARCH, EXPERIMENT = frames("research"), frames("experiment")
THINK = re.compile(r"^\s*(?:you|i|we|somebody|someone|people|one)?\s*(?:think|believe|suspect|guess|assume|are sure|have the feeling|have noticed|suppose)s?(?: that)?\s+", re.I)
HANGS = re.compile(r"\b(?:when|if|because|after|by|with|without|from|near|during|on)\b", re.I)
SENSED = frozenset("music light sleep color noise smell rain sound song story dream weather temperature wind sunlight laughter".split())  # one cannot take them in one's hands, but can take them away
HEARD = 0.35  # as near to sound in meaning as that is what one can record
THERE = 10  # so much of what is there is thought of
FOLK = frozenset("people person children child baby students student teachers workers adults everybody everyone men women friends neighbors tribe villagers inhabitants".split())


@lru_cache(maxsize=1024)
def there(memory: Memory, about: tuple[int, ...]) -> tuple[tuple[float, int], ...]:
    """What one finds where these things are, without the things themselves."""
    got: dict[int, float] = {}
    for x in about:
        for i, w in around(memory, x).items():
            if i not in about and plain(memory, i):
                got[i] = max(got.get(i, 0.0), w)
    return tuple(sorted(((w, i) for i, w in got.items()), key=lambda x: (-x[0], x[1])))[:THERE]


def alive(memory: Memory, text: str, about: tuple[int, ...]) -> list[Fill]:
    """Who or what lives there, as one says it of many: "the bats", "the people", "the robots"."""
    out = [Fill("people" if w in ("people", "person", "everybody", "everyone") else w if w.endswith("s") or w in ("children", "men", "women") else more(memory, i), (i,), {"told": 1.0})
           for w in dict.fromkeys(spoken(text)) if w in FOLK and (i := noun(memory, w)) is not None]
    out += [Fill(more(memory, i), (i,), {"told": 1.0}) for i in about if memory.cat[i] == ANIMAL or memory.texts[i] in ("robot", "alien", "ghost")]
    ties = {b: max((tied(memory, b, a) for a in about), default=0.0) for b in animals(memory)}
    out += [Fill(more(memory, b), (b,), {"tie": ties[b]}) for b in sorted(ties, key=lambda b: (-ties[b], b))[:8]]
    return out


def named_there(memory: Memory, scene: Scene) -> tuple[int, ...]:
    return tuple(i for i in scene.things if memory.conc[i] > 3.5 and memory.noun[i] > 0.6 and memory.texts[i] not in PERSONS | UNSAID)


def pools_of(memory: Memory, text: str, rng: random.Random) -> tuple[dict[str, list[Fill]], tuple[int, ...]]:
    scene = read(memory, text)
    about = named_there(memory, scene)
    lies = there(memory, about)
    own = [Fill(more(memory, i), (i,), {"told": 1.0}) for i in about]
    near = [Fill(more(memory, i), (i,), {"tie": w}) for w, i in lies if countable(memory, i) != "mass"]
    others = [i for i in known(memory, named("study_things")) if i not in about]
    pools = {
        "living": alive(memory, text, about), "things": own + near[:4], "thing": [Fill(one(memory, i), (i,), {"told": 1.0}) for i in about if not big(memory, i)] + [Fill(one(memory, i), (i,), {"tie": w}) for w, i in lies if not big(memory, i)][:4],
        "it": [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in about], "human": listed(memory, "study_human"), "lack": listed(memory, "study_lack"), "mystery": listed(memory, "study_mystery"),
        "new": [Fill(one(memory, i), (i,), {"far": far(memory, i, about)}) for i in some(rng, others, 12)], "trade": [Fill(one(memory, w), (w,), {"tie": max((max(0.0, memory.near(w, a)) for a in about), default=0.0)}) for w in some(rng, workers(memory), 12)],
        "being": [Fill(one(memory, i), (i,)) for i in some(rng, tales(memory), 6)], "count": listed(memory, "study_count"),
    }
    return pools, about


def researched(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """What one could want to find out there."""
    pools, about = pools_of(memory, text, rng)
    out: list[Made] = []
    filled(RESEARCH, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said) + "?", way, tuple(parts), max(1e-6, strong), clues)), 4)
    return out


def factor(memory: Memory, text: str, who: set[int]) -> list[int]:
    """What the guess says it hangs on: the music the cows hear, and not the milk they give."""
    parts = HANGS.split(text, maxsplit=1)
    for part in (parts[-1], text) if len(parts) > 1 else (text,):
        if found := [i for i in heads(memory, part) if i not in who and (memory.cat[i] in (ARTIFACT, FOOD, NATURE, PLANT, PLACE) or memory.texts[i] in SENSED)]:
            return found
    return []


def tested(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """How one could find out whether it is so."""
    text = THINK.sub("", text)
    pools, about = pools_of(memory, text, rng)
    told = [f for f in pools["living"] if f.clues.get("told")]
    subject = told[:1] or [Fill(more(memory, i), (i,)) for i in about[:1]]
    if not subject:
        return []
    who = {i for f in subject for i in f.parts}
    on = factor(memory, text, who)
    done = [Fill(d.said, tuple(i for i in (memory.ids.get(d.verb), d.what) if i is not None)) for d in deeds(memory, text) if d.what not in who]
    amount = lambda i: memory.texts[i] if countable(memory, i) == "mass" or memory.texts[i] in SENSED else more(memory, i)
    x = lambda of, said=amount: [Fill(said(i), (i,), {"told": 1.0}) for i in of]
    sound = memory.ids.get("sound")
    pools |= {"who": subject, "x": x(on), "more_x": x(on, lambda i: ("much " if amount(i) == memory.texts[i] else "many ") + amount(i)),
              "heard": x([i for i in on if sound is not None and memory.near(i, sound) > HEARD]), "do": done, "doing": [Fill(f"{doing(f.said.split()[0])} {f.said.partition(' ')[2]}".strip(), f.parts) for f in done], "stuff": listed(memory, "made_of"),
              "costume": [Fill(an(memory.texts[i]), (i,)) for i in who if memory.cat[i] in (ANIMAL, PERSON, PLANT)]}
    out: list[Made] = []
    filled(EXPERIMENT, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues)), 4)
    return out
