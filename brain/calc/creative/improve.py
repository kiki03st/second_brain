"""A thing made better, and inventions for a purpose: "umbrella" … "an umbrella with a parachute", "reduce the litter in parks" …
"train crows to collect it", "bins that hand out candy whenever somebody feeds them".

A thing is changed in ways inventors change things (source: design): it gets a part of something else, does a second job, is made of
another stuff, becomes as big or as small as something else, does something when one uses it, runs on something odd, is made for somebody
else, or is crossed with what looks like it. For a purpose the same is done to the things that have to do with it, and what is asked for
is left to an animal, a robot, volunteers, or whoever wins something with it. And a deed that would serve it is taken over from where it is
done already: "a street that melts snow the way salt melts ice". That deed may also be done to what brings the trouble about.
"""

import random
from collections.abc import Sequence
from dataclasses import replace
from functools import lru_cache
from itertools import pairwise

from brain.calc.creative import uses
from brain.calc.creative.forms import an, does, doing, many
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BODY, FOOD, NATURE, OWN, PLANT, STUFF, WEATHER, acts, animals, around, big, cast, clean, countable, far, heads, known, lookalikes, more, named, noun, one, plain,
                                       root, some, tales, tied, with_it)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, UNSAID, tokens

OPENING = frozenset("a the some develop find think design invent create make suggest ways way ideas idea how help".split())  # before the "to" of a purpose
MENDED = 10  # so many things that have to do with a purpose are changed
HAPPENS = 0.8  # what goes with the thing to be done, a pan with cooking, is as near as this
MUCH = 0.5  # deeds as near in meaning as this come to much the same, climbing stairs to mounting them
KEPT = {"cool": "cool", "warm": "warm", "clean": "clean", "dry": "dry", "safe": "protect", "quiet": "hush", "bright": "light"}  # to keep something so is to do that to it
OWN_PART = 0.42  # what is so near in meaning belongs to it anyway: legs to a bench
LIKE = (BODY, NATURE, STUFF, WEATHER)  # besides things and beings these do deeds one can liken something to: snow muffles sounds
FAINT, STATE = (7, 9, 10, 15, 23, 28), 26  # what one cannot well picture to be done something to: qualities, thoughts, what is said, places, amounts and times
FITS = 0.35  # a fuel that has to do with the purpose by so much serves it, as sunlight does to save energy; to become big, small or a second thing serves none
SAME = 0.75  # what is so near in meaning is the same thing: a bike protects no bicycles
ROOT = 0.02  # what texts say brings something about so surely is one of its causes
QUALITY = (4, 7, 9, 10, 11, 12, 14, 19, 26, 27)  # WordNet's fields of what a word like "stressful" or "dirty" is about: stress, dirt
AMOUNT = frozenset("number amount risk use rate level danger chance".split())  # "the number of visitors" is about visitors
PLAINER = tuple(tuple(x.split(": ")) for x in named("plainer"))
FOR = frozenset("help encourage make let allow enable teach get motivate promote support".split())  # what comes after it is to be done
AGAINST = frozenset("stop prevent avoid reduce fight discourage against lower remove eliminate eradicate minimize combat tackle limit restrict overcome cure ease relieve less fewer without".split())  # what comes after it is to be stopped
BEFORE = frozenset("of from to with at in on into onto by for about over under without off out up down away".split())  # what one does something to does not begin with these
VAGUE = frozenset("way idea amount number system use improve reduce increase help make develop people person space place city help public design risk source efficiency many can get less more better best most least new".split())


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
        if i is not None and i != x and not has(memory, x, i):
            put("with", f"{it} with {part}", (i,), 0.4 + 0.5 * max(0.0, memory.near(x, i)), near=max(0.0, memory.near(x, i)))
    for idea in uses.imagine(memory, x, IDEAL["uses"], enough=12):
        other = memory.ids[idea.thing]
        works = uses.sure(memory, x, other)
        put("second job", f"{it} that can also be used as {one(memory, other)}", (other,), works, works=works, new=idea.worth)
        if countable(memory, other) == "one" and countable(memory, x) == "one":
            put("folds out", f"{it} that folds out into {one(memory, other)}", (other,), 0.7 * works, works=works, new=idea.worth)
    for stuff in some(rng, named("made_of"), 10):
        i = memory.ids.get(stuff)
        if i is not None and i not in memory.out("made", x):
            put("made of", f"{it} made of {stuff}", (i,), 0.3 + 0.3 * max(0.0, memory.near(x, i)), far=far(memory, i, (x,)))
    for fit, act in acts(memory, x)[:8]:
        for voice in some(rng, named("voices"), 3):
            when = f"when you {with_it(act, 'them' if several else 'it')}"
            put("does", f"{it} that {plural_verb(voice) if several else voice} {when}", known(memory, act.split(" ")[:1]), 0.8 * fit, fit=fit)
    for fuel in some(rng, named("fuels"), 5):
        put("runs on", f"{it} that {'run' if several else 'runs'} on {fuel}", known(memory, fuel.split(" ")[-1:]), 0.3)
    for w in some(rng, who, 12):
        put("for", f"{it} for {more(memory, w)}", (w,), 0.3 + 0.3 * tied(memory, w, x), tie=tied(memory, w, x), far=far(memory, w, (x,)))
    for w in known(memory, named("vast")):
        put("big", f"{it} as big as {one(memory, w)}", (w,), 0.25, far=far(memory, w, (x,)))
    for w in known(memory, named("tiny")):
        if not memory.texts[w] == memory.texts[x]:
            put("small", f"{it} as small as {an(memory.texts[w])}", (w,), 0.2, far=far(memory, w, (x,)))
    for k, other in enumerate(lookalikes(memory, x)[:8]):
        put("crossed", f"{'a mix of ' + it} and {one(memory, other)}", (other,), 0.4 - 0.03 * k, look=memory.looks(x, other) or 0.0, far=far(memory, other, (x,)))
    return out


def has(memory: Memory, thing: int, part: int) -> bool:
    """Is that a part of it anyway, as a motor of a car?"""
    told = (field.get(part) for kind in ("part", "rel") for field in (memory.out(kind, thing), memory.into(kind, thing)))
    return memory.near(thing, part) > OWN_PART or any(told)


def plural_verb(voice: str) -> str:
    """ "sings" of one is "sing" of many."""
    verb, *rest = voice.split(" ")
    return " ".join([verb[:-1] if verb.endswith("s") and not verb.endswith("ss") else verb, *rest])


def aim(text: str) -> str:
    """What is to be done, in the words of the purpose: "help blind people cook" of "Develop ideas to help blind people cook.", but said plainly:
    who reduces the risk of accidents prevents accidents."""
    words = text.strip().rstrip(".!?").split()
    plain_ = [w.lower().strip(",;") for w in words]
    if plain_[:1] and plain_[0] not in named("purposes") or "to" in plain_ and not {"ideas", "ways", "designs", "things"}.isdisjoint(plain_[:plain_.index("to")]):
        start = plain_.index("to") + 1 if "to" in plain_ else len(words)
        words, plain_ = words[start:], plain_[start:]
    if not words or plain_[0] not in named("purposes"):
        return ""
    end = next((k for k, w in enumerate(plain_) if w == "and" and k > 1 and plain_[k + 1 : k + 2] and plain_[k + 1] in named("purposes")), len(words))
    said = " ".join([plain_[0], *words[1:end]]).rstrip(",;")
    return next((short + said[len(long):] for long, short in PLAINER if said.lower().startswith(long + " ")), said)


def plainly(memory: Memory, word: str) -> int | None:
    """The word in its plain form: "friendlier" is friendly, "cooking" is cook."""
    for end, put in (("ier", "y"), ("er", "e"), ("er", "")) if word.endswith("er") else ():
        i = memory.ids.get(word.removesuffix(end) + put) if word.endswith(end) else None
        if i is not None and memory.noun[i] < 0.6:
            return i
    verb = root(memory, word)
    return noun(memory, word) if verb is None else verb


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


def wanted(memory: Memory, text: str) -> list[tuple[str, str, bool]]:
    """What is to be done to what, as the purpose says it, and whether it is to be done or to be stopped: "help old people carry their shopping"
    is ("carry", "shopping", True), "stop thieves from stealing bicycles" is ("steal", "bicycles", False)."""
    words, wish, out = tokens(text), True, []
    for k, w in enumerate(words):
        if w in FOR or w in AGAINST:
            wish = w in FOR
            continue
        verb = root(memory, w)
        if verb is None or w in GRAMMAR or w.endswith("s") or w.endswith("ing") and words[k - 1 : k] in (["with"], ["of"], ["the"], ["a"], ["make"]) or memory.noun[verb] >= 0.6 or memory.texts[verb] in VAGUE or not memory.deeds("taker", memory.texts[verb]):
            continue
        name, i = first_named(memory, words[k + 1:])
        if i is not None and memory.conc[i] > 2.4 and i not in memory.out("pair", verb):  # "blind people" is nothing one does
            out.append((memory.texts[verb], name, wish))
    return list(dict.fromkeys(out))


@lru_cache(maxsize=1024)
def quality(memory: Memory, word: str) -> int | None:
    """What a word for how something is speaks of: "stressful" of stress, "boring" of boredom, "dirty" of dirt."""
    of = memory.ids.get(word)
    if of is None or len(word) < 3:
        return None
    like = {i: memory.near(of, i) for text, i in memory.ids.items() if text.startswith(word[:3]) and text != word and " " not in text and memory.cat[i] in QUALITY and memory.noun[i] > 0.3}
    best = max(like, key=lambda i: (like[i], -i), default=None)
    return best if best is not None and like[best] > 0.4 else None


@lru_cache(maxsize=1024)
def roots(memory: Memory, x: int) -> tuple[tuple[float, int], ...]:
    """What brings it about and can be pictured, the surest first: a fire comes from cigarettes and lightning."""
    told = ((w, memory.ids[name]) for name, w in memory.deeds("brought", memory.texts[x]).items())
    return tuple(sorted(((min(1.0, w / 0.1), i) for w, i in told if w >= ROOT and memory.conc[i] > 4.2 and memory.noun[i] > 0.6 and memory.texts[i] not in UNSAID), key=lambda c: (-c[0], c[1])))


def first_named(memory: Memory, words: Sequence[str]) -> tuple[str, int | None]:
    """What the words begin with, "bicycles" or "their old shopping bags", and what it is."""
    name, known_ = [], None
    if (k := next((k for k, w in enumerate(words[:3]) if w in AMOUNT), None)) is not None and words[k + 1 : k + 2] == ["of"]:
        words = words[k + 2:]
    for w in words[:5]:
        i = noun(memory, w)
        if w in OWN.values():
            continue
        named_ = w not in GRAMMAR and i is not None and (memory.noun[i] > 0.6 or known_ is not None and w != memory.texts[i])  # "forest fires" are fires
        if w in BEFORE or known_ is not None and not named_:
            break
        name.append(w)
        if named_:
            known_ = i
    return " ".join(name), known_


@lru_cache(maxsize=4096)
def elsewhere(memory: Memory, act: str) -> tuple[tuple[float, int, int], ...]:
    """Who or what does the deed elsewhere, and to what, the most telling first: bees collect pollen, a curtain blocks light."""
    out = []
    for both, w in memory.deeds("how", act).items():
        who, what = (memory.ids[t] for t in both.split(" "))
        clear = memory.conc[what] > 3.9 and memory.cat[what] not in FAINT or memory.cat[what] == STATE and memory.conc[what] > 3.4 or memory.texts[what] in named("sensed")
        if clear and memory.texts[what] not in UNSAID and memory.texts[what] not in named("stored") and (who in cast(memory) or plain(memory, who) or memory.cat[who] in LIKE):
            out.append((min(1.0, w / 3), who, what))
    return tuple(sorted(out, key=lambda x: (-x[0], x[1:])))


def mending(memory: Memory, text: str, deeds: Sequence[tuple[float, str, str]]) -> list[tuple[float, str, str, int, str]]:
    """Deeds that would serve the purpose and that somebody or something does elsewhere: how surely each does, what it is, to what, and how one
    came to it. Against noise one can do what texts say is done against it ("told"), or to what brings it about ("root"), what carries does
    much the same as what hauls, and what no text tells of may be meant as in a poem ("loose"): boredom is chased away."""
    out: dict[tuple[str, int], tuple[float, str, str]] = {}
    words, serves = tokens(aim(text)), {a: frozenset(told.split(", ")) for a, told in (x.split(": ") for x in named("serves"))}
    if words[:1] in (["keep"], ["make"]) and (k := next((k for k, w in enumerate(words) if w in KEPT or w.removesuffix("er") in KEPT or w.removesuffix("r") in KEPT), 0)):  # to keep a room cool is to cool it
        deeds = [*deeds, (0.9, next(KEPT[w] for w in (words[k], words[k].removesuffix("er"), words[k].removesuffix("r")) if w in KEPT), " ".join(words[1:k]))]

    def add(act: str, name: str, w: float, x: int, how: str = "told") -> None:
        if act not in VAGUE | FOR | AGAINST | frozenset(named("vague")) and elsewhere(memory, act):
            sure, said, before = out.get((act, x), (0.0, "", how))
            out[act, x] = max(sure, w), max(said, name, key=len), before  # "birds from windows" says more than "birds"

    bad, unseen = frozenset(named("unwanted")) | frozenset(named("harm")), lambda i: memory.cat[i] in (*QUALITY[:-1], 14, 18)

    away = words[:1] == ["keep"] and "away" in words  # to keep birds away is to chase them away
    for k, w in enumerate(words):
        better = w in named("more_of")
        name, x = first_named(memory, words[k + 1:]) if w in AGAINST or better or away and k == 0 else ("", None)
        if w in ("less", "without") and x is None and words[k + 1:] and (x := quality(memory, words[k + 1])) is not None:
            name = memory.texts[x]
        if x is None:
            continue
        for act, told in memory.deeds("done", memory.texts[x]).items():
            if act in named("toward" if better else "against"):
                add(act, name, min(1.0, told / 4), x)
        for act in named("fetching" if better else "banishing") if unseen(x) else ():
            add(act.replace("_", " "), name, 0.5, x, "loose")
        for w_, cause in roots(memory, x)[:6] if not better and not away else ():
            it = more(memory, cause)
            for act, told in memory.deeds("done", memory.texts[cause]).items():
                if act in named("against"):
                    add(act, it, w_ * min(1.0, 0.4 + told / 8), cause, "root")
            for act in named("banishing") if not big(memory, cause) else ():
                add(act.replace("_", " "), it, 0.4 * w_, cause, "root")
    for w, act, name in deeds:
        x, verb = first_named(memory, tokens(name))[1], memory.ids.get(act)
        if x is None or act in FOR | AGAINST or act in named("more_of") or noun(memory, name.split(" ")[-1]) != x and act in VAGUE | frozenset(named("vague")):  # "make medicine taste better" is not to make medicine
            continue
        add(act, name, w, x)
        for other in memory.deeds("done", memory.texts[x]):
            i = memory.ids.get(other)
            opposite = None not in (i, verb) and (i in memory.out("anti", verb) or verb in memory.out("anti", i))
            close = max(MUCH if other in serves.get(act, ()) else 0.0, memory.near(i, verb) if None not in (i, verb) and not opposite else 0.0)
            if other != act and close >= MUCH and other not in named("against") and (other.split(" ")[0] not in bad or act.split(" ")[0] in bad):  # who protects does no harm
                add(other, name, w * close, x)
    return [(sure, act, name, x, how) for (act, x), (sure, name, how) in out.items()]


def invented(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    things, happens = purpose(memory, text)
    near: dict[int, float] = {}
    words = tokens(aim(text))
    fought = {x for k, w in enumerate(words) if w in AGAINST and (x := first_named(memory, words[k + 1:])[1]) is not None}  # for less noise in a restaurant one changes what is in the restaurant
    for h, share in [(h, 1.0) for h in things if h not in fought or fought >= set(things)] + [(h, HAPPENS) for h in happens if memory.deeds("taker", memory.texts[h])]:
        if h in things and plain(memory, h):
            near[h] = 1.0
        for i, w in around(memory, h).items():
            if memory.cat[i] in (ARTIFACT, FOOD) and memory.near(h, i) > 0.3:
                near[i] = max(near.get(i, 0.0), share * w * min(1.0, memory.near(h, i) / 0.6))
        for i, w in memory.into("assoc", h).items() | memory.out("assoc", h).items():
            if plain(memory, i) and memory.cat[i] == ARTIFACT:
                near[i] = max(near.get(i, 0.0), share * min(1.0, w / 0.08))
    about = [i for i in (*things, *happens) if memory.conc[i] > 2]
    for i in near if len(about) > 1 else ():  # a lobby has to do with waiting in line, a railway only with a line
        near[i] *= 0.4 + 0.6 * min(1.0, sum(max(0.0, memory.near(i, a)) for a in about) / len(about) / 0.4)
    rank = sorted((i for i in near if i in things or not any(memory.near(i, h) > SAME for h in things)), key=lambda i: (-near[i], i))
    out: list[Made] = []
    for i in rank[:MENDED]:
        for m in changed(memory, i, rng, near[i], "goal "):
            fits = max((max(0.0, memory.near(p, a)) for p in m.parts[:1] for a in about if a != i), default=0.0)
            if m.way == "goal runs on" and fits > FITS:
                out.append(replace(m, strong=m.strong * fits, clues={**m.clues, "fits": fits}))

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said), "goal " + way, tuple(parts), max(1e-6, strong), clues))

    beasts, helpers, beings, written = animals(memory), known(memory, named("helpers")), tales(memory), {noun(memory, w): w for w in tokens(text)}
    posts = [i for i in rank if memory.cat[i] == ARTIFACT and countable(memory, i) == "one"][:8]  # things that could tell or do something there
    asked, whole = wanted(memory, text), aim(text)
    parts = {i for a, b in pairwise(tokens(text)) if (i := noun(memory, a)) in things and noun(memory, b) in things}  # food waste is no food
    deeds = [(1.0, act, name) for act, name, wish in asked if wish and f"{act} {name}" != whole.lower()]
    if " " in whole:
        deeds.append((0.9, *whole.split(" ", 1)))
    cared = {noun(memory, name.split(" ")[-1]) for _, name, wish in asked if wish}  # what one saves one need not fetch as well
    for h in [h for h in things if countable(memory, h) == "mass" and h not in cared and h not in parts] or (things[:1] if not deeds else ()):  # one can set to work on litter or on energy
        name = written.get(h, more(memory, h))
        chores = [(w, a) for w, a in acts(memory, h) if a.split(" ")[0] in named("chores") or a in named("chores")]
        if h in fought:  # who wants fewer fires does not light them
            chores = [(w, a) for w, a in chores if a.split(" ")[0] in named("against") or a in named("against")]
        deeds += [(w, a, name) for w, a in chores[:6]]
    for w, act, name in deeds:
        target = tuple(i for i in (noun(memory, name.split(" ")[-1]),) if i is not None) if name else ()
        does_it, w, all_ = does(with_it(act, name)), 0.2 + 0.6 * w, float(f"{act} {name}" == whole)
        for beast in some(rng, helpers, 5):
            put("trained", f"train {many(memory.texts[beast])} to {with_it(act, name)}", (beast, *target), w, fit=w, whole=all_, tie=tied(memory, beast, target[0]) if target else 0.0, far=far(memory, beast, things))
        put("contest", f"a contest for {doing(with_it(act, name))}, with a prize every week", target, 0.7 * w, fit=w, whole=all_)
        for thing, when in (c.split(": ") for c in some(rng, named("carriers"), 4)):
            put("while", f"{thing} that {with_it(act, name)} {when}", known(memory, [thing.rstrip("s")]), 0.8 * w, fit=w, whole=all_)
        for voice in some(rng, named("voices"), 3):
            for i in some(rng, posts, 2):
                put("tells", f"{one(memory, i)} that {voice} whenever somebody {does_it}", (i, *known(memory, voice.split(" ")[:1])), 0.8 * w * near[i], fit=w, whole=all_, sure=near[i])
        for beast in [i for t in memory.deeds("doer", act.split(" ")[0]) if (i := memory.ids.get(t)) in beasts and t not in named("vermin")][:3]:
            put("the way", f"a machine that {does_it} the way {many(memory.texts[beast])} do", (beast, *target), 0.8 * w, fit=w, far=far(memory, beast, things))
        for how, who in (t.split(": ") for t in some(rng, named("teachers"), 3)):
            put("teaches", f"{an(how)} that teaches {who} to {with_it(act, name)}", known(memory, [how.split(" ")[-1]]), 0.8 * w, fit=w, whole=all_)
        for being in some(rng, beings, 3):
            put("hero", f"{an(rng.choice(named('told_in')))} about {one(memory, being)} who {does_it}", (being, *target), 0.7 * w, fit=w, whole=all_, far=far(memory, being, things))
        for being in some(rng, beings + helpers, 3):
            put("dressed", f"volunteers dressed as {many(memory.texts[being])} who {with_it(act, name)}", (being, *target), 0.7 * w, fit=w, whole=all_, far=far(memory, being, things))
        for beast in some(rng, helpers, 2):
            put("robot", f"a robot {memory.texts[beast]} that {does_it}", (beast, *target), 0.9 * w, fit=w, whole=all_, far=far(memory, beast, things))
        for beast in some(rng, helpers, 2):
            put("school", f"a school in which {many(memory.texts[beast])} learn to {with_it(act, name)}", (beast, *target), 0.7 * w, fit=w, whole=all_, far=far(memory, beast, things))
        put("holiday", f"a holiday on which everybody {does_it}", target, 0.6 * w, fit=w, whole=all_)
    who_else = set(cast(memory))
    for w, act, name, x, came in mending(memory, text, deeds):
        it = with_it(act, name)
        for typical, who, what in elsewhere(memory, act)[:8]:
            if who == x or what in (x, who) or who in things:
                continue
            alike = float(memory.cat[what] == memory.cat[x] or {memory.cat[what], memory.cat[x]} <= {ANIMAL, PERSON})
            clues = {"same": alike, "sure": w, "typical": typical, "near": max(0.0, memory.near(what, x)), "far": far(memory, who, things), "root": float(came == "root"), "loose": float(came == "loose")}
            alone_ = countable(memory, who) == "mass"
            usual = with_it(act, more(memory, what))
            for post in some(rng, posts, 2):
                if post not in (who, what, x) and memory.near(post, x) < SAME:
                    at = {**clues, "post": near[post], "big": float(big(memory, post))}
                    put("like", f"{one(memory, post)} that {does(it)} the way {more(memory, who)} {does(usual) if alone_ else usual}", (post, who, what), w * typical * near[post], **at)
                    if memory.cat[who] in (ARTIFACT, FOOD, PLANT) or who in beasts:
                        put("helped", f"{one(memory, post)} with {more(memory, who)} that {does(it) if alone_ else it}", (post, who), w * typical * near[post], **at)
            if who in who_else:
                put("instead", f"{more(memory, who)} that {it} instead of {more(memory, what)}", (who, what), w * typical, **clues)
    if whole:
        verb, *rest = whole.split(" ", 1)
        sense = {i for w in tokens(whole) if w not in GRAMMAR and w not in VAGUE and (i := plainly(memory, w)) is not None}
        manners = {m.replace("*", ""): tuple(i for w in m.split(" ") if w.startswith("*") and (i := root(memory, w[1:])) is not None) for m in named("manners")}
        fits = {m: max((max(0.0, memory.near(a, b)) for a in how for b in sense if a != b), default=0.0) for m, how in manners.items()}
        for post in [i for i in posts if i not in sense]:
            for m in dict.fromkeys(some(rng, sorted(fits, key=lambda m: (-fits[m], m))[:8], 4) + some(rng, sorted(fits), 2)):
                put("by", f"{one(memory, post)} that {does(with_it(verb, *rest))} by {m}", (post, *manners[m]), near[post] * (0.3 + 0.7 * fits[m]), sure=near[post], tie=fits[m],
                    near=max((max(0.0, memory.near(post, a)) for a in manners[m]), default=0.0))
    for act, name, wish in asked:
        for i in posts if not wish else ():
            for voice in some(rng, named("alarms"), 2):
                put("alarm", f"{one(memory, i)} that {voice} whenever somebody {does(with_it(act, name))}", (i, *known(memory, voice.split(" ")[:1])), 0.3 + 0.6 * near[i], sure=near[i])
    for h in things:
        if plain(memory, h) or countable(memory, h) == "mass":
            for idea in uses.imagine(memory, h, IDEAL["uses"], enough=8) if h in memory.things else ():
                other = memory.ids[idea.thing]
                works = uses.sure(memory, h, other)
                put("turned into", f"a machine that turns {written.get(h, more(memory, h))} into {more(memory, other)}", (h, other), works, works=works, new=idea.worth)
    if not {memory.texts[h] for h in things}.isdisjoint(named("left_over")):
        for i in [i for i in rank if memory.cat[i] == ARTIFACT and not big(memory, i)][:6]:
            for food in some(rng, named("eaten"), 2):
                put("eaten", f"{more(memory, i)} made of {food} that one can eat afterwards", (i, *known(memory, [food])), 0.5 * near[i], sure=near[i])
    return out


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """Of a thing its better forms, of a purpose what serves it."""
    words = tokens(text)
    x = memory.find(text)
    if x is None and words and words[0] not in named("purposes") and len(words) < 5:  # "stuffed toy elephant" is an elephant
        x = noun(memory, words[-1])
    if x is None or memory.noun[x] <= 0.5 and x not in memory.things or words[0] in named("purposes") and len(words) > 1:
        return invented(memory, text, rng)
    return changed(memory, x, rng, 1.0, "", " ".join(words) if words[-1] != memory.texts[x] or len(words) > 1 else "")
