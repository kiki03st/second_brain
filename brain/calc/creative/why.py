"""Why something odd is so: "The river has turned red" … "a dragon has painted it".

Frames by hand (source: design) for what people write who are asked for a creative reason. Somebody did it, who one would not have
thought of; the thing is really something else for which it is nothing odd; it does so of its own accord, by a feeling, because it has
caught or swallowed something or for somebody's sake; it has just done what makes people do so, or has run out of what it takes; somebody needs it as something; there is a spell on it or it has lost a bet; those
who live there are paid for it or have been taught by a frog. Whoever is liked was one of them in an earlier life. And where one asks
what something is for, it is a trap for mermaids or part of a giant map. What brings about a change of that kind
(`brain/data/creative/stage.toml`), who could do so, what else is like that, what it is mistaken for, what an animal eats and what goes
with a feeling comes from memory. What would explain anything, as that a wizard was practicing, comes to mind a few times only.
"""

import random
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from functools import lru_cache

from brain.calc.creative import custom, misfit, needed, uses
from brain.calc.creative.forms import did, does, doing, done
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.so import bearers
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BODY, FOOD, NAMES, NATURE, NOWHERE, PLANT, STUFF, THE, TWINS, animals, around, big, cast, countable, far, known, lookalikes, more, named, noun, one,
                                       plain, root, some, tied, verbs, with_it)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

NEVER = frozenset("never no not without nobody nothing cannot cant dont doesnt didnt wont isnt arent refuse refuses refused".split())
ENDED = frozenset("stop stops stopped".split())
SEEN = re.compile(r"^.*\b(?:you|we|one) (?:[a-z]+ ){0,12}(?:see|notice|find|hear|spot|discover|observe|realize|learn|smell)\b(?: out)?(?: that)? ")
PASSED = re.compile(r"^.*?\byou (?:[a-z]+ ){0,8}?(?:meet|visit|(?:drive|walk|come|fly|run|sail|pass) (?:past|across|by|through|into)|pass) ")
ASKED = re.compile(r"^(?:what|why|how|which|who|can|could|do|give|list|think|come up)\b")
UNDONE = re.compile(r"\b(?:never|cannot|cant|(?:do|does|did|will|can|could) not|dont|doesnt|didnt|wont|no longer|refuses? to|refused to|stopped|stops?|nobody(?: ever)?)\b(.*)")
NOT_ONE = re.compile(r"\bno [a-z]+(?: (?:is|are|was|were|ever|has|have))? (.*)")
AUX = frozenset("be is are was were do does did have has had will would can could may to ever always all just really even also often seem seems keep keeps start starts started begin begins "
                "sometimes usually regularly frequently rarely mostly constantly".split())
MADE_SO = re.compile(r"\b((?:has|have|had) an? (?:[a-z-]+ ){1,3}?)([a-z]+ed) ")  # "the town has a museum dedicated to socks": nobody dedicates anything now
THEN = re.compile(r"\b(?:but|because|while|although|and|so|which|who|when|whenever)\b|[,;.!?]")  # and something else begins
OF_IT = THE | {"their", "his", "her", "its"}  # and a thing is named next
LONG, WHOLE = 7, 14  # what is done is told in so many words at most, else one says "do so", and so many words are looked at
ODDLY = re.compile(r"^(?:it(?:s| is| was)|theres|there is) (?:[a-z]+ )?(?:odd|strange|weird|peculiar|common|unusual|curious|funny|interesting|surprising|remarkable|amazing|bizarre|rare|normal|puzzling|mysterious)"
                   r" (?:that|how|when|to (?:see|find|notice|observe|meet|hear|spot|watch|discover)) ")  # and what is odd comes after it
ODD_FOR = re.compile(r"^(?:it(?:s| is| was)) (?:[a-z]+ )?[a-z]+ for ((?:[a-z]+ ){1,3}?)to ")  # "it is common for people to feel cold"
CAUGHT = re.compile(r"\b(is|are|was|were|has been|have been|been) (?:often |sometimes )?(?:seen|found|observed|spotted|caught|noticed|discovered|reported|heard) (?=[a-z]+ing\b)")  # "was seen riding"
MADE_TO = re.compile(r"\b(?:is|are|was|were) (?:instructed|expected|required|asked|told|forced|supposed) to ")  # and so they do
AT_ONE = re.compile(r" at \d[\d:.]*(?: ?[ap]m\b)?")  # the hour, which is no thing
NONE_OF = re.compile(r"\b(allows?|sells?|serves?|fits?|accepts?|takes?) no (?=[a-z])")  # a rule of that place: the thing is not what keeps away
LOT_OF = re.compile(r"\b(a|an|the|one|every|each) (?:pair|set|bunch|group|couple|bag|bottle|packet) of (?=[a-z])")  # a pair of socks is about socks
CALLED = {"coworker": "colleague", "coworkers": "colleagues", "smartphone": "phone", "smartphones": "phones", "folks": "people", "individuals": "people", "someone": "somebody",
          "nonstop": "all day", "non-stop": "all day"}  # what the memory knows by another name
WHERE = re.compile(r"\b(?:where|(?:in|on|at|of|from|for|with) which|that has|with)\b (?=(?:all|every|each|no|nobody|everybody|everyone|the|one|some|many)\b)(.*)")  # what is odd there comes after it
WHOSE = re.compile(r"\b(?:(?:the|a|an|your|my|our|their|his|her|one) (?:[a-z]+ )?)?(?!it|he|she|that|there|what|who|let)[a-z]+['’]s (?=[a-z])")
NAMED = re.compile(r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)days?\b|\b(?:january|february|april|june|july|august|september|october|november|december|christmas|easter|halloween)\b")
PEOPLE_ = frozenset(("somebody", "someone"))  # one says "they" of them
ALL = frozenset("nobody everybody everyone anybody people villagers".split())  # those who live there, whoever they are
DULL = frozenset("run go come get take make do turn keep look stand give put leave have become stay".split())  # that somebody does it says next to nothing
PEOPLED = frozenset(("town", "village", "class"))  # these do what the people in them do
OF_DEEDS = frozenset(("loud", "moved", "stopped"))  # changes that are deeds
SOAKED = frozenset(("coloured", "smelly", "hot", "cold", "bright", "loud", "wet"))  # changes that what is inside brings about
EMPTY = frozenset("one two see seem outside night day evening morning time look way every each all some many never always".split())
LIKING = re.compile(r"\b(like|love|adore|prefer|admire|trust)(?:s|d|ed)? (?!to\b|it\b|[a-z]+ing\b)(.*)")
LIKED, LIKED_THING, MEANT_FOR = (tuple(tuple(f.split(": ", 1)) for f in named(key)) for key in ("liked", "liked_thing", "meant_for"))  # the name of the frame, what is said
PURPOSE = re.compile(r"\bpurpose\b|\bwhat\b[^.!?]*\bfor\b[ ?]*$")  # one asks what it is for
SERVING = frozenset(("needs", "somebody", "really somebody", "plan", "signal", "practice", "test", "trick"))  # of what lies behind anything odd this tells what it is for
BEHIND = tuple(tuple(f.split(": ", 1)) for f in named("behind"))
WHATEVER = ("spell", "reward", "hypnotized", "potion", *(way for way, _ in BEHIND))  # this would explain whatever is odd
ANY = 4  # so many of those come to mind: what explains everything explains little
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
    deed: str  # what is done, or never done, in the words that tell it: "meet at the well at midnight"
    several: bool
    person: bool
    liked: str = ""  # whom or what the living like: "the gardener"
    alive: bool = True  # and whether that lives
    many_liked: bool = False  # several things: "the old boxes"
    unable: bool = False  # they cannot do it, which is not to say that they stay away from it

    @property
    def not_done(self) -> bool:
        return self.ended or self.never

    @property
    def about(self) -> tuple[int, ...]:
        return self.things + self.living + self.happens

    @property
    def so(self) -> str:
        """What is done, where it is not too long to be said again."""
        return self.deed if len(self.deed.split()) <= LONG else "do so"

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


def matter(text: str) -> str:
    """What is odd, without who sees it and what is asked about it: "You notice that dogs sing. Why?" is about dogs that sing."""
    text = WHOSE.sub("the ", text.lower().strip()).replace("'", "").replace("’", "")
    text = re.sub(r"[a-z]+(?:-stop)?", lambda m: CALLED.get(m[0], m[0]), text)
    kept = [s for s in re.split(r"(?<=[.!?]) +", text) if not ASKED.match(s)] or [text]
    kept = [SEEN.sub("", s) if SEEN.match(s) else PASSED.sub("", s) for s in (ODD_FOR.sub(r"\1", ODDLY.sub("", s)) for s in kept)]
    kept = [re.sub(r"^(?:many|some) (?=[a-z]+ing\b)", "people ", s) for s in kept]
    return LOT_OF.sub(lambda m: "the ", NONE_OF.sub(r"\1 ", MADE_TO.sub("", CAUGHT.sub(r"\1 ", AT_ONE.sub("", " ".join(kept))))))


def told_deed(memory: Memory, text: str, x: int, living: bool) -> tuple[int, str] | None:
    """What the living do, or what is never done or has ended: the verb and all of its words. A verb comes after a noun or an adverb: what comes
    after an article or a preposition is none, "at the wave"."""
    def of(rest: list[str]) -> tuple[int, str] | None:
        verb = None if rest[0] in GRAMMAR else root(memory, rest[0])
        if verb is None or memory.noun[verb] >= 0.7 and memory.texts[verb] not in memory.deeds("alone", "") and not does_so(memory, rest[0], (rest + [""])[1]):
            return None
        said = [memory.texts[verb], *rest[1:WHOLE]]
        for w in ("where", "between"):  # what comes then is another matter, or half of a pair
            said = said[:said.index(w, 2)] if w in said[2:] else said
        while len(said) > 1 and said[-1] in ("every", "each", "a", "an", "the", "at", "all") + (("in", "on", "near", "behind", "under", "of", "with") if len(rest) > WHOLE else ()):  # what was cut off
            said.pop()
        return verb, NAMED.sub(lambda m: m[0].capitalize(), " ".join(said))

    if m := UNDONE.search(text) or NOT_ONE.search(text):
        rest = tokens(THEN.split(m[1])[0])
        if rest[:1] and rest[0] in ("around", "about", "nearby", "else", "inside", "home"):  # "with no one around to see it" nothing is left undone
            return None
        if rest and rest[0] in ("in", "on", "at", "from", "of", "around", "near"):  # "nobody in the town washes the dishes"
            rest = next((rest[k:] for k in range(2, len(rest)) if rest[k - 1] not in GRAMMAR and rest[k] not in GRAMMAR and (v := root(memory, rest[k])) is not None and memory.noun[v] < 0.6
                         and (memory.texts[v] != rest[k] or memory.deeds("doer", rest[k]))), rest)
        while rest and rest[0] in AUX:
            rest = rest[1:]
        return of([w for w in rest if w not in ("anymore", "again")] if rest[-2:] != ["any", "more"] else rest[:-2]) if rest and rest != ["any", "more"] else None
    if not living:
        return None
    words = [w for part in THEN.split(text)[:1] for w in tokens(part)]
    start = next((k for k, w in enumerate(words) if w in ALL or noun(memory, w) == x), None)
    for k in range(start + 1, len(words)) if start is not None else ():
        w, before, then = words[k], words[k - 1], (words[k + 1:] + [""])[0]
        if w in GRAMMAR or w in AUX and not (memory.texts.get(root(memory, w)) in misfit.PUTS and then in OF_IT) or before in GRAMMAR - AUX or (verb := root(memory, w)) is None:
            continue  # "keeps singing", but "keeps the money in the oven"
        does_ = memory.texts[verb]
        if does_so(memory, w, then) or w != does_ and does_ in misfit.PUTS or (does_ in memory.deeds("alone", "") or memory.deeds("doer", does_) or w != does_ and memory.noun[verb] < 0.3) and memory.noun[verb] < 0.9 and (w != does_ or memory.noun[verb] < 0.7) and does_ not in ("near", "old", "new"):
            return of(words[k:])
    return None


def tells_what_kind(memory: Memory, word: str, then: str) -> bool:
    """Does the word only tell what kind of thing the next is: a giant bell, a church tower? But "the dog barks"."""
    i, head, verb = noun(memory, word), None if then in GRAMMAR else noun(memory, then), root(memory, then)
    does_ = verb is not None and memory.noun[verb] < 0.9 and (memory.texts[verb] in memory.deeds("alone", "") or memory.deeds("doer", memory.texts[verb]))
    return i is not None and word == memory.texts[i] and memory.noun[i] > 0.45 and head is not None and memory.noun[head] > 0.55 and memory.conc[head] > 3.3 and not does_


def does_so(memory: Memory, word: str, then: str) -> bool:
    """Is the word a verb because of what comes after it: the man waters a stone, the teacher irons the newspaper?"""
    i = root(memory, word)
    return word.endswith("s") and then in OF_IT and i is not None and memory.texts[i] != word


def split(memory: Memory, text: str) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
    """The things it is about, the living in it, and what happens."""
    things, living, happens, words = [], [], [], tokens(text)
    words = [w for w, then, last in zip(words, words[1:] + ["the"], words[2:] + ["", ""]) if does_so(memory, then, last) or not tells_what_kind(memory, w, then)]
    for k, word in enumerate(words):
        if word in ALL and (i := memory.ids.get("person")) is not None:
            living.append(i)
        if word in GRAMMAR or word in EMPTY or word in ALL or word in NOWHERE:
            continue
        i, verb = noun(memory, word), root(memory, word)
        if k > 0 and words[k - 1] not in GRAMMAR and verb is not None and does_so(memory, word, words[k + 1] if k + 1 < len(words) else ""):
            happens.append(verb)
            continue
        named_ = k > 0 and words[k - 1] in THE and i is not None and (memory.noun[i] > 0.25 or word != memory.texts[i]) and (k + 1 == len(words) or words[k + 1] in GRAMMAR or root(memory, words[k + 1]) is not None)
        if word.endswith("ing") and verb is not None and memory.texts[verb] != word and memory.noun[verb] < 0.7:
            happens.append(verb)
        elif i is not None and (memory.noun[i] > 0.55 or word in TWINS or named_) and memory.conc[i] > 3.3:
            (living if memory.cat[i] in (ANIMAL, PERSON) or not PERSONS.isdisjoint((word, memory.texts[i])) or memory.texts[i] in PEOPLED else things).append(i)
        elif verb is not None and memory.noun[verb] < 0.7:
            happens.append(verb)
    return tuple(dict.fromkeys(things)), tuple(dict.fromkeys(living)), tuple(dict.fromkeys(happens))


def changes(text: str) -> tuple[str, ...]:
    """The kinds of change the text tells of. Oranges are no colour."""
    exact = set(tokens(text))
    words = {form for w in exact for form in verbs(w)}
    return tuple(name for name, change in NAMES["changes"].items() if (exact if name == "coloured" else words) & set(change["signs"].split()))


def odd(memory: Memory, text: str) -> Odd | None:
    text = MADE_SO.sub(lambda m: m[1] if (v := root(memory, m[2])) is not None and memory.texts[v] != m[2] else m[0], matter(text))
    things, living, happens = split(memory, text)
    kinds, said = changes(text), tokens(text)
    holes = set(NAMES["changes"]["hole"]["signs"].split())
    x = next((i for i in things if memory.texts[i] in holes), None) if "hole" in kinds else None
    there = WHERE.search(text) or NOT_ONE.search(text)
    about = tokens(there[0]) if there else said  # "a forest where no bird sings" is about birds
    if x is None:  # who lives there, or what is named first
        x = memory.ids.get("person") if not ALL.isdisjoint(about) else next((i for w in about + said if (i := noun(memory, w)) in things + living), None)
    if x is None:
        return None
    if x not in living and all(memory.texts[i] in PEOPLED for i in living):  # the clocks of a town are no people
        things, living = things + living, ()
    signs = known(memory, [w for w in said if w in {s for k in kinds for s in NAMES["changes"][k]["signs"].split()}])
    name = memory.texts[x]
    flock = name in named("flocks") and not re.search(rf"\b(?:a|an|one|every|each|this|that) (?:[a-z]+ )?{name}\b", text)  # the sheep are many
    several = flock or x == memory.ids.get("person") or name in PEOPLE_ or any(w != name and w == more(memory, x) for w in said) or countable(memory, x) == "many"
    verbs_ = [i for i in happens if memory.noun[i] < 0.5]  # who runs without shoes runs, but a forest without birds has none
    denied = tokens(re.sub(r"\b(?:with(?:out| no)(?: any)?|but not)\b", "", text)) if verbs_ else said
    never, ended = not NEVER.isdisjoint(denied) or "no longer" in text, not ENDED.isdisjoint(denied) and not re.search(r"\bno stops?\b", text)
    person = memory.cat[x] == PERSON or name in PERSONS
    verb, deed = told_deed(memory, text, x, bool(living)) or (None, "")
    if verb is not None:
        happens = (verb, *(i for i in happens if i != verb))
        things = tuple(i for i in things if i == x or not any(noun(memory, w) == i and root(memory, w) == verb for w in said))
        kinds = tuple(k for k in kinds if k in OF_DEEDS)  # who paints the house red has not turned red
    whom, alive, many_liked = liked(memory, text) if living and not never and not ended else ("", True, False)
    return Odd(x, things, living, happens, kinds, signs, ended, never, deed, several, person, whom, alive, many_liked, re.search(r"\b(?:can ?not|cant|could not|couldnt|unable)\b", text) is not None)


def liked(memory: Memory, text: str) -> tuple[str, bool, bool]:
    """Whom or what somebody likes, "one of the friends", "the gardener", "jazz", or "whoever they like" where that cannot be told, whether
    it lives, and whether several things are liked. Who sings like a crow likes nobody."""
    if (m := LIKING.search(text)) is None:
        return "", True, False
    before = [w for w in tokens(text[:m.start()]) if w not in GRAMMAR and w not in AUX]
    if m[1] == "like" and len(before) > 1 and (verb := root(memory, before[-1])) is not None and memory.noun[verb] < 0.45 \
            and (memory.texts[verb] in memory.deeds("alone", "") or memory.deeds("doer", memory.texts[verb])):
        return "", True, False
    said = tokens(THEN.split(m[2])[0])
    who = next(((w, i) for w in said if w not in GRAMMAR and w not in EMPTY and (i := noun(memory, w)) is not None and memory.noun[i] >= 0.45), None)
    if who is None:
        return "whoever they like", True, False
    word, i = who
    alive = memory.cat[i] in (ANIMAL, PERSON) or not PERSONS.isdisjoint((word, memory.texts[i]))
    if said[:2] == ["one", "of"]:
        return f"one of the {word}", alive, False
    if countable(memory, i) == "mass" and not alive:
        return word, alive, False
    several = word != memory.texts[i] or countable(memory, i) == "many"
    return "whoever they like" if several and alive else f"the {word}", alive, several and not alive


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
    who = [w for w in cast(memory) if w != x]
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
                       {"works": works, "new": uses.worth(memory, x, other), "tie": tied(memory, w, other), "far": far(memory, w, what.about)})


def by_itself(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """It is really something else, or it is a feeling, an illness, something swallowed or its own will."""
    x, it, about = what.x, what.it, what.about
    kind_of = lambda i: more(memory, i) if what.several else one(memory, i)
    forms, name = what.forms(memory), f"the {more(memory, x) if what.several else memory.texts[x]}"
    they, are, has = forms["it"], forms["is"], forms["has"]
    who = what.they(memory)["it"]
    for event in dict.fromkeys(what.happens + what.signs) if not what.not_done else ():
        who_does = memory.deeds("doer", memory.texts[event]) if what.deed and event == what.happens[0] else None
        if what.deed and who_does is None or memory.texts[event] in DULL:  # what else is said of a deed tells nothing of who does it, and nearly everything runs
            continue
        fits = {i: s for i, s in normal(memory, event).items() if i not in about and (who_does is None or memory.texts[i] in who_does and i in cast(memory)) and memory.freq[i] >= 1.8 and memory.texts[i] not in PERSONS | UNSAID
                and (plain(memory, i) or i in animals(memory))}
        rank = {i: s * (0.25 + 0.5 * max(0.0, memory.looks(x, i) or 0.0) + 0.4 * max(0.0, memory.near(x, i))) for i, s in fits.items()}
        for i in sorted(rank, key=lambda i: (-rank[i], i))[:14]:
            clues = {"sure": fits[i], "look": max(0.0, memory.looks(x, i) or 0.0), "far": far(memory, i, (x,))}
            yield Made(f"{name} {are} really {kind_of(i)} in disguise", "really", (x, i), min(1.0, 1.6 * rank[i]), clues)
            yield Made(f"{they} {forms['wants']} to look like {kind_of(i)}", "wants to look like", (x, i), 0.8 * min(1.0, 1.6 * rank[i]), clues)
        eaten = [i for i in sorted(fits, key=lambda i: (-fits[i], i)) if countable(memory, i) != "many" and memory.cat[i] != BODY]
        swallows = "loud" in what.kinds or not what.deed and (what.living or not big(memory, x))  # a cow that barks may have swallowed a dog, but no baker gives bread away for that, and no road does
        for i in eaten[:12] if swallows else ():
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
        for w in guests(memory, x, 6, rng) if what.never and what.deed else ():
            yield Made(f"{they} {has} promised {one(memory, w)} never to {what.so}", "promised", (w,), 0.3, {"tie": tied(memory, w, x), "far": far(memory, w, about), "long": float(" " in what.deed)})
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


def by_anything(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """What may lie behind whatever is odd, of the living and of things."""
    about, they, thing = what.about, what.they(memory) if what.living else what.forms(memory) | {"them": what.it}, float(not what.living)
    everybody = [w for w in cast(memory) if w not in about]
    it = they["it"]
    tie = lambda w: max(tied(memory, w, i) for i in about)
    pools = {"being": [w for w in guests(memory, what.x, 5, rng) if w not in about], "mage": known(memory, named("spells")), "tester": known(memory, named("testers"))}
    for way, words in BEHIND:
        of = next((of for of in pools if of in words), None)
        for w in some(rng, pools[of], 6) if of else (None,):
            who = {} if w is None else {"a_" + of: one(memory, w), of + "s": more(memory, w)}
            clues = {"thing": thing} if w is None else {"tie": tie(w), "far": far(memory, w, about), "thing": thing}
            yield Made(words.format(them=they["them"], **who), way, () if w is None else (w,), 0.3, clues)
    for w in some(rng, everybody, 12) if what.living or not big(memory, what.x) else ():  # a whole road bets with nobody
        clues = {"tie": tie(w), "far": far(memory, w, about), "thing": thing}
        yield Made(f"{it} {they['has']} lost a bet with {one(memory, w)}", "bet", (w,), 0.2 + 0.2 * clues["tie"], clues)
        yield Made(f"{it} {they['wants']} to impress {one(memory, w)}", "impress", (w,), 0.2 + 0.2 * clues["tie"], clues)


def by_magic(memory: Memory, what: Odd) -> Iterator[Made]:
    """There is a spell on them. That goes with whatever is odd."""
    them = what.they(memory)["them"] if what.living else what.it
    for w in known(memory, named("spells")):
        yield Made(f"{one(memory, w)} has put a spell on {them}", "spell", (w,), 0.3, {"tie": max(tied(memory, w, i) for i in what.about), "far": far(memory, w, what.about), "thing": float(not what.living)})


def fond_of(memory: Memory, beast: int) -> list[tuple[int, float]]:
    """What an animal likes to eat, the surest first."""
    likes: dict[int, float] = {}
    for deed, w in memory.deeds("deed", memory.texts[beast]).items():
        i = memory.ids.get(deed.split(" ")[-1])
        if i is not None and memory.cat[i] in (FOOD, PLANT) and memory.conc[i] > 4.3:
            likes[i] = max(likes.get(i, 0.0), min(1.0, w / 4))
    for i, w in memory.into("assoc", beast).items() | memory.out("assoc", beast).items():
        if memory.cat[i] == FOOD and memory.conc[i] > 4.3 and memory.texts[i] not in UNSAID:
            likes[i] = max(likes.get(i, 0.0), min(1.0, w / 0.05))
    return sorted(likes.items(), key=lambda x: (-x[1], x[0]))


def of_several(words: str) -> str:
    """What is said of one thing that is liked, said of several: "{whom} tells them stories" becomes "{whom} tell them stories", and it is one of them that is somebody in disguise."""
    words = words.replace("{whom} is one of them", "{whom} are family").replace("{whom} is {a_being}", "one of {whom} is {a_being}")
    return re.sub(r"(?<!of )\{whom\} ([a-z]+)s ", r"{whom} \1 ", words)


def by_liking(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """Why they like whom or what they like."""
    beast = what.x if what.x in what.living else what.living[0]
    foods = [i for i, _ in fond_of(memory, beast)[:8]] or list(known(memory, named("eaten")))
    pools = {"{foods}": foods, "{a_foe}": some(rng, [i for i in known(memory, named("foes")) if i != beast], 6), "{a_being}": guests(memory, beast, 3, rng)}
    fixed = {"whom": what.liked, "a_beast": one(memory, beast), "beasts": more(memory, beast)}
    for way, words in LIKED if what.alive else LIKED_THING:
        of = next((k for k in pools if k in words), None)
        for i in pools[of] if of else (None,):
            fill = {} if i is None else {of[1:-1]: more(memory, i) if of == "{foods}" else one(memory, i)}
            yield Made((of_several(words) if what.many_liked else words).format(**fixed, **fill), "liked " + way, () if i is None else (i,), 0.4, {} if i is None else {"far": far(memory, i, (beast,))})


def by_purpose(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """What it is there for."""
    forms = what.forms(memory) | {"them": what.it}
    for way, words in MEANT_FOR:
        pool = some(rng, animals(memory), 5) if "{a_beast}" in words else [w for w in guests(memory, what.x, 5, rng) if w not in what.about]
        for w in pool:
            yield Made(words.format(**forms, a_beast=one(memory, w), a_being=one(memory, w), beings=more(memory, w)), "for " + way, (w,), 0.3 + 0.2 * tied(memory, w, what.x),
                       {"tie": tied(memory, w, what.x), "far": far(memory, w, what.about)})


def by_everyday(memory: Memory, what: Odd, text: str, rng: random.Random) -> Iterator[Made]:
    """What makes people do so on any day: what came before, what they do it for, and that they have run out of what it takes."""
    they = what.they(memory) if what.living else what.forms(memory)
    it, has, wants, its, thing = they["it"], they["has"], they["wants"], they["its"], float(not what.living)
    own = lambda words: re.sub(r"\btheir\b", its, words)
    parts = lambda words: known(memory, [w for w in words.split() if w not in GRAMMAR])
    words = tokens(matter(text))
    if what.not_done:
        verb = memory.texts[what.happens[0]] if what.deed else ""
        for_ = next((memory.texts[i] for w in what.deed.split()[1:] if w not in GRAMMAR and (i := noun(memory, w)) is not None), "")
        for sure, i in needed.takes(memory, verb, for_) if verb else ():
            name, clues = more(memory, i), {"sure": sure, "far": far(memory, i, (what.happens[0],)), "thing": thing}
            yield Made(f"{it} {has} run out of {name}", "run out", (i,), 0.3 + 0.6 * sure, clues)
            for w in guests(memory, what.x, 2, rng):
                yield Made(f"{one(memory, w)} has stolen {its} {name}", "stolen", (w, i), 0.3 + 0.5 * sure, clues | {"tie": tied(memory, w, what.x)})
        return
    base = [memory.texts[v] if w not in GRAMMAR and (v := root(memory, w)) is not None else w for w in words]
    acts_ = dict.fromkeys([f"{verb} {then}" for verb, then in zip(base, words[1:]) if then not in GRAMMAR] + [memory.texts[i] for i in what.happens])
    for act in acts_:
        verb, _, rest = act.partition(" ")
        for b in needed.beside(memory, "led", verb, rest):
            yield Made(f"{it} {has} {own(done(b.act))}", "led", parts(b.act), 0.3 + 0.5 * b.sure, b.clues | {"thing": thing})
        for b in needed.beside(memory, "aims", verb, rest) if what.living else ():
            yield Made(f"{it} {wants} to {own(b.act)}", "aims", parts(b.act), 0.3 + 0.5 * b.sure, b.clues)


def by_what_is_usual(memory: Memory, what: Odd) -> Iterator[Made]:
    """What would be usual instead of the one odd piece, and what changes a thing on any day."""
    if what.deed and what.not_done:
        yield from misfit.avoided(memory, what.deed) if not what.unable else ()
    elif what.deed and what.living:
        forms = what.forms(memory)
        yield from misfit.reasons(memory, what.deed, forms if what.several else forms | {"it": f"the {memory.texts[what.x]}"})
    if what.kinds and not what.never:
        yield from misfit.on_any_day(what.kinds, bool(what.living), what.they(memory) if what.living else what.forms(memory) | {"them": what.it})


def by_the_living(memory: Memory, what: Odd, rng: random.Random) -> Iterator[Made]:
    """What makes those who live there do so, or keeps them from it."""
    everybody, about, they = cast(memory), what.about, what.they(memory)
    it = they["it"]
    beasts = float(all(memory.cat[i] == ANIMAL for i in what.living))
    reasons = [("order", "rulers", "{} has ordered it")]
    if what.not_done or "stopped" in what.kinds:
        reasons.append(("fear", "sleepers", "{it} {is} afraid of waking {}"))
    elif "loud" in what.kinds:
        reasons.append(("wake", "sleepers", "{it} {is} trying to wake {}"))
    tie = lambda w: max(tied(memory, w, i) for i in about)
    for way, key, words in reasons:
        for w in known(memory, named(key)):
            yield Made(words.format(one(memory, w), **they), way, (w,), 0.3, {"tie": tie(w), "far": far(memory, w, about), "beasts": beasts})
    for w in guests(memory, what.x, 6, rng) if what.several else ():
        yield Made(f"they are planning a surprise party for {one(memory, w)}", "party", (w,), 0.25, {"tie": tie(w), "far": far(memory, w, about), "beasts": beasts})
    for w in known(memory, named("spells")):
        if what.deed:
            yield Made(f"{one(memory, w)} has promised {they['them']} a wish for it", "reward", (w,), 0.3, {"tie": tie(w), "far": far(memory, w, about), "beasts": beasts})
        yield Made(f"{one(memory, w)} has hypnotized {they['them']}", "hypnotized", (w,), 0.3, {"tie": tie(w), "far": far(memory, w, about), "beasts": beasts})
    yield Made(f"{it} {they['has']} drunk a magic potion", "potion", (), 0.3, {"beasts": beasts})
    deeds = [(what.happens[0], what.so)] if what.deed else [(e, memory.texts[e]) for e in what.happens if memory.texts[e] in memory.deeds("alone", "") or memory.deeds("doer", memory.texts[e])]
    for event, act in deeds:
        long, there = float(" " in act), "" if " " in act else " there"
        if what.not_done:
            for w in known(memory, named("rulers")):
                yield Made(f"{one(memory, w)} has put a tax on {doing(act)}", "tax", (w, event), 0.3, {"far": far(memory, w, about), "long": long, "beasts": beasts})
            for w in [w for w in known(memory, named("sleepers")) if memory.cat[w] != PERSON]:
                yield Made(f"the last one who {did(act)} was eaten by {one(memory, w)}", "eaten", (w, event), 0.3, {"tie": tie(w), "far": far(memory, w, about), "long": long})
            for w in some(rng, animals(memory), 8):
                yield Made(f"whoever {does(act)}{there} turns into {one(memory, w)}", "whoever", (w, event), 0.25, {"far": far(memory, w, about), "long": long})
            for w in guests(memory, what.x, 4, rng):
                yield Made(f'{one(memory, w)} has put up a sign that says "no {doing(act)}"', "sign", (w, event), 0.25, {"tie": tie(w), "far": far(memory, w, about), "long": long, "beasts": beasts})
            continue
        yield Made(f"{it} {they['is']} practicing for a {f'contest in {doing(act)}' if long else f'{doing(act)} contest'}", "contest", (event,), 0.3, {"long": long, "beasts": beasts})
        verb = memory.texts[event]
        can = {w: min(1.0, memory.deeds("doer", verb).get(memory.texts[w], 0.0) / 4) for w in everybody if w not in what.living}
        for w in sorted((w for w in can if can[w] > 0), key=lambda w: (-can[w], w))[:8] + some(rng, everybody, 4):
            yield Made(f"{one(memory, w)} has taught {they['them']} to {act}", "taught", (w, event), 0.3 + 0.5 * can.get(w, 0.0), {"fit": can.get(w, 0.0), "far": far(memory, w, about), "long": long})
        for w in guests(memory, what.x, 6, rng):
            yield Made(f"{one(memory, w)} pays {they['them']} to {act}", "paid", (w, event), 0.25 + 0.2 * tie(w), {"tie": tie(w), "far": far(memory, w, about), "long": long, "beasts": beasts})
    for beast in (i for i in what.living if memory.cat[i] == ANIMAL and not what.not_done):
        for i, sure in fond_of(memory, beast)[:8]:
            yield Made(f"somebody there smells of {more(memory, i)}, and that draws the {more(memory, beast)}", "lure", (i, beast), 0.5 * sure, {"sure": sure, "far": far(memory, i, (beast,))})


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    what = odd(memory, text)
    if what is None:
        return []
    if what.liked:  # no king orders whom one likes
        return [*by_liking(memory, what, rng), *by_magic(memory, what)]
    if PURPOSE.search(text.lower()):
        return [*by_purpose(memory, what, rng), *(a for a in (*by_somebody(memory, what, rng), *by_anything(memory, what, rng)) if a.way in SERVING)]
    ways = [*by_somebody(memory, what, rng), *by_itself(memory, what, rng), *by_magic(memory, what), *by_anything(memory, what, rng), *by_everyday(memory, what, text, rng), *by_what_is_usual(memory, what),
            *(by_the_living(memory, what, rng) if what.living else ()),
            *custom.made(memory, what, matter(text), [w for w in guests(memory, what.x, 5, rng) if w not in what.about], rng)]
    come = frozenset(some(rng, WHATEVER, ANY))
    return [a for a in ways if a.way in come or a.way not in WHATEVER]
