"""What a sentence is peopled and furnished with: who may turn up in it, what is there, how a thing is named.

The lists by hand stand in `stage.toml` (source: design). Who does what to what comes from web text (`Memory.deeds`), what goes
with what from the norms and ConceptNet.
"""

import random
import re
import tomllib
from collections.abc import Iterator, Sequence
from functools import lru_cache

from brain.calc.creative.forms import ONE, VERB, an, did, does, doing, many
from brain.calc.creative.hangul import romanized
from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR, LISTS, PERSONS, UNSAID, singulars, tokens

ANIMAL, ARTIFACT, BODY, FEELING, FOOD, GROUP, PLACE, NATURE, WEATHER, PLANT, POSSESSION, STUFF, TIME = 5, 6, 8, 12, 13, 14, 15, 17, 19, 20, 21, 27, 28  # WordNet's fields of nouns
SOLID = {ARTIFACT, BODY, FOOD, PLACE, NATURE, PLANT}
ACT, UTTERED, HAPPENING, UNSEEABLE = 4, 10, 11, {7, 9, 12, 19, 26}  # what one does, what one says, events; qualities, thoughts, feelings, what happens in nature, states
NAMES = tomllib.loads((LISTS / "stage.toml").read_text(encoding="utf-8"))


def named(key: str) -> tuple[str, ...]:
    """The words of one list, "_" standing for a space, or its phrases where they are set apart by ";"."""
    text = NAMES[key]
    return tuple(" ".join(x.split()) for x in text.split(";")) if ";" in text else tuple(w.replace("_", " ") for w in text.split())


STUFFS, TWINS, COUNTED, SINGLE = (frozenset(named(k)) for k in ("stuffs", "twins", "counted", "single"))
NO_ANIMALS, NO_PROPS, NO_TRADES, UNSEEN, BUSY = (frozenset(named(k)) for k in ("no_animals", "no_props", "no_trades", "unseen", "busy"))
HARM = frozenset((*named("harm"), *named("unfit")))  # what nobody does in an answer
BUILT = frozenset(named("buildings"))
CALLED = {name: romanized(name) for name in named("korean_names")} | dict(pair.split("=") for pair in named("foreign_names"))  # first names in Latin letters
OWN = {"i": "my", "we": "our", "they": "their", "he": "his", "she": "her", "you": "your", "my": "my", "our": "our", "their": "their", "his": "his", "her": "her"}
PIECES = frozenset(("glass", "light", "iron"))  # stuffs that are one thing in a longer name: a wine glass, a traffic light
THE = frozenset("a an the this that these those some every each".split()) | {*OWN.values(), "its"}  # what follows is a noun, or leads to one
NOWHERE = frozenset("middle end beginning start top bottom side front back way day time first last part kind sort lot moment".split())  # and says nothing of what is there
NEAR_BY = 0.45  # as near in meaning as what is surely there
OUT = frozenset("up down out off away over behind".split())  # small words that stand behind the thing: "switch it off"


@lru_cache(maxsize=65536)
def several(memory: Memory, thing: int) -> bool:
    """Is the word itself more than one of something, as "trunks" and "teeth" are?"""
    last = memory.texts[thing].split(" ")[-1]
    if last in TWINS or last in STUFFS or last.endswith("ss"):
        return False
    return last in ONE or last.endswith("s") and any(memory.noun[memory.ids[s]] > 0.2 for s in singulars(last) if s in memory.ids)


def some(rng: random.Random, of: Sequence, n: int) -> list:
    """So many of them by chance, or all where there are no more."""
    return rng.sample(of, min(n, len(of)))


def known(memory: Memory, words) -> tuple[int, ...]:
    return tuple(dict.fromkeys(i for w in words if (i := memory.ids.get(w)) is not None))


@lru_cache(maxsize=8)
def tales(memory: Memory) -> tuple[int, ...]:
    """Beings of tales and persons one knows by their trade."""
    return known(memory, named("beings") + named("trades"))


@lru_cache(maxsize=8)
def animals(memory: Memory) -> tuple[int, ...]:
    """Animals everybody can picture."""
    return tuple(i for i, cat in memory.cat.items() if cat == ANIMAL and memory.noun[i] > 0.7 and memory.freq[i] > 1.8 and memory.conc[i] > 4.4
                 and " " not in memory.texts[i] and memory.texts[i] not in UNSAID | PERSONS | NO_ANIMALS and not several(memory, i))


@lru_cache(maxsize=8)
def cast(memory: Memory) -> tuple[int, ...]:
    """Everybody who may turn up."""
    return tuple(dict.fromkeys(tales(memory) + animals(memory)))


@lru_cache(maxsize=8)
def workers(memory: Memory) -> tuple[int, ...]:
    """Persons one is by trade: "she works as a …"."""
    return tuple(i for w in memory.deeds("job", "") if (i := memory.ids.get(w)) and memory.freq[i] > 1.5 and memory.conc[i] > 3.4 and w not in UNSAID | PERSONS | NO_TRADES)


def countable(memory: Memory, thing: int) -> str:
    """"one", or "mass" where it takes no article, or "many" where one of it is said like more. What one cannot see takes none where texts
    never tell of more than one of it: envy, but a secret."""
    text = memory.texts[thing]
    *before, last = text.split(" ")
    if last in TWINS or several(memory, thing):
        return "many"
    if (last in STUFFS and not (before and last in PIECES) or text in STUFFS) and memory.cat[thing] != ANIMAL:  # chicken is eaten, but a chicken walks about
        return "mass"
    vague = memory.cat[thing] in UNSEEABLE or memory.cat[thing] == ACT and last.endswith("ing")
    return "mass" if vague and memory.conc[thing] <= 4.4 and text not in memory.deeds("several", "") and text not in COUNTED else "one"


def one(memory: Memory, thing: int) -> str:
    text = memory.texts[thing]
    return an(text) if countable(memory, thing) == "one" else text


def more(memory: Memory, thing: int) -> str:
    text = memory.texts[thing]
    return many(text) if countable(memory, thing) == "one" else text


def big(memory: Memory, thing: int) -> bool:
    """Is there one of it where one is?"""
    last = memory.texts[thing].split(" ")[-1]
    return memory.cat[thing] == PLACE or last in SINGLE or last in BUILT


@lru_cache(maxsize=65536)
def numerous(memory: Memory, thing: int) -> bool:
    """Is there mostly more than one of it?"""
    return countable(memory, thing) == "one" and memory.deeds("several", "").get(memory.texts[thing], 0.0) > 0.45


def counted(memory: Memory, thing: int) -> bool:
    """Does one count it? Of what is hardly ever told of as more than one only what one can see: a rainbow, but not warmth. A name of two
    words of which nothing is known goes by the last."""
    text, told = memory.texts[thing], memory.deeds("several", "")
    return countable(memory, thing) == "one" and (told.get(text, told.get(text.split(" ")[-1], 0.0)) >= 0.1 or memory.conc[thing] > 4.4)


def ours(memory: Memory, thing: int, own: str) -> str:
    """The thing as belonging to who is told of: "the fridge", "my shoes", "our tent"."""
    text = memory.texts[thing]
    return f"the {text}" if big(memory, thing) else f"{own} {many(text) if numerous(memory, thing) else text}"


def plain(memory: Memory, thing: int) -> bool:
    """A thing one can see or touch, by a word that is mostly a noun and that everybody knows."""
    text = memory.texts[thing]
    return (memory.cat[thing] in SOLID and memory.noun[thing] > 0.6 and memory.conc[thing] > 4.2 and memory.freq[thing] > 1.8
            and text not in UNSAID and text not in PERSONS and text not in NO_PROPS and not text.endswith("ing") and not several(memory, thing))


@lru_cache(maxsize=8)
def props(memory: Memory) -> tuple[int, ...]:
    """The plain things among those something can be turned into."""
    return tuple(i for i in memory.things if plain(memory, i))


def verbs(word: str) -> Iterator[str]:
    """What it may be a form of, the likeliest first, and last the word itself. "Riding" is of "ride", for of "rid" it would be "ridding"."""
    if word in VERB:
        yield VERB[word]
    found: list[str] = []
    for end, put in (("ying", "ie"), ("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        stem = word.removesuffix(end)
        if stem != word and (put == "ie" or len(stem) > (1 if put else 2) or stem in ("go", "do")):
            found += (stem + put,) if put else (stem, stem + "e", stem[:-1] if stem[-1] == stem[-2] else stem)
        elif end in ("ed", "ing") and len(stem) == 2 and stem[-1] != "e" and set(stem) & set("aeiouy"):  # "aged" and "died", but not "seed" and "shed"
            found.append(stem + "e")
    yield from sorted(dict.fromkeys(found), key=lambda verb: (word not in (does(verb), did(verb), doing(verb)), verb in VERB))  # nor is "ranged" of "rang"
    yield word


def root(memory: Memory, word: str) -> int | None:
    """The verb of a form of it: "raining" is of "rain", "cries" of "cry", "grown" of "grow". "Breathing" could be of "breath" or of "breathe",
    and one of them is no verb."""
    of = next((memory.ids[v] for v in verbs(word) if v in memory.ids), None)
    longer = memory.ids.get(memory.texts[of] + "e") if of is not None and memory.texts[of] != word and memory.noun[of] > 0.9 else None
    return longer if longer is not None and memory.noun[longer] < 0.5 and word in (did(memory.texts[longer]), doing(memory.texts[longer])) else of


def noun(memory: Memory, word: str) -> int | None:
    """The word as a noun, more than one of it as one. What is said like more than one goes by itself where the memory can picture it:
    glasses do, shoes are told of as a shoe."""
    if word in ONE and ONE[word] in memory.ids:
        return memory.ids[ONE[word]]
    i = memory.find(word)
    if word.endswith("s") and not word.endswith("ss") and word not in STUFFS and not (word in TWINS and i is not None and memory.conc[i]):
        one = [memory.ids[s] for s in singulars(word) if s in memory.ids]
        return next((s for s in one if memory.noun[s] > 0.4), i if i is not None and (memory.noun[i] or memory.conc[i]) else next(iter(one), i))
    return i


def heads(memory: Memory, text: str) -> tuple[int, ...]:
    """The things a text is about, names of two words as one. After "the" a word is a noun if it can be one, "the train stopped", unless one
    follows: "the blue car". A form of a verb is none by itself: "he fed the cows", "stealing bicycles", but "he went fishing"."""
    words, out, k = tokens(text), [], 0
    while k < len(words):
        pair = memory.ids.get(" ".join(words[k:k + 2])) if k + 1 < len(words) else None
        if pair is not None and pair in memory.things:
            out.append(pair)
            k += 2
            continue
        word, then, i = words[k], words[k + 1] if k + 1 < len(words) and words[k + 1] not in GRAMMAR else "", noun(memory, words[k])
        after, follows = k > 0 and words[k - 1] in THE, noun(memory, then) if then else None
        does = not after and (word in VERB or word.endswith("ing") and then and root(memory, word) != i)
        least = 0.25 if after and (follows is None or memory.noun[follows] < 0.5) else 0.5 if i is not None and memory.texts[i] == word else 0.3
        if i is not None and word not in GRAMMAR and word not in NOWHERE and not does and (word in TWINS or memory.noun[i] > least) and memory.conc[i] > 3:
            out.append(i)
        k += 1
    return tuple(dict.fromkeys(out))


@lru_cache(maxsize=4096)
def around(memory: Memory, thing: int) -> dict[int, float]:
    """What is there where the thing is, 0 to 1. What a word makes one think of is there the surer the nearer it is in meaning: with a train a
    station, not a gown."""
    out: dict[int, float] = {}
    for text, w in memory.deeds("in", memory.texts[thing]).items():
        if (i := memory.ids.get(text)) is not None:
            out[i] = min(1.0, w / 6) * 0.9
    for kind, full in (("rel", 8.0), ("assoc", 0.2), ("part", 1.0)):
        for field in (memory.into(kind, thing), memory.out(kind, thing)):
            for i, w in field.items():
                out[i] = max(out.get(i, 0.0), min(1.0, w / full))
    return {i: s for i, w in out.items() if i != thing and plain(memory, i) and memory.cat[i] != ANIMAL and memory.reminders.get(i, 0.0) > 0.1
            and (s := w * min(1.0, max(0.0, memory.near(thing, i)) / NEAR_BY)) > 0}


@lru_cache(maxsize=16384)
def acts(memory: Memory, thing: int) -> tuple[tuple[float, str], ...]:
    """What one could see somebody do with the thing, with how much it is done with it and not with others, 0 to 1. Everyday doings, and
    others only where texts tell of none."""
    out = []
    for act, w in memory.deeds("done", memory.texts[thing]).items():
        verb = act.split(" ")[0]
        i = memory.ids.get(verb)
        if i is not None and UNSEEN.isdisjoint((verb, act)) and verb not in HARM and memory.conc[i] >= 3.0 and memory.freq[i] > 1.4 and memory.noun[i] < 0.8 or verb in BUSY and act not in UNSEEN:
            out.append((min(1.0, w / 5), act))
    return tuple(x for x in out if x[1].split(" ")[0] in BUSY) or tuple(out)


def with_it(act: str, thing: str) -> str:
    """The act done with what is named: "huddle under" an umbrella, "switch off" the lamp, "switch" it "off", "put {} to sleep"."""
    if "{}" in act:
        return act.format(thing)
    verb, _, small = act.partition(" ")
    apart = small in OUT or act.endswith(("switch on", "switching on"))  # but one sits on it
    return f"{verb} {thing} {small}" if apart and thing in ("it", "them") else f"{act} {thing}"


@lru_cache(maxsize=65536)
def tied(memory: Memory, who: int, thing: int) -> float:
    """How much a being has to do with a thing, 0 to 1."""
    known = max((min(1.0, max(memory.out(kind, who).get(thing, 0.0), memory.into(kind, who).get(thing, 0.0)) / full)
                 for kind, full in (("assoc", 0.1), ("rel", 3.0), ("part", 1.0), ("act", 0.3))), default=0.0)
    told = min(1.0, memory.deeds("with", memory.texts[who]).get(memory.texts[thing], 0.0) / 4)
    return max(known, told, min(1.0, max(0.0, memory.near(who, thing) - 0.25) / 0.35))


def far(memory: Memory, i: int, others) -> float:
    """How little it has to do with any of the others, 0 to 1."""
    return 1.0 - max((max(0.0, memory.near(i, o)) for o in others), default=0.0)


@lru_cache(maxsize=4096)
def livers(memory: Memory, thing: int) -> tuple[tuple[float, int], ...]:
    """Who lives on it: persons one is by trade who come to mind with it, or do it, the surest first."""
    trades, out = frozenset(workers(memory)), {}
    for field in (memory.out("assoc", thing), memory.into("assoc", thing)):
        for i, w in field.items():
            out[i] = max(out.get(i, 0.0), min(1.0, w / 0.1))
    for name, w in memory.deeds("doer", memory.texts[thing]).items():
        if (i := memory.ids.get(name)) is not None:
            out[i] = max(out.get(i, 0.0), min(1.0, w / 6))
    got = ((w * min(1.0, max(0.0, memory.near(i, thing)) / 0.4), i) for i, w in out.items() if i in trades)
    return tuple(sorted((x for x in got if x[0] > 0.2), key=lambda x: (-x[0], x[1])))


@lru_cache(maxsize=2048)
def lookalikes(memory: Memory, thing: int) -> tuple[int, ...]:
    """What looks like it and means something quite different, the likest first."""
    if memory.look(thing) is None:
        return ()
    got = []
    for i in props(memory) + animals(memory):
        if i != thing and memory.conc[i] > 4.4 and memory.freq[i] > 2 and memory.reminders.get(i, 0.0) > 0.3 and (like := memory.looks(thing, i)) is not None:
            near = max(0.0, memory.near(thing, i))
            if near <= 0.38:
                got.append((like - 0.5 * near, i))
    return tuple(i for _, i in sorted(got, key=lambda g: (-g[0], g[1]))[:40])


def shape(text: str) -> str:
    """What is missing at the end of a beginning: a "verb" after "we", a "that" clause after "to tell me", else a "clause"."""
    words = tokens(text)
    if words and words[-1] in ("we", "i", "they", "he", "she", "it", "you"):
        return "verb"
    return "that" if words and (words[-1] == "that" or "tell" in words[-3:] or words[-1] in ("said", "says", "say")) else "clause"


def owner(text: str) -> str:
    """Whose the things are that the beginning tells of. Of somebody known by name nothing says what else to call them than "they"."""
    return next((OWN[w] for w in reversed(tokens(text)) if w in OWN), "their" if any(w in CALLED.values() for w in re.findall(r"[A-Z][a-z]+", text)) else "the")


def kin(text: str) -> str:
    """Whose the things are that somebody tells of: "my sister called to tell me"."""
    return next((OWN[who] for w in tokens(text) for who in ("she", "he") if w in named(who)), "their")


def clean(text: str) -> str:
    """One space between words."""
    return re.sub(r"\s+", " ", text).strip()
