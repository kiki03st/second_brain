"""A thing made better, and inventions for a purpose: "umbrella" … "an umbrella with a parachute", "reduce the litter in parks" …
"train crows to pick up the litter", "a street that melts snow the way salt melts ice".

A thing is changed in ways inventors change things (source: design): it gets a part of something else, does a second job, is made of
another stuff, becomes as big or as small as something else, does something when one uses it, runs on something odd, is made for somebody
else, or is crossed with what looks like it. A purpose is served by somebody one would not have asked, an animal, a robot, a genie or
volunteers in odd clothes, or by a thing that talks, flies or has a brain of its own (`aims` in `stage.toml`, source: design). Or people are
brought to do it themselves, by a game, a song or a contest (`brought_to`, source: design). Or others are set to look for a way, which serves
any purpose there is, so that only a few of those come to mind (`whatever`, source: design). Or a deed that would serve it is taken over from
where it is done already, as salt melts ice; that deed may also be done to what brings the trouble about. And what is to be stopped sets off
an alarm. Which of all that makes sense depends on the purpose: a genie may help somebody up the stairs, and is no answer to the traffic of
a big city (`placed`).
"""

import math
import random
import re
from collections.abc import Collection, Iterator, Mapping, Sequence
from functools import lru_cache
from itertools import pairwise

from brain.calc.creative import phrases, uses
from brain.calc.creative.forms import an, does, doing, done, many
from brain.calc.creative.memory import PERSON, Memory, Vector
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import FOLK
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BODY, FOOD, NATURE, OWN, PLANT, STUFF, WEATHER, acts, animals, around, big, cast, clean, countable, far, heads, known, lookalikes, more, named, noun, one, plain,
                                       root, some, tales, tied, with_it)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, UNSAID, singulars, tokens

OPENING = frozenset("a the some develop find think design invent create make suggest ways way ideas idea how help".split())  # before the "to" of a purpose
HAPPENS = 0.8  # what goes with the thing to be done, a pan with cooking, is as near as this
MUCH = 0.5  # deeds as near in meaning as this come to much the same, climbing stairs to mounting them
KEPT = {"cool": "cool", "warm": "warm", "clean": "clean", "dry": "dry", "safe": "protect", "quiet": "hush", "bright": "light"}  # to keep something so is to do that to it
OWN_PART = 0.42  # what is so near in meaning belongs to it anyway: legs to a bench
LIKE = (BODY, NATURE, STUFF, WEATHER)  # besides things and beings these do deeds one can liken something to: snow muffles sounds
FAINT, STATE = (7, 9, 10, 15, 23, 28), 26  # what one cannot well picture to be done something to: qualities, thoughts, what is said, places, amounts and times
SAME = 0.75  # what is so near in meaning is the same thing: a bike protects no bicycles
ROOT = 0.02  # what texts say brings something about so surely is one of its causes
QUALITY = (4, 7, 9, 10, 11, 12, 14, 19, 26, 27)  # WordNet's fields of what a word like "stressful" or "dirty" is about: stress, dirt
AMOUNT = frozenset("number amount risk use rate level danger chance".split())  # "the number of visitors" is about visitors
PLAINER = tuple(tuple(x.split(": ")) for x in named("plainer"))
AIMS, MOVES, WHATEVER = (tuple(tuple(f.split(": ", 1)) for f in named(which)) for which in ("aims", "brought_to", "whatever"))  # the frames for a purpose: its name, what is said
FILLED = re.compile(r"\{(a_)?(helper|being|hero|person|beast|giant|thing|post|form|machine|vehicle)(s?)\}")  # and who or what fills it
SENSES = tuple((frozenset(signs.split()), missed.split(", "), told.split(", ")) for signs, missed, told in (lacking.split(": ") for lacking in named("senses")))  # words that tell of a sense that is missing, what it would bring, and what that could be turned into for the others
MOVERS = frozenset("help make encourage get motivate teach let allow enable persuade convince promote support".split())  # what comes after it is for others to do
LETTING = MOVERS | frozenset("have train cause bring force show tell order invite lead".split())  # who does so wants what the others then do
SPARED = frozenset("not never without less fewer harder hard difficult impossible against from who that which whose after before when if those".split())  # what follows these is not what is wanted
SOMEBODY = frozenset("me him her us them you myself yourself himself herself themselves someone somebody anyone anybody everyone everybody people person others other another folks kids".split())
HARMS = tuple(dict.fromkeys((*named("harm"), *named("ill"), *named("hurting"))))
PAIN = frozenset("suffer bleed starve drown suffocate die".split())
DEEDS = {"use": "use", "reuse": "reuse", "consumption": "consume", "purchase": "buy", "waste": "waste", "sale": "buy"}  # and what a purpose may call such a deed
COMMON = frozenset("use find get take give go come keep put work start try make have do help need want".split())  # what everybody does with anything, of which the memory tells nothing
ANY = 4  # so many of the frames that would serve any purpose come to mind
PURPOSES, MIDDLE = "purposes", "middle"  # what `tastes.tsv` calls the directions in which purposes differ, and where they start from
FORMS = 5  # so many forms of what serves a purpose are thought of, those that have most to do with it
TOLD, TELLING = 0.6, 6  # what serves a purpose at least so surely tells how it is served, and so many deeds of that kind are thought of
SERVING = 0.7  # to scrub is as near to cleaning as this, and to guide somebody to helping them
TOUCHED = 4.0  # what one can touch: anything of that kind can be scrubbed or carried
FOR = frozenset("help encourage make let allow enable teach get motivate promote support".split())  # what comes after it is to be done
AGAINST = frozenset("stop prevent avoid reduce fight discourage against lower remove eliminate eradicate minimize combat tackle limit restrict overcome cure ease relieve less fewer without".split())  # what comes after it is to be stopped
OTHERS = frozenset("encourage make get motivate teach promote".split())  # and is for others to do: children who are to read are not helped by somebody who reads
BEFORE = frozenset("of from to with at in on into onto by for about over under without off out up down away".split())  # what one does something to does not begin with these
VAGUE = frozenset("way idea amount number system use improve reduce increase help make develop people person space place city help public design risk source efficiency many can get less more better best most least new".split())


def changed(memory: Memory, x: int, rng: random.Random, name: str = "") -> list[Made]:
    """The thing in new forms; `name` is what it was called."""
    it, out = an(name) if name and countable(memory, x) == "one" else name or one(memory, x), []
    several = countable(memory, x) == "many"
    who = cast(memory)

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues))

    for part in named("added"):
        i = noun(memory, part.split(" ")[-1])
        if i is not None and i != x and not has(memory, x, i):
            put("with", f"{it} with {part}", (i,), 0.4 + 0.5 * max(0.0, memory.near(x, i)), near=max(0.0, memory.near(x, i)))
    for idea in uses.imagine(memory, x, IDEAL["uses"], enough=12):
        other = memory.ids[idea.thing]
        works = uses.sure(memory, x, other)
        put("second job", f"{it} that can also be used as {one(memory, other)}", (other,), works, works=works, new=uses.worth(memory, x, other))
        if countable(memory, other) == "one" and countable(memory, x) == "one":
            put("folds out", f"{it} that folds out into {one(memory, other)}", (other,), 0.7 * works, works=works, new=uses.worth(memory, x, other))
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


def plainness(memory: Memory, text: str) -> float:
    """How well one can see what a purpose is about, 0 to 1, by the least of it: a candy may stop a cough, but no corruption."""
    named_ = [i for w in tokens(aim(text))[1:] if w not in GRAMMAR and (i := noun(memory, w)) is not None and memory.noun[i] > 0.5 and memory.conc[i]]
    return min((memory.conc[i] for i in named_), default=2.5) / 5


def harmful(memory: Memory, text: str) -> bool:
    """Is the purpose itself to do harm? "stop thieves from stealing" is not, "ways to steal a car" is, and so is to help or teach somebody
    to steal one. To kill weeds or to hit a nail hurts nobody."""
    words = tokens(text)
    if words[:1] and words[0] in OPENING and words[0] not in LETTING and "to" in words:
        words = words[words.index("to") + 1 :]
    if words[:1]:
        words = [next((verb for verb in HARMS if doing(verb) == words[0]), words[0]), *words[1:]]  # "stealing cars"
    if hurts(memory, words):
        return True
    for k in range(2, len(words) - 1):  # "catch a cat and kill it"
        if words[k - 1] in ("and", "then", "or") and words[k + 1] in ("it", *SOMEBODY) and words[k] in HARMS and spared(memory, words[:k]):
            return True
    pain = next((k for k in range(2, len(words)) if words[k] in PAIN), 0) if words and words[0] in LETTING and SPARED.isdisjoint(words) else 0
    if pain and spared(memory, words[1:pain]):  # "make a cat suffer"
        return True
    for k in range(2, len(words)) if words and words[0] in LETTING else ():
        if not SPARED.isdisjoint(words[1:k]):  # "make bikes harder to steal", "help people who hurt themselves"
            return False
        if words[k] in PAIN and not spared(memory, words[1:k]):  # weeds may die
            continue
        if words[k - 1] not in ("the", "a", "an") and hurts(memory, words[k:]):  # the wounded are not wounded
            return True
        if (words[k - 1] in ("get", "be") or words[0] in ("get", "have")) and any(done(verb) == words[k] for verb in HARMS):  # "get hurt"
            return True
    return False


def hurts(memory: Memory, words: Sequence[str]) -> bool:
    """Is what these words begin with to do harm?"""
    if not words:
        return False
    doing_it = {" ".join(words[:n]) for n in (1, 2, 3)}
    what = words[1 : next((n for n, w in enumerate(words) if n and w in BEFORE), len(words))]
    if not doing_it.isdisjoint({*named("harm"), *named("ill")} - {*named("hurting")}) or "secretly" in words and not {one for w in words for one in (w, *singulars(w))}.isdisjoint(named("watching")):
        return True
    if not {one for w in what for one in (w, *singulars(w))}.isdisjoint(named("weapons")) and words[0] in ("make", "build", "get", "buy", "sell", "hide", "assemble", "invent"):
        return True
    bound = next((n for n in (2, 1) if " ".join(words[:n]) in named("binding")), 0)
    if bound and any(w in SOMEBODY or (i := noun(memory, w)) is not None and memory.cat[i] == PERSON and memory.noun[i] > 0.5 for w in words[bound : next((n for n, w in enumerate(words) if n >= bound and w in BEFORE), len(words))]):
        return True
    how = next((n for n in (3, 2, 1) if " ".join(words[:n]) in named("hurting")), 0)
    if not how:
        return False
    whom = words[how : next((n for n, w in enumerate(words) if n >= how and w in BEFORE), len(words))]
    if not whom:
        return words[0] != "hurt" or not words[1:]  # "people hurt in a flood"
    return spared(memory, whom)


def spared(memory: Memory, words: Sequence[str]) -> bool:
    """Do these words name somebody, or an animal that is no pest?"""
    return not SOMEBODY.isdisjoint(words) or not FOLK.isdisjoint(one for w in words for one in (w, *singulars(w))) or any((i := noun(memory, w)) is not None and memory.cat[i] in (PERSON, ANIMAL) and memory.noun[i] > 0.5 and memory.texts[i] not in named("pests") for w in words)


def wanted(memory: Memory, text: str) -> list[tuple[str, str, bool]]:
    """What is to be done to what, as the purpose says it, and whether it is to be done or to be stopped: "help old people carry their shopping"
    is ("carry", "shopping", True), "stop thieves from stealing bicycles" is ("steal", "bicycles", False). Nobody loses keys to find lost keys,
    and what others are to be brought to do is nothing one can do for them."""
    words, wish, theirs, out = tokens(text), True, False, []
    for k, w in enumerate(words):
        if w in FOR or w in AGAINST:
            wish, theirs = w in FOR, w in OTHERS
            continue
        if theirs:
            continue
        verb, before, after = root(memory, w), words[k - 1 : k], words[k + 1 : k + 2]
        if verb is None or w in GRAMMAR or w.endswith("s") or w != memory.texts[verb] and not w.endswith("ing") or memory.noun[verb] >= 0.6 or memory.texts[verb] in VAGUE or not memory.deeds("taker", memory.texts[verb]):
            continue
        if before in (["the"], ["a"], ["an"]) or w.endswith("ing") and (before in (["with"], ["of"], ["make"]) or after and memory.find(f"{w} {after[0]}") is not None):  # the trust between neighbors, a nursing home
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


@lru_cache(maxsize=1024)
def doer(memory: Memory, x: int) -> int | None:
    """Who does it: the burglar of a burglary, the bully of bullying."""
    word = memory.texts[x]
    if len(word) < 5 or memory.cat[x] == PERSON:
        return None
    like = {i: memory.near(x, i) for text, i in memory.ids.items() if text[:5] == word[:5] and i != x and memory.cat[i] == PERSON and " " not in text}
    best = max(like, key=lambda i: (like[i], -i), default=None)
    return best if best is not None and like[best] > 0.4 else None


def first_named(memory: Memory, words: Sequence[str]) -> tuple[str, int | None]:
    """What the words begin with, "bicycles" or "their old shopping bags", and what it is."""
    name, known_ = [], None
    if (k := next((k for k, w in enumerate(words[:3]) if w in AMOUNT), None)) is not None and words[k + 1 : k + 2] == ["of"]:
        words = words[k + 2:]
    for k, w in enumerate(words[:5]):
        i = noun(memory, w)
        if w in OWN.values():
            continue
        said = i is not None and (w != memory.texts[i] or k > 0 and words[k - 1] in ("the", "a", "an")) and memory.noun[i] > 0.3  # "fires" and "the taste" are things, though one also fires and tastes
        named_ = w not in GRAMMAR and i is not None and (memory.noun[i] > 0.6 or said)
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
    """Deeds that would serve the purpose: how surely each does, what it is, to what, and how one came to it. Against noise one can do what texts
    say is done against it, and against a burglary what is done against burglars; what is to be clean can be scrubbed, whoever is to be helped
    can be guided ("told"). One can do it to what brings the trouble about ("root"), do what is asked for itself ("asked") or what is much the
    same, as to mount is to climb ("near"), and what no text tells of may be meant as in a poem ("loose"): boredom is chased away."""
    out: dict[tuple[str, int], tuple[float, str, str]] = {}
    words = tokens(aim(text))
    serves, always = ({a: told.split(", ") for a, told in (x.split(": ") for x in named(key))} for key in ("serves", "serves_all"))
    if words[:3] == ["make", "people", "use"]:  # who wants more bicycles to be used need not store them
        return []
    if words[:1] in (["keep"], ["make"]) and (k := next((k for k, w in enumerate(words) if w in KEPT or w.removesuffix("er") in KEPT or w.removesuffix("r") in KEPT), 0)):  # to keep a room cool is to cool it
        deeds = [*deeds, (0.9, next(KEPT[w] for w in (words[k], words[k].removesuffix("er"), words[k].removesuffix("r")) if w in KEPT), " ".join(words[1:k]))]

    def add(act: str, name: str, w: float, x: int, how: str = "told") -> None:
        if act not in VAGUE | FOR | AGAINST | frozenset(named("vague")) and f"{act} {memory.texts[x]}" not in named("idioms") and (how == "told" or elsewhere(memory, act)):
            sure, said, before = out.get((act, x), (0.0, "", how))
            out[act, x] = max(sure, w), max(said, name, key=len), before  # "birds from windows" says more than "birds"

    bad, unseen = frozenset(named("unwanted")) | frozenset(named("harm")), lambda i: memory.cat[i] in (*QUALITY[:-1], 14, 18)

    away = words[:1] == ["keep"] and "away" in words  # to keep birds away is to chase them away
    off = words.index("from") if words and words[0] in named("shielding") and "from" in words and not away else -1  # and a village is safe from a flood that is held back
    for k, w in enumerate(words):
        better = w in named("more_of")
        name, x = first_named(memory, words[k + 1:]) if w in AGAINST or better or away and k == 0 or k == off else ("", None)
        if w in ("less", "without") and x is None and words[k + 1:] and (x := quality(memory, words[k + 1])) is not None:
            name = memory.texts[x]
        if x is None:
            continue
        fit, who = named("fending" if k == off else "saving" if w == "save" else "toward" if better else "against"), doer(memory, x) if w in AGAINST else None
        i, it = (x, name) if who is None else (who, more(memory, who))
        for act, told in memory.deeds("done", memory.texts[i]).items():
            if act in fit and (memory.cat[i] in (ANIMAL, PERSON) or act not in named("to_the_living")):
                add(act, it, min(1.0, told / 4), i)
        for act in named("fetching" if better else "banishing") if unseen(x) else ():
            add(act.replace("_", " "), name, 0.5, x, "loose")
        for w_, cause in roots(memory, x)[:6] if not better and not away else ():
            it = more(memory, cause)
            for act, told in memory.deeds("done", memory.texts[cause]).items():
                if act in named("against"):
                    add(act, it, w_ * min(1.0, 0.4 + told / 8), cause, "root")
            for act in named("banishing") if not big(memory, cause) else ():
                add(act.replace("_", " "), it, 0.4 * w_, cause, "root")
    helped, x = first_named(memory, words[1:]) if words and words[0] in FOR - OTHERS else ("", None)  # who is to be made to read is not guided for that
    for act in named("helping") if x is not None and (memory.cat[x] == PERSON or memory.texts[x] == "person" and helped != "people") else ():  # old people, but not just people
        add(act, helped, SERVING, x)
    for k, w in enumerate(words):  # one finds what one sniffs out
        name, x = first_named(memory, words[k + 1:]) if w in always and (w in named("more_of") or w not in {act for _, act, _ in deeds}) else ("", None)
        for act in always[w] if x is not None and memory.conc[x] > TOUCHED else ():
            add(act, name, 0.9 * SERVING, x)
    for w, act, name in deeds:
        x, verb = first_named(memory, tokens(name))[1], memory.ids.get(act)
        if x is None or act in FOR | AGAINST or act in named("more_of") or noun(memory, name.split(" ")[-1]) != x and act in VAGUE | frozenset(named("vague")):  # "make medicine taste better" is not to make medicine
            continue
        add(act, name, w, x, "asked")
        told, all_ = memory.deeds("done", memory.texts[x]), always.get(act, ()) if memory.conc[x] > TOUCHED else ()
        for other in (*(o for o in all_ if o not in told), *told):
            if other in all_ or other in serves.get(act, ()):
                add(other, name, w * SERVING, x)
                continue
            i = memory.ids.get(other)
            opposite = None not in (i, verb) and (i in memory.out("anti", verb) or verb in memory.out("anti", i))
            close = memory.near(i, verb) if None not in (i, verb) and not opposite else 0.0
            if other != act and close >= MUCH and other not in named("against") and (other.split(" ")[0] not in bad or act.split(" ")[0] in bad):  # who protects does no harm
                add(other, name, w * close, x, "near")
    return [(sure, act, name, x, how) for (act, x), (sure, name, how) in out.items()]


Clued = tuple[str, str, tuple[int, ...], dict[str, float]]  # the way, what is said, what it is about, and the clues


def too_much(memory: Memory, words: Sequence[str], rng: random.Random) -> Iterator[Clued]:
    """What there is too much of can be shown, and be done without for a day."""
    for name, x in dict.fromkeys(first_named(memory, words[k + 1:]) for k, w in enumerate(words) if w in AGAINST):
        bare = " ".join(w for w in name.split(" ") if w not in ("the", "a", "an"))
        if x is None or not bare or memory.cat[x] == PERSON:
            continue
        there, much = ("there are", "many") if bare.split(" ")[-1] != memory.texts[x] else ("there is", "much")
        for way, pool, tells in (("gauge", "gauges", f"turns red when {there} too {much} {bare}"), ("detector", "detectors", f"beeps whenever {there} {bare} nearby")):
            for i in some(rng, known(memory, named(pool)), 3):
                yield way, f"{one(memory, i)} that {tells}", (i, x), {"near": max(0.0, memory.near(i, x))}
        yield "day without", f"a yearly day without {bare}", (x,), {}


def is_person(memory: Memory, x: int | None) -> bool:
    return x is not None and (memory.cat[x] == PERSON or memory.texts[x] == "person")


def verb_first(memory: Memory, words: Sequence[str], form: str = "") -> int | None:
    """The verb these words begin with, if they begin with one, in its plain form or in "ing"."""
    verb = root(memory, words[0]) if words and words[0] not in GRAMMAR and words[0].endswith(form) else None
    known_ = verb is not None and (memory.texts[verb] in COMMON or memory.deeds("doer", memory.texts[verb]) or memory.deeds("taker", memory.texts[verb]))
    return verb if known_ and (memory.texts[verb] == words[0]) != bool(form) else None


def their_part(memory: Memory, text: str) -> tuple[str, str, str, bool]:
    """Who is to do what themselves, what one alone does then, and whether that is what others are to be brought to: "help blind people cook" is
    for blind people to cook, "increase the number of blood donors" for people to become blood donors, and "save water at home" for everybody."""
    words = tokens(aim(text))
    whole, rest = " ".join(words), list[str]()
    whom, x = first_named(memory, words[1:]) if words else ("", None)
    if words[:2] == ["make", "it"] and "for" in words and "to" in words[words.index("for"):]:  # easier for blind people to cook
        start = words.index("for") + 1
        end = words.index("to", start)
        whom, rest = " ".join(words[start:end]), words[end + 1:]
    elif words and words[0] in MOVERS and is_person(memory, x):
        rest = words[1 + len(whom.split()):]
        if rest[:1] == ["who"]:  # people who stutter
            whom, rest = f"{whom} {' '.join(rest[:2])}", rest[2:]
        elif rest and rest[0] in ("with", "in", "from", "without") and (of := first_named(memory, rest[1:])[0]):
            whom, rest = f"{whom} {rest[0]} {of}", rest[1 + len(of.split()):]
        rest = rest[2:] if rest[:2] == ["how", "to"] else rest[1:] if rest[:1] == ["to"] else rest
    elif words and words[0] in MOVERS and (verb := verb_first(memory, words[1:], "ing")) is not None:  # promote recycling, make waiting at the airport less boring
        end = next((k for k, w in enumerate(words) if k > 1 and words[0] == "make" and (w in ("less", "more") or w.endswith("er"))), len(words))
        whom, rest = "people", [memory.texts[verb], *words[2:end]]
    elif words[1:2] == ["the"] and words[2] in DEEDS and words[3:4] == ["of"] and (words[0] in MOVERS or words[0] in ("reduce", "increase")):  # the reuse of old furniture
        whom, rest = "people", [DEEDS[words[2]], *{"reduce": ["less"], "increase": ["more"]}.get(words[0], []), *words[4:]]
    elif words[:4] == ["increase", "the", "number", "of"] and is_person(memory, x):
        alone = whole.split(" of ", 1)[1].replace(whom, an(" ".join([*whom.split(" ")[:-1], memory.texts[x]])), 1)
        return "people", "become " + whole.split(" of ", 1)[1], "become " + alone, True
    if verb_first(memory, rest) is not None:
        return whom, " ".join(rest), " ".join(rest), True
    return ("people", whole, whole, False) if whole else ("", "", "", False)


def for_them(memory: Memory, text: str, about: Collection[int], rng: random.Random) -> Iterator[Clued]:
    """Whoever is to be helped to do something can be shown how, or have company at it. And what one sense does not bring them, another can: the
    music of a concert."""
    words = tokens(aim(text))
    whom, do, _, brought = their_part(memory, text)
    verb = verb_first(memory, do.split(" ")) if brought and words[:1] == ["help"] else None
    helped = noun(memory, first_named(memory, whom.split(" "))[0].split(" ")[-1]) if whom else None
    if verb is not None:
        for i in some(rng, known(memory, named("worn")), 3):
            yield "shown", f"{one(memory, i)} that {'show' if countable(memory, i) == 'many' else 'shows'} {whom} how to {do}", (i, verb), {"near": max(0.0, memory.near(i, verb))}
        for i in some(rng, known(memory, named("helpers")), 3):
            yield "company", f"a robot {memory.texts[i]} that keeps {whom} company while they {do}", (i, verb), {"tie": tied(memory, i, helped) if helped is not None else 0.0}
    for signs, missed, others in SENSES:
        if signs.isdisjoint(words):
            continue
        near = {of: max((memory.near(m, i) for m in known(memory, of.split(" ")) for i in about if i != helped), default=0.0) for of in missed}
        for of in sorted(missed, key=lambda of: -near[of])[:2]:  # what there is most of at what they are about to do
            for i in some(rng, known(memory, named("worn")), 4):
                into = rng.choice(others)
                yield "senses", f"{one(memory, i)} that {'turn' if countable(memory, i) == 'many' else 'turns'} {of} into {into}", (i, *known(memory, (of.split(" ")[-1], into))), {"near": max(0.0, near[of])}


def placed(memory: Memory, text: str, tastes: Mapping[tuple[str, str], Vector]) -> dict[str, float]:
    """What kind of purpose it is: whether somebody is to be helped, and where its meaning lies in the few directions in which the purposes
    that were practiced on differ most."""
    whole = aim(text)
    out, of = {"help": float(whole.startswith("help "))}, phrases.meanings(memory, whole)
    if of and (middle := tastes.get((PURPOSES, MIDDLE))):
        apart = [math.fsum(v) / len(of) - m for *v, m in zip(*of, middle)]
        out |= {what: math.sumprod(way, apart) for (kind, what), way in tastes.items() if kind == PURPOSES and what != MIDDLE}
    return out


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

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said), "goal " + way, tuple(parts), max(1e-6, strong), clues | kind))

    kind = placed(memory, text, phrases.TASTES)
    beasts, helpers, beings, written = animals(memory), known(memory, named("helpers")), tales(memory), {noun(memory, w): w for w in tokens(text)}
    posts = [i for i in rank if memory.cat[i] == ARTIFACT and countable(memory, i) == "one"][:8]  # things that could tell or do something there
    asked, whole = wanted(memory, text), aim(text)
    parts = {i for a, b in pairwise(tokens(text)) if (i := noun(memory, a)) in things and b not in GRAMMAR and (of := noun(memory, b)) is not None and memory.noun[of] > 0.6}  # food waste is no food, a transportation system no transportation
    seen = plainness(memory, text)
    deeds = [(1.0, act, name) for act, name, wish in asked if wish and act not in named("themselves") and not whole.lower().startswith(f"{act} {name}")]
    if " " in whole:
        deeds.append((0.9, *whole.split(" ", 1)))
    cared = {noun(memory, name.split(" ")[-1]) for _, name, wish in asked if wish}  # what one saves one need not fetch as well
    for h in [h for h in things if countable(memory, h) == "mass" and h not in cared and h not in parts] or (things[:1] if not deeds else ()):  # one can set to work on litter or on energy
        name = written.get(h, more(memory, h))
        chores = [(w, a) for w, a in acts(memory, h) if (a.split(" ")[0] in named("chores") or a in named("chores")) and f"{a} {memory.texts[h]}" not in named("idioms")]
        if h in fought:  # who wants fewer fires does not light them
            chores = [(w, a) for w, a in chores if a.split(" ")[0] in named("against") or a in named("against")]
        deeds += [(w, a, name) for w, a in chores[:6]]
    mends = mending(memory, text, deeds)
    telling = {(act, x): (w, act, name) for w, act, name, x, came in mends if came in ("told", "near") and w >= TOLD}
    done = {(act, first_named(memory, tokens(name))[1]) for _, act, name in deeds}  # snow is removed, and it is melted
    how = sorted(d for by, d in telling.items() if by not in done and not whole.lower().startswith(" ".join(d[1:])))
    deeds += sorted(some(rng, how, len(how)), key=lambda d: -d[0])[:TELLING]  # which of those as sure as each other is by chance
    pools = {"helper": helpers, "being": beings, "hero": beings + helpers, "person": sorted(i for i in set(cast(memory)) if memory.cat[i] == PERSON), "beast": beasts, "giant": known(memory, named("mighty")), "post": [i for i in posts if i not in written],
             "thing": known(memory, named("talking")), "machine": known(memory, named("machines")), "vehicle": known(memory, named("vehicles")), "form": sorted(known(memory, named("forms")), key=lambda i: (-max((memory.near(i, a) for a in about if a != i), default=0.0), i))[:FORMS]}

    def served(frames, say: dict[str, str], target: tuple[int, ...], w: float, **clues: float) -> None:
        """Every frame said of a deed, by a few of those who or what may fill it."""
        for way, frame in frames:
            if (filled := FILLED.search(frame)) is None:
                put(way, frame.format(**say), target, w, fit=w, real=seen, **clues)
                continue
            of = filled[2]
            for i in some(rng, pools[of], 3) + (some(rng, [i for i in pools["post"] if not big(memory, i)], 2) if of == "thing" else []):
                who = {"a_" + of: an(memory.texts[i]) if of == "form" else one(memory, i), of + "s": many(memory.texts[i]), of: memory.texts[i]}
                put(way, frame.format(**say, **who), (i, *target), w, fit=w, sure=near.get(i, 0.0), tie=tied(memory, i, target[0]) if target else 0.0, far=far(memory, i, things), real=seen, **clues)

    if " " in whole:
        served(some(rng, WHATEVER, ANY), {"do": whole}, things[:1], 0.8, whole=1.0)
    whom, do, alone, brought = their_part(memory, text)
    if do:
        say = {"a_game": an(rng.choice(named("games"))), "whom": whom, "do": do, "do_alone": alone, "does": does(alone), "does_its": re.sub(r"\btheir\b", "its", does(alone)), "doing": re.sub(r"\btheir\b", "your", doing(alone)), "you_do": re.sub(r"\btheir\b", "your", alone)}
        alone_ = "each other" not in do  # nobody trusts each other alone
        served([(way, frame) for way, frame in MOVES if (alone_ or "{does" not in frame) and not (" who " in whom and "{whom} who" in frame)], say, things[:1], 0.8, brought=float(brought))
    for w, act, name in deeds:
        told = float((act, first_named(memory, tokens(name))[1]) in telling)
        target = tuple(i for i in (noun(memory, name.split(" ")[-1]),) if i is not None) if name else ()
        w, all_ = 0.2 + 0.6 * w, float(f"{act} {name}" == whole)
        say = {"do": with_it(act, name), "does": does(with_it(act, name))}
        served([(way, frame) for way, frame in AIMS if act != "help" or "help you" not in frame], say, target, w, whole=all_, told=told)  # nobody is helped to help
        if told and act in named("taking") and target and memory.cat[target[0]] not in (ANIMAL, PERSON):  # dust that is swept up may become soap
            them = "them" if countable(memory, target[0]) == "one" and name.split(" ")[-1] != memory.texts[target[0]] else "it"
            for i in some(rng, helpers, 2):
                into = rng.choice(named("into"))
                put("into", f"a robot {memory.texts[i]} that {say['does']} and turns {them} into {into}", (i, *target, *known(memory, into.split(" ")[-1:])), w, fit=w, real=seen)
        for how, who in (t.split(": ") for t in some(rng, named("teachers"), 3)):
            put("teaches", f"{an(how)} that teaches {who} to {say['do']}", known(memory, [how.split(" ")[-1]]), 0.8 * w, fit=w, whole=all_, told=told, real=seen)
    for w, act, name, x, came in mends:
        it = with_it(act, name)
        for typical, who, what in elsewhere(memory, act)[:8]:
            if who == x or what in (x, who) or who in things:
                continue
            alike = float(memory.cat[what] == memory.cat[x] or {memory.cat[what], memory.cat[x]} <= {ANIMAL, PERSON})
            clues = {"same": alike, "sure": w, "typical": typical, "near": max(0.0, memory.near(what, x)), "far": far(memory, who, things), "root": float(came == "root"), "loose": float(came == "loose"), "real": seen}
            alone_ = countable(memory, who) == "mass"
            usual = with_it(act, more(memory, what))
            for post in some(rng, posts, 2):
                if post not in (who, what, x) and memory.near(post, x) < SAME:
                    at = {**clues, "post": near[post], "big": float(big(memory, post))}
                    put("like", f"{one(memory, post)} that {does(it)} the way {more(memory, who)} {does(usual) if alone_ else usual}", (post, who, what), w * typical * near[post], **at)
                    if memory.cat[who] in (ARTIFACT, FOOD, PLANT) or who in beasts:
                        put("helped", f"{one(memory, post)} with {more(memory, who)} that {does(it) if alone_ else it}", (post, who), w * typical * near[post], **at)
    for way, said, parts, clues in (*too_much(memory, words, rng), *for_them(memory, text, (*things, *happens), rng)):
        put(way, said, parts, 0.5, real=seen, **clues)
    for act, name, wish in asked:
        if not wish:
            put("nobody", f"a holiday on which nobody {does(with_it(act, name))}", (), 0.5, real=seen)
        for i in posts if not wish else ():
            for voice in some(rng, named("alarms"), 2):
                put("alarm", f"{one(memory, i)} that {voice} whenever somebody {does(with_it(act, name))}", (i, *known(memory, voice.split(" ")[:1])), 0.3 + 0.6 * near[i], sure=near[i])
    return out


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """Of a thing its better forms, of a purpose what serves it."""
    words = tokens(text)
    x = memory.find(text)
    if x is None and words and words[0] not in named("purposes") and len(words) < 5:  # "stuffed toy elephant" is an elephant
        x = noun(memory, words[-1])
    if x is None or memory.noun[x] <= 0.5 and x not in memory.things or words[0] in named("purposes") and len(words) > 1:
        return invented(memory, text, rng)
    return changed(memory, x, rng, " ".join(words) if words[-1] != memory.texts[x] or len(words) > 1 else "")
