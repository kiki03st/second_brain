"""What if there were no more of something: "no sleep" … "pillows would be used as sleds", "roosters would play cards instead of sleeping".

First comes what hangs on it. That has a direction: a pillow needs sleep, sleep needs no pillow. What is there for it, what is made of
it, what it brings about, what makes people think of it, who does it and who lives on it tell that. Then, in frames by hand (source:
design), what becomes of all that: there is no more of it or it has to be made of something else, it serves as something else,
nobody does any more what one did with it, who worked with it looks for other work, its places become other places, its
words are forgotten, and who did it does something else, or does it for people who pay. Some of it takes two steps: no sugar, no
cavities, no work for dentists. The last of it is guarded, paid for with a fortune or looked for in shipwrecks, smugglers bring it from
the moon, people try to make it anew out of what looks like it and dream of it, painters paint it from memory, and children ask Santa Claus
for it (the table `if_gone` of `stage.toml`).

A sentence that tells of no loss, "everyone could fly", is left to `suppose.py`.
"""

import math
import random
import re
from collections.abc import Callable
from functools import lru_cache

from brain.calc.creative import needed, suppose, uses, ways, were
from brain.calc.creative.forms import an, doing, many
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BODY, BUILT, FEELING, FOOD, NAMES, NATURE, NO_PROPS, PLANT, POSSESSION, SOLID, STUFF, WEATHER, acts, animals, cast, countable, counted, far, known,
                                       livers, lookalikes, more, named, noun, one, plain, root, several, some, tied, with_it, workers)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

AFTER_ALL = re.compile(r"\b(disappeared) (?:for (?:a|an|one|two|three|some) (?:day|week|month|year|hour|while|time)s?|tomorrow|tonight|today|overnight|everywhere|for good|for ever|forever|one (?:day|morning|night))(?=\W*$)")  # "for a week" is not what is gone
VANISHED = re.compile(r"(?<!\bwe)(?<!\bthey)(?<!\byou)(?: (?:had|have|has|all|suddenly|just|simply|completely|finally))* (?:dried up|dried out|ran dry|evaporated|melted(?: away)?|went out|burned out|burnt out|burned down|burnt down|broke down|crashed|collapsed"
                      r"|stopped working|ran out(?! of)|died out|went extinct|became extinct|went missing|(?:was|were|got) (?:destroyed|abolished|wiped out|used up|deleted|erased|taken away))(?= ?(?:$|[?.!,]| (?:one|tomorrow|tonight|today|forever|overnight|everywhere|for (?:good|a|ever))\b))")
BY = r"(?: that| which| who| where)? (?:you|we|they|i|he|she|one|people|nobody|no one)(?:[’']ve|[’']d| have| had)?"
ASIDE = ((re.compile(rf"\bthings{BY} (?:had |have )?never \w+(?: before| yet| until now)?(?=\W*$)"), "new things"),  # what nobody has seen yet
         (re.compile(rf"(?<!\bif) (\w+){BY} (?:had |have )?never \w+(?: \w+)*?(?=\W*$)"), r" \1"), (re.compile(r" (?:that|which|who) (?:(?:had|have|has|do|did|does|could|would|are|were|was)(?: not|n[’']t)|never|nobody|no one) .*?(?=\W*$)"), ""),  # songs you had never heard before
         (re.compile(r",? (?:and|but|or) not (?!only|just).*?(?=\W*$)"), ""), (re.compile(r"\bnot (?:just|only|merely|simply) (?:.*?,? but (?:also |even )?)?"), ""),  # a word that denies something aside is no loss
         (re.compile(r"(\bif (?!we\b|you\b|i\b|they\b|people\b|humans\b|every(?:one|body)\b|nobody\b)\w+(?: \w+){0,3} (?:could|can) (?!live|exist|survive|do\b|get\b|manage)\w+.*?) without (?:any |the |human |a |an )?\w+(?: \w+)?(?=\W*$)"), r"\1"),
         (re.compile(r",? (?:just |exactly )?(?:like|as) (?:humans|people|we|us|they|animals) (?:do|did|can|are|have)(?=\W*$)"), ""), (re.compile(r"(?<=\w) as \w+ly as .*?(?=\W*$)"), ""))
PLAINLY = (*ASIDE, (re.compile(r"\b(?:the |a )?(?:concept|idea|notion|phenomenon) of (?:a |an |the )?(?=\w)"), ""), (re.compile(r"\b(?:AI|an AI|artificial intelligence)\b"), "computers"),
           (re.compile(r"\b((?:all|every|each)(?: of)?(?: the)? \w+) in (?:the|this|our|your|a) (?:world|town|village|city|country|universe|neighbou?rhood|street|land)(?= )"), r"\1"),  # every house in the town
           (re.compile(r"\b(be|been|was|were) (?:physically|completely|suddenly|instantly|directly|actually|truly|really|literally|simply|easily|entirely|also|even|now) (?=\w)"), r"\1 "), (re.compile(r"\brose and (?:set|fell)\b"), "set"),
           (re.compile(r"\b((?:was|were) (?:only |just )?an? (?:[\w-]+,? ){0,3}?[\w-]+) (?:where|that|which|who|with) .*?(?=\W*$)"), r"\1"),  # a maze that changes its shape is a maze
           (re.compile(r"\b((?:was|were) alive) and .*?(?=\W*$)"), r"\1"), (re.compile(r"\b(?:had been|was|were|got) replaced by (?:something else|other things)(?: long ago| overnight)?(?=\W*$)"), "disappeared"),
           (VANISHED, " disappeared"), (AFTER_ALL, r"\1"), (re.compile(r"\bthe (?:world|earth|sky|night sky) (?:had |has |have )?(?:always |suddenly )?(?:had|has|have|got) (?:(?:a second|another) (\w+)|(?:two|three|several) (\w+))(?=\W*$)"),
                                                                   lambda m: f"there were two {many(m[1]) if m[1] else m[2]}"),
           (re.compile(r"\bif (?:we|you|people|they|somebody|someone|everybody|everyone) (?:swapped|switched|exchanged|reversed) (?:the )?(\w+) (?:and|with|for) (?:the )?(\w+)(?=\W*$)"), r"if \1 and \2 switched places"),
           (re.compile(r"\bif (?:the )?(\w+) and (?:the )?(\w+) (?:were|was|got) (?:swapped|switched|exchanged|reversed)(?=\W*$)"), r"if \1 and \2 switched places"),
           (re.compile(r"\b(?:were|was|became|got) (?:suddenly )?(?:weaker|only half as strong|less strong|half as strong)\b"), "were cut in half"),
           (re.compile(r"\b(?:had|have|has) (?:real |human )?(?:feelings|emotions|a soul|souls|(?:a )?(?:life|lives|minds?|wills?) of (?:their|its) own)\b"), "were alive"),
           (re.compile(r"\b(?:you|we|i) (?:suddenly )?(?:woke up (?:one morning )?(?:as|and were)|(?:were|was) (?:suddenly )?turned into|turned into|became|changed into) an?\b"), "you were a"))
FELT = (9, 12, 26, 28)  # WordNet's fields of what one has without having it in one's hand: dreams, fear, sleep, weekends
IF_GONE = tuple(tuple(f.split(": ", 1)) for f in named("if_gone"))  # what follows from any loss: its name, what is said
IF_SCARCE = tuple(tuple(f.split(": ", 1)) for f in named("if_scarce"))  # and from there being less of it
EASED = {word: tuple(tuple(f.split(": ", 1)) for f in frames.split("; ")) for word, frames in NAMES["eased"].items()}  # what one could do if a force or a feeling did not hold one back
LESS = frozenset("half less fewer".split())
FORCE, ABSTRACT = 19, 3.5  # WordNet's field of phenomena; what is so hard to picture among them nobody can have or guard
SURE = 0.75  # how far one source alone makes sure that something hangs on it
SERVE = 10  # of so many things it is asked what else they could be used as
SMALL = 0.25  # what is only written together with it has to be so near in meaning
TIED = 0.2  # what one does with a thing has to have so much to do with what is gone
COMMON = 130  # a word that stands before so many others means too much to be forgotten
FORGOTTEN = 0.3  # a word is forgotten when it is so near in meaning to what is gone itself: without sleep nobody knows nightmares, but imagination
ROOMS = BUILT | frozenset(named("rooms"))
HEAD = 0.75  # from here on a word is no verb after the noun before it


def deeds_of(memory: Memory, thing: int) -> tuple[int, ...]:
    """The verbs one thinks of: without sleep nobody sleeps, dreams or naps, without singing nobody sings, without dreams nobody dreams."""
    text = memory.texts[thing]
    if listed := known(memory, NAMES["deeds"].get(text, "").split()):
        return listed
    verb = root(memory, text) if text.endswith("ing") else thing if text in memory.deeds("alone", "") and thing not in memory.things and memory.noun[thing] < 0.97 else None
    return (verb,) if verb is not None and (verb == thing or memory.noun[verb] < 0.7) else ()


@lru_cache(maxsize=256)
def meant(memory: Memory, thing: int) -> dict[int, float]:
    """What is there for it, 0 to 1: a bed for sleep, a pen for writing, and whatever is named after it, as a snow shovel is."""
    out: dict[int, float] = {}
    for side in (thing, *deeds_of(memory, thing)):
        for i, w in memory.into("act", side).items():
            out[i] = max(out.get(i, 0.0), min(1.0, w / 0.6))
    text = memory.texts[thing]
    if len(text) > 3:
        for i in memory.things:
            name = memory.texts[i]
            if name.startswith(text) and name != text and (name[len(text):].strip() in memory.ids) and memory.near(thing, i) > 0.3:
                out[i] = max(out.get(i, 0.0), min(1.0, memory.near(thing, i) / 0.6))
    return {i: w for i, w in out.items() if i != thing and plain(memory, i) and thing not in memory.out("made", i)}


@lru_cache(maxsize=256)
def made_of_it(memory: Memory, thing: int) -> tuple[int, ...]:
    """What is made of it: windows of glass."""
    return tuple(sorted((i for i in memory.into("made", thing) if plain(memory, i) and i != thing and memory.freq[i] > 2), key=lambda i: (-memory.freq[i], i)))


@lru_cache(maxsize=256)
def does_it(memory: Memory, thing: int) -> tuple[tuple[float, int], ...]:
    """Which animals and other things are told to do what cannot be done any more, the surest first: nightingales sing, snowflakes fall."""
    out: dict[int, float] = {}
    for verb in deeds_of(memory, thing)[:1]:
        for name, w in memory.deeds("doer", memory.texts[verb]).items():
            i = memory.ids.get(name)
            if i is not None and w >= 2 and (i in cast(memory) or plain(memory, i) and memory.cat[i] in (NATURE, PLANT, WEATHER)):
                out[i] = min(1.0, w / 5)
    return tuple(sorted(((w, i) for i, w in out.items()), key=lambda x: (-x[0], x[1])))


@lru_cache(maxsize=256)
def hangs(memory: Memory, thing: int) -> dict[int, tuple[float, float]]:
    """What hangs on the thing: how surely, 0 to 1, and how near it is in meaning."""
    sides, left = (thing, *deeds_of(memory, thing)), {}

    def add(i: int, w: float) -> None:
        text = memory.texts[i]
        if i not in sides and memory.noun[i] >= 0.5 and memory.freq[i] >= 1 and text not in UNSAID and text not in PERSONS and text not in GRAMMAR:
            left.setdefault(i, []).append(w)

    for side in sides:
        text = memory.texts[side]
        for i, w in memory.into("act", side).items():
            add(i, min(1.0, w / 0.4))
        for i, w in memory.into("assoc", side).items():
            add(i, min(1.0, w / 0.12))
        for field in (memory.into("comp", side), memory.out("comp", side)):
            for i in field:
                if memory.near(thing, i) > SMALL:
                    add(i, 0.6)
        for name, w in memory.deeds("brings", text).items():
            add(memory.ids[name], min(1.0, w / 0.25))
        for kind, share in (("served", 1.0), ("doer", 0.7), ("maker", 0.8)):
            for name, w in memory.deeds(kind, text).items():
                i = memory.ids.get(name)
                if i is not None and (kind == "served" or i in workers(memory)):
                    add(i, share * min(1.0, w / 4))
    out = {}
    for i, got in left.items():
        near = max(max(0.0, memory.near(side, i)) for side in sides)
        out[i] = (1.0 - math.prod(1.0 - SURE * w for w in got)) * min(1.0, 0.35 + 1.3 * near), near
    return out


def plainly(text: str) -> str:
    """A supposition in other words that say the same: what dries up, goes out or breaks down is gone, what has feelings is alive, who wakes up as a cat is one."""
    for words, plain_ in PLAINLY:
        text = words.sub(plain_, text)
    m = suppose.DONE_TO.search(text)
    return suppose.active(m, text) or text if m and m["be"] == "had to be" else text


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    out, text = [], plainly(text)

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(said, way, tuple(parts), max(1e-6, strong), clues))

    if (way := ways.read(memory, text)) is not None:
        ways.follows(memory, way, put, rng)
    elif (other := were.read(memory, text)) is not None:
        were.follows(memory, other, put, rng)
    elif (x := topic(memory, text)) is not None:
        if needed.spared(text):
            spared(memory, x, text, put, rng)
        elif LESS.isdisjoint(tokens(text)):
            lost(memory, x, text, put, rng)
        else:
            scarce(memory, x, text, put, rng)
    elif (new := suppose.read(memory, text)) is not None:
        if new.how == "can" and new.who is None and new.act in memory.ids:  # nobody needs any more what was there for it
            verb = memory.ids[new.act]
            idle(memory, new.what, (verb,), meant(memory, new.what), {}, put, rng)
        suppose.follows(memory, new, put, rng)
    return out


def called(memory: Memory, x: int, text: str) -> tuple[str, bool]:
    """How what is gone is spoken of, "the moon", "sleep", "umbrellas", and whether one could hold it or see it."""
    name = memory.texts[x]
    solid = memory.cat[x] in SOLID | {ANIMAL, STUFF, WEATHER} and memory.conc[x] > 4 and name not in NO_PROPS
    bare = not solid and (bool(deeds_of(memory, x)) or memory.cat[x] == FEELING or countable(memory, x) != "one"  # sleep and fear, but nightmares
                          or re.search(rf"\b(?:much|less|more|no) {re.escape(name)}\b", text.lower()) is not None)  # "half as much time"
    return f"the {name}" if name in named("lone") else name if bare else more(memory, x), solid


def eased(memory: Memory, x: int, put: Callable[..., None], rng: random.Random) -> None:
    """What one could do if what holds one back were weaker or gone: jump over houses, tickle lions."""
    for way, words in EASED.get(memory.texts[x], ()):
        slots, heavy = set(re.findall(r"\{(\w+)\}", words)), known(memory, named("giant"))
        who = [i for i in cast(memory) if "folk" not in slots or memory.cat[i] == PERSON]  # whoever has fingers
        for w in some(rng, who if slots & {"beings", "folk"} else heavy, 8):
            big = rng.choice([i for i in (known(memory, named("vast")) if "beings" in slots else heavy) if i != w] or [w]) if slots & {"beings", "folk"} else w
            place, thing = (rng.choice(known(memory, named(k)) or (w,)) for k in ("places", "ties"))
            parts = [i for slot, i in (("beings", w), ("folk", w), ("a_giant", big), ("a_place", place), ("things", thing)) if slot in slots]
            said = words.format(beings=more(memory, w), folk=more(memory, w), a_giant=one(memory, big), a_place=one(memory, place), things=more(memory, thing))
            put(way, said, parts, 0.4 + 0.3 * tied(memory, w, x), tie=tied(memory, w, x), far=far(memory, parts[0], (x,)))


def minded(memory: Memory, x: int, i: int) -> float:
    """How readily the one makes people think of the other, 0 to 1: weight comes to mind with gravity, resonance does not."""
    return min(1.0, max(memory.out("assoc", x).get(i, 0.0), memory.into("assoc", x).get(i, 0.0)) / 0.05)


def scarce(memory: Memory, x: int, text: str, put: Callable[..., None], rng: random.Random) -> None:
    """What follows when there is less of it than before. It can still be done and had, but a force like gravity nobody has."""
    them, solid = called(memory, x, text)
    the_rest = them if them.startswith("the ") else f"the {them}"
    several_ = {"are": "are", "much": "many"} if them == more(memory, x) != memory.texts[x] or countable(memory, x) == "many" else {"are": "is", "much": "much"}

    def still(way: str, *said, **clues: float) -> None:
        if way not in ("no more", "no longer", "taught again"):
            put(way, *said, **clues)

    had = not (memory.cat[x] == FORCE and memory.conc[x] < ABSTRACT)
    for way, words in IF_SCARCE if had else ():
        put(way, words.format(them=them, of_them=them.removeprefix("the "), **several_), (), 0.3)
    for w in some(rng, cast(memory), 12) if had else ():
        clues = {"tie": tied(memory, w, x), "far": far(memory, w, (x,))}
        put("guarded", f"{more(memory, w)} would guard the rest of {the_rest}", (w,), 0.25 + 0.3 * clues["tie"], **clues)
        put("blamed", f"{more(memory, w)} would be blamed for stealing {the_rest}", (w,), 0.25 + 0.3 * clues["tie"], **clues)
    for sure, i in does_it(memory, x)[:14]:
        act = memory.texts[deeds_of(memory, x)[0]]
        put("half as fast", f"{more(memory, i)} would {act} only half as fast", (i,), 0.5 * sure, fit=sure, force=float(not had))
        if countable(memory, i) == "one":
            put("every second", f"only every second {memory.texts[i]} would still {act}", (i,), 0.5 * sure, fit=sure, force=float(not had))
    eased(memory, x, put, rng)
    weak = named("weak")
    for name, share in list(memory.deeds("brings", memory.texts[x]).items())[:12]:
        i = memory.ids[name]
        if name not in weak and memory.near(x, i) <= 0.8:
            put("less effect", f"there would be {'fewer ' + more(memory, i) if counted(memory, i) else 'less ' + name}", (i,), max(share, minded(memory, x, i)), sure=share, near=max(0.0, memory.near(x, i)),
                minded=minded(memory, x, i))
    if solid:
        dear(memory, x, them, put)
    weary(memory, x, still, rng)
    idle(memory, x, deeds_of(memory, x), meant(memory, x), hangs(memory, x), still, rng)


def dear(memory: Memory, x: int, them: str, put: Callable[..., None]) -> None:
    """What takes its place, and what that costs then."""
    for k, (sure, i) in enumerate(needed.stand_ins(memory, x)):
        if i not in made_of_it(memory, x) and x not in memory.out("isa", i):
            put("stands in", f"people would use {more(memory, i)} as {them}", (i,), sure, works=sure, far=far(memory, i, (x,)))
            if k < 6:
                put("fortune", f"{more(memory, i)} would cost a fortune", (i,), sure, works=sure, near=max(0.0, memory.near(i, x)))


def weary(memory: Memory, x: int, put: Callable[..., None], rng: random.Random) -> None:
    """Who did it does something else, does it for people who pay or teaches them again."""
    deeds = deeds_of(memory, x)
    for sure, i in does_it(memory, x)[:14]:
        act = memory.texts[deeds[0]]
        if countable(memory, i) == "one":
            put("no longer", f"{more(memory, i)} would no longer {act}", (i,), sure, fit=sure)
        if i in cast(memory):
            put("does it for them", f"people would pay {many(memory.texts[i])} to {act} for them", (i,), 0.8 * sure, fit=sure)
            put("taught again", f"{many(memory.texts[i])} would teach people to {act} again", (i,), 0.4 * sure)
            for other in some(rng, [p for p in named("play") if act not in p.split(" ")], 2):
                put("they instead", f"{many(memory.texts[i])} would {other} instead of {doing(act)}", (i, *known(memory, other.split(" ")[-1:])), 0.7 * sure, fit=sure)


def spared(memory: Memory, x: int, text: str, put: Callable[..., None], rng: random.Random) -> None:
    """What follows when nobody needs it any more: nobody misses it, what was there for it stands idle, and who had none of it is well."""
    deeds, (them, _) = deeds_of(memory, x), called(memory, x, text)
    needed.freed(memory, x, deeds[0] if deeds else None, them, put, rng)
    for fit, act in acts(memory, x)[:4]:
        put("no more of it", f"nobody would {with_it(act, them)} any more", known(memory, act.split(" ")[:1]), fit, fit=fit)
    idle(memory, x, deeds, meant(memory, x), hangs(memory, x), put, rng)


def lost(memory: Memory, x: int, text: str, put: Callable[..., None], rng: random.Random) -> None:
    """What follows when there is no more of it."""
    hang, weak = hangs(memory, x), frozenset(named("weak"))
    rank = sorted(hang, key=lambda i: (-hang[i][0], i))

    trades, beasts = workers(memory), animals(memory)
    for name, share in list(memory.deeds("brings", memory.texts[x]).items())[:12]:
        i = memory.ids[name]
        if name in weak or memory.near(x, i) > 0.8:
            continue
        near, end = max(0.0, memory.near(x, i)), f"there would be no more {more(memory, i) if counted(memory, i) else name}"
        put("no effect", end, (i,), max(share, minded(memory, x, i)), sure=share, near=near, minded=minded(memory, x, i))
        for tie, who in livers(memory, i)[:3]:
            put("no effect, no work", f"{more(memory, who)} would have to look for other work, because {end}", (i, who), share * tie, sure=share, near=near, fit=tie)
    eased(memory, x, put, rng)
    made_, there, deeds = made_of_it(memory, x), meant(memory, x), deeds_of(memory, x)
    needed.missed(memory, x, deeds[0] if deeds else None, called(memory, x, text)[0], put, rng)
    lone = memory.texts[x] in named("lone")  # there is one of it for all
    them_, solid = called(memory, x, text)
    held = solid or memory.cat[x] == POSSESSION
    for place in named("abroad") if not lone else ():
        there_ = known(memory, place.split(" ")[-1:])
        if held:
            put("smuggled", f"smugglers would bring {them_} from {place}", there_, 0.3)
    last = f"the last {'bit of ' if countable(memory, x) == 'mass' else 'pair of ' if countable(memory, x) == 'many' else ''}{memory.texts[x]}"
    for sold in named("sold") if not solid and not lone and memory.cat[x] in FELT else ():
        put("sold", sold.format(them_), known(memory, sold.split(" ")[-1:]), 0.3)
    if not solid and not lone:
        put("hoarded", f"one could buy {them_} only on the black market", known(memory, ("market",)), 0.3)
    for beside in named("exhibits") if solid and not lone else ():
        put("exhibits", f"a museum would show {last} next to {beside}", known(memory, beside.split(" ")[-1:]), 0.3)
    for w in some(rng, known(memory, named("rich")), 4) if solid and not lone else ():
        put("auction", f"{one(memory, w)} would pay a fortune for {last}", (w,), 0.3, tie=tied(memory, w, x), far=far(memory, w, (x,)))
    for fit, act in acts(memory, x)[:8] if not lone else ():
        put("no more of it", f"nobody would {with_it(act, them_)} any more", known(memory, act.split(" ")[:1]), fit, fit=fit)
    if solid:
        dear(memory, x, them_, put)
    for where in named("sought") if solid and not lone else ():
        put("treasure", f"treasure hunters would look for {last} {where}", known(memory, where.split(" ")[-1:]), 0.3)
    for way, words in IF_GONE:
        if way != "dreamt of" or {"dream", "sleep"}.isdisjoint(memory.texts[i] for i in (x, *deeds)):
            put(way, words.format(them=them_), (), 0.3)
    if solid:
        for k, i in enumerate([i for i in lookalikes(memory, x) if memory.cat[i] in (FOOD, STUFF, NATURE, PLANT, ARTIFACT) and i not in made_][:12]):
            put("made anew", f"people would try to make {'a new ' + memory.texts[x] if lone else them_} out of {more(memory, i)}", (i,), 0.5 - 0.03 * k, look=memory.looks(x, i) or 0.0, far=far(memory, i, (x,)))
        for w in some(rng, cast(memory), 12) if not lone else ():
            put("guarded", f"{last} would be guarded by {one(memory, w)}", (w,), 0.25 + 0.3 * tied(memory, w, x), tie=tied(memory, w, x), far=far(memory, w, (x,)))
    for i in made_[:12]:
        put("not made", f"there would be no more {more(memory, i)}", (i,), 0.5, near=max(0.0, memory.near(x, i)))
        for stuff in some(rng, named("made_of"), 3):
            if (s := memory.ids.get(stuff)) is not None and s != x:
                put("made of another", f"{more(memory, i)} would have to be made of {stuff}", (i, s), 0.4, near=max(0.0, memory.near(x, i)), far=far(memory, i, (s,)))
    for act in (memory.texts[d] for d in deeds if memory.texts[d] in memory.deeds("alone", "")):
        for other in some(rng, [p for p in named("play") if act not in p.split(" ")], 6):
            put("instead", f"people would {other} instead of {doing(act)}", known(memory, [other.split(" ")[-1], act]), 0.4)
        put("taught again", f"robots would teach people to {act} again", (), 0.4)
    weary(memory, x, put, rng)
    for i in [i for i in rank if i in beasts and hang[i][1] > SMALL][:10]:
        sure, near = hang[i]
        put("die out", f"{many(memory.texts[i])} would die out", (i,), sure, sure=sure, near=near)
    idle(memory, x, deeds, there, hang, put, rng)
    for i in [i for i in rank if i not in memory.things and i not in trades and memory.noun[i] > 0.7 and memory.conc[i] > 0 and hang[i][1] < 0.8 and i not in cast(memory)
              and memory.texts[i] not in weak and not several(memory, i) and len(memory.out("pair", i)) < COMMON and memory.near(x, i) > FORGOTTEN][:24]:
        clues = {"sure": hang[i][0], "near": hang[i][1], "core": max(0.0, memory.near(x, i))}
        put("lost word", f'nobody would know what the word "{memory.texts[i]}" means', (i,), clues["sure"], **clues)
        put("lost word", f"children would ask what {an(memory.texts[i]) if counted(memory, i) else memory.texts[i]} was", (i,), 0.7 * clues["sure"], **clues)


def idle(memory: Memory, x: int, deeds: tuple[int, ...], there: dict[int, float], hang: dict[int, tuple[float, float]], put: Callable[..., None], rng: random.Random) -> None:
    """What becomes of the things, the persons and the places that were there for it."""
    trades, rank = workers(memory), sorted(hang, key=lambda i: (-hang[i][0], i))
    first = sorted((i for i in there if i in memory.things), key=lambda i: (-there[i], i))[:16]
    things = [i for i in first + [i for i in rank if i in memory.things and plain(memory, i) and i not in trades and i not in first and x not in memory.out("isa", i)][: 32 - len(first)] if memory.cat[i] != BODY]
    for k, i in enumerate(things):
        sure, near = max(there.get(i, 0.0), hang.get(i, (0.0, 0.0))[0]), max(0.0, memory.near(x, i))
        clues = {"sure": sure, "near": near, "meant": there.get(i, 0.0)}
        them = more(memory, i)
        for idea in uses.imagine(memory, i, IDEAL["uses"], enough=4) if k < SERVE else ():
            other = memory.ids[idea.thing]
            to = more(memory, other) if countable(memory, i) != "mass" else one(memory, other)
            put("serves", f"{them} would be used as {to}", (i, other), sure, works=uses.sure(memory, i, other), new=uses.worth(memory, i, other), **clues)
        for fit, act in acts(memory, i)[:8]:  # without soap nobody rinses out shampoo any more, but one still buys it
            verb = known(memory, act.split(" ")[:1])
            tie = max((1.0 if a == b else max(0.0, memory.near(a, b)) for a in (x, *deeds) for b in verb), default=0.0)
            if tie > TIED:
                put("no more", f"nobody would {with_it(act, them)} any more", (i, *verb), sure * fit * min(1.0, tie / 0.3), fit=fit, tie=tie, **clues)
    living = {i: w for side in (x, *deeds[:1]) for w, i in livers(memory, side)}
    for side in (x, *deeds[:1]):
        living |= {i: max(living.get(i, 0.0), min(1.0, w / 0.4)) for i, w in memory.into("act", side).items() if w >= 0.2 and memory.cat[i] == PERSON and i in trades}
    for i in dict.fromkeys([*sorted(living, key=lambda i: (-living[i], i))[:8], *[i for i in rank if i in trades][:8]]):
        sure, near = max(living.get(i, 0.0), hang.get(i, (0.0, 0.0))[0]), max(0.0, memory.near(x, i))
        put("out of work", f"{more(memory, i)} would have to look for other work", (i,), sure, sure=sure, near=near, lives=living.get(i, 0.0))
    places = sorted((i for i in there if memory.texts[i] in ROOMS), key=lambda i: (-there[i], i))
    for i in list(dict.fromkeys(places + [i for i in rank if memory.texts[i] in ROOMS]))[:12]:
        sure, near = max(there.get(i, 0.0), hang.get(i, (0.0, 0.0))[0]), max(0.0, memory.near(x, i))
        put("empty", f"the {many(memory.texts[i])} would be empty", (i,), sure, sure=sure, near=near, meant=there.get(i, 0.0))
        for k, other in enumerate(o for o in lookalikes(memory, i) if memory.texts[o] in ROOMS):
            if k < 5:
                put("new place", f"{many(memory.texts[i])} would be turned into {many(memory.texts[other])}", (i, other), sure * (1 - 0.1 * k), sure=sure, near=near,
                    meant=there.get(i, 0.0), far=far(memory, i, (other,)))


GONE = frozenset("no without nobody none longer lost lose gone stopped stop never vanished disappeared ran forgot forgotten".split())  # what is missing comes after it
CAN = frozenset("to could can cannot nobody never not longer".split())  # what one can do no more comes after it
VAGUE = frozenset("nobody none no-one more any sense ability need use result end world people everyone everybody society kind sort lack idea half how again anymore needed wanted used longer every each all whole suddenly humans we you they".split())
WITH = frozenset("tell see hear feel make take get find buy wear eat drink own keep play give know believe watch speak catch pay tie have".split())  # verbs that mean little without what comes after them
OWN = frozenset("a an the any their his her its our your my in".split())  # what may stand between a verb and what it is done to: "believe in ghosts"
THERE = frozenset("go goes going went visit visits visiting visited attend attends attending attended own owns owned buy buys bought wear wears wore".split())  # what one only does because the thing is there
ARTICLE = re.compile(r"^(?:the|a|an) ")


def topic(memory: Memory, text: str) -> int | None:
    """What is gone: the word itself, or in a sentence the first noun after "no", "lost" and the like, else the first one. What one can do no
    more goes by the noun of it: "to read" and "nobody could read" by "reading", but "tell lies" by "lie". A thing that has stopped doing what
    it does is gone itself: the wind that never blows. A word that is more often a verb, "sleep", is taken for a noun when there is no other.
    None where a sentence tells of no loss. "The ability to sing" is no sentence, and gone."""
    name = ARTICLE.sub("", " ".join(text.lower().split()))
    if (whole := memory.ids.get(name)) is not None:
        return whole
    words = tokens(suppose.said(text))
    if " " in name and suppose.LESS.isdisjoint(words) and words[:3] != ["the", "ability", "to"]:
        return None
    after = next((k for k, w in enumerate(words) if w in GONE), -1)
    if words[after] in ("stopped", "never") and after > 0 and words[after + 1:]:
        who = noun(memory, words[after - 1])
        if who is not None and words[after - 1] not in PERSONS | VAGUE | GRAMMAR and who not in animals(memory) and memory.noun[who] > 0.5:
            return who
    rest = words[after + 1:]
    if rest[:1] == ["be"] and words[after] in CAN and rest[1:] and (does := root(memory, rest[1])) is not None and memory.texts[does] != rest[1]:
        return memory.ids.get(doing(memory.texts[does]), does)  # "pencils could never be erased"
    for least, some_ in ((0.3, rest), (0.1, rest), (0.3, words)):
        for k, w in enumerate(some_):
            if w in GRAMMAR or w in VAGUE or w in THERE and any((there := noun(memory, v)) is not None and memory.noun[there] > 0.5 and v not in GRAMMAR | VAGUE for v in some_[k + 1:]):  # nobody went to school
                continue
            verb = root(memory, w)
            if verb is not None and (k and some_[k - 1] in CAN or not k and after >= 0 and words[after] in CAN | {"stopped"}) and (memory.noun[verb] < 0.7 or memory.texts[verb] != w):
                return deed(memory, verb, some_[k + 1:])
            i = noun(memory, w)
            if i is not None and memory.noun[i] > least:
                return head(memory, i, w, some_[k + 1:])
    return None


def head(memory: Memory, i: int, word: str, then: list[str]) -> int:
    """Of two nouns in a row the pair, or else the second: traffic lights, and money where paper money is gone."""
    second = noun(memory, then[0]) if then and then[0] not in GRAMMAR and then[0] not in VAGUE and word == memory.texts[i] else None
    if second is None:
        return i
    pair = memory.ids.get(f"{word} {memory.texts[second]}")
    return pair if pair is not None and pair in memory.things else second if min(memory.noun[i], memory.noun[second]) > HEAD else i


def deed(memory: Memory, verb: int, rest: list[str]) -> int | None:
    """The noun for what is done: "whistling", or what it is done to where the verb alone says little: "lie"."""
    act, gerund = memory.texts[verb], memory.ids.get(doing(memory.texts[verb]))
    to = next((w for w in rest if w not in OWN), None)
    what = noun(memory, to) if to and to not in GRAMMAR and to not in VAGUE else None
    if what is not None and (act in WITH or gerund is None):
        return what
    return gerund if gerund is not None and memory.noun[verb] < 0.7 else verb
