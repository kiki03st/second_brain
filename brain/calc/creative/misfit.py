"""Why somebody does an everyday thing to the wrong thing, in the wrong place or with the wrong tool: waters a stone, keeps shoes in the
refrigerator, paints a car with yogurt.

What is odd is the one piece that does not go with the others, and what would usually stand there tells the reason: the stone is taken for a
plant, the shoes are to be kept cold, the paint has run out, the closet is full. What one usually does a deed to and with, what a place is
there for and where a thing usually is come from the memory; how it is said is by hand (source: design), as are the reasons of any day for
a change, the wind and an empty battery, and for what nobody ever does (`why_avoided` and `everyday` in `stage.toml`).
"""

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import needed
from brain.calc.creative.forms import doing
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import ANIMAL, ARTIFACT, FOOD, HARM, NAMES, STUFF, THE, TIME, countable, more, named, noun, one, plain
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

PLACED = frozenset("in into on onto under at inside behind near through over".split())
WITH = frozenset("with using".split())
TELLS = frozenset("talk speak sing read write whisper explain".split())  # to a tree
AT = frozenset("in on under at inside behind near".split())  # where one stays
PUTS = frozenset("put keep leave store hide place lay hang stuff throw pack".split())  # deeds that only say where a thing is
TENDS = frozenset("water plant feed sow bury".split())  # who does so waits for something to grow
DONE_WITH = {verb: tool.replace("_", " ") for verb, tool in (pair.split(":") for pair in NAMES["done_with"].split())}
OFTEN = 3  # so many tell of it, and it is usual
AVOIDED, THERE, TOLD = (tuple(tuple(f.split(": ", 1)) for f in named(key)) for key in ("why_avoided", "why_there", "why_told"))  # why nobody ever does so, why somebody does it there, and why they talk to a thing: its name, what is said


@dataclass(frozen=True)
class Misfit:
    """A deed and its pieces: what it is done to, and where or with what."""

    verb: str
    thing: int | None
    them: str  # "it", or "them"
    where: int | None = None  # the place
    said: str = ""  # "in the refrigerator"
    tool: int | None = None
    told: bool = False  # it is talked to, sung to, read to


def pieces(memory: Memory, deed: str) -> Misfit | None:
    """The pieces of "put her shoes in the refrigerator"."""
    words = deed.lower().split()
    if len(words) < 2:
        return None
    parts: list[tuple[str, list[str]]] = [("", [])]
    told = words[0] in TELLS and "to" in words[1:]
    for w in words[words.index("to"):] if told else words[1:]:
        if w in PLACED | WITH:
            parts.append((w, []))
        elif w in ("every", "each", "all", "until", "when", "because", "and", "before", "after"):
            break
        else:
            parts[-1][1].append(w)

    def head(rest: list[str]) -> tuple[int, str] | None:
        got = [(i, w) for w in rest if w not in GRAMMAR and w not in PERSONS and (i := noun(memory, w)) is not None and memory.noun[i] > 0.5 and memory.conc[i] > 3.8 and memory.cat[i] != TIME]
        return got[-1] if got else None

    thing, where, tool, said = head(parts[0][1]), None, None, ""
    for prep, rest in parts[1:]:
        if (found := head(rest)) is not None:
            if prep in WITH:
                tool = found[0] if tool is None else tool
            elif where is None:
                where, said = found[0], f"{prep} the {found[1]}"
    if thing is None and where is None and tool is None:
        return None
    several = thing is not None and (thing[1] != memory.texts[thing[0]] or countable(memory, thing[0]) == "many")
    return Misfit(words[0], thing[0] if thing else None, "them" if several else "it", where, said, tool, told)


@lru_cache(maxsize=1024)
def usual(memory: Memory, verb: str) -> dict[int, float]:
    """What one usually does it to, 0 to 1: waters plants, feeds the dog."""
    seen: Counter[int] = Counter()
    for rows in (memory.db.execute("select distinct a, b from deed where kind = 'needs' and b like ?", (f"{verb} %",)), ((i, f"{verb} {' '.join(words)}") for i, words in needed.told_uses(memory).get(verb, ()))):
        for _, act in rows:
            rest = act.split()[1:]
            end = next((k for k, w in enumerate(rest) if w in PLACED | WITH or w in ("to", "from", "for", "of")), len(rest))
            what = next((i for w in reversed(rest[:end]) if w not in GRAMMAR and (i := noun(memory, w)) is not None), None)
            if what is not None:
                seen[what] += 1
    for name, w in memory.deeds("taker", verb).items():
        if (i := memory.ids.get(name)) is not None and i in seen:
            seen[i] += 1
    return {i: min(1.0, n / OFTEN) for i, n in seen.items() if memory.texts[i] not in UNSAID | HARM | PERSONS and not memory.texts[i].endswith("ing") and memory.conc[i] > 4 and memory.noun[i] > 0.5}


@lru_cache(maxsize=1024)
def kept(memory: Memory, thing: int) -> tuple[tuple[float, int], ...]:
    """Where the thing usually is, the surest first: shoes in the closet."""
    rows = memory.db.execute("select a, max(w) from deed where kind in ('in', 'on') and b = ? group by a", (memory.texts[thing],))
    got = {i: min(1.0, w / 4) for a, w in rows if (a in named("rooms") or a in named("holds"))
           and (i := memory.ids.get(a)) is not None and memory.cat[i] == ARTIFACT and plain(memory, i)}
    return tuple(sorted(((w, i) for i, w in got.items() if w > 0.4), key=lambda x: (-x[0], x[1])))[:4]


def tools(memory: Memory, verb: str, what: str) -> list[tuple[float, int]]:
    """What one usually does it with, the surest first: paint with paint, eat soup with a spoon."""
    others = usual(memory, verb)  # a house is painted, and no tool for it
    got = {i: 0.8 * w for w, i in needed.takes(memory, verb, what) if i not in others and memory.cat[i] in (STUFF, ARTIFACT) and memory.texts[i] != what}
    if (own := memory.ids.get(DONE_WITH.get(verb, ""))) is not None:
        got[own] = 1.0
    return sorted(((w, i) for i, w in got.items()), key=lambda x: (-x[0], x[1]))[:4]


def reasons(memory: Memory, deed: str, forms: dict[str, str]) -> Iterator[Made]:
    """Reasons that lie in what would be usual instead."""
    m = pieces(memory, deed)
    if m is None:
        return
    it, has, wants, takes = forms["it"], forms["has"], forms["wants"], "takes" if forms["has"] == "has" else "take"
    about = tuple(i for i in (m.thing, m.where, m.tool) if i is not None)
    usually = tools(memory, m.verb, memory.texts[m.thing] if m.thing is not None else "")
    if m.told and m.thing is not None and memory.cat[m.thing] not in (PERSON, ANIMAL):
        them = f"the {more(memory, m.thing) if m.them == 'them' else memory.texts[m.thing]}"
        for way, said in TOLD:
            yield Made(said.format(**forms, them=them, does="" if m.them == "them" else "s", have="have" if m.them == "them" else "has", obj=m.them), way, about, 0.4)
    elif m.thing is not None and m.verb not in PUTS and (m.tool is None or m.tool in {i for _, i in usually}):
        others = usual(memory, m.verb)
        if others.get(m.thing, 0.0) < 0.6:
            like = {i: w * (0.4 + max(0.0, memory.looks(m.thing, i) or 0.0) + max(0.0, memory.near(m.thing, i))) for i, w in others.items() if i != m.thing}
            for i in sorted(like, key=lambda i: (-like[i], i))[:5]:
                for_ = more(memory, i) if m.them == "them" else one(memory, i)
                clues = {"sure": others[i], "look": memory.looks(m.thing, i) or 0.0}
                yield Made(f"{it} {takes} {m.them} for {for_}", "takes it for", (i, *about), 0.3 + 0.6 * min(1.0, like[i]), clues)
                yield Made(f"nobody has told {'them' if it != 'it' else it} that {'they are' if m.them == 'them' else 'it is'} not {for_}", "nobody told", (i, *about), 0.3 + 0.5 * min(1.0, like[i]), clues)
                if m.verb in TENDS and countable(memory, i) == "one":
                    yield Made(f"{it} {'hopes' if has == 'has' else 'hope'} that {one(memory, i)} will grow out of {m.them}", "grows", (i, *about), 0.3 + 0.5 * min(1.0, like[i]), clues)
    if m.where is not None and m.thing is not None and m.verb in PUTS:
        said_ = set()
        for p in needed.purposes(memory, m.where)[:12]:
            verb, *rest = p.act.split()
            end = next((k for k, w in enumerate(rest) if w not in THE and w != "their" and (noun(memory, w) is not None and memory.noun[noun(memory, w)] > 0.5)), None)
            if end is not None and verb != m.verb and rest[end + 1: end + 2] != ["of"] and (p.said > 0.6 or p.near > 0.3) and all(w in THE or w in GRAMMAR or w == "their" for w in rest[:end]) and verb not in ("find", "take", "bring", "buy", "make", "get"):
                act = " ".join([verb, m.them, *rest[end + 1:]])
                if act in said_ or verb == "try":
                    continue
                said_.add(act)
                yield Made(f"{it} {wants} to {act}", "what it is there for", (m.where, *about), 0.4 + 0.5 * p.said, {"sure": p.said, "near": p.near})
        yield Made(f"no thief would ever look {m.said}", "safe from thieves", about, 0.35)
        yield Made(f"nobody else would think of looking {m.said}", "well hidden", about, 0.35)
    if m.where is not None and m.thing is not None:
        for w, i in kept(memory, m.thing):
            if i != m.where:
                yield Made(f"there is no more room in the {memory.texts[i]}", "no more room", (i, *about), 0.3 + 0.5 * w, {"sure": w})
    for way, said in THERE if m.where is not None and m.verb not in PUTS and m.said.split()[0] in AT else ():
        if way != "hiding" or "neighbor" not in forms["it"]:  # nobody hides from themselves
            yield Made(said.format(**forms), way, about, 0.35)
    if m.where is not None and m.thing is None or m.tool is not None:
        for w, i in usually:
            if i in about:
                continue
            name = memory.texts[i] if countable(memory, i) == "mass" else more(memory, i)
            if m.tool is not None:
                tool = memory.texts[m.tool]
                yield Made(f"{it} {has} run out of {name}", "no usual tool", (i, *about), 0.4 + 0.5 * w, {"sure": w})
                if w > 0.6 or memory.near(m.tool, i) > 0.3:
                    yield Made(f"{it} {has} mixed up the {tool} and the {memory.texts[i]}", "mixed up the tools", (i, *about), 0.3 + 0.5 * w, {"sure": w, "look": memory.looks(m.tool, i) or 0.0})
                    yield Made(f"{tool if countable(memory, m.tool) == 'mass' else one(memory, m.tool)} is cheaper than {name if countable(memory, i) == 'mass' else one(memory, i)}", "cheaper", (i, *about), 0.3 + 0.5 * w, {"sure": w})
            elif memory.cat[i] == ARTIFACT and countable(memory, i) == "one" and w > 0.4:
                yield Made(f"{forms['its']} {memory.texts[i]} is broken", "broken", (i, *about), 0.3 + 0.5 * w, {"sure": w})
                yield Made(f"somebody has borrowed {forms['its']} {memory.texts[i]}", "borrowed", (i, *about), 0.3 + 0.5 * w, {"sure": w})
        if m.tool is not None and memory.cat[m.tool] == FOOD:
            yield Made(f"the {memory.texts[m.tool]} had to be used up before it goes bad", "used up", about, 0.4)


def avoided(memory: Memory, deed: str) -> Iterator[Made]:
    """Why nobody ever does it, on any day."""
    m = pieces(memory, deed)
    if m is None or (x := m.where if m.where is not None else m.thing) is None:
        return
    for way, said in AVOIDED:
        yield Made(said.format(name=memory.texts[x], act=f"{doing(m.verb)}"), way, (x,), 0.35)


def on_any_day(kinds: tuple[str, ...], living: bool, forms: dict[str, str]) -> Iterator[Made]:
    """What makes a thing change, or somebody look or sound different, on any day."""
    for kind in kinds:
        for said in NAMES["changes"][kind].get("any_day_of_the_living" if living else "any_day", "").split("; "):
            if said:
                yield Made(said.format(**forms), "on any day", (), 0.4, {"living": float(living)})
