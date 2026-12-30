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

from brain.calc.creative.forms import an, doing
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import NOT, Scene, deeds, done_to, named_so, read, spoken, unknown
from brain.calc.creative.slots import Fill, filled, frames, listed, meant
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BUILT, FOOD, NATURE, OWN, PLACE, PLANT, animals, around, big, clean, countable, far, heads, known, more, named, noun, one, plain, root, some, tales,
                                       tied, workers)
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

RESEARCH, NEVER, ALSO, EXPERIMENT, ABILITY, ROLE = (frames(key) for key in ("research", "research_never", "research_also", "experiment", "experiment_one", "experiment_is"))
ANYWHERE = tuple((way, there) for way, frame in RESEARCH if " there" not in (there := frame.replace("{living} there", "{living}")) and "{things}" not in there and "{mystery}" not in there)
CLAIM = re.compile(r"(?:^|(?<=[.!?] ))(?P<who>[A-Za-z' ]*?)\b(?:(?:thinks?|believes?|suspects?|guess(?:es)?|assumes?|claims?|says?|hypothesi[sz]es?|supposes?|wonders?|has a theory|have a theory)|(?:is|are) sure|has the feeling|have the feeling|have noticed|has noticed)\b"
                   r"(?: (?:that|whether|if))? (?P<claim>[^.?!]+)", re.I)  # "you think that …", "your uncle says that …"
ASKED = re.compile(r"^\s*(?:how|what|which|design|describe|find|name|think of|suggest)\b", re.I)  # that is the task and no guess
CAUSES = re.compile(r"^(?P<x>.+?) (?:(?:can|could|may|might|will|would) )?(?:determines?|affects?|influences?|decides?|controls?) (?:(?:how(?: (?:much|many|well|fast|long|often|big|tall|happy|good))?|whether|when|if|what) )?(?P<y>.+)$", re.I)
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
UNTOUCHED = re.compile(r"\b(?:nobody|no one|no human|no person|no man)\b[^.,;?!]*\b(?:ever|yet)\b", re.I)  # "a cave that nobody has ever entered"
ANYBODY = frozenset("somebody someone something anybody anyone anything everybody everyone everything nobody nothing time way day".split())
ALL = frozenset(("people", "person", "everybody", "everyone", "nobody"))
WHERE = re.compile(r"\b(?:where|in which|on which|who|that|which)\b", re.I)
BY_ITSELF = frozenset("rain snow hail thunder storm drizzle freeze thaw".split())  # nobody does so
THE_ONE = frozenset(("the", "a", "an", "all", "these", "those", *OWN.values()))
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
    text = UNTOUCHED.sub("", text)
    out = [Fill("people" if w in ALL else w if w.endswith("s") or w in ("children", "men", "women") else more(memory, i), (i,), {"told": 1.0})
           for w in dict.fromkeys("people" if w in GROUPS else w for w in spoken(text)) if w in FOLK and (i := noun(memory, "people" if w in ALL else w)) is not None]
    out += [Fill(of_many(memory, text, i), (i,), {"told": 1.0}) for i in about if memory.cat[i] == ANIMAL or memory.texts[i] in ("robot", "alien", "ghost", "animal", "creature", "pet")]
    ties = {b: max((tied(memory, b, a) for a in about), default=0.0) for b in animals(memory)}
    out += [Fill(more(memory, b), (b,), {"tie": ties[b]}) for b in sorted(ties, key=lambda b: (-ties[b], b))[:8]]
    return out


def odd(memory: Memory, text: str) -> tuple[str, bool, int | None] | None:
    """What they do there that others do not, or do not do, and who does it where that is told: "a village where nobody sleeps", "a robot that
    can dream". That it never rains there is nothing anybody does, and in "all the clocks are wrong" nobody clocks anything."""
    for m in WHERE.finditer(text):
        words = spoken(re.split(r"[.,;?!]", text[m.end() :])[0])
        if "ever" in words or "yet" in words:  # where nobody has ever been nobody lives
            continue
        for k, w in enumerate(words):
            verb = root(memory, w) if w not in GRAMMAR and w not in NOT and w not in FOLK else None
            if verb is None or memory.texts[verb] in BY_ITSELF or words[k - 1 : k] and words[k - 1] in THE_ONE or not (memory.deeds("feels", memory.texts[verb]) or memory.deeds("doer", memory.texts[verb])):
                continue
            what, said = done_to(memory, words[k + 1 :])
            who = next(iter(heads(memory, " ".join(spoken(text[: m.start()])[-3:]))[::-1]), None) if m[0].lower() in ("that", "who", "which") else None
            return " ".join([memory.texts[verb], *said]), any(b in NOT or b == "no" or b.endswith("n't") for b in words[:k]), who
    return None


def somewhere(memory: Memory, text: str, about: tuple[int, ...]) -> bool:
    """Is a place told of, where others live too?"""
    return any(memory.cat[i] in (PLACE, NATURE) or memory.texts[i] in BUILT for i in about) or re.search(r"\b(?:where|in which|on which|there)\b", text, re.I) is not None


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
        "it": [Fill(memory.texts[i], (i,), {"told": 1.0}) for i in about], "human": listed(memory, "study_human"), "lack": listed(memory, "study_lack"), "mystery": listed(memory, "study_mystery"),
        "new": [Fill(one(memory, i), (i,), {"far": far(memory, i, about)}) for i in some(rng, others, 12)], "trade": [Fill(one(memory, w), (w,), {"tie": max((max(0.0, memory.near(w, a)) for a in about), default=0.0)}) for w in some(rng, workers(memory), 12)],
        "being": [Fill(one(memory, i), (i,)) for i in some(rng, tales(memory), 6)], "count": listed(memory, "study_count"),
    }
    return pools, about


def researched(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """What one could want to find out there."""
    out: list[Made] = []
    if unknown(memory, text):
        return out
    pools, about = pools_of(memory, text, rng)

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said) + "?", way, tuple(parts), max(1e-6, strong), clues))

    if somewhere(memory, text, about):
        filled(RESEARCH, rng, pools, put, 4)
    else:  # "a machine that can smell" is told of, but no place where others live
        pools["living"] = [f for f in pools["living"] if f.clues.get("told")]
        filled(ANYWHERE, rng, pools, put, 4)
    if (strange := odd(memory, text)) is not None:
        do, none, who = strange
        told = [f for f in pools["living"] if f.clues.get("told") and (who is None or who in f.parts)]
        if not told and who is not None:  # "a machine that can smell", "a family that lives on a ship"
            told = [Fill("people" if memory.texts[who] in GROUPS else more(memory, who), (who,), {"told": 1.0})]
        first, _, rest = do.partition(" ")
        done = set(meant(memory, do))
        own = {"do": [Fill(do, meant(memory, do), {"told": 1.0})], "doing": [Fill(f"{doing(first)} {rest}".strip(), meant(memory, do), {"told": 1.0})], "living": [f for f in told or pools["living"] if done.isdisjoint(f.parts)]}
        filled(NEVER if none else ALSO, rng, pools | own, put, 3)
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
    claim = re.sub(r"^(?:only|just) ", "", claim.strip(), flags=re.I)
    if (m := CAUSES.match(claim)) and heads(memory, m["y"]):
        return f"{m['y']} with {m['x']}", who
    if (m := MAKES.match(claim)) and noun(memory, m["of"].lower()) is not None and m["how"].lower() not in GRAMMAR and (m["how"].endswith("er") or root(memory, m["how"].lower()) is not None or (i := memory.find(m["how"].lower())) is not None and memory.noun[i] < 0.4):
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


def tested(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    """How one could find out whether it is so."""
    if out := able_to(memory, text, rng) or is_one(memory, text, rng):
        return out
    alone = ONLY.search(text) is not None
    text = guess(memory, text)[0]
    pools, about = pools_of(memory, text, rng)
    told = [f for f in pools["living"] if f.clues.get("told")]
    before = set(meant(memory, HANGS.split(text, maxsplit=1)[0]))  # "a flower grows with water" is about flowers
    subject = told[:1] or [Fill(of_many(memory, text, i), (i,)) for i in sorted(about, key=lambda i: i not in before)[:1]]
    if not subject:
        return []
    who = {i for f in subject for i in f.parts}
    on = factor(memory, text, who)
    done = [Fill(" ".join(w for w in d.said.split() if w not in MEASURED), tuple(i for i in (memory.ids.get(d.verb), d.what) if i is not None)) for d in deeds(memory, HANGS.split(text, maxsplit=1)[0]) if d.what not in who and d.what not in on]
    amount = lambda i: memory.texts[i] if countable(memory, i) == "mass" or memory.texts[i] in SENSED else more(memory, i)
    x = lambda of, said=lambda i: as_said(memory, text, i): [Fill(said(i), (i,), {"told": 1.0}) for i in of]
    sound = memory.ids.get("sound")
    if happens := condition(memory, text):
        pools["cond"] = [Fill(happens, meant(memory, happens), {"told": 1.0})]
    pools |= {"who": subject, "able": [f for f in subject if all(memory.cat[i] in (ANIMAL, PERSON) or memory.texts[i] in ("robot", "alien", "ghost", "people", "animal", "creature", "pet") for i in f.parts)], "x": x([i for i in on if memory.cat[i] != PERSON]), "whom": x([i for i in on if memory.cat[i] == PERSON]), "more_x": x([i for i in on if as_said(memory, text, i).split()[0] not in THE_ONE], lambda i: ("much " if amount(i) == memory.texts[i] else "many ") + amount(i)),
              "the_x": x(on, lambda i: said if (said := as_said(memory, text, i)).split()[0] in THE_ONE - {"a", "an"} else f"the {said.removeprefix('a ').removeprefix('an ')}"),
              "heard": x([i for i in on if sound is not None and memory.near(i, sound) > HEARD]), "noise": listed(memory, "study_noises"), "solid": x([i for i in on if plain(memory, i) and memory.texts[i] not in SENSED], lambda i: as_said(memory, text, i).removeprefix("the ").removeprefix("a ").removeprefix("an ")), "do": done, "doing": [Fill(f"{doing(f.said.split()[0])} {f.said.partition(' ')[2]}".strip(), f.parts) for f in done], "stuff": listed(memory, "made_of"),
              "costume": [Fill(an(memory.texts[i]), (i,)) for i in who if memory.cat[i] in (ANIMAL, PERSON, PLANT)],
              "else": listed(memory, "study_else") if alone else [], "stream": x([i for i in on if memory.texts[i] in named("study_streams")], lambda i: f"the {memory.texts[i]}")}
    out: list[Made] = []
    filled(EXPERIMENT, rng, pools, lambda way, said, parts, strong, **clues: out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues)), 4)
    return out
