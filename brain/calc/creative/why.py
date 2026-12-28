"""Why something odd may be so: "the river has turned red" … "a giant is bathing in it", "stars are going out" … "they are really candles".

Three families of guesses (source: design). Somebody is busy with it, needs it for something or has filled it with what is so. It is
really something else, for which that is nothing odd, or wants to look like that. Or whoever does it has a reason: a spell, an order, a
tax, fear, a contest, a lost bet, love, a teacher, how they grew up, or what somebody smells of.
"""

import random
from functools import lru_cache

from brain.calc.creative import uses
from brain.calc.creative.forms import did, does, doing
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.so import bearers
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, FOOD, GROUP, NAMES, NATURE, PLANT, STUFF, TWINS, animals, around, cast, countable, far, known, lookalikes, more, named, noun, one, plain,
                                       root, some, tied, with_it)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

NOT = frozenset("never no not without stop stops stopped nobody nothing cannot".split())
ALL = frozenset("nobody everybody everyone anybody people villagers".split())  # those who live there, whoever they are
SOAKED = frozenset(("coloured", "smelly", "hot", "cold", "bright", "loud", "wet"))  # changes that what is inside brings about
EMPTY = frozenset("one two see seem outside night day evening morning time look way every each all some many never always".split())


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
            (living if memory.cat[i] in (ANIMAL, PERSON, GROUP) or word in PERSONS else things).append(i)
        elif verb is not None and memory.noun[verb] < 0.7:
            happens.append(verb)
    return tuple(dict.fromkeys(things)), tuple(dict.fromkeys(living)), tuple(dict.fromkeys(happens))


def changes(memory: Memory, text: str) -> tuple[str, ...]:
    """The kinds of change the text tells of."""
    words = {form for w in tokens(text) for form in (w, memory.texts.get(root(memory, w), ""))}
    return tuple(name for name, change in NAMES["changes"].items() if words & set(change["signs"].split()))


@lru_cache(maxsize=4096)
def normal(memory: Memory, event: int) -> dict[int, float]:
    """For what this is nothing odd, 0 to 1: what is so, and what does so."""
    out = dict(bearers(memory, event))
    for name, w in memory.deeds("doer", memory.texts[event]).items():
        if (i := memory.ids.get(name)) is not None:
            out[i] = max(out.get(i, 0.0), min(1.0, w / 5) * 0.9)
    return out


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    things, living, happens = split(memory, text)
    kinds, out, said = changes(memory, text), [], tokens(text)
    holes = set(NAMES["changes"]["hole"]["signs"].split())
    x = next((i for i in things if memory.texts[i] in holes), None) if "hole" in kinds else None
    if x is None:  # who lives there, or what is named first
        x = next((memory.ids.get("person") if w in ALL else i for w in said if w in ALL or (i := noun(memory, w)) in things + living), None)
    if x is None:
        return []
    about = things + living + happens
    several = x == memory.ids.get("person") or any(w != memory.texts[x] and w == more(memory, x) for w in said) or countable(memory, x) == "many"
    it, are, name = ("them", "are", more(memory, x)) if several else ("it", "is", memory.texts[x])
    not_done = bool(set(said) & NOT)
    who_all = cast(memory)
    mighty = known(memory, named("mighty"))

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(said, way, tuple(parts), max(1e-6, strong), clues))

    def kind_of(i: int) -> str:
        return more(memory, i) if several else one(memory, i)

    for kind in kinds:
        for act in NAMES["changes"][kind]["acts"].split("; "):
            fits = memory.deeds("doer", act)
            undergo = {i: min(1.0, w / 5) for t, w in memory.deeds("taker", act).items() if (i := memory.ids.get(t)) is not None and i != x
                       and memory.cat[i] in (ANIMAL, ARTIFACT, FOOD, NATURE, PLANT, STUFF) and memory.conc[i] > 4.3 and memory.freq[i] > 2 and memory.noun[i] > 0.6}
            like = {i: w * (0.4 + max(0.0, memory.looks(x, i) or 0.0) + 0.5 * max(0.0, memory.near(x, i))) for i, w in undergo.items()}
            best = sorted(like, key=lambda i: (-like[i], i))[:4]
            score = {w: min(1.0, 0.6 * min(1.0, fits.get(memory.texts[w], 0.0) / 4) + 0.5 * tied(memory, w, x)) for w in dict.fromkeys(who_all + mighty)}
            chosen = dict.fromkeys(sorted(score, key=lambda w: (-score[w], w))[:8] + some(rng, mighty, 5))
            busy = with_it(doing(act), it)
            for w in chosen:
                clues = {"fit": score[w], "far": far(memory, w, about), "mighty": float(w in mighty)}
                put("somebody", f"{one(memory, w)} is {busy}", (w, *known(memory, act.split(" ")[:1])), 0.4 + 0.6 * score[w], **clues)
            for i in best:
                put("really somebody", f"{'they are' if several else 'it is'} really {kind_of(i)}, and somebody is {busy}", (i,), min(1.0, 0.3 + like[i]), like=min(1.0, like[i]),
                    look=max(0.0, memory.looks(x, i) or 0.0), far=far(memory, i, (x,)))
    for idea in uses.imagine(memory, x, IDEAL["uses"], enough=12) if x in things else ():
        other = memory.ids[idea.thing]
        works = uses.sure(memory, x, other)
        ties = sorted(who_all, key=lambda w: (-tied(memory, w, other), w))[:6]
        for w in some(rng, ties, 2) + some(rng, mighty, 1):
            put("needs", f"{one(memory, w)} needs {it} as {kind_of(other)}", (w, other), 0.6 * works, works=works, new=idea.worth, tie=tied(memory, w, other),
                far=far(memory, w, about))
    signs = known(memory, [w for w in said if w in {s for k in kinds for s in NAMES["changes"][k]["signs"].split()}])
    for event in dict.fromkeys(happens + signs) if not not_done else ():
        fits = {i: s for i, s in normal(memory, event).items() if i not in about and memory.freq[i] >= 1.8 and memory.texts[i] not in PERSONS | UNSAID
                and (plain(memory, i) or i in animals(memory))}
        rank = {i: s * (0.25 + 0.5 * max(0.0, memory.looks(x, i) or 0.0) + 0.4 * max(0.0, memory.near(x, i))) for i, s in fits.items()}
        for i in sorted(rank, key=lambda i: (-rank[i], i))[:14]:
            put("really", f"the {name} {are} really {kind_of(i)} in disguise", (x, i), min(1.0, 1.6 * rank[i]), sure=fits[i], look=max(0.0, memory.looks(x, i) or 0.0),
                far=far(memory, i, (x,)))
            put("wants to look like", f"{'they want' if several else 'it wants'} to look like {kind_of(i)}", (x, i), 0.8 * min(1.0, 1.6 * rank[i]), sure=fits[i],
                look=max(0.0, memory.looks(x, i) or 0.0), far=far(memory, i, (x,)))
        if x in things and SOAKED & set(kinds):
            inside = sorted((i for i in fits if memory.cat[i] in (FOOD, STUFF, PLANT) or i in animals(memory)), key=lambda i: (-fits[i], i))[:10]
            for i in inside:
                for w in some(rng, who_all, 1) + some(rng, mighty, 1):
                    put("filled", f"{one(memory, w)} has filled {it} with {more(memory, i)}", (i, w), 0.7 * fits[i], sure=fits[i], far=far(memory, i, (x,)))
        if living:
            for i in sorted((i for i in fits if i in animals(memory)), key=lambda i: (-fits[i], i))[:10]:
                put("raised", f"they were raised by {more(memory, i)}", (i, event), 0.3 + 0.7 * fits[i], sure=fits[i], far=far(memory, i, living))
    if not_done:  # what looks like it and does nothing at all
        for k, i in enumerate([i for i in lookalikes(memory, x) if memory.cat[i] != ANIMAL][:10]):
            put("only like it", f"the {name} {are} really {kind_of(i)} in disguise", (x, i), 0.7 - 0.05 * k, look=memory.looks(x, i) or 0.0, far=far(memory, i, (x,)))
    for i in [i for i in around(memory, x) if countable(memory, i) == "one"][:10] if x in things else ():
        put("in love", f"the {name} {'have' if several else 'has'} fallen in love with {one(memory, i)}", (x, i), 0.4, near=max(0.0, memory.near(x, i)))
    if living:
        reasons = [("spell", "spells", "{} has put a spell on them"), ("order", "rulers", "{} has ordered it")]
        if not_done or "stopped" in kinds:
            reasons.append(("fear", "sleepers", "they are afraid of waking {}"))
        elif "loud" in kinds:
            reasons.append(("wake", "sleepers", "they are trying to wake {}"))
        for way, key, words in reasons:
            for w in known(memory, named(key)):
                put(way, words.format(one(memory, w)), (w,), 0.3, tie=max(tied(memory, w, i) for i in about), far=far(memory, w, about))
        for w in some(rng, who_all, 12):
            clues = {"tie": max(tied(memory, w, i) for i in about), "far": far(memory, w, about)}
            put("bet", f"they have lost a bet with {one(memory, w)}", (w,), 0.2 + 0.2 * clues["tie"], **clues)
            put("impress", f"they want to impress {one(memory, w)}", (w,), 0.2 + 0.2 * clues["tie"], **clues)
        for event in [e for e in happens if memory.texts[e] in memory.deeds("alone", "") or memory.deeds("doer", memory.texts[e])]:
            act = memory.texts[event]
            if not_done:
                for w in known(memory, named("rulers")):
                    put("tax", f"{one(memory, w)} has put a tax on {doing(act)}", (w, event), 0.3, far=far(memory, w, about))
                for w in known(memory, named("sleepers")):
                    put("eaten", f"the last one who {did(act)} was eaten by {one(memory, w)}", (w, event), 0.3, tie=max(tied(memory, w, i) for i in about), far=far(memory, w, about))
                for w in some(rng, animals(memory), 8):
                    put("whoever", f"whoever {does(act)} there turns into {one(memory, w)}", (w, event), 0.25, far=far(memory, w, about))
                continue
            put("contest", f"they are practicing for a {doing(act)} contest", (event,), 0.3)
            can = {w: min(1.0, memory.deeds("doer", act).get(memory.texts[w], 0.0) / 4) for w in who_all if w not in living}
            for w in sorted((w for w in can if can[w] > 0), key=lambda w: (-can[w], w))[:8] + some(rng, who_all, 4):
                put("taught", f"{one(memory, w)} has taught them to {act}", (w, event), 0.3 + 0.5 * can[w], fit=can[w], far=far(memory, w, about))
        for beast in (i for i in living if memory.cat[i] == ANIMAL and not not_done):
            likes = {}
            for deed, w in memory.deeds("deed", memory.texts[beast]).items():
                i = memory.ids.get(deed.split(" ")[-1])
                if i is not None and memory.cat[i] in (FOOD, PLANT) and memory.conc[i] > 4.3:
                    likes[i] = max(likes.get(i, 0.0), min(1.0, w / 4))
            for i, w in memory.into("assoc", beast).items() | memory.out("assoc", beast).items():
                if memory.cat[i] == FOOD and memory.conc[i] > 4.3 and memory.texts[i] not in UNSAID:
                    likes[i] = max(likes.get(i, 0.0), min(1.0, w / 0.05))
            for i in sorted(likes, key=lambda i: (-likes[i], i))[:8]:
                put("lure", f"somebody there smells of {more(memory, i)}, and that draws the {more(memory, beast)}", (i, beast), 0.5 * likes[i], sure=likes[i], far=far(memory, i, (beast,)))
    return out
