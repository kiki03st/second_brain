"""What one could do about a problem of daily life: "Your neighbor plays the drums every night" … "record it and play it back at noon",
"learn the drums as well and found a band".

What people do after such a thing has happened comes from what they told of it (`needs.tsv`), and what serves a purpose from what they say
things are there for. What is missing is stood in for, borrowed, swapped or made. What is to be done is done by somebody whose trade is near
to it, by an animal that is trained for it, or for a reward. Who makes trouble is asked over, written to, bet with, joined or swapped places
with, and what went wrong is passed off as art. These frames are by hand (source: design), in the tables `solve_` of `stage.toml`. Where
others are to be brought to do something it is a purpose, and what serves one is thought of in `improve.py`.

Where people do not get on, where somebody has to decide and where something is the matter with a whole house, what helps does not hang on what it
is about: to listen, to write it down, to try it for two weeks. A long story is mostly of that sort, and who does what in it is easily mistaken.
"""

import random
import re
from collections.abc import Callable
from functools import lru_cache

from brain.calc.creative import improve, needed, uses
from brain.calc.creative.forms import did, does, doing
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import FOLK, Deed, Scene, read, unknown
from brain.calc.creative.slots import Fill, filled, frames, listed, meant
from brain.calc.creative.stage import ARTIFACT, BODY, BUILT, PLACE, animals, big, clean, countable, far, known, more, named, one, plain, some, tied, workers
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import PERSONS, UNSAID, tokens

FRAMES = {key: frames("solve_" + key) for key in ("missing", "goal", "people", "comfort", "lost", "gone", "owed", "crowd", "mishap", "any", "between", "decide", "house")}
UNDECIDED = re.compile(r"\b(?:not|n't|cannot) (?:(?:quite|really|yet) )?(?:know|sure|decide|certain)\b|\bunsure\b|\btorn\b|\bon (?:the )?one hand\b|\bha(?:ve|s) to (?:choose|decide)\b", re.I)
WHOSE = re.compile(r"\b(?:your|my|our) ([a-z]+)'s (?=[a-z])", re.I)  # whose dog barks all day
HOUSES = frozenset(named("solve_houses"))
MAIN = 4  # who is told of so often in a story is what it is about, and not the house
MATTERS = 0.5  # in a long story only what so many feel bad about is the trouble, and only if the one does it who is told of most
GONE = frozenset(("lose", "forget", "miss"))  # it is somewhere else now
LENT = re.compile(r"\bborrowed (?:\w+ ){0,3}?from (?P<who>(?:your |the |a |my )?(?:\w+'s )?[a-z]+)\b|\b(?P<by>(?:your |the |a |my )?[a-z]+) (?:had |has )?lent (?:to )?(?:you|me|us)\b", re.I)
MISHAPS, DESIGNS = frozenset(named("mishaps")), frozenset(named("solve_designs"))
OURS = {"his": "their", "her": "their", "its": "their", "him": "them", "himself": "themselves", "herself": "themselves", "itself": "themselves"}  # nobody is told whether somebody is a he or a she
BAD, HURTING = frozenset(named("feel_bad")), frozenset(named("hurting")) | frozenset(named("solve_bad"))
FEW_TOLD = 2.0  # what so many tell of a deed counts as much as what is told of any
ABLE = 0.12  # whose trade is no nearer to it has nothing to do with it
GOALS = 2  # so many of what is wanted are seen to: what is asked for, and what to do about what stands in the way
BARS = frozenset("stop reduce keep prevent".split())  # for what is to be no more things can be made as well
STUFFS = 5  # what is at hand to make a thing of: the nearest to it of the list


@lru_cache(maxsize=1024)
def able(memory: Memory, about: tuple[int, ...]) -> tuple[tuple[float, int], ...]:
    """Whose trade has most to do with it."""
    of = [i for i in about if memory.vector(i) is not None]
    got = ((max(0.0, sum(memory.near(w, i) for i in of) / len(of)), w) for w in workers(memory)) if of else ()
    return tuple(sorted((x for x in got if x[0] > ABLE), key=lambda x: (-x[0], x[1]))[:12])


def theirs(text: str) -> str:
    return " ".join(OURS.get(w, w) for w in text.split())


@lru_cache(maxsize=1)
def annoying(memory: Memory) -> dict[str, float]:
    """By verb how much oftener than after any deed others feel bad after it, of 0 to 1: after one steals, and not after one sings."""
    bad, all_ = {}, {}
    for of, act, n in memory.db.execute("select a, b, w from deed where kind = 'moves'"):
        verb = act.split()[0]
        all_[verb] = all_.get(verb, 0.0) + n
        if of in BAD:
            bad[verb] = bad.get(verb, 0.0) + n
    usual = sum(bad.values()) / max(1.0, sum(all_.values()))
    return {verb: (bad.get(verb, 0.0) + usual * FEW_TOLD) / (n + FEW_TOLD) for verb, n in all_.items()}


def bad(memory: Memory, d: Deed) -> float:
    return max(1.0 if d.verb in HURTING else 0.0, annoying(memory).get(d.verb, 0.0))


def who_troubles(memory: Memory, scene: Scene) -> tuple[str, Deed] | None:
    """Who else in it does something, and what: what others feel bad about first of all, and what they do again and again before what they did once."""
    main = scene.people[0][0] if scene.story and scene.people else ""
    done = sorted((d for d in scene.deeds if not d.you and (not scene.story or d.who == main and bad(memory, d) >= MATTERS)), key=lambda d: (-round(bad(memory, d) + 0.3 * d.often, 1), d.what is None))
    return (done[0].who or scene.people[0][0], done[0]) if scene.people and done else None


def mishaps(memory: Memory, scene: Scene) -> tuple[Deed, ...]:
    """What went wrong: a cup is broken, a train is missed."""
    return tuple(d for d in scene.deeds if d.verb in MISHAPS and d.what is not None and (d.you or not scene.people))


def by_what_people_do(memory: Memory, scene: Scene, put: Callable[..., None]) -> None:
    for d in mishaps(memory, scene):
        for b in needed.beside(memory, "then", d.verb, memory.texts[d.what]):
            if b.own >= 0.5 and b.near > 0.1 and len(b.act.split()) > 1:
                put("people do", " ".join({"their": "your", "themselves": "yourself", "they": "you", "them": "it"}.get(w, w) for w in b.act.split()), meant(memory, b.act), 0.2 + 0.6 * b.sure, **b.clues)


def by_missing(memory: Memory, scene: Scene, put: Callable[..., None], rng: random.Random) -> None:
    """What could do instead of what is missing, and how to come by it."""
    at_hand = [Fill(one(memory, i), (i,)) for i in (*(i for i in scene.things if plain(memory, i) and not big(memory, i)), *known(memory, named("solve_gifts")))]
    for x in [x for x in scene.missing if memory.conc[x] > 4 and memory.cat[x] != PLACE and memory.texts[x].split(" ")[-1] not in BUILT and memory.texts[x] not in PERSONS][:2]:
        it = Fill(one(memory, x), (x,))
        for sure, i in needed.stand_ins(memory, x)[:10]:
            put("instead", f"use {one(memory, i)} as {it.said}", (i, x), 0.2 + 0.8 * sure, works=sure, new=uses.worth(memory, i, x) if i in memory.things else 0.0)
        stuff = sorted((Fill(s, i, {"near": max((memory.near(j, x) for j in i), default=0.0)}) for s in named("solve_stuff") if (i := meant(memory, s))), key=lambda f: -f.clues["near"])[:STUFFS] if memory.cat[x] == ARTIFACT else []
        filled(FRAMES["missing"], rng, {"it": [it], "its": [Fill(memory.texts[x], (x,))], "stuff": stuff, "good": at_hand}, put)


def by_goal(memory: Memory, scene: Scene, put: Callable[..., None], rng: random.Random) -> None:
    """Who or what could do what is wanted."""
    for goal in [g for g in scene.goals if g.split()[0] not in improve.MOVERS][:GOALS]:
        towards(memory, scene, goal, put, rng)


def towards(memory: Memory, scene: Scene, goal: str, put: Callable[..., None], rng: random.Random) -> None:
    about = meant(memory, goal)
    if not about:
        return
    first, _, rest = goal.partition(" ")
    name, x = improve.first_named(memory, tokens(rest))
    other = tuple(i for i in about if i != x and memory.noun[i] > 0.6)
    near = lambda i: max((memory.near(i, a) for a in about), default=0.0)
    for sure, i in needed.serving(memory, first, memory.texts[x] if x is not None else "", other):
        if i not in about and i not in scene.missing and memory.cat[i] == ARTIFACT and not big(memory, i):
            put("serves", f"use {one(memory, i)}", (i,), 0.2 + 0.6 * sure, sure=sure, near=near(i))
    for b in needed.beside(memory, "led", first, memory.texts[x] if x is not None else ""):  # what people do first who do it
        if b.own >= 0.5 and b.near > 0.35 and len(b.act.split()) > 1:
            put("do first", " ".join({"their": "your", "themselves": "yourself", "they": "you"}.get(w, w) for w in b.act.split()) + " first", meant(memory, b.act), 0.2 + 0.6 * b.sure, **b.clues)
    trades = [(Fill(one(memory, w), (w,), {"able": s}), Fill(more(memory, w), (w,), {"able": s})) for s, w in able(memory, about)]
    beasts = [(Fill(one(memory, b), (b,), tie), Fill(more(memory, b), (b,), tie)) for b in some(rng, animals(memory), 40) for tie in ({"tie": max((tied(memory, b, a) for a in about), default=0.0)},)]
    pools = {"do": [Fill(goal, about[:2])], "does": [Fill(does(goal), about[:2])], "did": [Fill(did(goal), about[:2])], "doing": [Fill(f"{doing(first)} {rest}".strip(), about[:2])], "trade": [a for a, _ in trades], "trades": [b for _, b in trades],
             "beast": [a for a, _ in beasts], "beasts": [b for _, b in beasts], "treat": listed(memory, "solve_treats"), "good": [Fill(one(memory, i), (i,)) for i in known(memory, named("solve_gifts"))]}
    filled(FRAMES["goal"], rng, pools, put, 4)


def by_people(memory: Memory, scene: Scene, put: Callable[..., None], rng: random.Random) -> None:
    """How to get on with who makes the trouble."""
    if (trouble := who_troubles(memory, scene)) is None:
        return
    who, d = trouble
    if scene.story and d.verb in MISHAPS:
        return
    said = theirs(d.said)
    rest = said.partition(" ")[2]
    about = tuple(i for i in (memory.ids.get(d.verb), d.what) if i is not None)
    pools = {"who": [Fill(who)], "mine": [Fill(did(" ".join("your" if w == "their" else w for w in said.split())), about)],
             "do": [Fill(" ".join({"their": "your", "themselves": "yourself", "you": "them"}.get(w, w) for w in said.split()), about)], "they_do": [Fill(said, about)], "does": [Fill(does(said), about)], "did": [Fill(did(said), about)],
             "doing": [Fill(f"{doing(d.verb)} {rest}".strip(), about)], "treat": listed(memory, "solve_treats"), "chore": listed(memory, "solve_chores"),
             "being": [Fill(one(memory, i), (i,), {"far": far(memory, i, about)}) for i in known(memory, named("beings"))],
             "gift": [Fill(one(memory, i), (i,), {"near": max((memory.near(i, a) for a in about), default=0.0)}) for i in known(memory, named("solve_gifts"))]}
    pools["trade"] = [Fill(one(memory, w), (w,), {"able": s}) for s, w in able(memory, about)]
    if d.what is not None and (d.verb not in MISHAPS or memory.cat[d.what] != BODY and countable(memory, d.what) == "one"):  # nobody makes a new arm or a new coffee
        pools |= {"thing": [Fill(memory.texts[d.what], (d.what,))], "things": [Fill(more(memory, d.what), (d.what,))],
                  "another": [Fill(one(memory, i), (i,), {"sure": sure, "near": max(0.0, memory.near(i, d.what))}) for sure, i in needed.stand_ins(memory, d.what)[:4]]}
    if d.verb in MISHAPS and not d.often:  # who has lost something has done nothing to stop them from
        filled((*FRAMES["comfort"], *(FRAMES["lost"] if d.verb in GONE else ())), rng, pools, put)
    else:
        filled(FRAMES["people"], rng, pools, put)


def by_talk(memory: Memory, scene: Scene, text: str, put: Callable[..., None], rng: random.Random) -> None:
    """What helps between people, whoever has to decide and a house of many, whatever it is about."""
    trouble = who_troubles(memory, scene)
    if scene.story:
        names = [name for name, i in scene.people if i is None] or [name for name, i in scene.people if i is not None and more(memory, i).split()[-1] != name.split()[-1]][:1]
    else:
        names = [trouble[0]] if trouble and trouble[1].verb not in MISHAPS else [f"your {m[1].lower()}" for m in WHOSE.finditer(text) if m[1].lower() in FOLK][:1]
        names = names or [name for name, _ in scene.people if any(g.startswith(f"get {name} to ") for g in scene.goals)][:1]  # who never does what they should
    filled(FRAMES["between"], rng, {"who": [Fill(name) for name in names[:2]]}, put, 2)
    if scene.story or UNDECIDED.search(text):
        filled(FRAMES["decide"], rng, {}, put)
    main = scene.people[0][0].split()[-1] if scene.people else ""
    if (scene.story and tokens(text).count(main.lower()) < MAIN or not scene.story and not trouble) and HOUSES & set(tokens(text)):
        filled(FRAMES["house"], rng, {}, put)


def by_crowd(memory: Memory, scene: Scene, put: Callable[..., None], rng: random.Random) -> None:
    """What to do where many do what they should not."""
    if scene.crowd is None or not scene.crowd[2]:
        return
    who, act, _ = scene.crowd
    first, _, rest = act.partition(" ")
    if first in ("find", "feel", "think", "have", "need", "want", "like", "suffer", "know", "believe"):  # this is nothing that one could stop them from
        return
    about = meant(memory, act)
    pools = {"who": [Fill(who)], "do": [Fill(act, about)], "does": [Fill(does(act), about)], "doing": [Fill(" ".join(w for w in f"{doing(first)} {rest}".split() if w != "their"), about)], "chore": listed(memory, "solve_chores"), "treat": listed(memory, "solve_treats"),
             "beasts": [Fill(more(memory, b), (b,), {"tie": max((tied(memory, b, a) for a in about), default=0.0)}) for b in some(rng, animals(memory), 40)],
             "being": [Fill(one(memory, i), (i,), {"far": far(memory, i, about)}) for i in known(memory, named("beings"))]}
    filled(FRAMES["crowd"], rng, pools, put)


def by_loss(memory: Memory, scene: Scene, text: str, put: Callable[..., None], rng: random.Random) -> None:
    """What to do about a thing that you have lost yourself, and about whoever had lent it to you."""
    for d in [d for d in mishaps(memory, scene) if d.you and d.verb in ("lose", "forget") and plain(memory, d.what) and memory.cat[d.what] == ARTIFACT and not big(memory, d.what)][:1]:
        pools = {"thing": [Fill(memory.texts[d.what], (d.what,))], "treat": listed(memory, "solve_snacks")}
        if d.verb == "lose":
            filled(FRAMES["gone"], rng, pools, put)
        if m := LENT.search(text):
            who = re.sub(r"^(?:my|a) ", "your ", (m["who"] or m["by"]).lower())
            who = f"your {who[:-1]}" if who.endswith("s") and who[:-1] in FOLK else f"your {who}" if who in FOLK else who
            filled(FRAMES["owed"], rng, pools | {"owner": [Fill(who)]}, put)


def by_mishap(memory: Memory, scene: Scene, put: Callable[..., None], rng: random.Random) -> None:
    """What to make of what is broken or spilled."""
    for d in [d for d in mishaps(memory, scene) if plain(memory, d.what)][:1]:
        x = d.what
        pools = {"it": [Fill(memory.texts[x], (x,))], "small": [] if big(memory, x) or memory.cat[x] == PLACE or d.verb in GONE else [Fill(memory.texts[x], (x,))], "being": [Fill(one(memory, i), (i,)) for i in known(memory, named("beings"))], "did": [Fill(did(d.said), (x,))],
                 "doing": [Fill(f"{doing(d.verb)} {d.said.partition(' ')[2]}".strip(), (x,))]}
        filled(FRAMES["mishap"], rng, pools, put)
        for idea in uses.imagine(memory, x, IDEAL["uses"], enough=6) if x in memory.things and d.verb not in GONE else ():
            other = memory.ids[idea.thing]
            sure = uses.sure(memory, x, other)
            put("use it as", f"use the {memory.texts[x]} as {one(memory, other)} from now on", (other,), 0.6 * sure, works=sure, new=uses.worth(memory, x, other))


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    scene, out = read(memory, text), []
    if unknown(memory, text):
        return out

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues | {"story": 1.0} if scene.story else clues))

    if (scene.for_all or not scene.story) and (move := next((g for g in scene.goals if scene.for_all or g.split()[0] in improve.MOVERS | BARS or g.startswith("get rid of")), "")):
        out += [m for m in improve.made(memory, move, rng) if scene.for_all or m.way.removeprefix("goal ") in DESIGNS]
    if scene.for_all:
        by_crowd(memory, scene, put, rng)
        return out
    if not scene.story:  # what is wanted and missing in a long one is easily mistaken
        by_what_people_do(memory, scene, put)
        by_missing(memory, scene, put, rng)
        by_goal(memory, scene, put, rng)
        by_mishap(memory, scene, put, rng)
        by_loss(memory, scene, text, put, rng)
    by_people(memory, scene, put, rng)
    by_talk(memory, scene, text, put, rng)
    about = [i for i in (*scene.things, *scene.missing) if not scene.story and plain(memory, i) and memory.texts[i] not in UNSAID]
    pools = {"thing": [Fill(memory.texts[i], (i,)) for i in about], "things": [Fill(more(memory, i), (i,)) for i in about], "game": listed(memory, "solve_games"), "treat": listed(memory, "solve_treats")}
    filled(FRAMES["any"], rng, pools, put, 2)
    return out
