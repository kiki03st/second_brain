"""The yardsticks of the sixth and seventh round of docs/bench/creativity_criteria.md: against people, on terms that are the
same for everybody.

    python bench/creative_fair.py                      all of it on the choosing part, a rehearsal
    python bench/creative_fair.py uses thinker         some of it
    python bench/creative_fair.py --part fresh         once, on what nobody had read, to runs/creative/fair_fresh.json
    python bench/creative_fair.py --part confirming    once more on what the sixth round read, to runs/creative/fair_again.json
    python bench/creative_fair.py --part marked        what takes people's marks, on the marked answers of both, to runs/creative/fair_marked.json

A list of twenty things is worth the share of people's answers that name one of them. That share does not hang on how many
answers there are, so small and large groups of people can be held side by side, and a list that knows nothing of the object
covers other objects' answers just as well. Others that face the crowd: half of the people, held against the other half; what
people of the same language name most for other objects; and, for likenesses, each table the engine reads.

The sixth round confirmed on the 127 objects of the fourth, read a second time; on 53 beginnings nobody had read, 50 of them
Spanish; and on what people wrote down in turn, 166 of them for a brick and a newspaper, 123 for tin cans and 101 for
cardboard boxes. Its record is runs/creative/fair_confirm.json and stays as it is. The seventh round reads the answers of
`cr_fresh` and the last part of `cr_figures`.
"""

import argparse
import collections
import json
import math
import random
import re
import statistics
import sys
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import cr_abroad
import cr_figures
import cr_fresh
import creative_like
from creative_answers import thing
from creative_crowd import IDEAS, LARGE, MINUTE, Cell, Things, best, by_object, counted, first, measure_readings, measure_stages, naming, said, top, twice
from creative_like import SHORT, Start, asked
from run_creative import DRAWS, OUT, correlation, memory, rounded, slope, spread

import cr_data

from brain.calc.creative import liken, uses
from brain.calc.creative.people import person

CROWD = 1000  # simulated people
PICKS = 10_000  # sets of things picked at random
OTHERS = 3  # objects of the same language that a list of what is popular there needs at least
mean = statistics.fmean
flat = lambda groups: mean(map(mean, groups))  # every object counts once
interval = lambda rows, f: [f(rows), *spread(rows, f)]


def covers(things: Sequence[int], answers: Sequence[Things]) -> float:
    """The share of the answers that name one of the things, in any meaning."""
    wanted = set(things)
    return mean(float(not wanted.isdisjoint(a)) for a in answers)


def beside(cell: Cell, cells: Mapping[Cell, object]) -> list[Cell]:
    """The other objects of the same language."""
    return [c for c in cells if c[0] == cell[0] and c[1] != cell[1]]


def own_other(lists: Mapping[Cell, Sequence[int]], where: Mapping[Cell, Sequence[Things]]) -> dict[Cell, tuple[float, float]]:
    """What a list covers of the answers to its object and, on average, of those to the others of the language."""
    return {c: (covers(things, where[c]), mean(covers(things, where[d]) for d in near)) for c, things in lists.items() if (near := beside(c, where))}


# ---- new uses: does the crowd know the object


def crowd(object: str) -> collections.Counter:
    m, out = memory(), collections.Counter()
    for n in range(CROWD):
        rng = random.Random(f"crowd {object} {n}")
        out.update(m.ids[x.thing] for x in uses.imagine(m, m.find(object), person(rng), 10 * MINUTE, rng, IDEAS))
    return out


def popular(cell: Cell, where: Mapping[Cell, Sequence[Things]]) -> collections.Counter:
    """How often people of this language name a thing for the other objects, every object counting the same."""
    out = collections.Counter()
    for c in beside(cell, where):
        for t, n in collections.Counter(a[0] for a in where[c]).items():
            out[t] += n / len(where[c])
    return out


def together(ours: Mapping[int, float], theirs: Mapping[int, float]) -> dict[int, float]:
    """What either says, by the product of the two shares."""
    share = lambda c, t: 0.001 + c.get(t, 0.0) / sum(c.values())
    return {t: share(ours, t) * share(theirs, t) for t in {*ours, *theirs}}


def halves(ours: Mapping[Cell, Sequence[int]], where: Mapping[Cell, Sequence[Things]], among: Sequence[Cell]) -> list[tuple[float, float]]:
    """Per object what the crowd's list, and that of half of the people, cover of the other half more than of the other
    objects' answers. Mean of ten ways to halve them."""
    got: dict[Cell, list[tuple[float, float]]] = collections.defaultdict(list)
    for seed in range(10):
        rng = random.Random(f"half {seed}")
        mixed = {c: rng.sample(a, len(a)) for c, a in where.items()}
        rest = {c: a[len(a) // 2 :] for c, a in mixed.items()}
        lists = {c: ours[c] for c in among}, {c: first(mixed[c][: len(mixed[c]) // 2]) for c in among}
        crowds, people = (own_other(x, rest) for x in lists)
        for c in among:
            got[c].append((crowds[c][0] - crowds[c][1], people[c][0] - people[c][1]))
    middle = lambda rows: tuple(map(mean, zip(*rows)))
    return [middle(cells) for cells in by_object({c: middle(pairs) for c, pairs in got.items()})]


Alike = tuple[float, float, float]  # the chance that somebody of the crowd and a person, two people, two of the crowd say the same


def cosine(rows: Sequence[Alike]) -> float:
    """How alike what the crowd says is to what people say, 0 to 1, whatever the size of the groups."""
    ab, bb, aa = (mean(r[k] for r in rows) for k in range(3))
    return ab / math.sqrt(aa * bb) if aa > 0 and bb > 0 else 0.0


def measure_uses(pool, part: str) -> dict:
    where, cells = naming(part), counted(part)
    objects = sorted({o for _, o in cells})
    counts = dict(zip(objects, pool.map(crowd, objects)))
    ours = {c: top(counts[c[1]]) for c in cells}
    rows = own_other(ours, where)
    more = by_object({c: a - b for c, (a, b) in rows.items()})
    large = [c for c in cells if len(where[c]) >= LARGE and beside(c, where)]
    pairs = halves(ours, where, large)
    reached = lambda rows: sum(a for a, _ in rows) / sum(b for _, b in rows)
    among = [c for c in cells if len(beside(c, where)) >= OTHERS]
    known = {c: popular(c, where) for c in among}
    lists = {
        "crowd": {c: ours[c] for c in among}, "popular": {c: top(known[c]) for c in among}, "both": {c: top(together(counts[c[1]], known[c])) for c in among},
    }
    share = {k: {c: covers(things, where[c]) for c, things in v.items()} for k, v in lists.items()}
    ahead = lambda a, b: by_object({c: share[a][c] - share[b][c] for c in among})
    named = {c: collections.Counter(t[0] for t in where[c]) for c in cells}
    alike = by_object({c: (creative_like.same(counts[c[1]], theirs), twice(theirs), twice(counts[c[1]])) for c, theirs in named.items()})
    alike = [tuple(map(mean, zip(*r))) for r in alike]
    return {
        "cells, objects, answers": [len(cells), len(objects), sum(len(where[c]) for c in cells)],
        "covers of its object, of the others": [flat(by_object({c: r[k] for c, r in rows.items()})) for k in (0, 1)],
        "U1 the difference": [*interval(more, flat), sum(mean(x) > 0 for x in more), len(more)],
        "U2 large cells, objects": [len(large), len(pairs)], "U2 crowd, half of the people": [mean(p[k] for p in pairs) for k in (0, 1)],
        "U2 part": interval(pairs, reached), "U2 by object": {o: pair for o, pair in zip(dict.fromkeys(c[1] for c in large), pairs)},
        "U3 cells, objects": [len(among), len({o for _, o in among})], "covers": {k: flat(by_object(v)) for k, v in share.items()},
        "U3 both, more than the popular alone": interval(ahead("both", "popular"), flat), "the crowd, more than the popular": interval(ahead("crowd", "popular"), flat),
        "U4 likeness": interval(alike, cosine), "the same thing is said by the crowd and a person, by two people, by two of the crowd": [mean(r[k] for r in alike) for k in range(3)],
        "by language": {l: [mean(r[0] for r in rs), mean(r[1] for r in rs), len(rs)] for l in sorted({c[0] for c in rows}) if (rs := [r for c, r in rows.items() if c[0] == l])},
        "ideas": {o: [memory().texts[t] for t in top(c)] for o, c in counts.items()},
    }


# ---- the thinker: what people had, too, against anything else people had


def measure_thinker(pool, part: str) -> dict:
    """In spreads of the marks of all answers to the object in the language. The mark of a thing is the mean of the answers
    that name it, and zero is a thing picked at random among all that people named. The interval is over objects. The chance
    is that as many things picked at random for the same objects are marked as high. Where nobody marked anything, there is
    nothing to say."""
    marked = {c: given for c in counted(part) if (given := [a for a in said(part)[c] if a.mark is not None])}
    objects = sorted({o for _, o in marked})
    ideas, rows, had, urns = dict(zip(objects, pool.map(best, objects))), collections.defaultdict(list), [], []
    for c, answers in marked.items():
        wide, marks = statistics.stdev(a.mark for a in answers), collections.defaultdict(list)
        for a in answers:
            for t in a.things:
                marks[t].append(a.mark / wide)
        any_thing = mean(map(mean, marks.values()))
        rows[c[1]] += (got := [mean(marks[t]) - any_thing for t in ideas[c[1]] if t in marks])
        had.append(len(got) / len(ideas[c[1]]))
        urns.append(([mean(v) - any_thing for v in marks.values()], len(got)))
    groups = [r for r in rows.values() if r]
    pooled = lambda g: mean(x for r in g for x in r)
    rng, high = random.Random(0), pooled(groups)
    picked = [pooled([rng.sample(urn, n) for urn, n in urns if n]) for _ in range(PICKS)]
    return {"ideas people had, objects": [sum(map(len, groups)), len(groups)], "share of the ideas": mean(had), "U5 above any thing people named": interval(groups, pooled),
            "U5 as high by chance": mean(x >= high for x in picked),
            "by object": {o: [len(r), mean(r)] for o, r in rows.items() if r}}


# ---- likenesses

SPANISH = {  # the beginnings nobody had read; a question mark where the collection lost an accent
    "La hermosa flor es": "beautiful flower", "El edificio feo es": "ugly building", "El taz?n vac?o es": "empty bowl", "El abrigo largo es": "long coat", "El queso viejo es": "old cheese",
    "La falda corta es": "short skirt", "La ensalada saludable es": "healthy salad", "La superficie lisa es": "smooth surface", "La lija ?spera es": "rough sandpaper",
    "La pizza grasienta es": "greasy pizza", "El p?jaro temprano es": "early bird", "La maleta completa es": "full suitcase", "Las tijeras desafiladas son": "dull scissors",
    "La hoja verde es": "green leaf", "El olor dulce es": "sweet smell", "El corredor r?pido es": "fast runner", "La cuerda fuerte es": "strong rope", "El suelo marr?n es": "brown floor",
    "La computadora r?pida es": "fast computer", "El sol radiante es": "bright sun", "La cama inc?moda es": "uncomfortable bed", "El t?nel oscuro es": "dark tunnel", "El sabor agrio es": "sour taste",
    "El l?piz afilado es": "sharp pencil", "La pluma ligera es": "light feather", "La sopa deliciosa es": "delicious soup", "La comida sosa es": "bland food", "La cama blanda es": "soft bed",
    "El pastel dulce es": "sweet cake", "La piedra rugosa es": "rough stone", "El amigo cercano es": "close friend", "El toque suave es": "gentle touch", "El pelo mojado es": "wet hair",
    "El port?til cerrado es": "closed laptop", "El ?rbol viejo es": "old tree", "La estrella distante es": "distant star", "El libro grueso es": "thick book", "El libro abierto es": "open book",
    "La c?moda silla es": "comfortable chair", "La silla dura es": "hard chair", "La toalla seca es": "dry towel", "El tren tarde es": "late train", "La caja pesada es": "heavy box",
    "El papel delgado es": "thin paper", "La planta joven es": "young plant", "La pimienta picante es": "spicy pepper", "El coche sucio es": "dirty car", "El caminante lento es": "slow walker",
    "El reloj lento es": "slow clock", "El plato limpio es": "clean plate",
}
ENGLISH = ("boring class", "bad movie", "messy room")  # nobody had read these either
LOST = "\u00d4\u00f8\u03a9"  # what stands where a letter with an accent was
ACCENTS = re.compile("[áéíóúüñ]")
THAN = re.compile(r"\b(?:como|(?:más|menos)\b.*?\bque|igual(?:es)? (?:a|que)|parecid[oa]s? a|similar(?:es)? a)\s+(.+)")  # "más lento que un caracol"
PASSED = frozenset("es son está están tan muy mi mis tu tus su sus este esta".split())  # before the noun


@lru_cache(maxsize=1)
def mended() -> dict[str, str]:
    """Spanish words whose accent is a question mark, and the only word each can be."""
    means, forms = cr_abroad.dictionary("es")
    out = collections.defaultdict(set)
    for w in (*means, *forms):
        if " " not in w and ACCENTS.search(w):
            out[ACCENTS.sub("?", w)].add(w)
    return {k: next(iter(v)) for k, v in out.items() if len(v) == 1}


def spanish(answer: str, beginning: str = "") -> tuple[int, ...]:
    """What a Spanish answer compares with: the noun after "como un", or else the first one. The beginning may be repeated."""
    text = " ".join(answer.replace(LOST, "?").lower().split())
    if ACCENTS.sub("?", text).startswith(beginning.lower()):
        text = text[len(beginning) :]
    text = re.sub(r"[^\s.,;:!()]+", lambda g: mended().get(g[0], g[0]), text)
    if than := THAN.search(text):
        text = than[1]
    return cr_abroad.first_noun("es", [w for w in re.findall(r"[^\W\d_]+", text) if w not in PASSED], memory(), 2)


Told = tuple[Things, str, float]  # the thing in up to three meanings, the answer, its mark


@lru_cache(maxsize=2)
def likened(part: str) -> dict[Start, list[Told]]:
    """By beginning. The choosing half of the fifth round to choose on, what nobody had read in the sixth to confirm on."""
    if part == "choosing":
        return {s: [((t,) if t else (), text, y) for t, text, y in creative_like.said(False)[s]] for s in creative_like.metaphors(False)}
    m, out = memory(), collections.defaultdict(list)
    for language, prompt, text, mark in cr_abroad.rows("Metaphors"):
        if language == "spanish":
            beginning = prompt.removesuffix("...").replace(LOST, "?")
            start, things = tuple(SPANISH[beginning].split()), spanish(text, beginning)
        elif prompt in ENGLISH:
            start = tuple(prompt.split())
            things = (t,) if (t := creative_like.vehicle(m, text, *start)) else ()
        else:
            continue
        out[start].append((() if m.find(start[1]) in things else things, text, mark))
    return dict(sorted(out.items()))


def compared(part: str) -> dict[Start, list[Things]]:
    """The answers that name a thing, of every beginning that has enough of them."""
    out = {s: [t for t, _, _ in answers if t] for s, answers in likened(part).items()}
    return {s: things for s, things in out.items() if len(things) >= cr_abroad.LEAST}


def other_topics(starts: Sequence[Start]) -> dict[Start, str]:
    """For every beginning the topic of one that is far down the list."""
    return {s: starts[(i + len(starts) // 2) % len(starts)][1] for i, s in enumerate(starts)}


def likes(job: tuple[Start, str | None]) -> collections.Counter:
    """The first likeness of every simulated person within a minute, of a quality and a topic, or of the quality alone."""
    start, topic = job
    m, out = memory(), collections.Counter()
    for n in range(CROWD):
        rng = random.Random(f"like {start} {n}")
        out.update(m.ids[x.thing] for x in liken.imagine(m, *asked((start[0], topic or "")), person(rng), MINUTE, rng, 1))
    return out


def liked(start: Start) -> list[int]:
    """The thinker's likenesses."""
    m = memory()
    return [m.ids[x.thing] for x in liken.imagine(m, *asked(start), creative_like.IDEAL["like"], enough=creative_like.TOP)]


def as_people(ours: Mapping[int, float], answers: Sequence[Things]) -> Alike:
    """`ours` may be a table of the engine, too: then its shares are taken as they are."""
    theirs, whole = collections.Counter(a[0] for a in answers), sum(ours.values())
    if not whole:
        return 0.0, twice(theirs), 0.0
    counted = isinstance(ours, collections.Counter)
    return creative_like.same(ours, theirs) if counted else sum(x * theirs[t] for t, x in ours.items()) / whole / theirs.total(), twice(theirs), twice(ours) if counted else sum((x / whole) ** 2 for x in ours.values())


def measure_likes(pool, part: str) -> dict:
    m, where = memory(), compared(part)
    starts = list(where)
    topics = other_topics(starts)
    jobs = [(s, t) for s in starts for t in (s[1], topics[s], None)]
    counts = dict(zip(jobs, pool.map(likes, jobs)))
    can = set(liken.nameable(m))
    kinds = {"crowd": lambda s: counts[s, s[1]], "with another topic": lambda s: counts[s, topics[s]], "without a topic": lambda s: counts[s, None]}
    kinds |= {k: lambda s, k=k: {t: x for t, x in liken.told(m, m.find(s[0]))[k].items() if t in can} for k in liken.NEVER}
    rows = {k: [as_people(f(s), where[s]) for s in starts] for k, f in kinds.items()}
    crossed = [mean(as_people(counts[s, s[1]], where[o])[0] for o in starts if o[0] != s[0] and o[1] != s[1]) for s in starts]
    less = {}
    for k in list(kinds)[1:]:
        pairs = list(zip(rows["crowd"], rows[k]))
        less[k] = interval(pairs, lambda c: cosine([a for a, _ in c]) - cosine([b for _, b in c]))
    marked = []
    for s in starts:
        quality, topic = asked(s)
        got = [(liken.far(m, topic, a[0]), liken.works(m, quality, a[0]), liken.worth(m, quality, topic, a[0]), y, float(n))
               for a, text, y in likened(part)[s] if a and a[0] in can and (n := len(text.split())) <= SHORT]
        middle = [mean(c) for c in zip(*got)]
        marked.append([tuple(x - c for x, c in zip(r, middle)) for r in got])
    longer = slope([(r[4], r[3]) for rs in marked for r in rs])
    of = lambda k: lambda groups: correlation([(r[k], r[3] - longer * r[4]) for g in groups for r in g])
    ideas = dict(zip(starts, pool.map(liked, starts)))
    hit = lambda s, o: mean([float(any(t in a for a in where[o])) for t in ideas[s]] or [0.0])
    had = [(hit(s, s), mean(hit(s, o) for o in starts if o[0] != s[0] and o[1] != s[1])) for s in starts]
    return {
        "beginnings, answers": [len(starts), sum(map(len, where.values()))], "answers that name a thing": sum(map(len, where.values())) / sum(map(len, likened(part).values())),
        "L1 likeness": {k: interval(r, cosine) for k, r in rows.items()}, "L1 the crowd, more than": less,
        "the same thing is said by the crowd and a person, by two people, by two of the crowd": [mean(r[k] for r in rows["crowd"]) for k in range(3)],
        "beginnings where its own is above the others": [sum(a[0] > b for a, b in zip(rows["crowd"], crossed)), len(starts)],
        "L3 marks go with": {k: interval(marked, of(n)) for n, k in enumerate(("far from the topic", "goes with the quality", "what the engine goes by"))}, "marked answers": sum(map(len, marked)),
        "L4 the thinker's ideas that people had, of its own beginning, of another": [mean(a for a, _ in had), mean(b for _, b in had)],
        "L4 the difference": interval([a - b for a, b in had], mean),
        "ideas": {" ".join(s): [m.texts[t] for t in ideas[s]] for s in starts}, "ideas of the crowd": {" ".join(s): [m.texts[t] for t, _ in counts[s, s[1]].most_common(12)] for s in starts},
    }


# ---- likenesses people wrote one by one


def figures(part: str) -> dict[Start, set[int]]:
    """By quality and topic what people wrote for Fig-QA that is so: four of five pairs to choose on, the rest is fresh."""
    m, out = memory(), collections.defaultdict(set)
    for x in cr_figures.likenesses(m, part == "fresh"):
        if x.so and x.topic:
            out[m.texts[x.quality], m.texts[x.topic]].add(x.thing)
    return dict(sorted(out.items()))


def measure_figures(pool, part: str) -> dict:
    """How likely somebody of the crowd says of a topic just what a person wrote: "The train is as slow as a snail". It is
    held against the root of the chance that two of the crowd agree. How often two people would agree nobody knows here, but
    that is the same for everybody who is held against them."""
    m, written = memory(), figures(part)
    starts, can = list(written), set(liken.nameable(m))
    topics = other_topics(starts)
    jobs = [(s, t) for s in starts for t in (s[1], topics[s])]
    counts = dict(zip(jobs, pool.map(likes, jobs)))
    kinds = {"crowd": lambda s: counts[s, s[1]], "with another topic": lambda s: counts[s, topics[s]]}
    kinds |= {k: lambda s, k=k: {t: x for t, x in liken.told(m, m.find(s[0]))[k].items() if t in can} for k in liken.NEVER}
    rows = {}
    for k, said_of in kinds.items():
        rows[k] = []
        for s in starts:
            ours = said_of(s)
            whole = sum(ours.values())
            agree = 0.0 if not whole else twice(ours) if isinstance(ours, collections.Counter) else sum((x / whole) ** 2 for x in ours.values())
            rows[k].append((mean(ours.get(t, 0.0) for t in written[s]) / whole if whole else 0.0, agree))
    near = lambda c: mean(a for a, _ in c) / math.sqrt(mean(b for _, b in c))
    ideas = dict(zip(starts, pool.map(liked, starts)))
    hit = lambda s, o: mean(float(t in ideas[s]) for t in written[o])
    had = [(hit(s, s), mean(hit(s, o) for o in starts if o[0] != s[0] and o[1] != s[1])) for s in starts]
    return {
        "beginnings, those whose thing the engine could say": [len(starts), sum(not written[s].isdisjoint(can) for s in starts)],
        "the crowd says it, two of the crowd agree": [mean(r[k] for r in rows["crowd"]) for k in (0, 1)],
        "L1 likeness": {k: interval(r, near) for k, r in rows.items()},
        "L1 the crowd, more than": {
            k: interval(list(zip(rows["crowd"], rows[k])), lambda c: near([a for a, _ in c]) - near([b for _, b in c])) for k in list(kinds)[1:]
        },
        "L4 it is among the thinker's ideas, of its own beginning, of another": [mean(a for a, _ in had), mean(b for _, b in had)],
        "L4 the difference": interval([a - b for a, b in had], mean),
        "ideas": {" ".join(s): [m.texts[t] for t in ideas[s]] for s in starts},
    }


# ---- one idea after the other, where it is known who wrote what in which order

ASKED = {"can": "Tin Cans", "box": "Cardboard Boxes"}
Line = list[tuple[int, int | None, float | None]]  # the place in somebody's list, the thing the answer names, its mark where people gave one


def written(part: str) -> dict[tuple[str, str], Line]:
    """By object and person. The marks of the Spanish set are two experts'. Those of the cans and boxes are no marks: a program
    counted how far every answer is from the one before. Nobody marked what the students of the fresh part wrote."""
    m, out = memory(), collections.defaultdict(list)
    english = lambda answer, object: i if (t := thing(answer, m.ids)) and t != object and (i := m.ids[t]) in m.things else None
    if part == "fresh":
        for x in cr_fresh.students():
            if cr_fresh.unread(("students", object := cr_fresh.called(x.object, m)), m):
                out[object, x.person].append((x.place, next(iter(cr_fresh.names(x.answer, object, m)), None), None))
        return dict(out)
    if part == "choosing":
        for u in cr_data.uses(True):
            line = out[u.object, u.person]
            line.append((len(line) + 1, english(u.answer, u.object), u.score))
        return dict(out)
    for r in cr_data.sheet(cr_data.SRC / "spanish.xlsx")[1:]:
        object = {"ladrillo": "brick", "periódico": "newspaper"}[r[2].lower()]
        line, things = out[object, r[1]], cr_abroad.names("es", r[3], m)
        line.append((len(line) + 1, things[0] if things and m.find(object) not in things else None, mean((float(r[4]), float(r[5])))))
    _, *rows = cr_data.sheet(cr_data.SRC / "cans.xlsx")
    for object, start, answers in (("can", 1, 34), ("box", 186, 43)):  # whom, then again and again what was asked, the answer and the distance
        for r in rows:
            if start in r and r.get(start + 1, "").startswith(ASKED[object]):
                said_in_turn = [r[c] for k in range(answers) if (c := start + 2 + 3 * k) in r]
                out[object, r[start]] = [(k, english(answer, object), None) for k, answer in enumerate(said_in_turn, 1)]
    return dict(out)


def one_after_another(line: Line, m) -> float | None:
    """How much more alike two ideas next to each other are than two that stand three or more apart."""
    near, far = [], []
    for a, b in ((a, b) for i, a in enumerate(line) for b in line[i + 1 :]):
        if a[1] and b[1] and a[1] != b[1] and (gap := b[0] - a[0]) != 2:
            (near if gap == 1 else far).append(m.near(a[1], b[1]))
    return mean(near) - mean(far) if near and far else None


def rising(line: Sequence[tuple[int, float]]) -> list[tuple[float, float]]:
    """Places and values as differences from the list's own means, so that who writes more or better does not count."""
    if len(line) < 3:
        return []
    x, y = mean(k for k, _ in line), mean(v for _, v in line)
    return [(k - x, v - y) for k, v in line]


def anew(objects: Sequence[Sequence], f) -> list[float]:
    """The value for the lists of all objects, and the middle 95% when objects are drawn anew and lists within each."""
    over, rng = lambda groups: f([line for lines in groups for line in lines]), random.Random(0)
    drawn = (over([rng.choices(lines, k=len(lines)) for lines in rng.choices(objects, k=len(objects))]) for _ in range(DRAWS))
    got = sorted(v for v in drawn if v is not None)
    return [over(objects), *(round(got[int(len(got) * q)], 4) for q in (0.025, 0.975))]


def wrote(job: tuple[str, tuple[int, ...]]) -> list[list[tuple[int, int, float]]]:
    """Twenty lists of simulated people for each of people's, as long as it: place, thing, the engine's own estimate of how
    original it is. With five the draw alone moved O2 from 0.004 to 0.011."""
    object, lengths = job
    m, out = memory(), []
    for n, length in enumerate(lengths * 20):
        rng = random.Random(f"list {object} {n}")
        found = uses.imagine(m, m.find(object), person(rng), 10 * MINUTE, rng, length)
        out.append([(k, m.ids[x.thing], x.new) for k, x in enumerate(found, 1)])
    return out


def measure_order(pool, part: str) -> dict:
    """Do later ideas get more original, and does one idea bring the next? In people's lists and in those of simulated people,
    who write as many of the same length for every object."""
    m, lines = memory(), written(part)
    objects = sorted({o for o, _ in lines})
    of = {o: [l for (q, _), l in lines.items() if q == o] for o in objects}
    marks = {o: [y for l in of[o] for *_, y in l if y is not None] for o in objects}
    lengths = {o: tuple(n for l in of[o] if (n := sum(t is not None for _, t, _ in l)) >= 3) for o in objects}
    ours = dict(zip(objects, pool.map(wrote, lengths.items())))
    fresh = lambda o, t: uses.new(m, m.find(o), t)
    over = lambda groups: slope([p for g in groups for p in g])
    each = lambda row, among: [rows for o in objects if (rows := [r for l in among[o] if (r := row(o, l))])]  # by object, those lists that tell something
    climbs = {
        "people, marks": each(lambda o, l: rising([(k, y / statistics.stdev(marks[o])) for k, _, y in l] if marks[o] else []), of),
        "people, the engine's estimate": each(lambda o, l: rising([(k, fresh(o, t)) for k, t, _ in l if t]), of),
        "simulated people, the engine's estimate": each(lambda o, l: rising([(k, x) for k, _, x in l]), ours),
    }
    apart = lambda o, l: [] if (x := one_after_another(l, m)) is None else [x]
    chains = {"people": each(apart, of), "simulated people": each(apart, ours)}
    both = lambda groups, f: {"over objects": anew(groups, f), "over lists": interval([r for g in groups for r in g], f), "objects, lists": [len(groups), sum(map(len, groups))]}
    return {
        "lists by object": {o: len(of[o]) for o in objects}, "answers, those that name a thing": [sum(map(len, lines.values())), sum(t is not None for l in lines.values() for _, t, _ in l)],
        "O1 change with every idea": {k: both(v, over) for k, v in climbs.items() if v},
        "O2 next to each other, more alike than farther apart": {k: both(v, lambda rows: mean(x for r in rows for x in r)) for k, v in chains.items() if v},
    }


MEASURES = {
    "uses": measure_uses, "thinker": measure_thinker, "likes": measure_likes, "figures": measure_figures, "order": measure_order,
    "stages": measure_stages, "readings": measure_readings,
}
PARTS = {  # what is measured on it, and where the numbers go
    "choosing": (tuple(MEASURES), "fair_rehearsal.json"),
    "confirming": (tuple(k for k in MEASURES if k != "figures"), "fair_again.json"),
    "fresh": (tuple(k for k in MEASURES if k != "likes"), "fair_fresh.json"),
    "marked": (("thinker", "stages"), "fair_marked.json"),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("measures", nargs="*", choices=[*MEASURES, []], help="all of the part when none is named")
    parser.add_argument("--part", choices=PARTS, default="choosing")
    args = parser.parse_args()
    there, name = PARTS[args.part]
    path = OUT / name
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    wanted = args.measures or there
    if args.part != "choosing" and (done := [w for w in wanted if w in out]):
        print(f"already read once: {', '.join(done)}", file=sys.stderr)
        return 1
    if nothing := [w for w in wanted if w not in there]:
        print(f"the {args.part} part has nothing for: {', '.join(nothing)}", file=sys.stderr)
        return 1
    with ProcessPoolExecutor(4) as pool:
        for name in wanted:
            start = time.time()
            out[name] = rounded(MEASURES[name](pool, args.part))
            path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"== {name}, {time.time() - start:.0f} s")
            for k, v in out[name].items():
                if "ideas" not in k:
                    print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
