"""What if something were so that never was: "cats could talk", "clouds had strings", "the moon were made of cheese".

What follows comes in frames by hand (source: design). Where somebody can do what they never could, there are signs against it, others take
lessons in it, a championship is held, it is done where nobody would expect it, who could always do it feels special no longer, and
there are prizes, licenses and an opera (the table `if_can` of `stage.toml`). Where something has what it never had, that serves as
something, is pulled, washed or mended by somebody, becomes a trade, is forbidden, is stolen, and others want it, too. What is made of
something else is eaten, melts or breaks, smells of it, is made by other people and is sold beside other things. Who does what, what goes
with what and what else a thing could serve as comes from the memory.

`read` tells which of the three a sentence is. One that tells of a loss belongs to `whatif.py`.
"""

import random
import re
from collections.abc import Callable
from dataclasses import dataclass

from brain.calc.creative import needed, uses
from brain.calc.creative.forms import DID, VERB, did, doing, many
from brain.calc.creative.forms import done as participle
from brain.calc.creative.memory import Memory
from brain.calc.creative.stage import FOOD, NAMES, acts, animals, around, big, cast, countable, counted, far, heads, known, more, named, noun, one, plain, root, some, tied, with_it, workers
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, PERSONS, tokens

LESS = frozenset(  # one of them is in every loss
    "no without nobody none longer lost lose gone stopped vanished disappeared ran forgot forget forgotten not never cannot cant couldnt nothing cut half less fewer stop stops ended died dead extinct missing empty broke broken banned forbidden illegal unable".split())
WHERE = frozenset("in on at under over through into".split())  # an act with one of them is somewhere already
IF_CAN = tuple(tuple(f.split(": ", 1)) for f in named("if_can"))  # what follows where somebody can do something: its name, what is said
LONG = 7  # so many words of an act are told
A_NOUN = frozenset("a an the my your our his her their its this that of in on at with no some".split())  # what follows one of them is no verb
THEIRS = {"my": "their", "our": "their", "your": "their", "myself": "themselves", "ourselves": "themselves", "yourself": "themselves", "yourselves": "themselves", "me": "them", "us": "them", "you": "them"}
JUST = frozenset("suddenly all also now ever really just always only".split())
ALL_DAY = re.compile(r"\b(all (?:the )?(?:day|night|week|month|year|morning|afternoon|evening|spring|summer|autumn|winter|weekend|time)\b(?: long)?)")
WHEN = re.compile(rf"{ALL_DAY.pattern}|\b(?:every|each|at night|at noon|at midnight|forever|for a|for the|in the (?:morning|afternoon|evening)|once|twice)\b")
FOLK = frozenset("people everyone everybody human humans person persons somebody someone anyone anybody one we you they i he she society mankind humanity all us".split())  # nobody in particular
FALLS = re.compile(r"\bit (rained|snowed|hailed)\b(?= (?:in|on|at|every|all|for|inside|again|only|from|all)\b|\W*$)")  # and nothing is said that falls
THERE = re.compile(r"\bthere (?:was|were|is|are|would be)\b")
RULES = re.compile(r"\b(?:was|were|is|are) in charge of\b")
CAN = re.compile(r"\b(?:could|can|had to|have to|must|(?:was|were|are|is|became) able to|learned to|learnt to|knew how to)\b")
HAS = re.compile(r"\b(?:had|have|has|grew|got|wore|came with|(?:was|were) full of|(?:was|were) covered (?:in|with)|it (?:rained|snowed|hailed))\b")
MADE = re.compile(r"\b(?:(?:was|were|is|are) )?made (?:out )?of\b")
IS = re.compile(r"\b(?:was|were|is|are)\b")
DONE_TO = re.compile(r"(?:^|(?<=\bif ))(?P<what>(?:(?:all|every|each|the|most|our|your|their|a|an) )*[\w’'-]+(?: [\w’'-]+)?) (?P<be>was|were|got|had to be) (?P<verb>\w+) (?!of\b|to be\b|as\b|by (?!\w+ing\b|hand\b|lot\b))(?P<rest>[^?.!]+)", re.I)
END = frozenset("that which who where when while because so if as like than with without in on at to for from of and but or into onto through across based just rather about after before".split())  # an act too long to be told whole ends before one of them


@dataclass(frozen=True)
class New:
    """What is new: how ("can", "has", "made"), of whom or what (nobody in particular: everybody), and what: the word for doing it, the thing one has or
    the stuff. The act is what is done, in the words of the question."""

    how: str
    who: int | None
    what: int
    act: str = ""
    several: bool = False  # does the question speak of more than one of what one has?
    folk: bool = False  # is it people who have it?


def parts(text: str) -> list[str]:
    """Its words, and its numbers."""
    return re.findall(r"[a-z]+|\d+", text.lower().replace("'", "").replace("’", ""))


def said(text: str) -> str:
    """What comes after the "if" of a question, or all of it."""
    return text.lower().partition(" if ")[2] or text.lower()


def read(memory: Memory, text: str) -> New | None:
    """What a sentence supposes, or None where it cannot be told or something is lost."""
    text = said(text)
    if not LESS.isdisjoint(tokens(text)):
        return None

    text = RULES.sub("ruled", text)

    def last(part: str) -> int | None:
        return next((i for i in reversed(heads(memory, part)) if memory.texts[i] not in FOLK and memory.conc[i] > 4), None)

    def first(part: str) -> int | None:
        return next((i for i in heads(memory, part) if memory.texts[i] not in PERSONS), None)

    def doer(part: str) -> tuple[bool, int | None]:
        """Is it told who does it, and who: nobody in particular is None."""
        who = last(part)
        if who is None and FOLK.isdisjoint(tokens(part)):  # the wind
            who = next((i for w in reversed(tokens(part)) if w not in GRAMMAR and w not in PERSONS and (i := noun(memory, w)) is not None and memory.noun[i] > 0.5), None)
        return who is not None or not FOLK.isdisjoint(tokens(part)), who

    def of(who: int | None, got: int | None, words: str) -> New | None:
        several = got is not None and not re.search(rf"\b{re.escape(memory.texts[got])}\b", words)
        return New("has", who, got, several=several, folk=who is None and not FOLK.isdisjoint(tokens(words))) if got is not None and memory.conc[got] > 4.2 else None

    if m := MADE.search(text):
        x, stuff = last(text[: m.start()]), next((memory.ids[w] for w in tokens(text[m.end():]) if w in memory.ids and w not in GRAMMAR), None)
        return New("made", x, stuff) if x is not None and stuff is not None and x != stuff else None
    if (m := CAN.search(text)) and (act := done(memory, text[m.end():])) and not act[0].startswith("have "):
        there, who = doer(text[: m.start()])
        return New("can", who, act[1], theirs(act[0], who is not None)) if there else None
    if m := THERE.search(text):
        return of(None, first(text[m.end():]), text)
    if (m := FALLS.search(text)) and (falls := root(memory, m[1])) is not None:
        return New("has", None, falls)
    if m := HAS.search(text):
        if text[m.end():].startswith(" on "):  # what grows on trees is what the trees have
            return of(first(text[m.end():]), last(text[: m.start()]), text)
        return of(last(text[: m.start()]), first(text[m.end():]), text)
    if (m := DONE_TO.match(text)) and (x := doer(m["what"])[1]) is not None and x not in cast(memory) and (told := active(m, text)):
        text = told
    who = last(text)
    if (m := IS.search(text)) and (act := done(memory, "be" + text[m.end():])) and ((who := doer(text[: m.start()])[1]) is None or who in cast(memory)):
        return New("can", who, act[1], act[0])
    words = parts(text)
    for k, w in enumerate(words[1:], 1):
        verb = root(memory, w)
        as_before = DID.get(w) == w and memory.noun[verb] < 0.5 and words[k - 1] not in A_NOUN if verb is not None else False  # "people read books"
        if verb is not None and (w in VERB or w.endswith("ed") and memory.texts[verb] != w or as_before):
            act, (there, who) = done(memory, " ".join([memory.texts[verb], *words[k + 1:]])), doer(" ".join(words[:k]))
            return New("can", who, act[1], theirs(act[0], who is not None)) if act and there else None
    return None


def theirs(act: str, thing: bool) -> str:
    """A deed as said of others: "talk to your younger self" is "talk to their younger self", and an umbrella that follows you follows people."""
    return " ".join("people" if thing and w in ("me", "us", "you") else THEIRS.get(w, w) for w in act.split())


def done(memory: Memory, text: str) -> tuple[str, int] | None:
    """The act at the beginning of a text, "read minds", and the word for it: reading, or what one is: invisible."""
    words = [w for bit in ALL_DAY.split(text) for w in parts(bit) if w not in JUST or ALL_DAY.fullmatch(bit)]
    words = words if len(words) <= LONG else words[: next((k for k in range(LONG, 3, -1) if words[k] in END and words[k - 1] not in END), LONG)]
    if not words or words[0] != "be" and (words[0] in GRAMMAR and not (words[0] == "do" and len(words) > 2) or words[0] not in memory.ids):
        return None
    if words[0] == "be":
        what = next((memory.ids[w] for w in reversed(words[1:]) if w in memory.ids and w not in GRAMMAR), None)
    else:
        what = next((i for form in (doing(words[0]), words[0]) if (i := memory.ids.get(form)) is not None), None)
    return (" ".join(words), what) if what is not None else None


def active(m: re.Match[str], text: str) -> str | None:
    """What is done to a thing, told as what people do: "every task had to be done backwards", they had to do every task backwards."""
    word = m["verb"].lower()
    verb = VERB.get(word) or next((v for v in (word.removesuffix("ed"), word.removesuffix("d"), word[:-3], word.removesuffix("ied") + "y") if word.endswith("ed") and len(v) > 2 and participle(v) == word), None)
    if verb is None or not (FOLK - {"all"}).isdisjoint(tokens(m["what"])):
        return None
    return f"{text[: m.start()]}people {'had to ' + verb if m['be'].lower() == 'had to be' else did(verb)} {m['what']} {m['rest']}{text[m.end():]}"


def follows(memory: Memory, new: New, put: Callable[..., None], rng: random.Random) -> None:
    {"can": able, "has": has, "made": made_of}[new.how](memory, new, put, rng)


def able(memory: Memory, new: New, put: Callable[..., None], rng: random.Random) -> None:
    folk, act, verb, x = new.who is None, new.act, new.act.partition(" ")[0], new.what
    who, what = "people" if folk else more(memory, new.who), doing(act)
    banned = f"no {what}" if folk else f"no {what} {who}" if verb == act else f"no {who} {what}"
    for i in known(memory, named("notices")):
        put("sign", f'the {memory.texts[i]} would put up signs that say "{banned}"', (i,), 0.4, far=far(memory, i, (x,)))
    does = {i: min(1.0, w / 5) for name, w in memory.deeds("doer", verb).items() if (i := memory.ids.get(name)) is not None} if verb == act else {}
    for w in some(rng, [w for w in cast(memory) if w not in does and w != new.who], 24):
        them, clues = more(memory, w), {"tie": tied(memory, w, x), "far": far(memory, w, (x,))}
        put("lessons", f"{them} would take lessons in {what}{'' if folk else f' from {who}'}", (w,), 0.35, **clues)
        if folk:
            put("contest", f"there would be a world championship in {what} for {them}", (w,), 0.3, **clues)
    for i, w in sorted(does.items(), key=lambda kv: (-kv[1], kv[0])):
        if i in cast(memory) and w >= 0.4 and i != new.who:
            put("not special", f"{more(memory, i)} would no longer feel special", (i,), w, sure=w)
    able_to(memory, new, put, rng)
    for where in named("odd_places") if WHERE.isdisjoint(act.split(" ")) else ():
        put("there", f"{who} would {act} {where}", known(memory, where.split(" ")[-1:]), 0.25)
    put("asleep", f"{who} would {act} in their sleep", (), 0.3)
    fields = {"who": who, "act": act, "doing": what} | ({} if folk else {"one": one(memory, new.who), "name": memory.texts[new.who]})
    for way, words in IF_CAN:
        if way == "rather" and "sleep" in act.split(" ") or way == "complain" and WHEN.search(act) or folk and ("{one}" in words or "{name}" in words):
            continue
        for i in known(memory, named("rulers")) if "{ruler}" in words else (None,):
            put(way, words.format(**fields, ruler=one(memory, i) if i is not None else ""), (i,) if i is not None else (), 0.3)
    if verb in named("going") and verb == act:
        for where in [*named("abroad"), *some(rng, [f"the {r}" for r in named("rooms")], 8)]:
            put("away", f"{who} would {act} to {where}", known(memory, where.split(" ")[-1:]), 0.3)
    if verb in named("about") and verb == act and not folk:
        there = {i: w for i, w in around(memory, new.who).items() if counted(memory, i)}
        for i in sorted(there, key=lambda i: (-there[i], i))[:12]:
            put("about", f"{who} would {act} about {more(memory, i)} all day", (i,), there[i], sure=there[i])
    if not folk:
        trade(memory, x, 16, lambda i, near: put("new trade", f"{who} would find work as {more(memory, i)}", (i,), near, near=near))


def able_to(memory: Memory, new: New, put: Callable[..., None], rng: random.Random) -> None:
    """What they would do it for and what comes after it, and what nobody would need any more, and whose trade it was."""
    folk, act, (verb, _, rest) = new.who is None, new.act, new.act.partition(" ")
    if verb == "be":
        return
    for of in NAMES["acts"].values() if not folk else ():
        for frame in of["said"].split(";") if verb in of["of"].split() else ():
            way, said_ = frame.strip().split(": ", 1)
            put(way, said_.format(who=more(memory, new.who), name=memory.texts[new.who]), (new.who, new.what), 0.45)
    who, parts_ = "people" if folk else more(memory, new.who), lambda words: known(memory, [w for w in words.split() if w not in GRAMMAR])
    for kind, way, words in (("aims", "what for", f"{who} would {act} to {{}}"), ("then", "afterwards", f"after {doing(act)}, {who} would {{}}")) if folk else ():
        for b in needed.beside(memory, kind, verb, rest):
            put(way, words.format(b.act), parts_(b.act), 0.3 + 0.5 * b.sure, **b.clues)
    for sure, i in needed.takes(memory, verb, rest) if folk else ():
        put("no need", f"nobody would buy {more(memory, i)} any more", (i,), 0.3 + 0.5 * sure, sure=sure, far=far(memory, i, (new.what,)))
    does = [(min(1.0, w / 5), i) for name, w in memory.deeds("doer", verb).items() if (i := memory.ids.get(name)) is not None and i in workers(memory)] if folk and not rest else ()
    for share, w in sorted(does, key=lambda t: (-t[0], t[1]))[:6]:
        put("no work left", f"{more(memory, w)} would have to look for other work", (w,), 0.3 + 0.5 * share, sure=share, near=max(0.0, memory.near(w, new.what)))


def trade(memory: Memory, x: int, n: int, put: Callable[[int, float], None]) -> None:
    """The trades nearest to it."""
    fit = {i: max(0.0, memory.near(i, x)) for i in workers(memory)}
    for i in sorted(fit, key=lambda i: (-fit[i], i))[:n]:
        put(i, fit[i])


def siblings(memory: Memory, x: int, n: int) -> list[tuple[float, int]]:
    """Things or animals of its kind, the nearest first."""
    of = animals(memory) if x in animals(memory) else tuple(i for i, cat in memory.cat.items() if cat == memory.cat[x] and memory.noun[i] > 0.7 and memory.freq[i] > 1.8 and memory.conc[i] > 4.2 and counted(memory, i))
    return sorted(((near, i) for i in of if i != x and 0.3 < (near := memory.near(x, i)) < 0.8), key=lambda g: (-g[0], g[1]))[:n]


def has(memory: Memory, new: New, put: Callable[..., None], rng: random.Random) -> None:
    y, x = new.what, new.who
    mass = countable(memory, y) == "mass" and not new.several
    them, it = many(memory.texts[y]) if new.several else more(memory, y), "it" if mass else "them"
    for idea in uses.imagine(memory, y, IDEAL["uses"], enough=20):
        other = memory.ids[idea.thing]
        to = one(memory, other) if mass else more(memory, other)
        put("serves", f"the {them} would be used as {to}", (y, other), 0.6, works=uses.sure(memory, y, other), new=uses.worth(memory, y, other))
    for fit, verb in [x for x in acts(memory, y) if " " not in x[1]][:12]:
        does = [i for name in memory.deeds("doer", verb) if (i := memory.ids.get(name)) is not None and i in cast(memory) and i != x]
        for w in some(rng, does or cast(memory), 3):
            put("others do", f"{more(memory, w)} would {with_it(verb, f'the {them}')}", (w, *known(memory, [verb])), fit, fit=fit, tie=tied(memory, w, y), far=far(memory, w, (y,)))
        put("forbidden", f"it would be forbidden to {with_it(verb, f'the {them}')}", known(memory, [verb]), 0.6 * fit, fit=fit)
        trade(memory, y, 2, lambda i, near: put("for a living", f"{more(memory, i)} would {with_it(verb, f'the {them}')} for a living", (i, *known(memory, [verb])), fit * near, fit=fit, near=near))
    owner = "people" if new.folk else more(memory, x) if x is not None else None
    if owner:
        put("mends", f"doctors would have to learn how to mend {them}", (), 0.3)
        put("shows off", f"{owner} would show off their {them} at parties", (), 0.3)
        if not mass:
            put("sold abroad", f"thieves would steal {them} and sell them abroad", (), 0.3)
    for most in named("prized"):
        put("prized", f"there would be a contest for the {most} {them}", known(memory, most.split(" ")[-1:]), 0.4)
    for i in known(memory, named("garments")) if not mass else ():
        if i != y:
            put("dressed", f"shops would sell {more(memory, i)} for {them}", (i,), 0.4, near=max(0.0, memory.near(i, y)), far=far(memory, i, (y,)))
    for near, i in siblings(memory, x, 14) if x is not None else ():
        put("envy", f"{more(memory, i)} would want {them}, too", (i,), near, near=near)
    for w in some(rng, cast(memory), 12):
        put("stolen", f"{more(memory, w)} would steal {it} at night", (w,), 0.3, tie=tied(memory, w, y), far=far(memory, w, (y,)))


def made_of(memory: Memory, new: New, put: Callable[..., None], rng: random.Random) -> None:
    x, stuff = new.who, new.what
    y = memory.texts[stuff]
    food = memory.cat[stuff] == FOOD or y in named("eaten")
    lone = memory.texts[x] in named("lone")  # there is one of it for all
    them = f"the {memory.texts[x]}" if lone else more(memory, x)
    tie = {w: tied(memory, w, stuff) for w in cast(memory)}
    fond = sorted((w for w in tie if tie[w] > 0.2), key=lambda w: (-tie[w], w))[:10]
    for w in dict.fromkeys(fond + some(rng, cast(memory), 8)) if food else ():
        put("eaten", f"{more(memory, w)} would eat {them}", (w,), 0.3 + 0.5 * tie[w], tie=tie[w], far=far(memory, w, (x,)))
        if lone or big(memory, x):
            put("moved in", f"{more(memory, w)} would move {'to' if lone else 'into'} {them}", (w,), 0.3 + 0.5 * tie[w], tie=tie[w], far=far(memory, w, (x,)))
    if food:
        put("breakfast", f"people would have {them} for breakfast", (), 0.4)
        put("licked", f"children would lick {them}", (), 0.4)
        put("not to eat", f'there would be signs that say "do not eat {them}"', (), 0.4)
    put("smells", f"{them} would smell of {y}", (), 0.3)
    put("used up", f"there would be no {y} left for anything else", (), 0.3)
    if not lone:
        put("works of art", f"museums would collect {them} as works of art", (), 0.3)
        if x in memory.things:
            put("sounds", f"{them} would sound different when one knocks on them", (), 0.3)
    for ends in (e for key in ("melts", "breaks", "dissolves") if y in named(key) for e in named(f"it_{key}")):
        put("undone", f"{them} would {ends}", known(memory, ends.split(" ")[-1:]), 0.5)
    of_it = sorted((i for i in memory.into("made", stuff) if plain(memory, i) and i != x and counted(memory, i)), key=lambda i: (-memory.freq[i], i))
    for i in of_it[:8] if not lone else ():
        put("old ones", f"old {them} would be turned into {more(memory, i)}", (i,), 0.4, far=far(memory, i, (x,)))
    for mends in some(rng, named("mending"), 5) if not lone else ():
        by = known(memory, mends.split(" ")[-1:])
        put("mended", f"people would mend their {them} with {mends}", by, 0.35, near=max((max(0.0, memory.near(stuff, i)) for i in by), default=0.0))
    trade(memory, stuff, 8, lambda i, near: put("other makers", f"{more(memory, i)} would {'repair' if lone else 'make'} {them}", (i,), near, near=near))
    beside = {i: min(1.0, w / 0.1) for i, w in memory.out("assoc", stuff).items() if i != x and plain(memory, i) and memory.near(stuff, i) > 0.3}
    for i in sorted(beside, key=lambda i: (-beside[i], i))[:10]:
        other = more(memory, i) if counted(memory, i) else memory.texts[i]
        if lone:
            put("brought", f"astronauts would bring {other} to {them}", (i,), beside[i], sure=beside[i])
        elif not big(memory, x):
            put("beside", f"shops would sell {them} next to the {other}", (i,), beside[i], sure=beside[i])
