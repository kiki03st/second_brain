"""What if something were done in another way, or there were more of it: people ate only soup, everybody sneezed at once, shells took the place
of coins, children ruled the world, dreams could be recorded, giants turned up, bread cost twice as much.

What follows comes from what the memory knows. Who eats only soup eats no bread, and bakers have to look for other work. What takes the
place of coins is needed for what coins are needed for and lies where they lie. Who rules is not hunted, and does what they always did. What turns up
does what it is told to do, and who fights it has work. The frames around that are by hand (source: design), in the tables `if_only`, `if_together` and so on
of `stage.toml`.

`read` tells what a sentence supposes, or None: whatever it does not know stays with `were.py`, `whatif.py` and `suppose.py`.
"""

import random
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import needed, suppose
from brain.calc.creative.forms import did, doing, done
from brain.calc.creative.memory import Memory
from brain.calc.creative.stage import FOOD, HARM, acts, animals, cast, countable, counted, far, heads, known, livers, more, named, noun, one, plain, root, some, tied, with_it, workers
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

NO = re.compile(r"\b(?:no|not|never|nobody|none|nothing|without|cannot|\w+n['’]t|no longer)\b")
CAN = r"(?:(?:could|can|would|will|had to|have to|has to|must|were allowed to|was allowed to|were able to|suddenly|all|just) )*"
ONLY = (re.compile(rf"^(?P<who>.+?) {CAN}(?:only|just) {CAN}(?P<verb>[a-z]+)(?P<small> (?:with|in|on|from|for|to|about))? (?P<what>.+)$"),
        re.compile(rf"^(?P<who>.+?) {CAN}(?P<verb>[a-z]+)(?P<small> (?:with|in|on|from|for|to|about))? only (?P<what>.+)$"))
BUT = re.compile(r"\bnothing (?:else )?(?:but|except|other than|than)\b")
SOME = re.compile(r"\b(?:only|just) (?:about |around )?(?:half|a (?:few|little|third|quarter|tenth|handful|single)|one|two|three|four|five|ten|once|twice)\b")  # so much, not that and nothing else
TOGETHER = re.compile(r"\b(?:(?:all )?at (?:exactly )?the (?:very )?same (?:time|moment|second|instant|hour)|all at once|at once|simultaneously|in unison|together)\b")
INSTEAD = (re.compile(r"^(?P<who>.+?) (?P<verb>[a-z]+)(?: (?:with|by|in|on|for))? (?P<new>.+?) (?:instead of|rather than|in place of) (?:with |by |in |on |for )?(?P<old>.+)$"),
           re.compile(r"^(?P<old>.+?) (?:was|were|is|are|got|had been|would be|could be) (?:all |suddenly )?(?:replaced|exchanged|swapped) (?:by|with|for) (?P<new>.+)$"),
           re.compile(r"^(?P<new>.+?) (?:replaced|took the place of|stood in for) (?P<old>.+)$"))
LIVED = re.compile(r"^(?:.+? )?(?:lived|live|lasted) (?:to be |for |only |until (?:they were )?)*(?P<long>twice as long|three times as long|ten times as long|(?:(?:a|two|three|five|ten) )?(?:hundred|thousand)(?: years)?(?: old)?|[1-9]\d\d+(?: years)?(?: old)?|half as long)$")
RULED = (re.compile(r"^(?P<what>.+?) (?:was|were|is|are|got|had been|would be|could be) (?:all |suddenly |only )*(?:ruled|run|led|governed|controlled|managed|headed|owned|guarded|taught) (?:only )?by (?P<who>.+)$"),
         re.compile(r"^(?P<who>.+?) (?:suddenly |all )*(?:ruled|ran|led|governed|controlled|managed|owned|(?:was|were|are|is) in charge of|took over|took charge of|became (?:the )?(?:rulers|masters|kings|leaders|owners) of) (?P<what>.+)$"))
POSSIBLE = re.compile(r"^(?P<what>.+?) (?:could|can) (?:now |suddenly |all |also )*be (?P<verb>[a-z]+)(?: (?:and|or|,) (?P<then>[a-z]+))?(?: (?:like|as|on|in|at|by|for|to|from|with|online|again|everywhere|forever).*)?$")
THERE = re.compile(r"^(?P<what>.+?) (?:suddenly |really |actually |all )*(?:(?:was|were|became|turned|turned out to be|came) real|existed|came to life|came alive|appeared|turned up|showed up|lived among us|lived (?:here|on earth|next door)|"
                   r"landed(?: on earth)?|came to earth|came to visit|came back|returned|moved in(?: next door)?|visited (?:us|earth|the earth))$")
AMOUNT = re.compile(r"^(?P<what>.+?) (?:suddenly |all |just )*(?P<how>doubled|tripled|quadrupled|rose|increased|soared|exploded|went up|halved|fell|dropped|decreased|sank|went down|(?:was|were|became|got|cost|lasted) (?:only )?(?:twice|half|three times|ten times|"
                    r"a hundred times) (?:as|the)?.*)$")
SIZE = re.compile(r"\bas (?!many|much|expensive|cheap|common|frequent|rare)\w+")
LESS = re.compile(r"\b(?:halved|fell|dropped|decreased|sank|went down|half|short|small|low|cheap|little|few)\b")
END = re.compile(r"[,.?!;:]| and (?:then|what|how)\b| for (?:a|one) (?:day|week|month|year)$")
CRUEL = frozenset((*named("ill"), *named("cruel"), *named("hurting")))
SMALL = 0.3
TOOK = 8  # so many others come to mind


@dataclass(frozen=True)
class Way:
    """What is supposed: how ("only", "together", "instead", "ruled", "possible", "there", "up", "down"), of whom (nobody in particular: people), what is
    done, to what, and what it stands instead of or who rules."""

    how: str
    who: int | None = None
    verb: str = ""
    what: int | None = None
    other: int | None = None
    act: str = ""
    then: str = ""


def read(memory: Memory, text: str) -> Way | None:
    """What a sentence supposes, or None."""
    text = BUT.sub("only", " ".join(END.split(suppose.said(text).replace("everyone", "everybody"))[0].split()))

    def thing(words: str) -> int | None:
        got = [i for i in heads(memory, words) if memory.texts[i] not in suppose.FOLK and memory.texts[i] not in UNSAID and memory.texts[i] not in PERSONS]
        last = next((i for w in reversed(suppose.parts(words)) if w not in GRAMMAR and w not in suppose.FOLK and (i := noun(memory, w)) is not None), None)  # dreams, which nobody can picture
        return got[-1] if got else last if last is not None and memory.noun[last] > 0.45 and memory.texts[last] not in UNSAID and memory.texts[last] not in PERSONS else None

    def being(words: str) -> int | None:
        return next((i for w in reversed(suppose.parts(words)) if (i := noun(memory, w)) is not None and (i in cast(memory) or i in animals(memory) or i in workers(memory) or memory.texts[i] in named("everybody"))), None)

    def verb(word: str) -> str | None:
        i = root(memory, word) if word not in GRAMMAR else None
        return memory.texts[i] if i is not None and memory.noun[i] < 0.85 and memory.texts[i] not in HARM and memory.texts[i] not in UNSAID else None

    if m := AMOUNT.match(text):
        x = thing(m["what"].partition(" of ")[2] or m["what"]) if PRICES & set(suppose.parts(m["what"])) else thing(m["what"])
        measure = next((w for w in suppose.parts(m["what"]) if any(w in of or w.removesuffix("s") in of for of in MEASURES.values())), "")
        kind = next((k for k, of in MEASURES.items() if measure in of or measure.removesuffix("s") in of), "") if measure else "price" if re.search(r"\b(?:cost|expensive|cheap|dear)\b", m["how"]) else ""
        if kind or x is not None and not SIZE.search(m["how"]):  # how big or how long it is, `were.py` knows
            return Way("down" if LESS.search(m["how"]) else "up", what=x, act=kind)
    if (m := LIVED.match(text)) and (LIFE.search(text) or not heads(memory, text)):
        return Way("down" if LESS.search(m["long"]) else "up", act="life")
    for pattern in INSTEAD:
        if (m := pattern.match(text)) and (new := thing(m["new"])) is not None and (old := thing(m["old"])) is not None and new != old:
            return Way("instead", what=new, other=old, verb=(verb(m.groupdict().get("verb") or "") or "") if "verb" in m.groupdict() else "")
    if NO.search(text):
        return None
    for pattern in RULED:
        if (m := pattern.match(text)) and (what := thing(m["what"])) is not None and (who := being(m["who"]) or thing(m["who"])) is not None and countable(memory, who) != "mass":
            return Way("ruled", who=who, what=what)
    if (m := TOGETHER.search(text)) and (act := suppose.CAN.split(text[: m.start()])[-1].split()):
        k = next((k for k, w in enumerate(act) if (k or w not in suppose.FOLK) and w not in ("everybody", "all", "people", "the", "world") and verb(w)), None)
        if k is not None:
            return Way("together", who=being(" ".join(w for w in act[:k] if w not in suppose.FOLK)), verb=verb(act[k]), act=" ".join([verb(act[k]), *act[k + 1:]]))
    if (m := POSSIBLE.match(text)) and (x := thing(m["what"])) is not None and x not in cast(memory) and x not in animals(memory) and (does := verb(m["verb"])):
        return Way("possible", verb=does, what=x, then=verb(m["then"]) or "" if m["then"] else "")
    if (m := THERE.match(text)) and (x := being(m["what"])) is not None and memory.texts[x] not in named("everybody"):
        return Way("there", what=x)
    for pattern in ONLY if not SOME.search(text) else ():
        if (m := pattern.match(text)) and not suppose.WHEN.search(m["what"]) and (does := verb(m["verb"])) and (x := thing(m["what"])) is not None:
            small = (m["small"] or "").strip()
            return Way("only", who=being(m["who"]) if suppose.FOLK.isdisjoint(suppose.parts(m["who"])) else None, verb=f"{does} {small}".strip(), what=x)
    return None


MEASURES = {"price": frozenset("price cost rent tax fee fare toll bill".split()), "pay": frozenset("wage salary income pay pension allowance".split()),
            "life": frozenset("life lives lifespan lifetime childhood youth".split()), "free": frozenset("vacation holiday weekend break".split()), "people": frozenset("population humanity mankind".split())}
LIFE = re.compile(r"\b(?:life|lives|lifespan|lifetime|people|everybody|humans?|we|persons?|you)\b")
PRICES = MEASURES["price"] | {"prices", "costs", "rents", "taxes", "fees", "fares", "tolls", "bills"}


def follows(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    {"only": only, "together": together, "instead": instead, "ruled": ruled, "possible": possible, "there": there, "up": amount, "down": amount}[new.how](memory, new, put, rng)


@lru_cache(maxsize=1024)
def ways_of(memory: Memory, who: int) -> tuple[tuple[float, str, int], ...]:
    """What they do, as far as it takes nobody and nothing else: cows moo, ghosts vanish."""
    alone, got = memory.deeds("alone", ""), []
    for act, w in memory.deeds("does", memory.texts[who]).items():
        i = memory.ids.get(act)
        if i is not None and act in alone and memory.noun[i] < 0.6 and memory.conc[i] < 4.5 and w > 1.0 and {act}.isdisjoint(HARM | UNSAID | CRUEL):
            got.append((min(1.0, w / 4), act, i))
    return tuple(sorted(got, key=lambda g: (-g[0], g[1])))


def said(key: str) -> tuple[tuple[str, str], ...]:
    """A table of what follows: the name of each frame, what is said."""
    return tuple(tuple(f.split(": ", 1)) for f in named(key) if f)


def tell(key: str, put: Callable[..., None], fields: dict[str, str], parts, strong: float, **clues: float) -> None:
    """Every frame of the table that asks for nothing that is not there."""
    for way, words in said(key):
        slots = set(re.findall(r"\{(\w+)\}", words))
        if slots <= fields.keys():
            put(way, words.format(**fields), parts, strong, **clues)


def names(memory: Memory, thing: int) -> dict[str, str]:
    """How it is spoken of, as many and as one, and whether there are or is."""
    mass = countable(memory, thing) == "mass"
    return {"them": more(memory, thing), "one": memory.texts[thing] if mass else one(memory, thing), "are": "is" if mass else "are", "it": "it" if mass else "them"}


@lru_cache(maxsize=1024)
def taken(memory: Memory, verb: str, but: int) -> tuple[tuple[float, int], ...]:
    """What else that is done to, the everyday things first."""
    small = verb.split(" ")[0]
    got = ((min(1.0, w / 4) * min(1.0, memory.freq[i] / 4), i) for name, w in memory.deeds("taker", small).items() if (i := memory.ids.get(name)) is not None and i != but
           and plain(memory, i) and memory.conc[i] > 4.4 and (memory.cat[i] == memory.cat[but]))
    return tuple(sorted(got, key=lambda x: (-x[0], x[1])))[:TOOK]


def only(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x, verb, who = new.what, new.verb, "people" if new.who is None else more(memory, new.who)
    mine = {f"new_{k}": v for k, v in names(memory, x).items()} | {"act": verb, "who": who, "doing": f"{doing(verb.split(' ')[0])} {verb.partition(' ')[2]}".strip()}
    tell("if_only", put, mine, (x,), 0.4)
    if memory.cat[x] == FOOD:
        tell("if_only_food", put, mine, (x,), 0.45)
    for share, i in taken(memory, verb, x):
        clues = {"fit": share, "near": max(0.0, memory.near(x, i))}
        tell("if_no_other", put, mine | names(memory, i), (i,), 0.3 + 0.6 * share, **clues)
        for sure, w in livers(memory, i)[:2]:
            put("other work", f"{more(memory, w)} would have to look for other work", (w, i), 0.4 + 0.5 * share * sure, sure=sure, **clues)
    for sure, w in livers(memory, x)[:4]:
        put("rich", f"{more(memory, w)} would be the richest people in town", (w,), 0.4 + 0.4 * sure, sure=sure)
    brought(memory, x, put)


def brought(memory: Memory, x: int, put: Callable[..., None], way: str = "everybody has") -> None:
    """What comes of it, there is more of that now: cavities of sugar."""
    sources = [(1.0, x), *((0.8, i) for i in memory.out("made", x) if memory.cat[i] == FOOD)]
    for share, i in sources:
        for name, w in memory.deeds("brings", memory.texts[i]).items():
            y = memory.ids.get(name)
            if y is not None and name not in named("weak") and y != x and memory.near(i, y) > SMALL:
                put(way, f"there would be more {more(memory, y) if counted(memory, y) else name}", (y,), 0.3 + 0.6 * share * min(1.0, w / 0.15), sure=share * min(1.0, w / 0.15), near=max(0.0, memory.near(x, y)))


def together(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    who, act, verb = "people" if new.who is None else more(memory, new.who), new.act, new.verb
    rest = act.partition(" ")[2]
    fields = {"who": who, "act": act, "doing": f"{doing(verb)} {rest}".strip(), "did": f"{did(verb)} {rest}".strip()}
    x = memory.ids.get(verb)
    about = (x,) if x is not None else ()
    tell("if_together", put, fields, about, 0.4)
    for kind in ("loud", "shaking", "still"):
        if verb in named(f"done_{kind}"):
            tell(f"if_{kind}", put, fields, about, 0.5)
    for share, i in needed.takes(memory, verb):
        tell("if_runs_out", put, fields | names(memory, i), (i,), 0.3 + 0.6 * share, sure=share, near=max(0.0, memory.near(i, x)) if x is not None else 0.0)
    for then, n in memory.deeds("then", act).items() or memory.deeds("then", verb).items():
        put("then all", f"then everybody would {then} at the same time, too" if new.who is None else f"then the {who} would {then}", known(memory, [w for w in then.split() if w not in GRAMMAR]), 0.3 + 0.5 * min(1.0, n / 3), told=min(1.0, n / 3))
    if verb in named("done_still") or new.who is None:  # nobody does what others need
        for w, does, y, share in some(rng, duties(memory), 16):
            put("nobody left", f"nobody would be left to {does} the {more(memory, y)}", (w, y), 0.3 + 0.4 * share, sure=share)


@lru_cache(maxsize=8)
def duties(memory: Memory) -> tuple[tuple[int, str, int, float], ...]:
    """What somebody does for others by trade: a pilot flies the plane."""
    out = []
    for w in workers(memory):
        got = []
        for deed, n in memory.deeds("deed", memory.texts[w]).items():
            does, _, what = deed.partition(" ")
            verb, y = memory.ids.get(does), memory.ids.get(what)
            if verb is not None and y is not None and memory.noun[verb] < 0.5 and memory.freq[verb] > 2 and does not in HARM and memory.conc[y] > 4 and what not in UNSAID and what not in PERSONS and memory.near(w, y) > 0.35 and n > 1:
                got.append((n * memory.near(w, y), does, y, min(1.0, n / 6)))
        out += [(w, does, y, share) for _, does, y, share in sorted(got, key=lambda g: (-g[0], g[1]))[:1]]
    return tuple(out)


def instead(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x, old = new.what, new.other
    fields = names(memory, x) | {f"old_{k}": v for k, v in names(memory, old).items()} | {"name": memory.texts[x], "old_name": memory.texts[old]}
    tell("if_instead", put, fields, (x,), 0.4, far=far(memory, x, (old,)))
    for p in needed.purposes(memory, old):
        put("needed for", f"people would need {fields['them']} to {p.act}", (x, *known(memory, [w for w in p.act.split() if w not in GRAMMAR])), 0.3 + 0.7 * p.said, told=p.said, near=p.near)
    for i in memory.things:
        if (w := memory.deeds("in", memory.texts[i]).get(memory.texts[old])) and plain(memory, i) and i not in (x, old) and memory.near(i, old) > SMALL:
            put("lies there", f"there would be {fields['them']} in every {memory.texts[i]}", (x, i), 0.3 + 0.6 * min(1.0, w / 5), sure=min(1.0, w / 5), near=max(0.0, memory.near(i, old)), far=far(memory, i, (x,)))
    for sure, w in livers(memory, old)[:6]:
        put("new to them", f"{more(memory, w)} would have to learn everything about {fields['them']}", (w, x), 0.3 + 0.5 * sure, sure=sure, far=far(memory, w, (x,)))
    for fit, act in acts(memory, old)[:10]:
        verb = act.split(" ")[0]
        put("done with", f"people would {with_it(act, fields['them'])}", (x, *known(memory, [verb])), 0.3 + 0.5 * fit, fit=fit, near=max((max(0.0, memory.near(x, i)) for i in known(memory, [verb])), default=0.0))
    for i in where(memory, x)[:6]:
        put("found there", f"the {more(memory, i)} would be full of people looking for {fields['them']}", (i, x), 0.6, near=max(0.0, memory.near(i, x)))


@lru_cache(maxsize=1024)
def where(memory: Memory, thing: int) -> tuple[int, ...]:
    """The places outside where it lies."""
    name = memory.texts[thing]
    got = [(memory.deeds(kind, memory.texts[i]).get(name, 0.0) * max(0.0, memory.near(i, thing)), i) for kind in ("in", "on") for i in known(memory, named("places") + named("outside"))]
    return tuple(dict.fromkeys(i for w, i in sorted(got, key=lambda x: (-x[0], x[1])) if w > 0.4))


def ruled(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    y, x = new.who, new.what
    place = f"the {memory.texts[x]}" if x is not None and memory.texts[x] in named("lone") else more(memory, x) if x is not None else "everything"
    fields = {"rulers": more(memory, y), "ruler": one(memory, y), "place": place, "name": memory.texts[y]}
    tell("if_ruled", put, fields, (y,), 0.4, far=far(memory, y, (x,)) if x is not None else 0.0)
    never = UNSAID | HARM | CRUEL if y not in animals(memory) else UNSAID | {"rape", "molest", "grope", "fondle"}
    for act, w in memory.deeds("done", memory.texts[y]).items():
        i = memory.ids.get(act.split(" ")[0])
        if i is not None and w > 1.5 and memory.noun[i] < 0.6 and act.split(" ")[0] not in named("honours") and never.isdisjoint(act.split(" ")):
            put("no longer allowed", f"it would be forbidden to {with_it(act, fields['rulers'])}", (y, i), 0.3 + 0.6 * min(1.0, w / 5), fit=min(1.0, w / 5))
    for share, act, i in ways_of(memory, y):
        tell("if_ruler_does", put, fields | {"act": act, "doing": doing(act)}, (y, i), 0.3 + 0.6 * share, fit=share)
    for i in fond(memory, y)[:6] if y in cast(memory) or y in animals(memory) or y in workers(memory) else ():  # a computer eats nothing
        tell("if_ruler_likes", put, fields | names(memory, i), (y, i), 0.3 + 0.6 * tied(memory, y, i), tie=tied(memory, y, i))


@lru_cache(maxsize=1024)
def fond(memory: Memory, who: int) -> tuple[int, ...]:
    """What they like to eat, as far as one is thought of with the other. Meat is nothing for a cow."""
    name = memory.texts[who]
    eats = who not in animals(memory) or name in named("foes") + named("eat_meat")
    got = [(tied(memory, who, i), i) for i in memory.things if memory.cat[i] == FOOD and plain(memory, i) and (eats or not set(memory.texts[i].split(" ")) & set(named("meats")))
           and (who not in animals(memory) or not {name, "food"} & set(memory.texts[i].split(" "))) and (who in animals(memory) or "food" not in memory.texts[i].split(" "))]
    return tuple(i for w, i in sorted(got, key=lambda x: (-x[0], x[1])) if w > (SMALL if who in animals(memory) else 0.5))[:TOOK]


def possible(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x = new.what
    for verb in filter(None, dict.fromkeys((new.verb, new.then))):
        i = memory.ids.get(verb)
        fields = names(memory, x) | {"act": verb, "doing": doing(verb), "done": done(verb), "name": memory.texts[x]}
        tell("if_possible", put, fields, (x,), 0.45)
        for kind in ("kept", "traded"):
            if verb in named(f"done_{kind}"):
                tell(f"if_{kind}", put, fields, (x,), 0.55)
        does = [(min(1.0, w / 4), j) for name, w in memory.deeds("doer", verb).items() if (j := memory.ids.get(name)) is not None and j in workers(memory)]
        for w, j in sorted(does, key=lambda t: (-t[0], t[1]))[:6]:
            put("does it for a living", f"{more(memory, j)} would {verb} {fields['them']} for a living", (j, x), 0.3 + 0.6 * w, sure=w, near=max(0.0, memory.near(j, i)) if i is not None else 0.0)


def there(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x = new.what
    fields = names(memory, x) | {"name": memory.texts[x]}
    tell("if_there", put, fields, (x,), 0.45)
    for share, act, i in ways_of(memory, x):
        tell("if_there_does", put, fields | {"act": act, "doing": doing(act)}, (x, i), 0.3 + 0.6 * share, fit=share)
    for sure, w in livers(memory, x)[:5]:
        put("work for them", f"{more(memory, w)} would have more work than ever", (w,), 0.4 + 0.4 * sure, sure=sure)
    for i in fond(memory, x)[:4]:
        put("shops sell", f"shops would sell {more(memory, i)} for {fields['them']}", (i, x), 0.3 + 0.5 * tied(memory, x, i), tie=tied(memory, x, i))


def amount(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x, kind = new.what, new.act or "thing"
    key = f"if_{new.how}_{kind}"
    fields = names(memory, x) | {"name": memory.texts[x]} if x is not None else {}
    if kind == "price" and x is not None:
        fields["use"] = needed.handled(memory, x, fields["them"])
        fields |= {"single": memory.texts[x]} if countable(memory, x) == "one" else {}
    tell(key, put, fields, (x,) if x is not None else (), 0.45)
    if kind in ("life", "free", "pay") and new.how == "up":
        for act, n in some(rng, list(memory.deeds("leisure", "").items()), needed.MANY):
            tell(f"{key}_other", put, fields | {"other": act, "doing": f"{doing(act.partition(' ')[0])} {act.partition(' ')[2]}".strip()}, known(memory, [w for w in act.split() if w not in GRAMMAR]), 0.3 + 0.3 * min(1.0, n / 3), told=min(1.0, n / 3))
    if kind == "price" and x is not None:
        for works, i in needed.stand_ins(memory, x)[:8] if new.how == "up" else ():
            put("cheaper", f"people would use {more(memory, i)} instead of {fields['them']}", (i,), 0.3 + 0.6 * works, works=works)
        for sure, w in livers(memory, x)[:3]:
            put("rich" if new.how == "up" else "other work", f"{more(memory, w)} would {'be the richest people in town' if new.how == 'up' else 'have to look for other work'}", (w,), 0.4 + 0.4 * sure, sure=sure)
