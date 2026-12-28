"""Why something odd is so: "The river has turned red" … "a dragon has painted it".

Frames by hand (source: design) for what people write who are asked for a creative reason. Somebody did it, who one would not have
thought of; the thing is really something else for which it is nothing odd; it does so of its own accord, by a feeling, because it has
caught or swallowed something or for somebody's sake; somebody needs it as something; those who live there have lost a bet, are under
a spell or have been taught by a frog. What brings about a change of that kind (`brain/data/creative/stage.toml`), who
could do so, what else is like that, what it is mistaken for and what goes with a feeling comes from memory.
"""

import random
from collections.abc import Iterator
from dataclasses import dataclass, replace
from functools import lru_cache

from brain.calc.creative import uses
from brain.calc.creative.forms import did, does, doing
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.so import bearers
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BODY, BUILT, FOOD, GROUP, NAMES, NATURE, OUT, PLANT, STUFF, TWINS, animals, around, cast, countable, far, known, lookalikes, more, named, noun, one,
                                       plain, root, some, tied, verbs, with_it)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

NEVER = frozenset("never no not without nobody nothing cannot".split())
ENDED = frozenset("stop stops stopped".split())
ALL = frozenset("nobody everybody everyone anybody people villagers".split())  # those who live there, whoever they are
SOAKED = frozenset(("coloured", "smelly", "hot", "cold", "bright", "loud", "wet"))  # changes that what is inside brings about
EMPTY = frozenset("one two see seem outside night day evening morning time look way every each all some many never always".split())
FEELINGS = tuple(tuple(f.split(": ")) for f in named("feelings"))  # a feeling, and how it came about
FELT = 0.3  # a feeling goes with a change by at least so much


@dataclass(frozen=True)
class Odd:
    """What is odd: what it is about, and what is said of it."""

    x: int
    things: tuple[int, ...]
    living: tuple[int, ...]
    happens: tuple[int, ...]
    kinds: tuple[str, ...]  # of change
    signs: tuple[int, ...]  # the words that tell of a change
    ended: bool  # it is over
    never: bool  # it is never so
    undone: str  # and what it is that is never done, where that is told
    several: bool
    person: bool

    @property
    def not_done(self) -> bool:
        return self.ended or self.never

    @property
    def about(self) -> tuple[int, ...]:
        return self.things + self.living + self.happens

    def they(self, memory: Memory) -> dict[str, str]:
        """How those are spoken of who live there, be it one or many."""
        alone = self.living == (self.x,) and not self.several
        return (self if alone else replace(self, several=True)).forms(memory) | {"them": "it" if alone and not self.person else "them"}

    @property
    def it(self) -> str:
        return "them" if self.several or self.person else "it"

    def forms(self, memory: Memory) -> dict[str, str]:
        """How it is spoken of: "they have", "it has", "the teacher has"."""
        if self.several:
            return {"it": "they", "is": "are", "has": "have", "wants": "want", "misses": "miss", "its": "their"}
        it, its = (f"the {memory.texts[self.x]}", "their") if self.person else ("it", "its")
        return {"it": it, "is": "is", "has": "has", "wants": "wants", "misses": "misses", "its": its}


def split(memory: Memory, text: str) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
    """The things it is about, the living in it, and what happens."""
    things, living, happens = [], [], []
    for word in tokens(text):
        if word in ALL and (i := memory.ids.get("person")) is not None:
            living.append(i)
        if word in GRAMMAR or word in EMPTY or word in ALL:
            continue
        i, verb = noun(memory, word), root(memory, word)
        if word.endswith("ing") and verb is not None and memory.texts[verb] != word and memory.noun[verb] < 0.7:
            happens.append(verb)
        elif i is not None and (memory.noun[i] > 0.55 or word in TWINS) and memory.conc[i] > 3.3:
            (living if memory.cat[i] in (ANIMAL, PERSON, GROUP) and memory.texts[i] not in BUILT - {"town", "village"} or word in PERSONS else things).append(i)
        elif verb is not None and memory.noun[verb] < 0.7:
            happens.append(verb)
    return tuple(dict.fromkeys(things)), tuple(dict.fromkeys(living)), tuple(dict.fromkeys(happens))


def changes(text: str) -> tuple[str, ...]:
    """The kinds of change the text tells of."""
    words = {form for w in tokens(text) for form in verbs(w)}
    return tuple(name for name, change in NAMES["changes"].items() if words & set(change["signs"].split()))


def odd(memory: Memory, text: str) -> Odd | None:
    things, living, happens = split(memory, text)
    kinds, said = changes(text), tokens(text)
    holes = set(NAMES["changes"]["hole"]["signs"].split())
    x = next((i for i in things if memory.texts[i] in holes), None) if "hole" in kinds else None
    if x is None:  # who lives there, or what is named first
        x = next((memory.ids.get("person") if w in ALL else i for w in said if w in ALL or (i := noun(memory, w)) in things + living), None)
    if x is None:
        return None
    signs = known(memory, [w for w in said if w in {s for k in kinds for s in NAMES["changes"][k]["signs"].split()}])
    several = x == memory.ids.get("person") or any(w != memory.texts[x] and w == more(memory, x) for w in said) or countable(memory, x) == "many"
    deed = next(((memory.texts[e], *(w for w in said[k + 1:k + 2] if w in OUT)) for e in happens for k, w in enumerate(said) if root(memory, w) == e and w not in ENDED), ())
    never = not NEVER.isdisjoint(said)
    person = memory.cat[x] == PERSON or memory.texts[x] in PERSONS
    return Odd(x, things, living, happens, kinds, signs, not ENDED.isdisjoint(said), never, " ".join(deed) if never else "", several, person)


@lru_cache(maxsize=4096)
def normal(memory: Memory, event: int) -> dict[int, float]:
    """For what this is nothing odd, 0 to 1: what is so, and what does so."""
    out = dict(bearers(memory, event))
    for name, w in memory.deeds("doer", memory.texts[event]).items():
        if (i := memory.ids.get(name)) is not None:
            out[i] = max(out.get(i, 0.0), min(1.0, w / 5) * 0.9)
    return out


@lru_cache(maxsize=4096)
def goes_with(memory: Memory, sign: int, word: int) -> float:
    """How much a feeling or an illness makes one think of a change, 0 to 1: red of angry, cold of the flu."""
    if sign == word or word in memory.out("anti", sign) or sign in memory.out("anti", word):
        return 0.0
    counted = max(memory.out("assoc", sign).get(word, 0.0), memory.into("assoc", sign).get(word, 0.0))
    return min(1.0, 0.6 * min(1.0, counted / 0.05) + max(0.0, memory.near(sign, word)))


def guests(memory: Memory, x: int, n: int, rng: random.Random) -> list[int]:
    """Some who have to do with it, and some by chance."""
    who = cast(memory)
    return list(dict.fromkeys(some(rng, sorted(who, key=lambda w: (-tied(memory, w, x), w))[:12], n) + some(rng, who, n)))


def told(memory: Memory, what: Odd, words: str, who: int, thing: int | None) -> str:
    """A phrase of the lists about it: "{it} {is} afraid of {who}"."""
    forms = what.forms(memory)
    if not words.startswith("{it}"):
        forms["it"] = what.it
    return words.format(**forms, who=one(memory, who), thing="" if thing is None else memory.texts[thing] if "{its} {thing}" in words else one(memory, thing))


def by_somebody(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """Somebody has done it, with it or with what it really is, or needs it for something."""
    x, it, everybody, mighty = what.x, what.it, cast(memory), known(memory, named("mighty"))
    kind_of = lambda i: more(memory, i) if what.several else one(memory, i)
    for kind in what.kinds:
        for act in NAMES["changes"][kind]["acts"].split("; "):
            fits = memory.deeds("doer", act)
            undergo = {i: min(1.0, w / 5) for t, w in memory.deeds("taker", act).items() if (i := memory.ids.get(t)) is not None and i != x
                       and memory.cat[i] in (ANIMAL, ARTIFACT, FOOD, NATURE, PLANT, STUFF) and memory.conc[i] > 4.3 and memory.freq[i] > 2 and memory.noun[i] > 0.6}
            like = {i: w * (0.4 + max(0.0, memory.looks(x, i) or 0.0) + 0.5 * max(0.0, memory.near(x, i))) for i, w in undergo.items()}
            score = {w: min(1.0, 0.6 * min(1.0, fits.get(memory.texts[w], 0.0) / 4) + 0.5 * tied(memory, w, x)) for w in dict.fromkeys(everybody + mighty)}
            busy = with_it(doing(act), it)
            for w in dict.fromkeys(sorted(score, key=lambda w: (-score[w], w))[:8] + some(rng, mighty, 5)):
                yield Made(f"{one(memory, w)} is {busy}", "somebody", (w, *known(memory, act.split(" ")[:1])), 0.4 + 0.6 * score[w],
                           {"fit": score[w], "far": far(memory, w, what.about), "mighty": float(w in mighty)})
            for i in sorted(like, key=lambda i: (-like[i], i))[:4]:
                yield Made(f"{'they are' if what.several else 'it is'} really {kind_of(i)}, and somebody is {busy}", "really somebody", (i,), min(1.0, 0.3 + like[i]),
                           {"like": min(1.0, like[i]), "look": max(0.0, memory.looks(x, i) or 0.0), "far": far(memory, i, (x,))})
    for idea in uses.imagine(memory, x, IDEAL["uses"], enough=12) if x in what.things else ():
        other = memory.ids[idea.thing]
        works = uses.sure(memory, x, other)
        ties = sorted(everybody, key=lambda w: (-tied(memory, w, other), w))[:6]
        for w in some(rng, ties, 2) + some(rng, mighty, 1):
            yield Made(f"{one(memory, w)} needs {it} as {kind_of(other)}", "needs", (w, other), 0.6 * works,
                       {"works": works, "new": idea.worth, "tie": tied(memory, w, other), "far": far(memory, w, what.about)})


def by_itself(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """It is really something else, or it is a feeling, an illness, something swallowed or its own will."""
    x, it, about = what.x, what.it, what.about
    kind_of = lambda i: more(memory, i) if what.several else one(memory, i)
    forms, name = what.forms(memory), f"the {more(memory, x) if what.several else memory.texts[x]}"
    they, are, has = forms["it"], forms["is"], forms["has"]
    who = what.they(memory)["it"]
    for event in dict.fromkeys(what.happens + what.signs) if not what.not_done else ():
        fits = {i: s for i, s in normal(memory, event).items() if i not in about and memory.freq[i] >= 1.8 and memory.texts[i] not in PERSONS | UNSAID
                and (plain(memory, i) or i in animals(memory))}
        rank = {i: s * (0.25 + 0.5 * max(0.0, memory.looks(x, i) or 0.0) + 0.4 * max(0.0, memory.near(x, i))) for i, s in fits.items()}
        for i in sorted(rank, key=lambda i: (-rank[i], i))[:14]:
            clues = {"sure": fits[i], "look": max(0.0, memory.looks(x, i) or 0.0), "far": far(memory, i, (x,))}
            yield Made(f"{name} {are} really {kind_of(i)} in disguise", "really", (x, i), min(1.0, 1.6 * rank[i]), clues)
            yield Made(f"{they} {forms['wants']} to look like {kind_of(i)}", "wants to look like", (x, i), 0.8 * min(1.0, 1.6 * rank[i]), clues)
        eaten = [i for i in sorted(fits, key=lambda i: (-fits[i], i)) if countable(memory, i) != "many" and memory.cat[i] != BODY]
        for i in eaten[:12]:
            yield Made(f"{they} {has} swallowed {one(memory, i)}", "swallowed", (x, i), 0.8 * fits[i], {"sure": fits[i], "far": far(memory, i, (x,)), "alive": float(i in animals(memory))})
        if x in what.things and SOAKED & set(what.kinds):
            for i in [i for i in eaten if memory.cat[i] in (FOOD, STUFF, PLANT) or i in animals(memory)][:10]:
                for w in some(rng, cast(memory), 1) + some(rng, known(memory, named("mighty")), 1):
                    yield Made(f"{one(memory, w)} has filled {it} with {more(memory, i)}", "filled", (i, w), 0.7 * fits[i], {"sure": fits[i], "far": far(memory, i, (x,))})
        for i in [i for i in eaten if i in animals(memory)][:10] if what.living else ():
            yield Made(f"{who} {'were' if who == 'they' else 'was'} raised by {more(memory, i)}", "raised", (i, event), 0.3 + 0.7 * fits[i], {"sure": fits[i], "far": far(memory, i, what.living)})
    if what.not_done:  # what looks like it and does nothing at all
        for k, i in enumerate([i for i in lookalikes(memory, x) if memory.cat[i] != ANIMAL][:10]):
            yield Made(f"{name} {are} really {kind_of(i)} in disguise", "only like it", (x, i), 0.7 - 0.05 * k, {"look": memory.looks(x, i) or 0.0, "far": far(memory, i, (x,))})
        for w in guests(memory, x, 6, rng) if what.undone else ():
            yield Made(f"{they} {has} promised {one(memory, w)} never to {what.undone}", "promised", (w,), 0.3, {"tie": tied(memory, w, x), "far": far(memory, w, about)})
    there = [i for i in around(memory, x) if countable(memory, i) == "one"][:10]
    for i in there if x in what.things else ():
        yield Made(f"{name} {has} fallen in love with {one(memory, i)}", "in love", (x, i), 0.4, {"near": max(0.0, memory.near(x, i))})
    fit = lambda word: max((goes_with(memory, s, i) for s in what.signs if (i := memory.ids.get(word)) is not None), default=0.0)
    felt = {f: fit(f) for f, _ in FEELINGS}
    for feeling, words in FEELINGS:
        if felt[feeling] < FELT or what.never:
            continue
        for w in guests(memory, x, 1, rng):
            i = rng.choice(there) if there else None
            if i is not None or "{thing}" not in words:
                yield Made(f"{name} {are} {feeling}, because {told(memory, what, words, w, i)}", "feels", (w, *known(memory, [feeling])), 0.7 * felt[feeling],
                           {"fit": felt[feeling], "tie": tied(memory, w, x), "far": far(memory, w, about)})
    for illness in named("caught") if not what.never else ():
        if (sure := fit(illness.split(" ")[-1])) >= 2 * FELT:
            for w in guests(memory, x, 3, rng):
                yield Made(f"{name} {has} caught {illness} from {one(memory, w)}", "caught", (w, *known(memory, illness.split(" ")[-1:])), 0.5 * sure,
                           {"fit": sure, "tie": tied(memory, w, x), "far": far(memory, w, about)})
    for words in [w for kind in what.kinds for w in NAMES["changes"][kind].get("own", "").split("; ") if w] if not what.never else ():
        for w in guests(memory, x, 3, rng):
            i = rng.choice(there) if there else None
            if i is not None or "{thing}" not in words:
                yield Made(told(memory, what, words, w, i), "of its own", (w,) if "{who}" in words else (i,), 0.3 + 0.3 * tied(memory, w, x), {"tie": tied(memory, w, x), "far": far(memory, w, about)})


def by_the_living(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """What makes those who live there do so, or keeps them from it."""
    everybody, about, they = cast(memory), what.about, what.they(memory)
    it = they["it"]
    reasons = [("spell", "spells", "{} has put a spell on {them}"), ("order", "rulers", "{} has ordered it")]
    if what.not_done or "stopped" in what.kinds:
        reasons.append(("fear", "sleepers", "{it} {is} afraid of waking {}"))
    elif "loud" in what.kinds:
        reasons.append(("wake", "sleepers", "{it} {is} trying to wake {}"))
    tie = lambda w: max(tied(memory, w, i) for i in about)
    for way, key, words in reasons:
        for w in known(memory, named(key)):
            yield Made(words.format(one(memory, w), **they), way, (w,), 0.3, {"tie": tie(w), "far": far(memory, w, about)})
    for w in some(rng, everybody, 12):
        clues = {"tie": tie(w), "far": far(memory, w, about)}
        yield Made(f"{it} {they['has']} lost a bet with {one(memory, w)}", "bet", (w,), 0.2 + 0.2 * clues["tie"], clues)
        yield Made(f"{it} {they['wants']} to impress {one(memory, w)}", "impress", (w,), 0.2 + 0.2 * clues["tie"], clues)
    for event in [e for e in what.happens if memory.texts[e] in memory.deeds("alone", "") or memory.deeds("doer", memory.texts[e])]:
        act = memory.texts[event]
        if what.not_done:
            for w in known(memory, named("rulers")):
                yield Made(f"{one(memory, w)} has put a tax on {doing(act)}", "tax", (w, event), 0.3, {"far": far(memory, w, about)})
            for w in known(memory, named("sleepers")):
                yield Made(f"the last one who {did(act)} was eaten by {one(memory, w)}", "eaten", (w, event), 0.3, {"tie": tie(w), "far": far(memory, w, about)})
            for w in some(rng, animals(memory), 8):
                yield Made(f"whoever {does(act)} there turns into {one(memory, w)}", "whoever", (w, event), 0.25, {"far": far(memory, w, about)})
            continue
        yield Made(f"{it} {they['is']} practicing for a {doing(act)} contest", "contest", (event,), 0.3)
        can = {w: min(1.0, memory.deeds("doer", act).get(memory.texts[w], 0.0) / 4) for w in everybody if w not in what.living}
        for w in sorted((w for w in can if can[w] > 0), key=lambda w: (-can[w], w))[:8] + some(rng, everybody, 4):
            yield Made(f"{one(memory, w)} has taught {they['them']} to {act}", "taught", (w, event), 0.3 + 0.5 * can.get(w, 0.0), {"fit": can.get(w, 0.0), "far": far(memory, w, about)})
    for beast in (i for i in what.living if memory.cat[i] == ANIMAL and not what.not_done):
        likes = {}
        for deed, w in memory.deeds("deed", memory.texts[beast]).items():
            i = memory.ids.get(deed.split(" ")[-1])
            if i is not None and memory.cat[i] in (FOOD, PLANT) and memory.conc[i] > 4.3:
                likes[i] = max(likes.get(i, 0.0), min(1.0, w / 4))
        for i, w in memory.into("assoc", beast).items() | memory.out("assoc", beast).items():
            if memory.cat[i] == FOOD and memory.conc[i] > 4.3 and memory.texts[i] not in UNSAID:
                likes[i] = max(likes.get(i, 0.0), min(1.0, w / 0.05))
        for i in sorted(likes, key=lambda i: (-likes[i], i))[:8]:
            yield Made(f"somebody there smells of {more(memory, i)}, and that draws the {more(memory, beast)}", "lure", (i, beast), 0.5 * likes[i],
                       {"sure": likes[i], "far": far(memory, i, (beast,))})


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    what = odd(memory, text)
    if what is None:
        return []
    return [*by_somebody(memory, what, rng), *by_itself(memory, what, rng), *(by_the_living(memory, what, rng) if what.living else ())]
