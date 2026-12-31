"""Questions one could study, and how to find out whether a guess is true.

"You have come to an island where nobody has ever lived" … "which of the birds there has never been afraid?". "You think that cows give more
milk when they hear music" … "play the cows a recording of a vacuum cleaner and compare". What there is comes from what is named and from
what the memory finds around it, what the living do there from texts. What is odd there, "where nobody sleeps", is asked about, too. The frames are by hand (source: design), in the tables `research` and
`experiment` of `stage.toml`: what somebody who studies something asks, and what they do to find out, compare two groups, take something
away, swap it, let choose, watch at night, ask somebody who knows nothing of it.
"""

import random
import re
from functools import lru_cache
from typing import NamedTuple

from brain.calc.creative.forms import an, does, doing, many
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import NOT, OFTEN, Scene, deeds, done_to, named_so, read, spoken, unknown
from brain.calc.creative.slots import Fill, filled, frames, listed, meant
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BUILT, FOOD, NATURE, OWN, PLACE, PLANT, STUFF, animals, around, big, clean, countable, far, heads, known, more, named, noun, one, plain, root, some, tales,
                                       tied, workers)
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

RESEARCH, NEVER, ALSO, FACT, THING, EXPERIMENT, ABILITY, ROLE = (frames(key) for key in ("research", "research_never", "research_also", "research_fact", "research_thing", "experiment", "experiment_one", "experiment_is"))
PLACE_ITSELF, WILD = frames("research_place"), frames("research_wild")
CAN, THOSE, LOOK = frames("experiment_can"), frames("experiment_those"), frames("experiment_look")
HOW = {"better": "well", "worse": "well", "faster": "fast", "slower": "fast", "longer": "long", "shorter": "long", "harder": "hard", "earlier": "early", "later": "late", "farther": "far", "further": "far",
       "higher": "high", "lower": "high", "deeper": "deeply", "louder": "loudly", "sooner": "soon", "more": "much", "less": "much"}  # how to ask after what is done so
HANGS_ON = re.compile(r"\b(?:next to|close to|far from|when|whenever|if|because|as soon as|once|while|after|before|by|with|without|from|near|during|on|in|at|out of|under|over|for|to|through|than)\b", re.I)
KNOWS = frozenset("know tell guess remember notice feel see sense forget say predict understand find ask wonder decide".split())  # "dogs know when somebody comes" hangs on nothing
ASKS = re.compile(r"(?:when|where|if|whether|how|what|why|who)\b", re.I)
SEEMS = frozenset("taste smell look feel sound seem".split())  # soup tastes good, not well
SELDOM = frozenset("rarely often never always seldom usually sometimes".split())
CAN_DO = re.compile(r"^(?P<who>[A-Za-z' ]+?) can (?:also |even |really |actually )?(?P<do>[a-z]+\b[^,;]*?)(?: than (?P<rival>[^,;]+))?$", re.I)
WHO_DO = re.compile(r"^(?P<who>[A-Za-z]+) (?:who|that) (?P<rest>.+)$", re.I)
BY_DOING = re.compile(r"^(?P<do>[A-Za-z]+ing\b[^,;]*?) (?:(?:can|could|may|might|will|would) )?(?:(?P<more>increases?|improves?|boosts?|strengthens?|encourages?|raises?|supports?)|(?P<less>(?:helps? (?:to )?)?(?:reduces?|lowers?|prevents?|decreases?))|(?P<has>leads? to|brings?|causes?|creates?|gives?)|(?:makes? (?:you|people|one|them|us)) (?P<makes>[a-z]+)$) ?(?P<what>.*)$", re.I)
MAIN = frozenset("are is feel have get become perform live sleep build make do earn learn remember like need find form seem look stay eat work know see tend win lose grow die think".split())  # after "people who listen"
OF_WHAT = re.compile(r"\b(?:the |a |an )?(?:colou?r|taste|shape|speed|size|weight|smell|sound|height|length|temperature|number|amount|direction|quality|surface|strength|age|noise|price|look|texture|brightness)s? of (?=[a-z])", re.I)  # what is guessed of the taste of bread is tried on bread
NOTICED = re.compile(r"\b(?:observ|notic|find|found|discover|witness|see|saw|seen|realiz|learn|reveal|suggest)[a-z]*\b(?: (?:that|how|when|why|the way|a change in (?:the way|how)|a pattern in (?:the way|how)))+ (?P<fact>[^.,;?!]+)", re.I)
NOTED = re.compile(r"\b(?:observ|notic|find|found|discover|see|saw|seen|realiz|learn|reveal|suggest|so|such)[a-z]* $", re.I)
SORTS = re.compile(r"^(?:(?:certain|some|most|many|specific|particular|different|various|several|all|other|unusual|the|my|our|your|their|these|those) )+", re.I)
OF_A_SORT = frozenset("types kinds sorts species breeds forms".split())
LONG = 6  # of what somebody noticed so many words are said again
ANYWHERE = tuple((way, there) for way, frame in RESEARCH if " there" not in (there := frame.replace("{living} there", "{living}")) and "{things}" not in there)
CLAIM = re.compile(r"(?:^|(?<=[.!?] ))(?P<who>[A-Za-z' ]*?)\b(?:(?:thinks?|believes?|suspects?|guess(?:es)?|assumes?|claims?|says?|hypothesi[sz]es?|supposes?|wonders?|has a theory|have a theory)|(?:is|are) sure|has the feeling|have the feeling|have noticed|has noticed)\b"
                   r"(?: (?:that|whether|if))? (?P<claim>[^.?!]+)", re.I)  # "you think that …", "your uncle says that …"
ASKED = re.compile(r"^\s*(?:how|what|which|design|describe|find|name|think of|suggest)\b", re.I)  # that is the task and no guess
CAUSES = re.compile(r"^(?P<x>.+?) (?:(?:can|could|may|might|will|would) )?(?:determines?|affects?|influences?|decides?|controls?) (?:(?P<how>how(?: (?:much|many|well|fast|long|often|big|tall|happy|good))?|whether|when|if|what) )?(?P<y>.+)$", re.I)
MAKES = re.compile(r"^(?P<x>.+?) (?:(?:can|could|may|might|will|would) )?(?:makes?|helps?|lets?|causes?) (?P<y>(?:(?:the|a|an|your|my|our|their) )?(?P<of>[a-z]+) (?P<how>[a-z]+)\b.*)$", re.I)
ABLE = re.compile(r"^(?P<one>(?i:your|my|our|his|her|their|the) (?:[a-z]+'s )?[a-z]+|[A-Z][a-z]+|(?i:he|she|they|it)) can (?P<do>[a-z][^,;]+)")  # one who is said to be able to do something
IS_ONE = re.compile(r"^(?P<one>(?i:your|my|our|his|her|their|the) (?:[a-z]+'s )?[a-z]+|[A-Z][a-z]+|(?i:he|she|they)) (?:is|are) (?:really |secretly |actually |in fact |in truth )?an? (?P<what>[a-z]+)$")  # "your neighbor is a spy"
ONLY = re.compile(r"\b(?:only|nothing else|alone)\b", re.I)
WHEN = re.compile(r"\b(?:when|if|because|whenever|as soon as|once)\s+([^.,;?!]+)", re.I)
HANGS = re.compile(r"\b(?:when|if|because|after|by|with|without|from|near|during|on)\b", re.I)
SENSED = frozenset("music light sleep color noise smell rain sound song story dream weather temperature wind sunlight laughter".split())  # one cannot take them in one's hands, but can take them away
HEARD = 0.35  # as near to sound in meaning as that is what one can record
MEASURED = frozenset("more less fewer better worse longer faster slower most least much many".split())  # "give more milk" is to give milk
THERE = 10  # so much of what is there is thought of
FOLK = frozenset("people person children child baby students student teachers workers adults everybody everyone nobody men women friends neighbors tribe villagers inhabitants".split())
NEVER_ONE = frames("research_lone")
WHERE_TO = frozenset("backwards sideways uphill upwards downwards upside alone together barefoot forever".split())
SO_LONG = re.compile(r" for (?:\w+ ){0,2}(?:years?|months?|weeks?|days?|hours?|decades?|centuries|century|ages)$")  # who has not eaten for a year does not eat
UNTOUCHED = re.compile(r"\b(?:nobody|no one|no human|no person|no man)\b[^.,;?!]*\b(?:ever|yet)\b", re.I)  # "a cave that nobody has ever entered"
EMPTY = re.compile(  # "a jungle without people", and who does not know of it does not live there either
    r"\b(?:contains?|has|have|with|there (?:is|are)) no (?:humans?|people|persons?|inhabitants|human (?:life|beings?))\b|\bwithout (?:any )?(?:humans?|people|inhabitants|human (?:life|beings?))\b"
    r"|\b(?:nobody|no one) (?:else )?lives\b(?: there| here)?|\bunknown to [^.,;?!]+", re.I)
SPACE, LIVED_IN = frozenset(named("study_space")), frozenset(named("study_lived_in"))
PLACES = frozenset((*BUILT, *named("outside"), *named("places"), *"village town city neighborhood country kingdom colony".split()))
ANYBODY = frozenset("somebody someone something anybody anyone anything everybody everyone everything nobody nothing time way day".split())
ALL = frozenset(("people", "person", "everybody", "everyone", "nobody"))
WHERE = re.compile(r"\b(?:where|in which|on which|who|that|which)\b", re.I)
BY_ITSELF = frozenset("rain snow hail thunder storm drizzle freeze thaw".split())  # nobody does so
THE_ONE = frozenset(("the", "a", "an", "all", "these", "those", *OWN.values()))
CUT = frozenset("in on at during when while if because although despite but and or after before under without".split())  # where it has been told well enough what they do
LONE = frozenset(named("lone"))
GROUPS = frozenset("family tribe crew team class couple gang band group club clan community society folk nation choir orchestra army".split())  # they are people
OPEN = frozenset((NATURE, PLANT))  # out in the open there are no walls
HOUSES = frozenset("wall floor roof door hallway ceiling window cellar entrance room house".split())


@lru_cache(maxsize=1024)
def there(memory: Memory, about: tuple[int, ...]) -> tuple[tuple[float, int], ...]:
    """What one finds where these things are, without the things themselves."""
    got: dict[int, float] = {}
    for x in about:
        seen = around(memory, x) | {memory.ids[a]: 0.4 + 0.1 * n for a, n in memory.deeds("in", memory.texts[x]).items() if a in memory.ids}
        for i, w in seen.items():
            if i not in about and plain(memory, i) and memory.cat[i] not in (ANIMAL, PERSON) and not (memory.cat[x] in OPEN and memory.texts[i] in HOUSES):
                got[i] = max(got.get(i, 0.0), min(1.0, w))
    return tuple(sorted(((w, i) for i, w in got.items()), key=lambda x: (-x[0], x[1])))[:THERE]


def of_many(memory: Memory, text: str, i: int) -> str:
    """The thing as one says it of many, "chickens" where the text says so."""
    return next((w for w in spoken(text) if w.endswith("s") and w not in GRAMMAR and noun(memory, w) == i and w != memory.texts[i]), more(memory, i))


def alive(memory: Memory, text: str, about: tuple[int, ...]) -> list[Fill]:
    """Who or what lives there, as one says it of many: "the bats", "the people", "the robots"."""
    text = EMPTY.sub("", UNTOUCHED.sub("", text))
    out = [Fill("people" if w in ALL else w if w.endswith("s") or w in ("children", "men", "women") else more(memory, i), (i,), {"told": 1.0})
           for w in dict.fromkeys("people" if w in GROUPS else w for w in spoken(text)) if w in FOLK and (i := noun(memory, "people" if w in ALL else w)) is not None]
    out += [Fill(of_many(memory, text, i), (i,), {"told": 1.0}) for i in about if memory.cat[i] == ANIMAL or memory.texts[i] in ("robot", "alien", "ghost", "animal", "creature", "pet")]
    if out:
        return out
    if any(memory.texts[i] in SPACE for i in about):
        return listed(memory, "study_beings")
    ties = {b: max((tied(memory, b, a) for a in about), default=0.0) for b in animals(memory)}
    out += [Fill(more(memory, b), (b,), {"tie": ties[b]}) for b in sorted(ties, key=lambda b: (-ties[b], b))[:8]]
    return out


def odd(memory: Memory, text: str) -> tuple[str, bool, int | None] | None:
    """What they do there that others do not, or do not do, and who does it where that is told: "a village where nobody sleeps", "a robot that
    can dream". That it never rains there is nothing anybody does, and in "all the clocks are wrong" nobody clocks anything."""
    text = EMPTY.sub("", text)
    for m in WHERE.finditer(text):
        words = spoken(re.split(r"[.,;?!]", text[m.end() :])[0])
        if "ever" in words or "yet" in words or m[0].lower() == "that" and NOTED.search(text[: m.start()]):  # where nobody has ever been nobody lives
            continue
        words = words[: next((n for n, w in enumerate(words) if w in ("when", "while", "if", "because")), None)]
        for k, w in enumerate(words):
            verb = root(memory, w) if w not in GRAMMAR and w not in NOT and w not in FOLK else None
            if verb is None or memory.texts[verb] in BY_ITSELF or (i := noun(memory, w)) is not None and memory.texts[i] == w and memory.noun[i] > 0.5 and w.endswith("ing") or w == "even" or words[k - 1 : k] and words[k - 1] in THE_ONE or not (memory.deeds("feels", memory.texts[verb]) or memory.deeds("doer", memory.texts[verb])):
                continue
            what, said = done_to(memory, words[k + 1 :])
            said = said or words[k + 1 : k + 3 if words[k + 1 : k + 2] == ["upside"] else k + 2] if words[k + 1 : k + 2] and words[k + 1] in WHERE_TO else said  # "a clock that runs backwards"
            who = next(iter(heads(memory, " ".join(spoken(text[: m.start()])[-3:]))[::-1]), None) if m[0].lower() in ("that", "who", "which") else None
            if who is not None and (memory.conc[who] < 4 or countable(memory, who) == "mass"):  # no pattern enjoys anything
                continue
            none = any(b in NOT or b == "no" or b.endswith("n't") for b in words[:k])
            do = " ".join([memory.texts[verb], *said])
            return SO_LONG.sub("", do) if none else do, none, who
    return None


def is_place(memory: Memory, i: int) -> bool:
    return memory.cat[i] in (PLACE, NATURE) or memory.texts[i] in PLACES


def somewhere(memory: Memory, text: str, about: tuple[int, ...]) -> bool:
    """Is a place told of, where others live too?"""
    return any(is_place(memory, i) for i in about) or re.search(r"\b(?:where|in which|on which|there)\b", text, re.I) is not None


def named_there(memory: Memory, scene: Scene) -> tuple[int, ...]:
    return tuple(i for i in scene.things if memory.conc[i] > 3.5 and memory.noun[i] > 0.4 and memory.texts[i] not in PERSONS | UNSAID)


def pools_of(memory: Memory, text: str, rng: random.Random) -> tuple[dict[str, list[Fill]], tuple[int, ...]]:
    scene = read(memory, text)
    about = named_there(memory, scene)
    lies = there(memory, about)
    own = [Fill(more(memory, i), (i,), {"told": 1.0}) for i in about]
    near = [Fill(more(memory, i), (i,), {"tie": w}) for w, i in lies if countable(memory, i) != "mass"]
    others = [i for i in known(memory, named("study_things")) if i not in about]
    pools = {
        "living": alive(memory, text, about), "things": own + near[:4], "thing": [Fill(one(memory, i), (i,), {"told": 1.0}) for i in about if not big(memory, i)] + [Fill(one(memory, i), (i,), {"tie": w}) for w, i in lies if not big(memory, i)][:4],
        "it": [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in about], "human": listed(memory, "study_human"), "lack": listed(memory, "study_lack"), 
        "new": [Fill(one(memory, i), (i,), {"far": far(memory, i, about)}) for i in some(rng, others, 12)], "trade": [Fill(one(memory, w), (w,), {"tie": max((max(0.0, memory.near(w, a)) for a in about), default=0.0)}) for w in some(rng, workers(memory), 12)],
        "being": [Fill(one(memory, i), (i,)) for i in some(rng, tales(memory), 6)], "count": listed(memory, "study_count"),
    }
    return pools, about


def noticed(memory: Memory, text: str) -> tuple[str, str] | None:
    """What somebody has seen many do: "these insects", "crawl towards the light"."""
    for m in NOTICED.finditer(text):
        words = SORTS.sub("", m["fact"].strip()).split()
        for k, w in enumerate(words[:5]):
            i, last = noun(memory, w.lower()), k + 1 >= len(words)
            if last or w in GRAMMAR or w.lower() not in OF_A_SORT and (i is None or memory.texts[i] == w.lower()) or w.lower() in OF_A_SORT and words[k + 1] == "of":
                continue
            if k and w.lower() not in OF_A_SORT and root(memory, w.lower()) is not None and memory.noun[i] < 0.9 and noun(memory, words[k - 1].lower()) is not None and words[k - 1].lower() not in GRAMMAR:  # "the recipe produces"
                break
            rest = [x for x in words[k + 1 :]]
            while rest and (rest[0] in OFTEN or rest[0].endswith("ly")):
                rest = rest[1:]
            verb = root(memory, rest[0].lower()) if rest and rest[0] not in GRAMMAR else None
            if verb is None or memory.texts[verb] != rest[0].lower() and (not rest[1:] or rest[1] in GRAMMAR) or w.lower() in OF_A_SORT and memory.noun[verb] > 0.7:
                continue
            rest[0] = memory.texts[verb]
            cut = next((n for n, x in enumerate(rest) if n and (x in CUT or n >= LONG and x in GRAMMAR)), len(rest))
            return "these " + " ".join(words[: k + 1]), " ".join(rest[:cut])
    return None


def of_the_one(frame: str, place: str, it: bool = True) -> str:
    """A question about many as one about the single one that is told of: "do the {things} change when …" as "does the {one} change when …". Somebody
    is not `it` but they."""
    many = "{" + place + "}"
    if f"the {many}" not in frame:
        return frame
    for word, for_one in (("do", "does"), ("have", "has"), ("are", "is")):
        frame = frame.replace(f"{word} the {many}", f"{for_one} the {many}")
    frame = frame.replace(f"the {many}", "the {one}").replace("really {do}", "really {does}")
    for word, for_one in () if not it else (("were they", "was it"), ("they want", "it wants"), ("they are", "it is"), ("they", "it"), ("them", "it"), ("their", "its")):
        frame = re.sub(rf"\b{word}\b", for_one, frame)
    return frame


def told_as_one(memory: Memory, text: str, i: int) -> bool:
    """Is a single one of it told of, "a machine that can smell", "the old clock", "a stone"?"""
    which = "an?|the|your|this|that" if countable(memory, i) == "one" else "an?"
    return countable(memory, i) != "many" and memory.texts[i] not in GROUPS and re.search(rf"\b(?:{which}) (?:[\w'-]+ ){{0,3}}?{re.escape(memory.texts[i])}\b", text, re.I) is not None


def researched(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """What one could want to find out there."""
    out: list[Made] = []
    if unknown(memory, text):
        return out
    pools, about = pools_of(memory, EMPTY.sub("", text), rng)

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said) + "?", way, tuple(parts), max(1e-6, strong), clues))

    if (seen := noticed(memory, text)) is not None:
        who, do = seen
        first, _, rest = do.partition(" ")
        parts = meant(memory, do)
        own = {"who": [Fill(who, meant(memory, who), {"told": 1.0})], "do": [Fill(do, parts, {"told": 1.0})], "doing": [Fill(f"{doing(first)} {rest}".strip(), parts, {"told": 1.0})],
               "other": [Fill(more(memory, b), (b,), {"far": far(memory, b, parts)}) for b in some(rng, animals(memory), 12) if b not in about]}
        filled(FACT, rng, pools | own, put, 3)
        return out
    if somewhere(memory, text, about):
        of = [i for i in about if is_place(memory, i)]
        if any(memory.texts[i] in SPACE for i in of):
            pools["things"] = listed(memory, "study_ground")
        else:  # what is there, and not the place itself: there are no jungles in the jungle
            pools["things"] = [f for f in pools["things"] if not set(f.parts) & set(of)]
        if not any(f.clues.get("told") for f in pools["living"]) and any(memory.texts[i] in LIVED_IN for i in about) and not (EMPTY.search(text) or UNTOUCHED.search(text) or re.search(r"\b(?:abandoned|deserted|empty)\b", text, re.I)):
            pools["living"] = [Fill("people", known(memory, ("people",)), {"tie": 1.0})] * 2 + pools["living"][:2]
        pools["place"] = [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in of[:1]]
        filled(RESEARCH, rng, pools, put, 4)
        nobody_yet = UNTOUCHED.search(text) is not None
        filled(((way, frame) for way, frame in (PLACE_ITSELF if any(memory.texts[i] in BUILT for i in of) else PLACE_ITSELF + WILD) if way != "last visitor" or not nobody_yet), rng, pools, put)
    else:  # "a machine that can smell" is told of, but no place where others live
        pools["living"] = [f for f in pools["living"] if f.clues.get("told")]
        filled(ANYWHERE, rng, pools, put, 4)
        if not pools["living"]:
            of = [i for i in about if memory.cat[i] not in (ANIMAL, PERSON) and memory.texts[i] not in LONE and (countable(memory, i) != "mass" or told_as_one(memory, text, i))][:3]
            single = [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in of if told_as_one(memory, text, i)]
            ones = [i for i in of if countable(memory, i) == "one" or told_as_one(memory, text, i)]
            kinds = {"things": [Fill(many(memory.texts[i]) if countable(memory, i) == "mass" else more(memory, i), (i,), {"told": 1.0}) for i in of], "thing": [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in ones], "a_thing": [Fill(an(memory.texts[i]), (i,), {"told": 1.0}) for i in ones]}
            filled(((way, of_the_one(frame, "things") if single else frame) for way, frame in THING), rng, pools | kinds | {"one": single}, put, 3)
    if (strange := odd(memory, text)) is not None:
        do, none, who = strange
        told = [f for f in pools["living"] if f.clues.get("told") and (who is None or who in f.parts)]
        if not told and who is not None:  # "a machine that can smell", "a family that lives on a ship"
            told = [Fill("people" if memory.texts[who] in GROUPS else more(memory, who), (who,), {"told": 1.0})]
        first, _, rest = do.partition(" ")
        done = set(meant(memory, do))
        own = {"do": [Fill(do, meant(memory, do), {"told": 1.0})], "does": [Fill(does(do), meant(memory, do), {"told": 1.0})], "doing": [Fill(f"{doing(first)} {rest}".strip(), meant(memory, do), {"told": 1.0})], "living": [f for f in told or pools["living"] if done.isdisjoint(f.parts)]}
        single = who is not None and told_as_one(memory, text, who)
        own["one"] = [Fill(memory.texts[who], (who,), {"told": 1.0})] if single else []
        filled((NEVER_ONE if single else NEVER) if none else [(way, of_the_one(frame, "living", memory.cat[who] != PERSON)) for way, frame in ALSO] if single else ALSO, rng, pools | own, put, 3)
    return out


def as_said(memory: Memory, text: str, i: int) -> str:
    """The thing in the words of who guesses: "the moon", "their owner", "a wooden box", "music". The smell where it is told that a shop smells."""
    if memory.texts[i] in SENSED:
        return memory.texts[i]
    words = spoken(text)
    k = next((k for k, w in enumerate(words) if w not in GRAMMAR and noun(memory, w) == i), None)
    if k is None:
        return memory.texts[i] if countable(memory, i) == "mass" or memory.texts[i] in SENSED else more(memory, i)
    start = next((n for n in range(k - 1, max(-1, k - 4), -1) if words[n] in THE_ONE), None)
    return " ".join(words[start : k + 1]) if start is not None and all(w not in GRAMMAR for w in words[start + 1 : k]) else words[k]


def factor(memory: Memory, text: str, who: set[int]) -> list[int]:
    """What the guess says it hangs on: the music the cows hear, and not the milk they give."""
    parts = HANGS.split(text, maxsplit=1)
    if len(parts) > 1 and (theirs := [i for i in heads(memory, parts[-1]) if i not in who and memory.cat[i] == PERSON and memory.texts[i] not in ANYBODY | PERSONS]):  # "when their owner is coming home"
        return theirs[:1]
    for part, least in ((parts[-1], ()), (text, (ARTIFACT, FOOD, NATURE, PLANT, PLACE))) if len(parts) > 1 else ((text, (ARTIFACT, FOOD, NATURE, PLANT, PLACE)),):
        if found := [i for i in heads(memory, part) if i not in who and memory.cat[i] != PERSON and memory.texts[i] not in ANYBODY and (not least or memory.cat[i] in least or memory.texts[i] in SENSED)]:
            return [i for i in found if memory.cat[i] != PLACE and memory.texts[i] not in HOUSES] or found
    return []


def condition(memory: Memory, text: str) -> str:
    """What has to happen for it, in the words of who guesses: "when somebody talks to them"."""
    if (m := WHEN.search(text)) is None or not any(root(memory, w) is not None and w not in GRAMMAR for w in spoken(m[1])[1:]):
        return ""
    return m[1].strip()


def guess(memory: Memory, text: str) -> tuple[str, str]:
    """What somebody thinks is so, and who says so: "your uncle says that he can hear the rain". What makes something so is told after it: that music makes
    plants grow is that plants grow with music."""
    told = CLAIM.search(text)
    claim, who = (told["claim"], told["who"].strip()) if told else (" ".join(s for s in re.split(r"(?<=[.!?])\s+", text) if not ASKED.match(s)).rstrip(" .?!") or text, "")
    claim = re.sub(r",? and nothing (?:else|more)(?: (?:matters|counts|does|is needed))?$", "", re.sub(r"^(?:only|just) ", "", claim.strip(), flags=re.I), flags=re.I)
    if (m := CAUSES.match(claim)) and heads(memory, m["y"]):
        return f"{m['y']} with {m['x']}", who
    if (m := MAKES.match(claim)) and m["of"].lower() not in MEASURED and noun(memory, m["of"].lower()) is not None and m["how"].lower() not in GRAMMAR and (m["how"].endswith("er") or root(memory, m["how"].lower()) is not None or (i := memory.find(m["how"].lower())) is not None and memory.noun[i] < 0.4):
        return f"{m['y']} with {m['x']}", who
    return claim, who


def whom(memory: Memory, one: str, who: str) -> str:
    """The single one a guess is about, as one calls them. "He" is who says so, and "her cat" is Lena's where Lena is sure of it. Nobody where it is about all
    of them, as in "cows can swim"."""
    alone, told = one.lower() in ("he", "she", "they", "it"), who if who and who.lower() not in ("i", "you", "we") else ""
    if told and not named_so(memory, told.split()[0]):
        told = told[0].lower() + told[1:]
    if alone:
        return told
    if " " not in one:
        return one if named_so(memory, one) else ""
    if (last := spoken(one)[-1]).endswith("s") and last not in memory.ids and last not in GROUPS and noun(memory, last) is not None:
        return ""
    first, _, rest = one.lower().partition(" ")
    return f"{told}'s {rest}" if told and first in ("his", "her", "their") else one.lower()


def is_one(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """How one could find out whether somebody is what is said of them: "your neighbor is a spy"."""
    claim, who = guess(memory, text)
    m = IS_ONE.match(claim)
    role = noun(memory, m["what"]) if m else None
    if role is None or not (one := whom(memory, m["one"], who)) or role not in (*tales(memory), *workers(memory)) and memory.cat[role] != PERSON or memory.texts[role] in PERSONS | UNSAID:
        return []
    name = memory.texts[role]
    with_ = {i: w for i, w in around(memory, role).items() if plain(memory, i) and memory.cat[i] == ARTIFACT and not big(memory, i) and memory.texts[i] not in HOUSES}
    pools = {"one": [Fill(one, meant(memory, one), {"told": 1.0})], "a_role": [Fill(an(name), (role,), {"told": 1.0})], "role": [Fill(name, (role,), {"told": 1.0})],
             "tool": [Fill(one_, (i,), {"tie": min(1.0, w)}) for i, w in sorted(with_.items(), key=lambda x: (-x[1], x[0]))[:6] for one_ in (memory.texts[i] if countable(memory, i) == "mass" else an(memory.texts[i]),)]}
    out: list[Made] = []
    filled(ROLE, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues)), 4)
    return out


def able_to(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """How one could find out whether somebody really can do what is said of them: "your uncle says that he can hear the rain coming"."""
    claim, who = guess(memory, text)
    m = ABLE.match(claim)
    if m is None or not (one := whom(memory, m["one"], who)):
        return []
    do = re.sub(r"\b(?:his|her)\b", "their", m["do"])
    first, _, rest = do.partition(" ")
    if root(memory, first) is None:
        return []
    parts = meant(memory, do)
    pools = {"one": [Fill(one, meant(memory, one), {"told": 1.0})], "do": [Fill(do, parts, {"told": 1.0})], "doing": [Fill(f"{doing(memory.texts[root(memory, first)])} {rest}".strip(), parts, {"told": 1.0})],
             "trade": [Fill(one_, (w,), {"tie": max((max(0.0, memory.near(w, a)) for a in parts), default=0.0)}) for w in some(rng, workers(memory), 12) for one_ in (an(memory.texts[w]),)],
             "being": [Fill(an(memory.texts[i]), (i,)) for i in some(rng, tales(memory), 6)], "where": listed(memory, "feel_where"), "treat": listed(memory, "solve_treats")}
    out: list[Made] = []
    filled(ABILITY, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues)), 4)
    return out


def those(memory: Memory, claim: str) -> tuple[str, str, str] | None:
    """Of whom something is said who do something, what they do, and what is said of them: "people who laugh a lot sleep better", "reading in bed makes
    you sleepy"."""
    if m := WHO_DO.match(claim):
        words = m["rest"].split()
        k = next((k for k, w in enumerate(words) if k and w not in OFTEN and w != "together" and not w.endswith("ly") and (w in MAIN or k > 1 and w not in GRAMMAR and (i := root(memory, w)) is not None and memory.texts[i] == w and memory.noun[i] < 0.35)), None)
        i = noun(memory, m["who"].lower())
        if k is None or root(memory, words[0].lower()) is None or words[0] != memory.texts[root(memory, words[0])] or i is None or m["who"].lower() != "people" and memory.cat[i] != PERSON and memory.texts[i] not in FOLK:
            return None
        return m["who"].lower(), " ".join(words[:k]), " ".join(words[k:])
    if (m := BY_DOING.match(claim)) and (verb := root(memory, m["do"].split()[0].lower())) is not None:
        said = f"{'have more' if m['more'] else 'have less' if m['less'] else 'have'} {m['what']}" if not m["makes"] else f"are {m['makes']}"
        said = re.sub(r"^have (?:more |less )?(?:to )?(?=better |more |less |fewer |a |an |the )", "have ", said)
        return "people", f"{memory.texts[verb]} {m['do'].partition(' ')[2]}".strip(), said if m["what"] or m["makes"] else ""
    return None


def by_a_kind(memory: Memory, claim: str, rng: random.Random) -> list[Made]:
    """How one could find out what a whole kind can do, or what becomes of those who do something."""
    out: list[Made] = []
    put = lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues))
    told = lambda said: [Fill(said, meant(memory, said), {"told": 1.0})]
    trades = [Fill(one(memory, w), (w,)) for w in some(rng, workers(memory), 12)]
    if (m := CAN_DO.match(claim)) and root(memory, m["do"].split()[0].lower()) is not None and m["do"].split()[0].lower() not in GRAMMAR:
        first, _, rest = m["do"].partition(" ")
        who = m["who"][0].lower() + m["who"][1:]
        last = noun(memory, who.split()[-1])
        many = last is not None and memory.texts[last] != who.split()[-1] and who.split()[0] not in ("a", "an")
        rivals = told(m["rival"]) if m["rival"] else [*listed(memory, "study_rivals"), *([Fill(more(memory, b), (b,)) for b in some(rng, animals(memory), 12)] if last is not None and memory.cat[last] == ANIMAL else [])]
        if m["rival"]:  # "carry heavier loads than an airplane"
            rest = re.sub(r"\b(?:more|less|fewer) (?=[a-z]+ ?$)", "", re.sub(r"\b(?:better|faster|farther|further|longer|higher|more [a-z]+ly)$", "", rest)).strip()
        do = f"{first} {rest}".strip()
        filled(CAN, rng, {"who": told(who), "many": told(who) if many else [], "do": told(do), "doing": told(f"{doing(first)} {rest}".strip()), "rival": rivals, "trade": trades, "treat": listed(memory, "solve_treats")}, put, 4)
        return out
    if (of := those(memory, claim)) is not None and of[2]:
        who, do, are = of
        filled(THOSE, rng, {"who": told(who), "do": told(do), "does": told(does(do)), "are": told(are)}, put, 4)
    return out


class Outcome(NamedTuple):
    """What one has to look at to see whether a guess is true, and what it is said to hang on."""

    look: str  # "how many eggs chickens lay"
    again: str  # "how many eggs they lay"
    hang: str  # "when they are happy"


def plain_form(memory: Memory, word: str) -> str:
    """The quality of which this is more: slow of "slower", happy of "happier", big of "bigger"."""
    for one_ in (word[:-3] + "y" if word.endswith("ier") else "", word[:-3] if len(word) > 5 and word[-3] == word[-4] else "", word[:-2], word[:-1]):
        if one_ and is_quality(memory, one_):
            return one_
    return ""


def is_quality(memory: Memory, word: str) -> bool:
    i = memory.find(word)
    return i is not None and memory.noun[i] < 0.3 and bool(memory.out("as", i)) and not memory.deeds("doer", word)


def outcome(memory: Memory, claim: str) -> Outcome | None:
    """What of a guess can be counted or measured: "chickens lay more eggs when they are happy" is seen from how many eggs they lay."""
    cut = next((m.start() for m in HANGS_ON.finditer(claim) if m.start()), len(claim))
    words, hang = spoken(claim[:cut]), re.split(r"\bthan\b", claim[cut:].strip())[0].strip()
    if not words or WHERE.search(claim[:cut]) or "can" in words:
        return None
    for k in range(1, len(words)):
        verb, before, rest = words[k], noun(memory, words[k - 1]), words[k + 1:]
        if before is None and words[k - 1] not in FOLK:
            continue
        who, many = " ".join(words[:k]), words[k - 1] in FOLK or memory.texts[before] != words[k - 1] or words[0] in OWN.values() and memory.cat[before] == PERSON
        they = "they" if many else "it"
        if verb in ("is", "are"):
            be, quality = "are" if many else "is", rest[-1] if rest else ""
            if quality in ("better", "worse", "good", "bad") and hang.startswith("at "):  # better at drawing
                return Outcome(f"how good {who} {be} {hang}", f"how good {they} {be} {hang}", "")
            if len(rest) == 2 and rest[0] in SELDOM:
                how = "often"
                return Outcome(f"how often {who} {be} {quality}", f"how often {they} {be} {quality}", hang)
            how = quality if quality and (len(rest) == 1 or rest[-2] in ("more", "less")) and is_quality(memory, quality) else plain_form(memory, quality)
            return Outcome(f"how {how} {who} {be}", f"how {how} {they} {be}", hang) if how else None
        if not rest and is_quality(memory, verb):  # "yellow classrooms make children awake"
            be = "are" if many else "is"
            return Outcome(f"how {verb} {who} {be}", f"how {verb} {they} {be}", hang)
        i = root(memory, verb)
        if i is None or verb in GRAMMAR or verb not in (memory.texts[i], does(memory.texts[i])) or memory.noun[i] >= 0.6 and (before is None or memory.texts[before] not in memory.deeds("doer", memory.texts[i])) or not (memory.deeds("doer", memory.texts[i]) or memory.deeds("feels", memory.texts[i])):
            continue
        name, last = memory.texts[i], rest[-1] if rest else ""
        if name in KNOWS and not rest and ASKS.match(hang):
            return None
        if len(rest) >= 2 and rest[0] in ("more", "less", "fewer") and not last.endswith("ly") and (what := noun(memory, last)) is not None:
            how, rest = f"{'much' if countable(memory, what) == 'mass' and memory.texts[what] == last else 'many'} {' '.join(rest[1:])}", []
        elif len(rest) >= 2 and rest[-2] in ("more", "less") and (last.endswith("ly") or last == "often"):
            how, rest = last, rest[:-2]
        elif last in HOW:
            how, rest = "good" if name in SEEMS and last in ("better", "worse") else HOW[last], rest[:-1]
        elif name in SEEMS and plain_form(memory, last):
            how, rest = plain_form(memory, last), rest[:-1]
        elif hang and not any(w in ("more", "less") for w in rest):
            how = ""
        else:
            return None
        does_ = " ".join([verb, *rest])
        return Outcome(*(f"how {how} {of} {does_}" if how else f"whether {of} {does_}" for of in (who, they)), hang)
    return None


def as_able(memory: Memory, claim: str) -> str:
    """What a whole kind is said to do is said to be possible: "goldfish recognize faces" is that goldfish can recognize faces."""
    words = claim.split()
    k = next((k for k, w in enumerate(words) if 0 < k < 4 and w not in GRAMMAR and (i := root(memory, w)) is not None and memory.texts[i] == w and memory.noun[i] < 0.5 and not is_quality(memory, w)
              and (memory.deeds("doer", w) or memory.deeds("feels", w)) and noun(memory, words[k - 1]) is not None), None)
    if k is None or k == len(words) - 1 or WHERE.search(" ".join(words[:k + 1])) or "can" in words or (hangs := HANGS_ON.search(claim)) and not (words[k] in KNOWS and hangs.start() == len(" ".join(words[:k + 1])) + 1) or not {"more", "less", "fewer", *HOW}.isdisjoint(words) or any(plain_form(memory, w) for w in words if w.endswith("er")):
        return ""
    return " ".join([*words[:k], "can", *words[k:]])


def tested(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """How one could find out whether it is so."""
    whole = guess(memory, text)[0]
    if out := able_to(memory, text, rng) or is_one(memory, text, rng) or by_a_kind(memory, whole, rng) or (by_a_kind(memory, able, rng) if (able := as_able(memory, whole)) else []):
        return out
    alone = ONLY.search(text) is not None
    measured = re.search(CAUSES.pattern.strip("^$"), text, re.I)  # "sunlight decides how much a flower grows"
    text = OF_WHAT.sub("", whole)
    pools, about = pools_of(memory, text, rng)
    told = [f for f in pools["living"] if f.clues.get("told")]
    before = set(meant(memory, HANGS.split(text, maxsplit=1)[0]))  # "a flower grows with water" is about flowers
    words = [noun(memory, w) if w not in GRAMMAR else None for w in spoken(text)]
    leads = {a for a, b in zip(words, words[1:]) if a in about and b in about}  # "a paper airplane" is an airplane
    subject = told[:1] or [Fill(of_many(memory, text, i), (i,)) for i in sorted((i for i in about if i not in leads), key=lambda i: i not in before)[:1]]
    if not subject:
        return []
    group = [f for f in subject if all(countable(memory, i) != "mass" and memory.texts[i] not in LONE for i in f.parts)]  # nobody has two skies
    who = {i for f in subject for i in f.parts}
    on = factor(memory, text, who)
    done = [] if (seen := outcome(memory, whole)) and is_quality(memory, seen.look.split()[1]) else [Fill(" ".join(w for w in d.said.split() if w not in MEASURED), tuple(i for i in (memory.ids.get(d.verb), d.what) if i is not None)) for d in deeds(memory, HANGS.split(text, maxsplit=1)[0]) if d.what not in who and d.what not in on]
    amount = lambda i: memory.texts[i] if countable(memory, i) == "mass" or memory.texts[i] in SENSED else more(memory, i)
    x = lambda of, said=lambda i: as_said(memory, text, i): [Fill(said(i), (i,), {"told": 1.0}) for i in of]
    sound = memory.ids.get("sound")
    if happens := condition(memory, whole):
        pools["cond"] = [Fill(happens, meant(memory, happens), {"told": 1.0})]
    if seen and measured and (measured["how"] or "").count(" ") == 1:
        seen = seen._replace(**{name: said.replace("whether ", f"{measured['how'].lower()} ", 1) for name, said in seen._asdict().items() if said.startswith("whether ")})
    if seen:
        pools |= {name: [Fill(said, meant(memory, said), {"told": 1.0})] for name, said in zip(("look", "again", "hang"), seen) if said} | {"treat": listed(memory, "solve_treats")}
    pools |= {"who": subject, "group": group, "able": [f for f in subject if all(memory.cat[i] in (ANIMAL, PERSON) or memory.texts[i] in ("robot", "alien", "ghost", "people", "animal", "creature", "pet") for i in f.parts)], "x": x([i for i in on if memory.cat[i] != PERSON]), "whom": x([i for i in on if memory.cat[i] == PERSON]), "more_x": x([i for i in on if as_said(memory, text, i).split()[0] not in THE_ONE], lambda i: ("much " if amount(i) == memory.texts[i] else "many ") + amount(i)),
              "the_x": x(on, lambda i: said if (said := as_said(memory, text, i)).split()[0] in THE_ONE - {"a", "an"} else f"the {said.removeprefix('a ').removeprefix('an ')}"),
              "heard": x([i for i in on if sound is not None and memory.near(i, sound) > HEARD]), "noise": listed(memory, "study_noises"), "solid": x([i for i in on if plain(memory, i) and memory.texts[i] not in SENSED], lambda i: as_said(memory, text, i).removeprefix("the ").removeprefix("a ").removeprefix("an ")), "do": done, "doing": [Fill(f"{doing(f.said.split()[0])} {f.said.partition(' ')[2]}".strip(), f.parts) for f in done], "stuff": listed(memory, "made_of"),
              "costume": [Fill(an(memory.texts[i]), (i,)) for i in who if memory.cat[i] in (ANIMAL, PERSON, PLANT)],
              "given": x([i for i in on if memory.cat[i] in (FOOD, ARTIFACT) and countable(memory, i) != "one" and not big(memory, i)]), "poured": x([i for i in on if countable(memory, i) == "mass" and memory.cat[i] in (FOOD, ARTIFACT, STUFF)], lambda i: memory.texts[i]),
              "else": listed(memory, "study_else") if alone else [], "stream": x([i for i in on if memory.texts[i] in named("study_streams")], lambda i: f"the {memory.texts[i]}")}
    out: list[Made] = []
    filled((*EXPERIMENT, *LOOK), rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues)), 4)
    return out
