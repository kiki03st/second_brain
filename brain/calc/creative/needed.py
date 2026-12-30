"""What one needs something for: nobody could do any more what takes it, and whoever does something has a reason for it.

People have told what kept somebody from washing the dishes ("there was no soap"), what they do it for and what comes before and after. The
memory has that as `needs`, `aims`, `led` and `then` (`tools/count_needs.py`), what a lack brings about as `lack` (`tools/count_causes.py`), and what people say
a thing is used for. What is lost takes with it all that needs it. What is no longer needed takes away the troubles of who lacked it. The
frames around that are by hand (source: design), in the tables `if_missed`, `if_lacking` and `if_spared` of `stage.toml`.
"""

import math
import random
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import uses
from brain.calc.creative.forms import VERB, an, doing
from brain.calc.creative.memory import Memory
from brain.calc.creative.stage import BODY, FOOD, HARM, PLACE, THE, TIME, countable, counted, known, more, named, noun, plain, props, root, some
from brain.calc.creative.words import GRAMMAR, PEOPLES, PERSONS, UNSAID, tokens

KIN = 0.72  # what is so near in meaning and of the same kind is needed for the same: a bike for a bicycle
MANY = 24  # so many purposes of a thing come to mind
UNFINISHED = frozenset("of to for with at from about by and a the in into on".split())  # "dreamed of" leaves one waiting
HANDLED = ("eat", "drink", "wear", "drive", "ride", "play", "read", "watch", "use")  # what one does with a thing first of all, else one uses it
DUMMY = frozenset("user person people item object thing something someone somebody anything everything indoors outdoors".split())  # nobody would say so of what they do
ASIDE = frozenset("what which that who how when where if etc eg other others up/down and/or".split())  # these begin a remark on what is done with it
ACT = 4  # WordNet's field of what is done, games among them
WITH_IT = frozenset("in on upon with from at by inside under".split())  # "swim in" is said of the lake
TOWARDS = frozenset("go talk listen speak travel come belong stick point return write sing add like want try learn help".split())  # these are said with "to"
SAME = 4  # so many of them may begin with the same verb: soap is there to wash the dishes, the feet, clothes and cars
FRAMED = 3  # in so many ways it is said that one can no longer do so
SAID = 3  # so many tell of it, and it is sure
ITS_OWN = 0.4  # what goes with nearly every deed says nothing of this one
FAR = 0.15  # what is no nearer to it in meaning is a purpose of something else that has the name
SMALL = 0.25  # what stands in for a thing has to be so near in meaning
ALIKE = 0.85  # what is told of the deed done to a thing of the same sort counts so much
WHICH = THE | frozenset("this that these those each every one no any some another what which".split())
LITTLE = frozenset("look get put take keep go come be see hold have make give place lay turn use set stay let".split())  # these say little without what comes after them
ASTRAY = frozenset("out off up down in on into over away back forth together or and quit quickly faster slowly".split())
WORLDLY = frozenset("air water rain snow sun wind fire ice sand dust dirt mud smoke steam foot feet heat cold light dark music".split())  # "keep rain off"
SIDES = frozenset("top bottom side end front back middle edge rest passage force center inside outside surface past future".split())  # there is one of it of what it is of
NOT_ONE = ("ion", "ment", "ness", "ity", "ance", "ence", "ing", "ics", "side", "ff")  # words that end so are said without an article more often than not, "erosion", "reading", "inside"
BARE = frozenset("home school work bed church town class college jail court lunch dinner breakfast supper help trouble place attention care part time advantage track pace shape sight hold fun space room".split())  # these are said without "the"
ONE_OF = re.compile(r"\ban? (\w+)")
KINDRED = 4  # a deed that begins with the same letters as a thing and is near to it in meaning is what one does with it
ALSO = 0.55  # a verb so near in meaning to another is served by the same things
ANY = 0.6  # what is there to do it, whatever to
LIKELY = 0.3  # what does it to one thing may do it to another: what scares people scares bears
SERVING = 16  # so many things are thought of that could serve a deed
STANDING = 14  # so many things are thought of that could stand in for what is gone
SPARED = re.compile(r"\b(?:no longer|not|never|nobody|no one|none|nothing|without|cannot|\w+n['’]t)\b(?: \w+){0,4} (?:need|needs|needed|needing|require|requires|required|have to|has to|had to|having to)\b|\bno (?:more )?need\b|\b(?:unnecessary|needless|superfluous)\b")
THEIRS = {"yourself": "themselves", "yourselves": "themselves", "oneself": "themselves", "your": "their", "one's": "their", "you": "them", "my": "their", "our": "their", "himself": "themselves", "herself": "themselves",
          "myself": "themselves", "me": "them", "us": "them"}
FRAMES = {key: tuple(tuple(f.split(": ", 1)) for f in named(key)) for key in ("if_missed", "if_lacking", "if_spared")}


@dataclass(frozen=True)
class Purpose:
    """What takes the thing, said in the base form, how many said so, 0 to 1, and how near it is to the thing in meaning."""

    act: str
    said: float
    near: float


@dataclass(frozen=True)
class Beside:
    """What people tell with a deed: what is done, how many say so, how near it is in meaning, and how far it belongs to this deed and not to any."""

    act: str
    said: float
    near: float
    own: float

    @property
    def sure(self) -> float:
        return self.own * (0.3 + self.said) * (0.3 + self.near)

    @property
    def clues(self) -> dict[str, float]:
        return {"told": self.said, "near": self.near, "its": self.own, "long": len(self.act.split()) / 5}


def spared(text: str) -> bool:
    """Does the sentence say that nobody needs it any more? Then it is not missed."""
    return SPARED.search(text.lower()) is not None


def close(memory: Memory, thing: int, act: str) -> float:
    """How near the nearest word of a deed is to the thing."""
    return max((max(0.0, memory.near(thing, i)) for i in known(memory, [w for w in act.split() if w not in GRAMMAR]) if i != thing), default=0.0)


@lru_cache(maxsize=1024)
def kin(memory: Memory, thing: int) -> tuple[tuple[float, int], ...]:
    """The thing itself, and other names for what it is."""
    near = ((memory.near(thing, i), i) for i in memory.needful if i != thing and memory.cat[i] == memory.cat[thing] and (i in memory.out("isa", thing) or thing in memory.out("isa", i)))
    return ((1.0, thing), *sorted((x for x in near if x[0] > KIN), key=lambda x: (-x[0], x[1]))[:3])


def told(memory: Memory, phrase: str) -> str | None:
    """A use as something people do: "looking at yourself" is "look at themselves". None where it names no deed, "decoration"."""
    words = [THEIRS.get(w, w) for w in phrase.lower().split()]
    verb = root(memory, words[0]) if words and words[0] not in GRAMMAR else None
    if verb is None or len(words) < 2 or len(words) > 5:
        return None
    does = memory.texts[verb]
    if words[0] != does and words[0].endswith("s") or words[1] == "to" and does not in TOWARDS:  # "ducks to swim in", "place to swim"
        return None
    if words[-1] in WITH_IT and does in memory.deeds("alone", ""):  # "swim in": what one does with it, or there
        return told(memory, " ".join(words[:-1])) if len(words) > 2 else does if does not in UNSAID | HARM | LITTLE else None
    if memory.noun[verb] > 0.6 and words[0] == does or does not in VERB.values() and not memory.deeds("doer", does) and not memory.deeds("taker", does) and does not in memory.deeds("alone", ""):
        return None
    if ASIDE & set(words) or any(before in ("and", "or") and (w.endswith("ing") or w == "to") for before, w in zip(words, words[1:])) or not all(w in memory.ids or w in GRAMMAR or w in THEIRS.values() or root(memory, w) is not None for w in words):
        return None
    names = {memory.texts[i] for w in words if w not in GRAMMAR for i in (noun(memory, w), root(memory, w)) if i is not None}
    if not (UNSAID | PERSONS | PEOPLES | HARM | DUMMY).isdisjoint(names | {*words, does}) or words[-1] in WITH_IT | {"a", "an", "the", "their", "to", "of", "and", "through", "into", "for", "about"}:
        return None
    return full(memory, " ".join([does, *words[1:]]))


def handled(memory: Memory, thing: int, them: str) -> str:
    """What one does with it first of all: eats bread, wears shoes, uses soap."""
    done = memory.deeds("done", memory.texts[thing])
    verb = max(HANDLED, key=lambda v: (done.get(v, 0.0), v == "use"))
    return f"{verb} {them}"


@lru_cache(maxsize=1024)
def purposes(memory: Memory, thing: int, deed: int | None = None) -> tuple[Purpose, ...]:
    """What people say they need it for, the surest first. For what one does, reading, also what it is done for."""
    found: dict[str, float] = {}
    text = memory.texts[thing]
    for alike, i in kin(memory, thing):
        for act, n in memory.deeds("needs", memory.texts[i]).items():
            found[full(memory, act)] = max(found.get(full(memory, act), 0.0), alike * min(1.0, n / SAID))
        for phrase in memory.uses(i) if i in memory.things else ():  # a fridge is there for what a refrigerator is
            if act := told(memory, phrase):
                found[act] = max(found.get(act, 0.0), alike * 2 / SAID)
    if deed is not None:
        for act, n in (*memory.deeds("needs", memory.texts[deed]).items(), *memory.deeds("aims", memory.texts[deed]).items()):
            found[full(memory, act)] = max(found.get(full(memory, act), 0.0), min(1.0, n / SAID))
    rows = (Purpose(act, said, max(close(memory, i, act) for i in {thing, deed} - {None})) for act, said in found.items() if text not in act.split())
    rows = (p for p in rows if p.said == 1 or p.near > FAR)  # the bridge that holds dentures is another
    best: dict[str, Purpose] = {}
    for p in sorted(rows, key=lambda p: (-(0.4 + p.said) * (0.3 + p.near), p.act)):  # "wash dishes" and "wash the dishes" are one
        if sum(q.act.split()[0] == p.act.split()[0] for q in best.values()) < SAME:
            best.setdefault(" ".join(w for w in p.act.split() if w not in ("the", "a", "an", "their", "some")), p)
    return tuple(best.values())[:MANY]


@lru_cache(maxsize=4096)
def takes(memory: Memory, verb: str, what: str = "") -> tuple[tuple[float, int], ...]:
    """What one needs for it, the surest first: a tissue to sneeze, soap to wash the dishes."""
    got: dict[int, float] = {}
    for i in memory.needful:
        if not plain(memory, i) or memory.texts[i] in (verb, what):
            continue
        n = sum(n * (3 if what and what in act.split() else 1) for act, n in memory.deeds("needs", memory.texts[i]).items() if act.split()[0] == verb)
        near = max((max(0.0, memory.near(i, j)) for j in known(memory, (verb, what))), default=0.0)
        if n and near > SMALL:
            got[i] = min(1.0, (n + 1) / 4) * min(1.0, near / 0.5)
    return tuple(sorted(((w, i) for i, w in got.items()), key=lambda x: (-x[0], x[1])))[:12]


@lru_cache(maxsize=2)
def told_uses(memory: Memory) -> dict[str, tuple[tuple[int, tuple[str, ...]], ...]]:
    """What people say things are there for, by what one does with them: reach, a stool, high cupboards."""
    out: dict[str, list[tuple[int, tuple[str, ...]]]] = {}
    for i, text in memory.db.execute("select word, text from use order by word, text"):
        said = [w for w in tokens(text) if w != "to"]
        verb = next(iter(said), "")
        if not verb or (v := root(memory, verb)) is None:
            continue
        out.setdefault(memory.texts[v], []).append((i, tuple(w for w in said[1:] if w not in GRAMMAR)))
    return {verb: tuple(rows) for verb, rows in out.items()}


@lru_cache(maxsize=1024)
def likewise(memory: Memory, verb: str) -> tuple[tuple[float, str], ...]:
    """Other verbs that mean nearly the same, "frighten" for "scare", with how nearly. The opposite is near in meaning, too, and is left out."""
    v = memory.ids.get(verb)
    if v is None or memory.vector(v) is None:
        return ()
    against = set(memory.out("anti", v)) | set(memory.into("anti", v))
    got = ((memory.near(v, i), act) for act in told_uses(memory) if (i := memory.ids.get(act)) is not None and i != v and i not in against and memory.noun[i] < 0.6 and memory.texts[i] not in HARM and memory.vector(i) is not None)
    return tuple((round(w, 3), act) for w, act in sorted((x for x in got if x[0] > ALSO), key=lambda x: (-x[0], x[1]))[:3])


def of_it(memory: Memory, what: str) -> tuple[tuple[float, str], ...]:
    """What one does that is nearly the name of the thing: to weigh, where weights are to be compared."""
    i = noun(memory, what.split(" ")[-1]) if what else None
    if i is None or memory.vector(i) is None:
        return ()
    name = memory.texts[i]
    got = ((memory.near(i, v), act) for act in told_uses(memory) if act != name and act[:KINDRED] == name[:KINDRED] and (v := memory.ids.get(act)) is not None and memory.noun[v] < 0.6 and memory.vector(v) is not None)
    return tuple(sorted((x for x in got if x[0] > ALSO), key=lambda x: (-x[0], x[1]))[:2])


@lru_cache(maxsize=4096)
def serving(memory: Memory, verb: str, what: str = "", about: tuple[int, ...] = ()) -> tuple[tuple[float, int], ...]:
    """What could be used to do it, the surest first: what one needs for it, and what people say is there for that or for something like it.
    What else the purpose names counts as well: against the rain a tent is protected by what protects others from the rain."""
    got = {i: w for w, i in takes(memory, verb, what)}
    to = noun(memory, what.split(" ")[-1]) if what else None
    said: dict[int, list[float]] = {}
    for alike, act in ((1.0, verb), *likewise(memory, verb), *of_it(memory, what)):
        for i, rest in told_uses(memory).get(act, ()):
            if not plain(memory, i) or memory.texts[i] in (verb, what):
                continue
            own = max((1.0 if j == to or j in about else max(0.0, memory.near(j, to)) for w in rest if (j := noun(memory, w)) is not None), default=0.0) if to is not None and rest else ANY
            own = max(own, LIKELY)
            said.setdefault(i, []).append(own * alike)
    for i, owns in said.items():
        near = max((max(0.0, memory.near(i, j)) for j in (*known(memory, (verb, what)), *(a for a in about if memory.vector(a) is not None))), default=0.0)
        got[i] = max(got.get(i, 0.0), min(1.0, max(owns) + 0.1 * (len(owns) - 1)) * min(1.0, 0.3 + near))
    return tuple(sorted(((w, i) for i, w in got.items() if w > 0.1), key=lambda x: (-x[0], x[1])))[:SERVING]


@lru_cache(maxsize=8)
def shared(memory: Memory, kind: str) -> dict[str, float]:
    """How far each thing people tell with a deed belongs to it and not to any: 0 for what goes with all of them, as that they smile."""
    mine = "from deed where kind = ? and instr(a, '#') = 0"  # what is told of a deed done to a train counts for "miss #6" as well
    of = max(2, *memory.db.execute(f"select count(distinct a) {mine}", (kind,)).fetchone())
    of_any = "select b, count(*) from deed where kind = ? and instr(b, '#') > 0 group by b"
    return {what: 1.0 - math.log(n) / math.log(of) for told in (f"select b, count(*) {mine} group by b", of_any) for what, n in memory.db.execute(told, (kind,))}


def missing(memory: Memory, words: list[str]) -> tuple[int, int] | None:
    """Where one of something is named without saying which, "buy new cup": before which word that is missing, and what is named. "Go to school" and
    "travel by car" are said so."""
    for k, w in enumerate(words[1:], 1):
        if w in GRAMMAR or w in BARE or words[k - 1] == "by" or w.endswith(NOT_ONE) or words[0] in ("play", "dance") and k == 1 and (w.endswith("ball") or (g := noun(memory, w)) is not None and memory.cat[g] == ACT) or words[k + 1 : k + 2] and (n := noun(memory, words[k + 1])) is not None and memory.noun[n] > 0.6 and words[k + 1] not in GRAMMAR:
            continue
        i = noun(memory, w)
        if i is None or memory.noun[i] < 0.6 or memory.texts[i] != w or memory.conc[i] < 3.5 or countable(memory, i) != "one" or memory.cat[i] in (FOOD, TIME) or w in WORLDLY:
            continue
        if words[k + 1 : k + 2] and words[k + 1] not in GRAMMAR and memory.find(words[k + 1]) is not None and words[k + 1].endswith("s"):  # "crossword puzzles"
            continue
        start = next((n for n in range(k - 1, -1, -1) if words[n] in GRAMMAR or not n), 0)  # the last small word before it, or the verb
        if words[start] not in WHICH and words[max(0, start - 1)] not in ("lots", "kinds", "plenty", "pair", "type", "kind") and not any(x.endswith("'s") for x in words[start:k]):
            return start + 1, i
    return None


@lru_cache(maxsize=8192)
def full(memory: Memory, act: str) -> str:
    """A deed told in shorthand, "sweeten cup of tea", "keep head dry", as one says it."""
    words = act.split()
    for _ in range(3):
        if (found := missing(memory, words)) is None:
            break
        k, i = found
        at = words.index(memory.texts[i], k)
        parts = [j for j in range(k, at) if words[j] in ASTRAY]  # "lock out outside world": what belongs to the verb stays there
        k = parts[-1] + 1 if parts else k
        words.insert(k, "their" if memory.cat[i] == BODY or memory.texts[i] == "body" else "the" if memory.texts[i] in SIDES or memory.texts[i] in named("lone") or memory.cat[i] == PLACE else an(words[k]).split(" ")[0])
    return " ".join(words)


def of_sort(verb: str, field: int) -> str:
    """What a deed is looked up by that is done to a thing of this field of the dictionary."""
    return f"{verb} #{field}"


def beside(memory: Memory, kind: str, verb: str, what: str = "") -> tuple[Beside, ...]:
    """What makes somebody do it ("led": found a snake, and ran away), what they do it for ("aims") or what comes after it ("then"), the best first."""
    nouns = lambda words: [None if w in GRAMMAR else noun(memory, w) for w in words.split()]
    its = nouns(what)
    x = next((i for i, then in zip(its, [*its[1:], None]) if i is not None and then is None), None)
    again = lambda act: any(w == doing(verb) or w not in GRAMMAR and (i := root(memory, w)) is not None and memory.texts[i] == verb for w, before in zip(act.split(), ["", *act.split()]) if kind == "aims" or before not in THE)
    got, other = {}, set(memory.deeds("taker", verb)) - {memory.texts[i] for i in its if i is not None} if x is not None else ()  # who reads minds does not finish the book
    told, moved = shared(memory, kind), {}
    own = lambda act: max(told.get(act, 0.0), moved.get(act, 0.0))
    alike = of_sort(verb, memory.cat[x]) if x is not None else ""  # who misses a train does not call old friends
    keys = [(f"{verb} {memory.texts[x]}", 1.0), *([(alike, ALIKE)] if memory.deeds(kind, alike) else [(verb, 0.7)] if verb not in LITTLE else [])] if x is not None else [(verb, 1.0)] if verb not in LITTLE else []
    for key, share in keys:  # of putting and taking alone nothing can be told
        for act, n in memory.deeds(kind, key).items():
            if "#" in act:  # the thing itself, whatever it was where they told of it
                belongs, act = told[act], ONE_OF.sub(lambda m: an(m[1]), act.replace("#s", more(memory, x)).replace("#", memory.texts[x]))
                moved[act] = max(moved.get(act, 0.0), belongs)
            if not again(act) and (share == 1.0 or not any(i is not None and memory.texts[i] in other for i in nouns(act.partition(" ")[2]))):
                moved[full(memory, act)] = max(moved.get(full(memory, act), 0.0), own(act))
                got[full(memory, act)] = max(got.get(full(memory, act), 0.0), share * min(1.0, n / SAID))
    to = tuple(i for i in (memory.ids.get(verb), *its) if i is not None)
    rows = (Beside(act, said, max((close(memory, i, act) for i in to), default=0.0), own(act)) for act, said in got.items() if own(act) > ITS_OWN and act.split()[-1] not in UNFINISHED)
    return tuple(sorted(rows, key=lambda r: (-r.sure, r.act)))[:MANY]


def lacks(memory: Memory, thing: int) -> tuple[tuple[float, float, int], ...]:
    """What comes where there is none of it: how much it belongs to that, how near it is in meaning, and what it is."""
    got = ((w, max(0.0, memory.near(thing, i)), i) for name, w in memory.deeds("lack", memory.texts[thing]).items() if (i := memory.ids.get(name)) is not None and name not in named("weak"))
    return tuple(sorted(got, key=lambda x: (-x[0], x[2])))


def missed(memory: Memory, thing: int, deed: int | None, them: str, put: Callable[..., None], rng: random.Random) -> None:
    """What nobody could do any more, and what would come instead."""
    for p in purposes(memory, thing, deed):
        words = known(memory, [w for w in p.act.split() if w not in GRAMMAR])
        verb, _, rest = p.act.partition(" ")
        for way, said in some(rng, FRAMES["if_missed"], FRAMED):
            put(way, said.format(act=p.act, doing=f"{doing(verb)} {rest}".strip(), them=them), words, 0.3 + 0.7 * p.said, told=p.said, near=p.near, long=len(p.act.split()) / 5)
    for share, near, i in lacks(memory, thing):
        for way, said in FRAMES["if_lacking"]:
            put(way, said.format(effect=more(memory, i) if counted(memory, i) else memory.texts[i]), (i,), 0.3 + 0.7 * share, sure=share, near=near)


def freed(memory: Memory, thing: int, deed: int | None, them: str, put: Callable[..., None], rng: random.Random) -> None:
    """What would be over, and what people would do with the time, when nobody needs it any more."""
    act = memory.texts[deed] if deed is not None else handled(memory, thing, them)
    for way, said in FRAMES["if_spared"]:
        if "{other}" not in said:
            put(way, said.format(act=act, them=them), (), 0.4)
    for share, near, i in lacks(memory, thing) + (lacks(memory, deed) if deed not in (None, thing) else ()):
        put("no lack", f"there would be no more {more(memory, i) if counted(memory, i) else memory.texts[i]}", (i,), 0.4 + 0.6 * share, sure=share, near=near)
    free = [(act_, n) for act_, n in memory.deeds("leisure", "").items() if act_.split()[0] not in (memory.texts[i] for i in (thing, deed) if i is not None)]
    for act_, n in some(rng, free, MANY):
        words = known(memory, [w for w in act_.split() if w not in GRAMMAR])
        for way, said in FRAMES["if_spared"]:
            if "{other}" in said:
                put(way, said.format(other=act_), words, 0.2 + 0.5 * min(1.0, n / SAID), told=min(1.0, n / SAID), near=close(memory, thing, act_))


def stand_ins(memory: Memory, thing: int) -> list[tuple[float, int]]:
    """What could do as the thing when there is no more of it, the surest first: what did so before, and what is near in meaning."""
    if thing not in memory.things:
        return []
    near = {i: max(0.0, memory.near(thing, i)) + 0.3 * math.log1p(memory.served("text", i).get(thing, 0) + memory.served("people", i).get(thing, 0)) for i in props(memory) if i != thing}
    best = sorted((i for i in near if near[i] > SMALL and memory.near(thing, i) < 0.7), key=lambda i: (-near[i], i))[:STANDING]
    return sorted(((uses.sure(memory, i, thing), i) for i in best), key=lambda x: (-x[0], x[1]))
