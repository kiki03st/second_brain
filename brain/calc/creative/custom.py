"""Why people hold to something odd: an old law says so, the factory has mixed up two orders, their mothers always told them not to.

What somebody has made, what is the rule at a place that somebody runs, what many people do, what one does again and again, what one sees
somewhere, and what beasts and the weather have always done are odd each in a way of its own, and each has reasons of its own. The frames
are by hand (source: design), in the tables `why_made`, `why_held`, `why_habit`, `why_one`, `why_seen` and `why_always` of `stage.toml`.
What stands in them comes from the memory: the piece that goes least with the rest, what it and the thing are for, and who has to do with it.
"""

import random
import re
from collections.abc import Iterator, Sequence

from brain.calc.creative import needed
from brain.calc.creative.forms import an
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.slots import SLOT, Fill, filled, frames
from brain.calc.creative.stage import ANIMAL, ARTIFACT, FOOD, GROUP, NATURE, PLACE, PLANT, STUFF, WEATHER, countable, far, more, named, noun, one
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

TABLES = {sort: frames(f"why_{sort}") for sort in ("made", "held", "habit", "one", "seen", "found", "acts", "wears", "has", "can", "body", "never", "always")}
RUN = dict(pair.split(":") for pair in named("run_by"))  # a place, and who runs it
SELLERS = frozenset("owner chef baker manager librarian curator zookeeper".split())  # and these have customers
RULERS = frozenset(RUN.values()) - {"teacher", "farmer", "driver"}  # what one of these does is a rule for others
SORTED = frozenset(way for table in TABLES.values() for way, _ in table)
MAKES = re.compile(r"\b(?:(?:has|have) (?:an?|one|two|three|no|some|many|built|hidden|only|its|extra)|comes? with|made (?:of|from|out of|entirely)|designed|shaped|built[- ]in|labeled|equipped|printed)\b")
PIECES = frozenset("piece part compartment storage material handle port collection pair set side kind sort type surface top bottom button label system design version size amount "
                   "number feature hole color day week month year night morning evening time room place street house front middle center floor wall ground air".split())  # these are pieces of anything
HAS = frozenset("have carry hold use own ride drive play read push pull".split())
BODILY = frozenset("feel smell sneeze urge experience taste yawn blush shiver dream hiccup itch forget remember".split())  # what happens to people
FOUND = frozenset("found lies lying lay stands standing stood hangs hanging hung floats floating floated sits sitting left delivered appears appeared arrived".split())  # it is somewhere
STAYS = frozenset("lie stand hang float sit appear arrive grow".split())
RULES = frozenset("sell offer open close charge serve hold give run pave allow ban forbid require build staff stock teach".split())  # what is done there because somebody wants it so
SURE = 0.6  # so sure it has to be what a thing is for
OWN = frozenset("their his her its your my a an the some any every each one two no".split())
ALONE = frozenset("time fun town space math pizza education peace".split())  # said without "a" or "the" also
FEW = 5  # so many purposes of a thing are thought of


def sorts(memory: Memory, what, text: str) -> tuple[str, ...]:
    """In what way it is odd."""
    called, field, said = memory.texts[what.x], memory.cat[what.x], {memory.texts[i] for i in what.happens}
    if what.not_done:
        return ("never",) if what.deed and what.living and not what.unable and field != ANIMAL else ()
    ruled = not RULERS.isdisjoint({called, *(memory.texts[i] for i in what.living)})
    can, made_so = " can " in text, MAKES.search(text) is not None
    if called in RUN and (not what.kinds or made_so or said & RULES):
        return "held", "seen"
    if called == "person":
        return ("held", "habit") if ruled else ("can",) if can else ("body",) if said & BODILY else ("habit",)
    if what.person:
        return () if not what.deed or said & {"cry", "weep"} else ("held", "one") if ruled else ("one", "habit") if what.several else ("one",)
    if what.x in what.things and made_so and field not in (PLACE, GROUP, NATURE, WEATHER, PLANT):
        return ("made",)
    if what.living and (what.deed or field == ANIMAL):
        if "wear" in said:
            return "seen", "wears", "has", "acts"
        if said & HAS or made_so:
            return "seen", "has", "acts"
        return ("always", "can") if what.several and can else ("always", "acts") if what.several and odd_piece(memory, what, text, what.x) is None else ("seen", "acts")
    if field in (NATURE, WEATHER) and not what.kinds:
        return ("always",)
    if not what.kinds and any(w in memory.deeds("alone", "") for w in said - STAYS):
        return "seen", "acts"
    return ("seen", "found") if FOUND & set(tokens(text)) else ("seen",)


def odd_piece(memory: Memory, what, text: str, x: int) -> int | None:
    """The thing that goes least with the rest: the umbrella, where a toaster has a place for umbrellas. `x` is what one speaks of."""
    named_ = {i for w in tokens(text) if w not in GRAMMAR and w not in PERSONS and (i := noun(memory, w)) is not None and memory.noun[i] > 0.5 and memory.conc[i] > 4.2
              and memory.cat[i] in (ARTIFACT, FOOD, PLANT, STUFF, *((ANIMAL,) if not what.living else ())) and memory.texts[i] not in PIECES | UNSAID and memory.texts[i] not in RUN}
    rest = {x, *what.things, *what.living, *what.happens[:1]}
    return min(sorted(named_ - {x}), key=lambda i: max((memory.near(i, o) for o in rest - {i}), default=0.0), default=None)


def whole(memory: Memory, act: str) -> bool:
    """Whether it is said as a sentence needs it: "protect the building", not "protect building" as one notes it down."""
    *before, last = re.split(r" (?:of|for|on|with|over|into|through|from|after|before|around) ", act)[-1].split()
    of_it = before or last != act  # "the top of building" lacks as much as "protect building"
    i = memory.ids.get(last)
    return (i is None or last in ALONE or last.endswith("ing") or memory.noun[i] < 0.7 or countable(memory, i) != "one"
            or not of_it or act.startswith("play ") or before[-1:] in (["to"], ["in"], ["at"], ["by"]) or not OWN.isdisjoint(before))


def acts(memory: Memory, thing: int | None, own: str) -> list[Fill]:
    """What it is there for, as people say, in words that go with whose it is."""
    return [Fill(re.sub(r"\btheir\b", own, p.act), (thing,), {"sure": p.said, "near": p.near}) for p in needed.purposes(memory, thing)[:3 * FEW] if p.said >= SURE and whole(memory, p.act)][:FEW] if thing is not None else []


def made(memory: Memory, what, text: str, who: Sequence[int], rng: random.Random) -> Iterator[Made]:
    """The reasons for what is odd in such a way. `who` are some who have to do with it, and some by chance."""
    x = what.living[0] if what.living and what.deed and what.x not in what.living else what.x  # the fish that swims in the mailbox
    piece, own = odd_piece(memory, what, text, x), what.forms(memory)
    alone = memory.texts[x]
    called = [memory.texts[i] for i in (x, *what.living, *what.things)]
    keeper = next((n for n in called if n in RULERS), None) or next((RUN[n] for n in called if n in RUN), None)
    s = "" if what.several else "s"
    forms = own | {"them": what.it, "was": "were" if what.several else "was", "does": "do" if what.several else "does", "knows": "know" + s, "needs": "need" + s,
                   "the_x": f"the {more(memory, x) if what.several else alone}", "ordinary": f"ordinary {more(memory, x)}" if what.several or countable(memory, x) != "one" else an(f"ordinary {alone}"),
                   "a_x": one(memory, x)}
    pools: dict[str, list[Fill]] = {"keeper": [Fill(keeper)] if keeper else [], "act_x": acts(memory, x, "their")}
    pools["a_being"] = [Fill(one(memory, w), (w,), {"far": far(memory, w, what.about)}) for w in who]
    pools["was_beings"] = [Fill(f"were {more(memory, w)}" if what.several else f"was {one(memory, w)}", (w,), {"far": far(memory, w, what.about)}) for w in who]
    pools["beings"] = [Fill(more(memory, w), (w,), {"far": far(memory, w, what.about)}) for w in who]
    if piece is not None:
        mass, clues = countable(memory, piece) == "mass", {"far": far(memory, piece, (x,))}
        pools |= {"part": [Fill(memory.texts[piece], (piece,), clues)], "a_part": [Fill(one(memory, piece), (piece,), clues)], "parts": [Fill(more(memory, piece), (piece,), clues)],
                  "too_many": [Fill(f"too much {memory.texts[piece]} was" if mass else f"too many {more(memory, piece)} were", (piece,), clues)]}
    out: list[Made] = []
    put = lambda way, said, parts, strong, **clues: out.append(Made(said, way, parts, strong, clues))
    for sort in sorts(memory, what, text):
        table = [(way, SLOT.sub(lambda m: forms.get(m[1], m[0]), frame)) for way, frame in TABLES[sort] if way != "best customers" or keeper in SELLERS]
        pools["act"] = acts(memory, piece, "their" if sort in ("made", "held") else own["its"])
        filled(table, rng, pools, put, 2, 0.35)
    yield from out
