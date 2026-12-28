"""How a sentence goes on: "When I opened my closet" … "a moth was ironing my shirts".

Frames by hand (source: design) for what children and grown-ups write who were asked for an unusual ending. Somebody who does not
belong there is busy with what is there, wants to borrow it, jumps out of it, lives in it, has left a letter in it, is paid for
something, is as big as a house or is not allowed there; a crowd is having its party. A thing turned into what looks like it, is made
of something odd, does what only the living do, asks for something or takes its leave, or everything there turned into glass. One has
become somebody else, has swapped voices with them or begins to croak like a frog, everybody has shrunk, it is another time, behind it
lies another place, one finds a map that leads there or an egg as big as a drum, somebody was only dreaming it, odd things fall from the
sky. What is there, what one does with it and who could comes from memory.
"""

import random

from brain.calc.creative.forms import an, did, doing, many
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import (ARTIFACT, FOOD, acts, animals, around, big, cast, clean, countable, far, heads, kin, known, lookalikes, named, numerous, one, ours, owner, plain, props,
                                       root, shape, some, tied, with_it)
from brain.calc.creative.words import GRAMMAR, tokens

THERE = 32  # so many of the things that are there are thought of
STRANGE = 0.45  # who turns up has at least so little to do with what the sentence is about
ME = {"my": ("I", "me"), "our": ("we", "us"), "their": ("they", "them"), "his": ("he", "him"), "her": ("she", "her"), "your": ("you", "you"), "the": ("everybody", "everybody")}


HOLDERS = frozenset(named("holders"))
ALONE = ("I", "he", "she")  # one alone turns into one


def last(memory: Memory, thing: int) -> str:
    return memory.texts[thing].split(" ")[-1]


def furnished(memory: Memory, text: str) -> tuple[tuple[int, ...], list[tuple[float, int]]]:
    """What the beginning is about, and what is there, the surest first."""
    about = heads(memory, text) or tuple(i for w in tokens(text) if w not in GRAMMAR and (i := root(memory, w)) is not None and memory.conc[i] > 3)
    there: dict[int, float] = {}
    for h in about:
        for part in (h, *known(memory, memory.texts[h].split(" ")[-1:])):
            for i, w in around(memory, part).items():
                there[i] = max(there.get(i, 0.0), w)
    most = max(there.values(), default=1.0)
    return about, sorted(((w / most, i) for i, w in there.items() if i not in about), key=lambda x: (-x[0], x[1]))[:THERE]


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    about, there = furnished(memory, text)
    form = shape(text)
    own = kin(text) if form == "that" else owner(text)
    outside = any(memory.texts[h] in named("weather") for h in about) or not about
    who = [w for w in cast(memory) if far(memory, w, about) >= STRANGE]
    me, form_one = ME[own], tokens(text)[-1:] in (["i"], ["he"], ["she"], ["it"])
    out: list[Made] = []

    def put(way: str, clause: str, verb: str, parts, strong: float, told: str = "", **clues: float) -> None:
        """One phrase in the three forms a beginning may want; `told` is what somebody tells, where that is said in another way."""
        said = verb if form == "verb" else f"that {told or clause}" if form == "that" else clause
        out.append(Made(clean(said), way, tuple(parts), max(1e-6, strong), clues))

    for sure, thing in there:
        name = ours(memory, thing, own)
        ties = sorted(((tied(memory, w, thing), w) for w in who), reverse=True)
        for fit, act in acts(memory, thing)[:8]:
            for tie, w in some(rng, ties[:10], 3) + some(rng, ties, 2):
                busy = with_it(doing(act), name)
                put("intruder", f"{one(memory, w)} was {busy}", f"found {one(memory, w)} {busy}", (w, thing), sure * fit * (0.3 + 0.7 * tie),
                    sure=sure, fit=fit, tie=tie, far=far(memory, w, about))
        if not big(memory, thing) and memory.cat[thing] == ARTIFACT:
            for tie, w in some(rng, ties[:12], 3):
                put("loan", f"{one(memory, w)} wanted to borrow {name}", f"lent {name} to {one(memory, w)}", (w, thing), sure * (0.3 + 0.7 * tie) * 0.5,
                    sure=sure, tie=tie, far=far(memory, w, about))
    for sure, thing in [(1.0, h) for h in about if plain(memory, h)] + there[:22]:
        text_, whole = memory.texts[thing], thing in about or big(memory, thing)
        name = f"the {text_}" if whole else ours(memory, thing, own)
        several = countable(memory, thing) == "many" or not whole and numerous(memory, thing)
        was = "were" if several else "was"
        for k, other in enumerate(i for i in lookalikes(memory, thing) if far(memory, i, about) >= 0.6 and countable(memory, i) != "many"):
            if k == 8:
                break
            into = one(memory, other) if not several or countable(memory, other) != "one" else many(memory.texts[other])
            put("turned", f"{name} turned into {into}", f"saw {name} turn into {into}", (thing, other), sure * (1 - 0.08 * k),
                sure=sure, like=memory.looks(thing, other) or 0.0, far=far(memory, thing, (other,)))
        for stuff in some(rng, named("made_of"), 4):
            if text_ != stuff and (i := memory.ids.get(stuff)) is not None:
                put("made of", f"{name} {was} made of {stuff}", f"noticed that {name} {was} made of {stuff}", (thing, i), sure * 0.6,
                    sure=sure, far=far(memory, thing, (i,)))
        for act in some(rng, named("alive"), 3):
            if (i := memory.ids.get(act)) is not None:
                put("alive", f"{name} began to {act}", f"{'heard' if act in named('heard') else 'saw'} {name} {act}", (thing, i), sure * 0.6,
                    sure=sure, tie=max(0.0, memory.near(thing, i)))
    for w in who:
        crowd, near = many(memory.texts[w]), 1 - far(memory, w, about)
        for act in some(rng, named("play"), 2):
            clause = f"a crowd of {crowd} started {doing(act)}" if outside else f"it was full of {crowd} {doing(act)}"
            put("crowd", clause, f"met a group of {crowd} {doing(act)}", (w, *known(memory, act.split(" ")[-1:])), 0.15 + 0.4 * near,
                f"the whole house was full of {crowd} {doing(act)}", far=1 - near)
    holds = [(1.0, h, "it") for h in about if last(memory, h) in HOLDERS] + [(s, i, ours(memory, i, own)) for s, i in there if last(memory, i) in HOLDERS]
    for sure, thing, name in holds[:12]:
        ties = sorted(((tied(memory, w, thing), w) for w in who), reverse=True)
        for tie, w in some(rng, ties[:12], 3) + some(rng, ties, 3):
            who_, clues = one(memory, w), {"sure": sure, "tie": tie, "far": far(memory, w, about)}
            easy = sure * (0.3 + 0.7 * tie)
            put("jumps out", f"{who_} jumped out of {name}", f"saw {who_} jump out of {name}", (w, thing), 0.8 * easy, **clues)
            put("letter", f"there was a letter from {who_} in {name}", f"found a letter from {who_} in {name}", (w, thing), 0.6 * easy, **clues)
            put("lives in", f"a family of {many(memory.texts[w])} was living in {name}", f"found a family of {many(memory.texts[w])} living in {name}", (w, thing), 0.7 * easy, **clues)
    for sure, thing in there[:14]:
        if big(memory, thing) or memory.cat[thing] not in (ARTIFACT, FOOD):
            continue
        name = ours(memory, thing, own)
        put("floats", f"{name} floated up into the air", f"saw {name} float up into the air", (thing,), 0.4 * sure, sure=sure)
        for wish in some(rng, named("wishes"), 2):
            put("asks", f"{name} asked {me[1]} for {wish}", f"heard {name} ask for {wish}", (thing, *known(memory, wish.split(" ")[-1:])), 0.4 * sure, sure=sure)
        for leave in some(rng, named("flies" if outside else "leaves"), 2):
            put("leaves", f"{name} {did(leave)}", f"saw {name} {leave}", (thing, *known(memory, leave.split(" ")[:1])), 0.4 * sure, sure=sure)
    vast, giant, tiny, voices = (known(memory, named(k)) for k in ("vast", "giant", "tiny", "voices_of"))
    for w in some(rng, who, 40):
        who_, crowd, near = one(memory, w), many(memory.texts[w]), 1 - far(memory, w, about)
        put("became", f"{me[0]} turned into {who_ if me[0] in ALONE else crowd}", f"turned into {who_ if form_one else crowd}", (w,), 0.2 + 0.4 * near, far=1 - near)
        put("dreams", f"{who_} woke up, and it had all been {'its' if w in animals(memory) else 'their'} dream", f"found out that {who_} was only dreaming it all", (w,), 0.15 + 0.3 * near, far=1 - near)
        put("not allowed", f"a sign said that {crowd} were not allowed there", f"saw a sign that said that {crowd} were not allowed there", (w,), 0.15 + 0.4 * near, far=1 - near)
        for work in some(rng, named("paid"), 1):
            put("job", f"{who_} was {doing(work)}", f"found {who_} {doing(work)}", (w, *known(memory, work.split(" ")[-1:])), 0.15 + 0.4 * near, far=1 - near)
        for what in some(rng, named("swapped"), 1):
            put("swapped", f"{me[0]} swapped {what} with {who_}", f"swapped {what} with {who_}", (w, *known(memory, [what])), 0.15 + 0.3 * near, far=1 - near)
        for size in some(rng, tiny if w in vast else giant, 1):
            whole = f"{who_} {'no bigger than' if w in vast else 'as big as'} {one(memory, size)}"
            put("other size", f"{whole} was waiting there", f"met {whole}", (w, size), 0.15 + 0.3 * near, far=1 - near)
    for voice in voices:
        does = {i: s for name, s in memory.deeds("doer", memory.texts[voice]).items() if (i := memory.ids.get(name)) in animals(memory)}
        for w in sorted(does, key=lambda w: (-does[w], w))[:1]:
            like = one(memory, w) if me[0] in ALONE else many(memory.texts[w])
            put("voice", f"{me[0]} began to {memory.texts[voice]} like {like}", f"began to {memory.texts[voice]} like {one(memory, w) if form_one else many(memory.texts[w])}", (voice, w), 0.3,
                sure=min(1.0, does[w] / 8), far=far(memory, w, about))
    for stuff in named("made_of"):
        if (i := memory.ids.get(stuff)) is not None:
            put("everything", f"everything there turned into {stuff}", f"saw everything there turn into {stuff}", (i,), 0.25, far=far(memory, i, about))
    for when in named("times"):
        when = when.replace("my ", own + " ") if own != "the" else when
        put("another time", f"it was suddenly {when}", f"found out that it was {when}", known(memory, when.split(" ")[-1:]), 0.25)
    for place in known(memory, named("places")):
        text_ = memory.texts[place]
        put("elsewhere", f"the whole street became {an(text_)}" if outside else f"there was a whole {text_} inside", f"found a door that led to {an(text_)}",
            (place,), 0.3, f"{me[0]} had found a door that led to {an(text_)}", far=far(memory, place, about))
        put("map", f"{me[0]} found a map that led to {an(text_)}", f"found a map that led to {an(text_)}", (place,), 0.25, far=far(memory, place, about))
    for small in tiny:
        size = f"shrank to the size of {an(memory.texts[small])}"
        put("size", f"everybody {size}", size, (small,), 0.25)
    fit = [i for i in props(memory) if memory.cat[i] in (FOOD, ARTIFACT) and not big(memory, i) and countable(memory, i) != "mass" and memory.conc[i] > 4.7
           and memory.freq[i] > 2 and memory.reminders.get(i, 0.0) > 0.6 and far(memory, i, about) > 0.7]
    for i in some(rng, [i for i in fit if countable(memory, i) == "one"], 12):
        put("egg", f"{me[0]} found an egg as big as {one(memory, i)}", f"found an egg as big as {one(memory, i)}", (i,), 0.25, far=far(memory, i, about))
    if outside:
        for i in some(rng, fit, 60):
            things = many(memory.texts[i]) if countable(memory, i) == "one" else memory.texts[i]
            put("fall", f"{things} fell from the sky", f"saw {things} fall from the sky", (i,), 0.4, far=far(memory, i, about), food=float(memory.cat[i] == FOOD))
    return out
