"""What if something were something else: "the sky were green", "apples were as big as houses", "people were birds", "it were always night".

What is so by nature tells what follows. A green sky is mistaken for a lawn by those who have to do with lawns, somebody tries to mow it, and
grass is nothing special any more. Who is a bird does what birds do, has what they have and lives where they live, and what is done
to birds is done to them. What is big is ridden, lived in and feared, what is small gets lost. Around that stand frames by hand (source: design) in the
tables `if_...` and `effects` of `stage.toml`: what follows from any change, and from a thing's being sweet, slippery or transparent.

`read` tells what a sentence supposes, or None: whatever it does not know stays with `suppose.py`.
"""

import random
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import so, stage, suppose
from brain.calc.creative.forms import an, done, many
from brain.calc.creative.memory import Memory
from brain.calc.creative.stage import (ARTIFACT, BUILT, FOOD, HARM, NAMES, STUFF, TIME, UNSEEN, acts, around, big, countable, counted, far, heads, known, lookalikes, more,
                                       named, noun, one, plain, some, tied, with_it, workers)
from brain.calc.creative.words import GRAMMAR, LANDS, PERSONS, UNSAID

IS = re.compile(r"\b(?:was|were|is|are|became|become|becomes|turned into|turned|had been|look(?:ed|s)?(?= (?:all |exactly )*(?:the same|alike|identical)))\b")
ENDS = re.compile(r"[,.?!;:]| and (?:then|what|how)\b")  # what comes after them is no part of what is supposed
VERY = suppose.JUST | frozenset("very so really completely totally quite truly actually much even far lot always forever today tomorrow".split())
TIMES = frozenset("twice half times times two three four five ten twenty hundred thousand million a an as much".split())  # "ten times as big"
BIG, SMALL, LONG, SHORT = (frozenset(named(k)) for k in ("big", "small", "long", "short"))
SAME, ALIVE, BRAVE = (frozenset(named(k)) for k in ("same", "animate", "surpassed"))
NOW = re.compile(r"^(?:it|the time|now) (?:were|was) (?:already |still |suddenly |now )?((?:the )?\w+)(?: now| right now| today)?\W*$")  # it were night
ALWAYS = re.compile(r"\b(?:always|forever|constantly|permanently|never ended|all the time|all year(?: round| long)?|all day(?: long)?|all night(?: long)?|the whole (?:year|day)|every (?:single )?(?:day|night|month)|all days|around the clock)\b")
OPPOSITE = dict(x.split(":") for x in named("opposite"))
FELT_AS = {"dark": "night", "light": "day", "bright": "day", "cold": "winter", "freezing": "winter", "hot": "summer", "warm": "summer", "sunny": "summer"}  # "it was always dark"
USUAL = {("day", "hour"): 24, ("week", "day"): 7, ("month", "day"): 30, ("year", "day"): 365, ("year", "month"): 12, ("year", "week"): 52, ("hour", "minute"): 60, ("minute", "second"): 60}
NUMBERS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(1, 20))) | dict(
    zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
METRES = {"meter": 1.0, "metre": 1.0, "foot": 0.3, "feet": 0.3, "inch": 0.025, "centimeter": 0.01, "centimetre": 0.01, "cm": 0.01, "millimeter": 0.001, "mm": 0.001, "kilometer": 1000.0, "km": 1000.0, "mile": 1600.0, "m": 1.0}
TALL = 1.7
SEEN = frozenset((5, 6, 10, 13, 17, 19, 21, 22, 25, 27))  # WordNet's fields of what can be seen or touched: animals, what people made, books and letters, food, the sky, weather, money, fire, shapes, stuffs
FOND = 0.35  # who has so much to do with a thing would take something else for it
SMALL_WORDS = frozenset("in on at with under over into through from to of by for about".split())  # an act with one of them is done near the thing, not to it
COLOURS, ONE_OF_THEM = frozenset(named("colours")), named("one_of_them")
CRUEL = HARM | frozenset((*named("ill"), *named("cruel")))
THEIR = r"\btheir\b"
SURE, KIN = 0.3, 0.75  # what is so has to be so by so much, and may be no nearer in meaning to what is changed
EFFECTS, LOST = (tuple((frozenset(e["of"].split()), tuple(tuple(f.split(": ", 1)) for f in map(str.strip, e["said"].split("; ")))) for e in NAMES[key].values()) for key in ("effects", "lost"))
NOT = re.compile(r"\b(?:was|were|is|are)(?: not| never| no longer|n['’]?t)\b|\b(?:stopped|stop|ceased) being\b")
PLACES = {where: name for name, at in NAMES["there"].items() for where in at["of"].split("; ")}
THERE = re.compile(rf"^(.+?) (?:was|were|is|are|lived|live|stood|stand|floated|hung|lay|lived all) (?:all |only )?({'|'.join(sorted(map(re.escape, PLACES), key=len, reverse=True))})$")
LIFE = re.compile(r"^(.+?) (?:(?:could |would )?(?:came|come|comes|coming) (?:to life|alive)|woke up)$")
TRADED = re.compile(r"^(.+?) and (.+?) (?:changed|swapped|switched|traded|exchanged|change|swap|switch|trade) (?:their )?(?:places|bodies|roles|lives|jobs|heads|souls)$")
ON_TREES = re.compile(r"^(.+?) (?:grew|grow|grows|hung|was growing|were growing) (?:on|from|in) (?:the )?trees$")
BACK = re.compile(r"^time (?:ran|went|flowed|moved|passed|flew|turned|was running|were running|could run|could go|could flow) (?:backwards?|back|in reverse|the other way(?: round| around)?)$")
TRUE = re.compile(r"^(.+?) (?:came|come|were|was|are|became|become|turned|would come|could come) (?:all )?(?:true|real|reality|a reality)$")
STORIES = frozenset("story tale legend myth fable fairytale book novel".split())  # what else is told as a fairy tale


def phrases(said: str) -> tuple[tuple[str, str], ...]:
    """What is written as "name: what is said; name: what is said"."""
    return tuple(tuple(" ".join(f.split()).split(": ", 1)) for f in said.split(";") if f.strip())


def frames(key: str) -> tuple[tuple[str, str], ...]:
    """A table of what follows: the name of each frame, what is said."""
    return phrases(NAMES[key])


@dataclass(frozen=True)
class Were:
    """What is supposed: how ("so", it is as it never was; "not", it is no longer as it always was; "alive", a thing feels and wants; "big", "small"; "over", it has more of something than
    another; "same", all are alike; "as", it is something or somebody else; "swap", two have changed places; "there", it is where it never is;
    "trees", it grows on trees; "true", it comes true; "always", a time that does not end; "longer", "shorter", a time; "back", time runs
    backwards), of whom or what (nobody in particular: people), and what: the quality, what it is now, what it is bigger than, the time."""

    how: str
    who: int | None
    what: int | None = None
    word: str = ""  # the quality in the words of the question
    mine: bool = False  # is it I, or you, of whom that is said?
    several: bool = False  # does the question speak of more than one of it?


def number(words: Iterable[str]) -> int | None:
    """"48", "forty eight", "a hundred"."""
    total, seen = 0, False
    for w in words:
        n = int(w) if w.isdigit() else NUMBERS.get(w)
        if w in ("hundred", "thousand"):
            total, seen = max(1, total) * (100 if w == "hundred" else 1000), True
        elif n is not None:
            total, seen = total + n, True
        elif seen:
            break
    return total if seen else None


def timed(memory: Memory, text: str) -> Were | None:
    """A time that does not end, or that is longer or shorter than it is."""
    words = suppose.parts(text)
    units = [(k, w.removesuffix("s")) for k, w in enumerate(words)]
    for (k, whole), (j, part) in ((a, b) for a in units for b in units if a[0] != b[0]):
        if (whole, part) in USUAL and whole in memory.ids and j and (n := number(words[max(0, j - 3): j])) is not None and n != USUAL[whole, part]:
            return Were("longer" if n > USUAL[whole, part] else "shorter", memory.ids[whole])
    if (m := IS.search(text)) or "lasted" in words:
        left, right = (text[: m.start()], text[m.end():]) if m else (text, "")
        time = next((i for w in reversed(suppose.parts(left)) if (i := noun(memory, w)) is not None and (memory.cat[i] == TIME or memory.texts[i] in OPPOSITE)), None)
        how = next(("longer" if w in LONG else "shorter" for w in suppose.parts(right) if w in LONG | SHORT), None)
        if time is not None and how and memory.texts[time] not in ("time", "moment"):
            return Were(how, time)
    if m := ALWAYS.search(text) or NOW.search(text):
        rest = suppose.parts(text[: m.start()] + " " + text[m.end():] if m.re is ALWAYS else m[1])
        time = next((i for w in reversed(rest) if (i := noun(memory, FELT_AS.get(w, w) if rest[0] == "it" else w)) is not None and memory.texts[i] in OPPOSITE), None)
        if time is not None:
            return Were("always", None, time)
    return None


def fine(memory: Memory, i: int) -> bool:
    """May something be said of it here? Of all that can be seen or touched and of beings, but of nobody who is what they are by birth, belief or land."""
    text = memory.texts[i]
    if text in UNSAID or text in LANDS or text in named("weapons") + named("drugs"):
        return False
    if i in cast(memory) or i in animals(memory) or text in named("everybody") or i in workers(memory) or plain(memory, i) or text in named("lone") + named("airy") or i in weather(memory):
        return True
    return memory.cat[i] in SEEN and memory.noun[i] > 0.6 and memory.conc[i] > 4.4 and memory.freq[i] > 1.8 and not text.endswith("ing") and text not in PERSONS


@lru_cache(maxsize=8)
def animals(memory: Memory) -> tuple[int, ...]:
    """Animals everybody can picture, also those whose names mean a person before they mean an animal: tiger, whale."""
    return tuple(dict.fromkeys((*stage.animals(memory), *known(memory, named("more_animals")))))


@lru_cache(maxsize=8)
def cast(memory: Memory) -> tuple[int, ...]:
    return tuple(dict.fromkeys((*stage.cast(memory), *known(memory, named("more_animals")))))


@lru_cache(maxsize=8)
def weather(memory: Memory) -> frozenset[int]:
    return frozenset(known(memory, named("weather")))


def read(memory: Memory, text: str) -> Were | None:
    """What a sentence supposes to be, or None where it supposes something else."""
    text = suppose.said(text)
    if (time := timed(memory, text)) is not None:
        return time
    text = " ".join(ENDS.split(text)[0].split())
    if (moved := elsewhere(memory, text)) is not None:
        return moved
    if m := NOT.search(text):
        return unlike(memory, text[: m.start()], text[m.end():])
    m = IS.search(text)
    if m is None or not suppose.LESS.isdisjoint(suppose.parts(text)):
        return None
    left, right = suppose.parts(text[: m.start()]), [w for w in suppose.parts(text[m.end():]) if w not in VERY]
    who = meant(memory, left)
    if not right or who is None and suppose.FOLK.isdisjoint(left) or who is not None and not fine(memory, who):
        return None
    mine = who is None and not {"i", "you"}.isdisjoint(left)
    several = who is not None and bool(left) and many(memory.texts[who]).split(" ")[-1] == left[-1] != memory.texts[who].split(" ")[-1]
    living = who is None or who in cast(memory) or memory.texts[who] in named("everybody")

    def other(words: list[str]) -> int | None:
        words = [w for w in words if w not in ("a", "an", "the", "that", "one", "are", "is", "my", "our", "your")]
        i = next((i for w in (" ".join(words), words[-1] if words else "") if w and (i := noun(memory, w)) is not None), None)
        return i if i is not None and i != who and memory.texts[i] not in UNSAID | LANDS else None

    if (long := next((METRES[u] for w in right for u in (w, w.removesuffix("s"), w.removesuffix("es")) if u in METRES), None)) and (n := number(right)) is not None:
        return Were("big" if n * long > TALL else "small", who, mine=mine, several=several)
    if right[:2] == ["the", "size"] and (y := other(right[3:])) is not None:
        grows = great(memory, y) if who is None else size_of(memory, y) > size_of(memory, who)
        return Were("big" if grows else "small", who, y, mine=mine, several=several)
    size = [w for w in right if w not in TIMES and w not in NUMBERS and not w.isdigit()]
    if right[0] == "as" and "as" in right[2:] and size and size[0] not in BIG | SMALL | LONG | SHORT:  # as light as a feather
        right = right[1: right.index("as", 2)]
        size = right
    if size and (size[0] in BIG | SMALL | LONG | SHORT or size[0] in BRAVE and len(size) > 1):
        at = next((k for k, w in enumerate(right) if w in ("than", "as") and k > right.index(size[0])), None)
        y = other(right[at + 1:]) if at is not None else None
        if size[0] in BRAVE:
            return Were("over", who, y, size[0], mine, several) if at is not None and right[at] == "than" and (y is not None or not suppose.FOLK.isdisjoint(right[at:])) else None
        if at is not None or len(size) == 1:
            up = size[0] in BIG | LONG
            return Were("big" if up != ("half" in right) else "small", who, y, mine=mine, several=several)
        return None
    word = " ".join(right)
    if not SAME.isdisjoint(right):
        return Were("same", who, mine=mine, several=several)
    if (y := other(right)) is not None and right[-1] not in GRAMMAR and len(right) < 4:
        thing = right[0] in ("a", "an", "the") or right[-1] != memory.texts[y].split(" ")[-1] or y in cast(memory) or memory.texts[y] in named("everybody")
        if thing:
            return Were("as", who, y, mine=mine, several=several) if fine(memory, y) else None
        if memory.cat[y] in (FOOD, STUFF) and memory.noun[y] > 0.7 and memory.conc[y] > 4 and who is not None:
            return Were("made", who, y, several=several)
    q = memory.find(word)
    if q is None or living and not (who in animals(memory) and (word in COLOURS or word in named("patterns"))) or memory.noun[q] >= 0.7 or word.endswith("ing") or word in GRAMMAR:
        return None  # of somebody it can be said what they would do if they could be so: `suppose.able`
    return Were("alive" if word in ALIVE else "so", who, q, word, several=several)


def meant(memory: Memory, words: list[str]) -> int | None:
    """What is spoken of before the verb, the last thing one can picture, or what these tables know: dreams, bears."""
    known_ = named("airy") + named("more_animals")
    here = next((i for w in reversed(words) if (i := noun(memory, w)) is not None and memory.texts[i] in known_), None)
    return next((i for i in reversed(heads(memory, " ".join(words))) if memory.texts[i] not in suppose.FOLK and memory.conc[i] > 4), here)


def unlike(memory: Memory, left: str, right: str) -> Were | None:
    """Something is no longer what it is by nature: sugar that is not sweet, a sky that is not blue."""
    by_nature = named("by_nature")
    who = next((i for w in reversed(suppose.parts(left)) for i in (memory.ids.get(w.removesuffix("s")),) if i is not None and memory.texts[i] in by_nature), None) or meant(memory, suppose.parts(left))
    word = " ".join(w for w in suppose.parts(right) if w not in VERY and w not in ("any", "more", "anymore"))
    q = memory.find(word)
    if who is None or q is None or not (fine(memory, who) or memory.texts[who] in by_nature) or who in cast(memory) and who not in animals(memory) or memory.texts[who] in named("everybody"):
        return None
    if memory.noun[q] >= 0.7 and word not in COLOURS or word.endswith("ing") or word in GRAMMAR:
        return None
    several = many(memory.texts[who]).split(" ")[-1] in suppose.parts(left)[-1:] and many(memory.texts[who]) != memory.texts[who]
    if word in BIG | SMALL | LONG | SHORT:
        return Were("small" if word in BIG | LONG else "big", who, several=several)
    return Were("not", who, q, word, several=several)


def elsewhere(memory: Memory, text: str) -> Were | None:
    """What is where it never is, changes places with another, grows on trees, comes to life or true, or runs backwards."""
    if BACK.match(text):
        return Were("back", memory.ids.get("time"))

    def told(words: str) -> tuple[bool, int | None, bool, bool]:
        """Is it understood; which thing it is (None: people), is it I, are there several of it?"""
        left = suppose.parts(words)
        i = next((i for i in reversed(heads(memory, " ".join(left))) if memory.texts[i] not in suppose.FOLK and memory.conc[i] > 2), None)
        if i is None:
            return not suppose.FOLK.isdisjoint(left), None, not {"i", "you"}.isdisjoint(left), False
        return fine(memory, i), i, False, bool(left) and many(memory.texts[i]).split(" ")[-1] == left[-1] != memory.texts[i].split(" ")[-1]

    if m := TRADED.match(text):
        (sure, x, mine, _), (known_, y, mine_too, _) = told(m[1]), told(m[2])
        if sure and known_ and x != y and not (x is None and y is None):
            return Were("swap", x, y, mine=mine or mine_too, several=True) if x is not None else Were("swap", y, x, mine=mine, several=True)
        return None
    if m := TRUE.match(text):
        name = next((n for w in reversed(suppose.parts(m[1])) for n in (w, *(memory.texts[i] for i in (noun(memory, w),) if i is not None)) if n in NAMES["real"] or n in STORIES), None)
        return Were("true", None, word="story" if name in STORIES else name) if name else None
    for pattern, how in ((LIFE, "alive"), (ON_TREES, "trees"), (THERE, "there")):
        if m := pattern.match(text):
            sure, x, mine, several = told(m[1])
            if not sure or x is None and how != "there" or x is not None and how != "trees" and (x in cast(memory) and memory.texts[x] not in named("lifeless") or memory.texts[x] in named("everybody")):
                return None
            return Were(how, x, memory.ids.get("alive") if how == "alive" else None, "alive" if how == "alive" else PLACES[m[2]] if how == "there" else "", mine, several)
    return None


def size_of(memory: Memory, i: int) -> tuple[int, float]:
    """Roughly: 0 like a mouse or smaller, 1 like a dog or a chair, 2 bigger than a person, 3 like a ship, and how much more often it is called big than small."""
    text = memory.texts[i]
    big_, small = (max((so.bearers(memory, q).get(i, 0.0) for q in known(memory, words)), default=0.0) for words in (("huge", "big", "large"), ("tiny", "small", "little")))
    return 3 if text in named("vast") else 2 if great(memory, i) else 0 if text in tiny() else 1, big_ - small


def tiny() -> tuple[str, ...]:
    """What is no bigger than a mouse."""
    return (*named("tiny"), *named("little"), *named("small_ones"))


def great(memory: Memory, i: int) -> bool:
    """Is it bigger than a person?"""
    text = memory.texts[i]
    return text in named("vast") + named("giant") or text not in tiny() and (big(memory, i) or text.split(" ")[-1] in BUILT)


class Said:
    """How what is changed is spoken of: the sky, snow, stones, people, I."""

    def __init__(self, memory: Memory, new: Were):
        x = new.who
        self.lone = x is not None and memory.texts[x] in named("lone")
        self.mass = x is not None and countable(memory, x) == "mass" and not new.several
        self.folk = x is None
        self.they = "I" if new.mine else "people" if x is None else f"the {memory.texts[x]}" if self.lone else many(memory.texts[x]) if new.several else more(memory, x)
        self.them = "me" if new.mine else self.they
        self.their = "my" if new.mine else "its" if self.lone or self.mass else "their"
        self.are, self.were = ("am", "was") if new.mine else ("is", "was") if self.lone or self.mass else ("are", "were")
        self.one = "me" if new.mine else "a person" if x is None else self.they if self.lone or self.mass else an(memory.texts[x]) if new.several else one(memory, x)
        self.name = "" if x is None else memory.texts[x]
        self.fields = {"they": self.they, "them": self.them, "their": self.their, "are": self.are, "were": self.were, "one": self.one, "name": self.name, "q": new.word}


def follows(memory: Memory, new: Were, put: Callable[..., None], rng: random.Random) -> None:
    x, say = new.who, Said(memory, new)

    def from_table(key: str, strong: float = 0.35, **fields: str) -> None:
        for way, words in frames(key):
            put(way, words.format(**say.fields | fields), (), strong)

    if new.how == "made":
        suppose.made_of(memory, suppose.New("made", x, new.what), put, rng)
    elif new.how in ("so", "alive"):
        from_table("if_so")
        if not (say.lone or say.mass):
            from_table("if_so_counted")
        (alive if new.how == "alive" else is_so)(memory, new, say, put, rng)
    elif new.how == "not":
        from_table("if_not_so")
        if not (say.lone or say.mass or memory.cat[x] == TIME):
            from_table("if_not_so_counted")
        no_longer(memory, new, say, put)
    elif new.how in ("big", "small"):
        kind = "folk" if say.folk else "living" if x in cast(memory) or memory.texts[x] in named("everybody") else "thing"
        from_table(f"if_{new.how}_{kind}")
        (grown if new.how == "big" else shrunk)(memory, new, say, kind, put, rng)
    elif new.how == "over":
        them = "people" if new.what is None else more(memory, new.what)
        from_table("if_over", others=them)
    elif new.how == "same":
        from_table("if_same" if say.folk else "if_same_thing")
        if not say.folk and not great(memory, x):
            from_table("if_same_small")
    elif new.how == "as":
        turned(memory, new, say, put, rng)
    elif new.how == "swap":
        person = next(iter(known(memory, named("grown_ups"))), None)
        for x, y in ((new.who, new.what), (new.what, new.who)):
            if (other := y if y is not None else person) is not None:
                follows(memory, Were("as", x, other, mine=new.mine and x is None, several=x is not None), put, rng)
    elif new.how == "there":
        placed(memory, new, say, put, rng)
    elif new.how == "true":
        for way, words in phrases(NAMES["real"][new.word]):
            put(way, words, (), 0.35)
    elif new.how in ("trees", "back"):
        from_table("if_on_trees" if new.how == "trees" else "if_backwards")
        if new.how == "back":
            undone(memory, put, rng)
    elif new.how == "always":
        endless(memory, new.what, put, rng)
    else:
        name = memory.texts[x]
        for way, words in frames(f"if_{new.how}_{name}" if f"if_{new.how}_{name}" in NAMES else f"if_{new.how}"):
            put(way, words.format(time=name, times=many(name)), (), 0.35)


def is_so(memory: Memory, new: Were, say: Said, put: Callable[..., None], rng: random.Random) -> None:
    """What is so by nature tells who comes, what is tried on it and what it is taken for."""
    x, q = new.who, new.what
    sure = {i: s for i, s in so.bearers(memory, q).items() if i != x and s > SURE and plain(memory, i) and memory.near(x, i) < KIN}
    alike = lambda g: say.lone or (countable(memory, g) == "mass") == say.mass  # one eats snow for sugar, not for peaches
    like, mine = sorted(sure, key=lambda i: (-sure[i] * min(1.0, memory.freq[i] / 3), i))[:20], {a for _, a in acts(memory, x)}
    for g in like:
        them, clues = more(memory, g), {"sure": sure[g]}
        fond = sorted(((t, w) for w in cast(memory) if (t := tied(memory, w, g)) > FOND), key=lambda f: (-f[0], f[1]))[:3]
        for t, w in fond if alike(g) else ():
            put("mistaken", f"{more(memory, w)} would mistake {say.them} for {one(memory, g) if say.lone else them}", (w, g), sure[g] * t, tie=t, far=far(memory, w, (x,)), **clues)
        for fit, act in [a for a in acts(memory, g) if a[1] not in mine and SMALL_WORDS.isdisjoint(a[1].split(" ")[1:])][:4]:
            put("tried on it", f"people would try to {with_it(act, say.them)}", (g, *known(memory, act.split(" ")[:1])), sure[g] * fit, fit=fit, far=far(memory, g, (x,)), **clues)
        if g in memory.things and not say.lone and alike(g):
            put("does as well", f"people would use {say.them} instead of {them}", (g,), 0.8 * sure[g], far=far(memory, g, (x,)), **clues)
        put("nothing special", f"{them} would no longer be anything special", (g,), 0.6 * sure[g], **clues)
    for i in [i for i in sorted(around(memory, x), key=lambda i: (-around(memory, x)[i], i)) if counted(memory, i)][:10] if say.lone and new.word in COLOURS else ():
        put("not seen", f"nobody could see {new.word} {more(memory, i)} any more", (i,), around(memory, x)[i], sure=around(memory, x)[i])
    for near, i in kin(memory, x):
        put("too", f"{'the ' + memory.texts[i] if memory.texts[i] in named('lone') else more(memory, i)} would want to be {new.word}, too", (i,), near, near=near)
    for w in [*some(rng, known(memory, named("spells")), 4), *some(rng, cast(memory), 6)]:
        doing = f"{'painting' if new.word in COLOURS else 'making'} {say.them} {new.word}"
        put("blamed for it", f"{one(memory, w)} would be blamed for {doing}", (w,), 0.25 + 0.3 * tied(memory, w, x), tie=tied(memory, w, x), far=far(memory, w, (x,)))
    for of, said in EFFECTS:
        for way, words in said if new.word in of else ():
            put(way, words.format(**say.fields), known(memory, [w for w in suppose.parts(words) if w not in GRAMMAR][:1]), 0.5)


def no_longer(memory: Memory, new: Were, say: Said, put: Callable[..., None]) -> None:
    """Who came for it stays away, what was done with it is over, and what else is so takes its place."""
    x, q = new.who, new.what
    same = {i: s for i, s in so.bearers(memory, q).items() if i != x and s > SURE and i in memory.things and plain(memory, i) and (countable(memory, i) == "mass") == say.mass and memory.near(x, i) > SURE}
    for g in sorted(same, key=lambda i: (-same[i] * memory.near(x, i), i))[:4] if not say.lone and x not in animals(memory) and memory.cat[x] != TIME else ():
        near = memory.near(x, g)
        put("instead", f"people would use {more(memory, g)} instead of {say.them}", (g,), same[g] * near ** 0.5, near=near, sure=same[g])
    for g in sorted(same, key=lambda i: (-same[i] * memory.near(x, i), i))[:2] if not say.lone and x not in animals(memory) and memory.cat[x] != TIME else ():
        put("worth more", f"{more(memory, g)} would cost a fortune", (g,), 0.7 * same[g] * memory.near(x, g) ** 0.5, near=memory.near(x, g), sure=same[g])
    for t, w in sorted(((t, w) for w in cast(memory) if (t := tied(memory, w, x)) > FOND and memory.near(x, w) < KIN), key=lambda f: (-f[0], f[1]))[:8] if x not in animals(memory) else ():
        put("lose interest", f"{more(memory, w)} would lose interest in {say.them}", (w,), t, tie=t)
    for fit, act in [a for a in acts(memory, x) if SMALL_WORDS.isdisjoint(a[1].split(" ")[1:])][:5] if memory.cat[x] == FOOD else ():
        put("no longer done", f"nobody would {with_it(act, say.them)} any more", known(memory, act.split(" ")[:1]), fit, fit=fit)
    for of, said in LOST:
        for way, words in said if new.word in of else ():
            put(way, words.format(**say.fields), known(memory, [w for w in suppose.parts(words) if w not in GRAMMAR][:1]), 0.5)


def alive(memory: Memory, new: Were, say: Said, put: Callable[..., None], rng: random.Random) -> None:
    """A thing that feels and wants does as persons do, and does not like what is done with it."""
    x = new.who
    for way, words in frames("if_alive"):
        put(way, words.format(**say.fields), (), 0.35)
    for wish in named("wishes"):
        put("asks for", f"{say.they} would ask for {wish}", known(memory, wish.split(" ")[-1:]), 0.3)
    for fit, act in acts(memory, x)[:10]:
        verb = known(memory, act.split(" ")[:1])
        them = "it" if say.lone or say.mass else "them"
        if " " not in act:
            put("refuse to be", f"{say.they} would refuse to be {done(act)}", verb, fit, fit=fit)
            put("ask first", f"people would have to ask {say.them} before they {with_it(act, them)}", verb, 0.7 * fit, fit=fit)
        for w in [i for n in memory.deeds("doer", act.split(" ")[0]) if (i := memory.ids.get(n)) is not None and i in cast(memory)][:3]:
            put("run away", f"{say.they} would run away from {more(memory, w)}", (w,), 0.6 * fit, tie=tied(memory, w, x))
    for near, i in kin(memory, x):
        them = "the " + memory.texts[i] if memory.texts[i] in named("lone") else more(memory, i)
        put("marry", f"{say.they} would fall in love with {them}", (i,), near, near=near)
        put("quarrel", f"{say.they} would quarrel with {them}", (i,), near, near=near)
    suppose.trade(memory, x, 8, lambda i, near: put("new trade", f"{say.they} would find work as {more(memory, i)}", (i,), near, near=near) if not (say.lone or say.mass) else None)


def placed(memory: Memory, new: Were, say: Said, put: Callable[..., None], rng: random.Random) -> None:
    """Who lives there comes to look, who has to do with it needs another way to it and other clothes, and what is in it does as things do there."""
    x, at = new.who, NAMES["there"][new.word]
    beasts = known(memory, at["beasts"].replace("_", "-").split(" ")) or ()
    for way, words in phrases(at["folk" if x is None else "said"]):
        put(way, words.format(**say.fields), (), 0.35 if x is None else 0.5)
    wear, ride = at["wear"].split("; "), at["ride"]
    if x is None:
        for w in beasts:
            put("as pets", f"{say.they} would keep {more(memory, w)} as pets", (w,), 0.4, far=far(memory, w, ()))
            put("neighbors", f"{more(memory, w)} would move in next door", (w,), 0.4, far=far(memory, w, ()))
        for busy in some(rng, workers(memory), 6):
            put("travels by", f"{more(memory, busy)} would come by {ride}", (busy, *known(memory, (ride,))), 0.35, far=far(memory, busy, ()))
        for clothes in wear:
            put("dressed", f"{say.they} would wear {clothes} to weddings", known(memory, (clothes.split(" ")[-1].removesuffix("s"),)), 0.4)
        return
    theirs = sorted(((t, w) for w in {*workers(memory), *known(memory, named("everybody"))} if w not in cast(memory) and memory.texts[w] not in ("human", "person") and (t := tied(memory, w, x)) > 0.4), key=lambda k: (-k[0], k[1]))[:5]
    for w in beasts:
        put("look in", f"{more(memory, w)} would look in through the windows", (w,), 0.4, far=far(memory, w, (x,))) if great(memory, x) else None
        for t, i in [k for k in theirs if k[1] in workers(memory) and memory.texts[k[1]] != "student"][:3]:
            put("new trade", f"{one(memory, w)} would find work as {one(memory, i)}", (w, i), 0.6 * t, tie=t, far=far(memory, w, (x,)))
    for t, i in theirs:
        put("travels by", f"{more(memory, i)} would come by {ride}", (i, *known(memory, (ride,))), t, tie=t)
        for clothes in wear:
            put("dressed", f"{more(memory, i)} would have to wear {clothes}", (i,), 0.9 * t, tie=t)
    inside = memory.deeds("in", memory.texts[x])
    for name in [n for n in sorted(inside, key=lambda n: (-inside[n], n)) if (i := memory.ids.get(n)) is not None and i in memory.things and plain(memory, i) and i not in workers(memory) and memory.near(i, x) > 0.25][:8]:
        i = memory.ids[name]
        for words in at["things"].split("; "):
            put("what is in it", words.format(things=more(memory, i)), (i,), min(1.0, inside[name] / 6), tie=min(1.0, inside[name] / 6))


def undone(memory: Memory, put: Callable[..., None], rng: random.Random) -> None:
    """What was made of something is that again."""
    for pair in some(rng, named("made_from"), 14):
        parts = known(memory, pair.split(":"))
        if len(parts) == 2:
            thing, stuff = parts
            put("back to what it was", f"{more(memory, thing)} would turn back into {more(memory, stuff)}", parts, 0.7, sure=0.7, far=far(memory, thing, known(memory, ("time",))))


def kin(memory: Memory, x: int) -> list[tuple[float, int]]:
    """Things of its kind, the nearest first: beside the sky the moon and the sea."""
    if memory.texts[x] in named("lone"):
        return sorted(((max(0.0, memory.near(x, i)), i) for i in known(memory, named("lone_kin")) if i != x), key=lambda k: (-k[0], k[1]))[:6]
    return [(near, i) for near, i in suppose.siblings(memory, x, 16) if memory.freq[i] > 2.3 and " " not in memory.texts[i]][:10]


def grown(memory: Memory, new: Were, say: Said, kind: str, put: Callable[..., None], rng: random.Random) -> None:
    x, y = new.who, new.what
    if kind == "folk":
        for small in some(rng, [i for i in known(memory, named("vast") + named("giant")) if i != y], 8):
            put("stepped over", f"{say.they} would step over {more(memory, small)}", (small,), 0.35, far=far(memory, small, ()))
        for w in some(rng, [i for i in animals(memory) if memory.texts[i] not in named("tiny")], 8):
            put("as pets", f"{say.they} would keep {more(memory, w)} in {say.their} {rng.choice(('pockets', 'jars', 'drawers'))}".replace("in my jars", "in jars"), (w,), 0.3)
        return
    for fit, act in acts(memory, x)[:8]:
        verb = known(memory, act.split(" ")[:1])
        put("needs a ladder", f"one would need {rng.choice(('a ladder', 'a crane', 'a helicopter'))} to {with_it(act, say.one)}", verb, fit, fit=fit)
        for w in some(rng, known(memory, named("mighty_folk")), 2) if kind == "thing" else ():
            put("only the mighty", f"only {more(memory, w)} could {with_it(act, say.them)}", (w, *verb), 0.7 * fit, fit=fit)
    if kind == "living":
        for verb in ("chase", "catch", "hunt", "scare", "eat", "swallow"):
            for name, w in memory.deeds("doer", verb).items():
                i = memory.ids.get(name)
                if i in cast(memory) and i != x and memory.deeds("taker", verb).get(memory.texts[x], 0.0) > 0 and (t := tied(memory, i, x)) > 0.4:
                    put("afraid", f"{more(memory, i)} would be afraid of {say.them}", (i,), t, tie=t)
                    put("the other way", f"{say.they} would {verb if verb != 'scare' else 'chase'} {more(memory, i)}", (i,), 0.8 * t, tie=t)
        for place in homes(memory, x)[:6]:
            put("home too small", f"{say.they} would no longer fit into {more(memory, place)}", (place,), 0.5, near=max(0.0, memory.near(x, place)))
        for w in some(rng, [i for i in known(memory, named("mighty")) if i != x], 5):
            put("afraid", f"{more(memory, w)} would be afraid of {say.them}", (w,), 0.35, tie=tied(memory, w, x))
    else:
        for k, i in enumerate([i for i in lookalikes(memory, x) if great(memory, i)][:8]):
            put("does as big", f"{say.they} would be used as {more(memory, i)}", (i,), 0.6 - 0.05 * k, look=memory.looks(x, i) or 0.0, far=far(memory, i, (x,)))
        for i in some(rng, known(memory, named("giant") + ("car", "truck", "tent")), 5):
            put("flattens", f"a falling {say.name} would flatten {one(memory, i)}", (i,), 0.35, far=far(memory, i, (x,)))
        for place in homes(memory, x)[:6]:
            put("home too small", f"{say.they} would no longer fit into {more(memory, place)}", (place,), 0.5, near=max(0.0, memory.near(x, place)))
        if memory.cat[x] == FOOD:
            for way, words in frames("if_big_food"):
                put(way, words.format(**say.fields), (), 0.5)
    if kind == "living":
        beast = y if y is not None and (y in cast(memory) or memory.texts[y] in named("everybody")) else None  # bigger than dogs, but as big as a house
        for way, words in frames("if_bigger"):
            put(way, words.format(**say.fields, others="people" if beast is None else more(memory, beast)), (beast,) if beast is not None else (), 0.3 if beast is None else 0.5)


def shrunk(memory: Memory, new: Were, say: Said, kind: str, put: Callable[..., None], rng: random.Random) -> None:
    x = new.who
    if kind == "folk":
        for pair in named("doll"):
            small, thing = pair.split(":")
            put("uses as", f"{say.they} would use {small} as {thing}", known(memory, (small.split(" ")[-1],)), 0.4)
        for w in some(rng, [i for i in animals(memory) if not great(memory, i)], 10):
            put("rides", f"{say.they} would ride on {more(memory, w)}", (w,), 0.35, far=far(memory, w, known(memory, ("horse",))))
            put("afraid", f"{say.they} would be afraid of {more(memory, w)}", (w,), 0.3)
        for hide in some(rng, named("hideouts"), 6):
            put("lives in", f"{say.they} would live in {many(hide)}", known(memory, (hide,)), 0.35)
        return
    for fit, act in [a for a in acts(memory, x) if kind == "thing" or a[1].split(" ")[0] not in CRUEL | {"eat", "swallow", "hunt"}][:8]:
        verb = known(memory, act.split(" ")[:1])
        put("magnifying glass", f"one would need a magnifying glass to {with_it(act, say.them)}", verb, fit, fit=fit)
        for w in some(rng, known(memory, named("little")), 2) if kind == "thing" else ():
            put("small enough", f"{more(memory, w)} would {with_it(act, say.them)}", (w, *verb), 0.8 * fit, fit=fit, tie=tied(memory, w, x), far=far(memory, w, (x,)))
    for hide in some(rng, named("hideouts"), 7):
        i = known(memory, (hide,))
        put("found in", f"people would find {say.them} in {many(hide)}", i, 0.35, far=far(memory, i[0], (x,)) if i else 0.0)
    for w in some(rng, [i for i in animals(memory) if i != x and memory.texts[i] in ("cat", "bird", "crow", "chicken", "pigeon", "duck", "goose", "frog", "owl", "seagull", "goat")], 5):
        put("by mistake", f"{more(memory, w)} would swallow {say.them} by mistake", (w,), 0.35, tie=tied(memory, w, x))
    if kind == "thing":
        for k, i in enumerate([i for i in lookalikes(memory, x) if not great(memory, i) and memory.cat[i] == ARTIFACT][:8]):
            put("does as small", f"{say.they} would be used as {more(memory, i)}", (i,), 0.5 - 0.04 * k, look=memory.looks(x, i) or 0.0, far=far(memory, i, (x,)))


@lru_cache(maxsize=8)
def within(memory: Memory) -> dict[str, dict[str, float]]:
    """In what each thing or animal is told to be, with how much more often than by chance."""
    out: dict[str, dict[str, float]] = {}
    for place, thing, w in memory.db.execute("select a, b, w from deed where kind = 'in'"):
        out.setdefault(thing, {})[place] = w
    return out


def homes(memory: Memory, y: int) -> list[int]:
    """Where it lives or is kept: birds in cages and nests, apples in baskets."""
    there = within(memory).get(memory.texts[y], {})
    return [i for name in sorted(there, key=lambda n: (-there[n], n)) if (i := memory.ids.get(name)) is not None and name in named("homes")]


def habits(memory: Memory, y: int) -> list[tuple[float, str, tuple[int, ...]]]:
    """What it is known to do, the surest first: "lay eggs", "flap their wings", "perch on branches"."""
    out: dict[str, tuple[float, tuple[int, ...]]] = {}
    name = memory.texts[y]
    body, alone = named("body"), memory.deeds("alone", "")
    if name in NAMES["habits"]:
        out = {act: (0.9, known(memory, [w for w in act.split(" ") if w not in GRAMMAR])) for act in NAMES["habits"][name].split("; ")}

    def seen(verb: str) -> int | None:
        i = memory.ids.get(verb)
        return i if i is not None and memory.conc[i] >= 3.0 and memory.freq[i] > 0.9 and memory.noun[i] < 0.75 and verb not in HARM and verb not in UNSEEN and verb not in named("no_habit") else None

    for act, w in memory.deeds("deed", name).items():
        verb, *small, what = act.split(" ")
        i, k = seen(verb), memory.ids.get(what)
        if i is None or k is None or w < 1.5 or memory.noun[k] < 0.6 or max(memory.near(y, k), memory.near(i, k), memory.near(y, i)) < 0.3 or what in UNSAID | LANDS or what in named("no_habit"):
            continue
        thing = f"their {many(what) if countable(memory, k) == 'one' else what}" if what in body else what if countable(memory, k) != "one" else many(what)
        out.setdefault(" ".join([verb, *small, thing]), (min(1.0, w / 4) * min(1.0, 0.4 + max(0.0, memory.near(y, i)) + max(0.0, memory.near(y, k))), (i, k)))
    for act, w in memory.deeds("does", name).items():
        i = seen(act) if " " not in act else None
        if i is not None and act in alone and w > 1.5 and memory.near(y, i) > 0.2:
            out.setdefault(act, (min(1.0, w / 5) * min(1.0, 0.4 + 1.2 * memory.near(y, i)), (i,)))
    return sorted(((s, act, parts) for act, (s, parts) in out.items()), key=lambda h: (-h[0], h[1]))


@lru_cache(maxsize=8)
def suffered(memory: Memory) -> dict[str, list[tuple[float, int, str]]]:
    """What is told to be done to each thing or animal, and by whom: the cat chases the mouse, birds perch in trees."""
    out: dict[str, list[tuple[float, int, str]]] = {}
    who = {memory.texts[i]: i for i in (*cast(memory), *workers(memory))}
    for name, act, w in memory.db.execute("select a, b, w from deed where kind = 'deed'"):
        verb, _, to = act.rpartition(" ")
        if name in who and verb and w >= 1.2 and verb.split(" ")[0] not in CRUEL and verb.split(" ")[0] not in UNSEEN:
            out.setdefault(to, []).append((min(1.0, w / 4), who[name], verb))
    for to, said in NAMES["done_to"].items():
        for name, _, verb in (x.partition(" ") for x in said.split("; ")):
            if (i := memory.ids.get(name.replace("_", " "))) is not None:
                out.setdefault(to, []).append((0.8, i, verb))
    return out


def turned(memory: Memory, new: Were, say: Said, put: Callable[..., None], rng: random.Random) -> None:
    """Who is a bird does what birds do, has what they have and lives where they live, and what is done to birds is done to them."""
    x, y = new.who, new.what
    name, them = memory.texts[y], more(memory, y)
    person = name in named("everybody") or y in workers(memory)
    living = person or y in cast(memory)
    away = lambda i: far(memory, i, (x,)) if x is not None and i is not None else 0.65  # people have to do with everything
    fields = {"others": them, "other": one(memory, y) if new.mine else them, "some": say.they if new.mine or say.lone or say.mass else f"some {say.they}"}
    for way, words in frames("if_turned" if living else "if_turned_thing"):
        put(way, words.format(**say.fields | fields), (y,), 0.35)
    everybody = name in named("grown_ups")
    does = [] if everybody else [(s, act, parts) for s, act, parts in habits(memory, y)[:16]]
    for sure, act, parts in does:
        put("does as they do", f"{say.they} would {re.sub(THEIR, say.their, act)}", parts, sure, fit=sure, far=away(next(iter(parts), None)))
        if living:
            put("taught by them", f"{them} would teach {say.them} to {re.sub(THEIR, say.their, act)}", (y, *parts), 0.7 * sure, fit=sure)
    for act in some(rng, named("human"), 14) if everybody or person and x is not None else ():
        parts = known(memory, [act.split(" ")[-1]])
        put("does as people do", f"{say.they} would {re.sub(THEIR, say.their, act)}", parts, 0.45, far=0.8 if x is not None else 0.4)
        put("taught by them", f"{them} would teach {say.them} to {re.sub(THEIR, say.their, act)}", (y, *parts), 0.3, far=0.8 if x is not None else 0.4)
    for act in some(rng, named("chores_left"), 5) if person and x is None and not new.mine else ():
        put("nobody left", f"nobody would be left to {act}", known(memory, [act.split(" ")[-1]]), 0.4)
    owned = {memory.texts[p]: p for p in {**memory.out("part", y), **memory.out("prop", y)}}
    for part, cares in NAMES["care"].items() if not everybody else ():
        p = next((owned[s] for s in (part, many(part)) if s in owned), None)
        if p is not None and not (part == "bark" and y in cast(memory)):  # a dog's bark is no tree's
            whole = part if part in ONE_OF_THEM or new.mine and part in ("beak", "tail", "crown", "trunk", "mane") else many(part)
            for care in cares.split("; "):
                put("takes care", f"{say.they} would {care} {say.their} {whole}", (p,), 0.5, far=away(p))
    for place in homes(memory, y)[:4]:
        put("lives in", f"{say.they} would live in {one(memory, place) if new.mine else more(memory, place)}", (place,), 0.55, near=max(0.0, memory.near(y, place)), far=away(place))
    for w, who, verb in sorted(suffered(memory).get(name, []), key=lambda s: (-s[0], s[1], s[2]))[:14] if not everybody else ():
        if who not in (x, y) and (x is not None and x not in cast(memory) or "in" not in verb.split(" ")):  # birds perch on people who are trees, but not in them
            put("done to them", f"{more(memory, who)} would {with_it(verb, say.them)}", (who, *known(memory, [verb.split(' ')[0]])), w, fit=w, tie=tied(memory, who, y), far=away(who))
    for fit, act in acts(memory, y)[:8] if x is not None and not everybody else ():
        verb = act.split(" ")[0]
        if verb not in CRUEL and SMALL_WORDS.isdisjoint(act.split(" ")[1:]):
            put("done to them", f"people would {with_it(act, say.them)}", known(memory, [verb]), 0.7 * fit, fit=fit)


def endless(memory: Memory, time: int, put: Callable[..., None], rng: random.Random) -> None:
    """A time that never ends: what belongs to it is dear, who is busy then wants a day off, and its opposite is told of like a tale."""
    name = memory.texts[time]
    title = lambda word: word.capitalize() if word in named("feasts") else word
    other = title(OPPOSITE[name])
    kind = "if_always_day" if name in named("hours") else "if_always_season" if name in named("seasons") else "if_always_feast"
    for key in ("if_always", kind):
        for way, words in frames(key):
            put(way, words.format(time=title(name), other=other), (), 0.35)
    busy = sorted(((t, w) for w in cast(memory) if (t := tied(memory, w, time)) > 0.34 and memory.near(w, time) > 0.2), key=lambda b: (-b[0], b[1]))[:8]
    for t, w in busy:
        put("day off", f"{more(memory, w)} would ask for a day off", (w,), t, tie=t)
        put("never at rest", f"{more(memory, w)} would never go to bed", (w,), 0.7 * t, tie=t)
    back = memory.find(other)
    if back is not None:
        for t, w in sorted(((t, w) for w in cast(memory) if (t := tied(memory, w, back)) > 0.35 and tied(memory, w, time) < t), key=lambda b: (-b[0], b[1]))[:8]:
            put("sleeps through", f"{more(memory, w)} would sleep all year", (w,), 0.7 * t, tie=t)
            put("moves abroad", f"{more(memory, w)} would move to where there is still {other}", (w,), 0.6 * t, tie=t)
