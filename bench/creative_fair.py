"""The yardsticks of the sixth to the eleventh round of docs/bench/creativity_criteria.md: against people, on terms that are
the same for everybody.

    python bench/creative_fair.py                      all of it on the choosing part, a rehearsal
    python bench/creative_fair.py uses thinker         some of it
    python bench/creative_fair.py --part books         likenesses out of the half of the books that may be read, to runs/creative/fair_books.json
    python bench/creative_fair.py --part control       people of the study that the tenth round reads, who had been read, to runs/creative/fair_control.json
    python bench/creative_fair.py --part eleventh      once, on what nobody had read, to runs/creative/fair_eleventh.json
    python bench/creative_fair.py --part lists         the order of ideas, in the lists of this round and of the tenth, to runs/creative/fair_eleventh_lists.json
    python bench/creative_fair.py --part marked        what takes people's marks, on every answer that has one, to runs/creative/fair_eleventh_marked.json
    python bench/creative_fair.py --part unheard       what takes people's marks, on those that nobody had read when the thinker got its shape, to runs/creative/fair_eleventh_unheard.json
    python bench/creative_fair.py --part tenth         what simulated people say, once more on what the tenth round read, to runs/creative/fair_eleventh_tenth.json,
                                                       and in the same way --part left, unread, fresh and confirming on what the rounds before it read
    python bench/creative_fair.py --part draws         U2 once more on the answers of the eleventh round, with others in the crowd's place, to runs/creative/fair_eleventh_draws.json
    python bench/creative_fair.py --part scale         what the zero of U5 is worth, and U5 by language, to runs/creative/fair_eleventh_scale.json
    python bench/creative_fair.py --part lists --now   any of the above once more, with the engine as it is now, to runs/creative/again.json

A list of twenty things is worth the share of people's answers that name one of them. That share does not hang on how many
answers there are, so small and large groups of people can be held side by side, and a list that knows nothing of the object
covers other objects' answers just as well. Others that face the crowd: half of the people, held against the other half; what
people of the same language name most for other objects; and, for likenesses, each table the engine reads.

The sixth round confirmed on the 127 objects of the fourth, read a second time; on 53 beginnings nobody had read, 50 of them
Spanish; and on what people wrote down in turn, 166 of them for a brick and a newspaper, 123 for tin cans and 101 for
cardboard boxes. The seventh read the answers of `cr_fresh` and the last part of `cr_figures`, the eighth those of `cr_unread`,
the ninth those of `cr_left` and `cr_books`, the tenth those of `cr_tenth`, the eleventh reads those of `cr_eleventh`. What the
rounds before measured stays as it is: fair_confirm.json is the record of the sixth, fair_fresh.json, fair_marked.json and fair_again.json are those of the
seventh, fair_unread.json, fair_marks.json, fair_fresh_again.json and fair_confirm_again.json those of the eighth,
fair_left.json and the fair_ninth_*.json those of the ninth, fair_tenth.json and the fair_tenth_*.json those of the tenth.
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
import cr_books
import cr_figures
import cr_fresh
import cr_unread
import creative_like
from cr_unread import Line
from creative_answers import thing
from creative_crowd import IDEAS, LARGE, MINUTE, NEW, Cell, Things, best, by_object, counted, first, measure_readings, measure_stages, naming, said, top, twice
from creative_like import SHORT, Start, asked
from run_creative import DRAWS, OUT, correlation, memory, rounded, slope, spread

import cr_data

from brain.calc.creative import liken, uses
from brain.calc.creative.people import person

CROWD = 1000  # simulated people
OTHER = 40  # times that many others, to see what hangs on who they are
HALF = 0.5  # what U2 asks for
PICKS = 10_000  # sets of things picked at random
OTHERS = 3  # objects of the same language that a list of what is popular there needs at least
TOPICS = 9  # other topics that a likeness is held against at most
MANY, FEWER = 1000, 300  # with more beginnings than that, each is put to so many simulated people only
mean = statistics.fmean
flat = lambda groups: mean(map(mean, groups))  # every object counts once
reached = lambda rows: sum(a for a, _ in rows) / sum(b for _, b in rows)  # the crowd, as a part of half of the people
middle = lambda rows: tuple(map(mean, zip(*rows)))  # the mean of every column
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


def voices(object: str, draw: int = 0) -> list[int]:
    """What a thousand simulated people say, one after another. Every draw is a thousand others."""
    m, out = memory(), []
    for n in range(CROWD):
        rng = random.Random(f"crowd {object} {n}" + f", draw {draw}" * (draw > 0))
        out += [m.ids[x.thing] for x in uses.imagine(m, m.find(object), person(rng), 10 * MINUTE, rng, IDEAS)]
    return out


def crowd(object: str) -> collections.Counter:
    return collections.Counter(voices(object))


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


def halves(ours: Mapping[Cell, Sequence[int]], where: Mapping[Cell, Sequence[Things]], among: Sequence[Cell], most: float = math.inf) -> list[tuple[float, float]]:
    """Per object what the crowd's list, and that of half of the people, cover of the other half more than of the other
    objects' answers. Mean of ten ways to halve them. People's list rests on so many answers at most."""
    got: dict[Cell, list[tuple[float, float]]] = collections.defaultdict(list)
    for seed in range(10):
        rng = random.Random(f"half {seed}")
        mixed = {c: rng.sample(a, len(a)) for c, a in where.items()}
        rest = {c: a[len(a) // 2 :] for c, a in mixed.items()}
        lists = {c: ours[c] for c in among}, {c: first(mixed[c][: min(len(mixed[c]) // 2, most)]) for c in among}
        crowds, people = (own_other(x, rest) for x in lists)
        for c in among:
            got[c].append((crowds[c][0] - crowds[c][1], people[c][0] - people[c][1]))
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
    among = [c for c in cells if len(beside(c, where)) >= OTHERS]
    known = {c: popular(c, where) for c in among}
    lists = {
        "crowd": {c: ours[c] for c in among}, "popular": {c: top(known[c]) for c in among}, "both": {c: top(together(counts[c[1]], known[c])) for c in among},
    }
    share = {k: {c: covers(things, where[c]) for c, things in v.items()} for k, v in lists.items()}
    ahead = lambda a, b: by_object({c: share[a][c] - share[b][c] for c in among})
    named = {c: collections.Counter(t[0] for t in where[c]) for c in cells}
    alike = by_object({c: (creative_like.same(counts[c[1]], theirs), twice(theirs), twice(counts[c[1]])) for c, theirs in named.items()})
    alike = [middle(r) for r in alike]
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


def measure_draws(pool, part: str) -> dict:
    """How much of U2 is the draw of the simulated people. The answers of people and their halves stay the same, the crowd is
    another one each time. Once more with as many ideas behind the crowd's twenty things as there are answers behind those of
    half of the people."""
    where = naming("eleventh")
    large = [c for c in counted("eleventh") if len(where[c]) >= LARGE and beside(c, where)]
    jobs = [(c, draw) for draw in range(OTHER + 1) for c in large]
    heard = dict(zip(jobs, pool.map(voices, [c[1] for c, _ in jobs], [draw for _, draw in jobs])))
    after = lambda draw, n: {c: top(collections.Counter(heard[c, draw][: n(c)])) for c in large}
    terms = {"as in U2": (lambda c: None, math.inf), "on equal numbers": (lambda c: len(where[c]) // 2, CROWD * IDEAS)}
    out: dict = {"cells": len(large), "other crowds": OTHER}
    for name, (n, most) in terms.items():
        pairs = [halves(after(draw, n), where, large, most) for draw in range(OTHER + 1)]
        parts = [reached(p) for p in pairs]
        out[name] = {
            "the crowd of U2": parts[0], "the others: mean, spread, least, most": [mean(parts[1:]), statistics.stdev(parts[1:]), min(parts[1:]), max(parts[1:])],
            "others that reach it": sum(p >= HALF for p in parts[1:]),
            "by object, the crowd of U2 and the others: mean, least, most": {o: [own[0], mean(own[1:]), min(own[1:]), max(own[1:])]
                for k, o in enumerate(dict.fromkeys(c[1] for c in large)) if (own := [p[k][0] / p[k][1] for p in pairs])},
        }
    out["the others as one crowd"] = reached(halves({c: top(collections.Counter(t for draw in range(1, OTHER + 1) for t in heard[c, draw])) for c in large}, where, large))
    return out


# ---- the thinker: what people had, too, against anything else people had


def marked(part: str) -> dict[Cell, tuple[dict[int, float], list[tuple[float, bool]]]]:
    """In spreads of the marks of all answers to the object in the language, from a thing picked at random among all that people
    named there: how high every thing is marked, which is the mean of the answers that name it, and how high every answer is,
    with whether it names a thing. Where nobody marked anything, there is nothing to say."""
    out = {}
    for c in counted(part):
        if given := [a for a in said(part)[c] if a.mark is not None]:
            wide, marks = statistics.stdev(a.mark for a in given), collections.defaultdict(list)
            for a in given:
                for t in a.things:
                    marks[t].append(a.mark / wide)
            zero = mean(map(mean, marks.values()))
            out[c] = {t: mean(v) - zero for t, v in marks.items()}, [(a.mark / wide - zero, bool(a.things)) for a in given]
    return out


def measure_thinker(pool, part: str) -> dict:
    """How high people mark the thinker's ideas, where they had them, too. The interval is over objects. The chance is that as
    many things picked at random for the same objects are marked as high."""
    marks = marked(part)
    objects = sorted({o for _, o in marks})
    ideas, rows, had, urns = dict(zip(objects, pool.map(best, objects))), collections.defaultdict(list), [], []
    for c, (things, _) in marks.items():
        rows[c[1]] += (got := [things[t] for t in ideas[c[1]] if t in things])
        had.append(len(got) / len(ideas[c[1]]))
        urns.append((list(things.values()), len(got)))
    groups = [r for r in rows.values() if r]
    pooled = lambda g: mean(x for r in g for x in r)
    rng, high = random.Random(0), pooled(groups)
    picked = [pooled([rng.sample(urn, n) for urn, n in urns if n]) for _ in range(PICKS)]
    return {"ideas people had, objects": [sum(map(len, groups)), len(groups)], "share of the ideas": mean(had), "U5 above any thing people named": interval(groups, pooled),
            "U5 as high by chance": mean(x >= high for x in picked),
            "by object": {o: [len(r), mean(r)] for o, r in rows.items() if r}}


def measure_scale(pool, part: str) -> dict:
    """What the zero of U5 is worth, and whose marks lift the thinker above it. What one person in a hundred names counts in the
    zero as much as what every other one names, and is marked higher. So the zero lies above what a person answers, and the
    thinker's ideas are held against that here, too. All of it on the answers of the marked part."""
    marks = marked("marked")
    objects = sorted({o for _, o in marks})
    ideas, by = dict(zip(objects, pool.map(best, objects))), collections.defaultdict(dict)
    for c, (things, answers) in marks.items():
        if had := [things[t] for t in ideas[c[1]] if t in things]:
            by[c[0].partition(",")[0]][c] = had, mean(x for x, _ in answers), mean(x for x, thing in answers if thing)
    out = {}
    for name, languages in {"all": sorted(by), "all but chinese": sorted(by.keys() - {"chinese"}), **{x: [x] for x in sorted(by)}}.items():
        groups = by_object({c: row for x in languages for c, row in by[x].items()})
        pooled = lambda f: interval(groups, lambda g: mean(x for rows in g for row in rows for x in f(*row)))
        out[name] = {
            "ideas people had, objects": [sum(len(had) for rows in groups for had, *_ in rows), len(groups)], "the thinker's ideas": pooled(lambda had, *_: had),
            "people's answers": pooled(lambda had, whole, named: [whole]), "those that name a thing": pooled(lambda had, whole, named: [named]),
            "the thinker's ideas, more than people's answers": pooled(lambda had, whole, named: [x - whole for x in had]),
        }
    return out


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


Told = tuple[Things, str, float | None]  # the thing in up to three meanings, the answer, its mark
Asking = tuple[Start, str | None, int]  # the beginning, the topic to put in its place or none, how many people


@lru_cache(maxsize=2)
def likened(part: str) -> dict[Start, list[Told]]:
    """By beginning. The choosing half of the fifth round to choose on, what nobody had read in the sixth to confirm on, and
    what new people say in the eighth, which nobody marked."""
    if part == "unread":
        return {s: [(things, text, None) for things, text in answers] for s, answers in cr_unread.likened(memory()).items()}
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


def other_topics(starts: Sequence[Start]) -> dict[Start, list[str]]:
    """For every beginning the topics of up to nine others, spread evenly over the list."""
    out = {}
    for i, s in enumerate(starts):
        others = [t for t in dict.fromkeys(t for _, t in (*starts[i:], *starts[:i])) if t != s[1]]
        out[s] = [others[k * len(others) // n] for k in range(n)] if (n := min(TOPICS, len(others))) else []
    return out


def likes(job: Asking) -> collections.Counter:
    """The first likeness of so many simulated people within a minute, of a quality and a topic, or of the quality alone."""
    start, topic, people = job
    m, out = memory(), collections.Counter()
    for n in range(people):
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


def asking(starts: Sequence[Start], alone: bool) -> dict[str, dict[Start, list[Asking]]]:
    """The crowd is asked every beginning, then shared out among the topics of others, and at last asked for the quality alone."""
    topics, people = other_topics(starts), FEWER if len(starts) > MANY else CROWD
    jobs = {"crowd": {s: [(s, s[1], people)] for s in starts}, "with another topic": {s: [(s, t, people // len(topics[s])) for t in topics[s]] for s in starts}}
    return jobs | ({"without a topic": {s: [(s, None, people)] for s in starts}} if alone else {})


def answered(pool, jobs: Mapping[str, Mapping[Start, Sequence[Asking]]]) -> dict[str, dict[Start, list[collections.Counter]]]:
    every = [job for of in jobs.values() for each in of.values() for job in each]
    counts = dict(zip(every, pool.map(likes, every)))
    return {k: {s: [counts[job] for job in each] for s, each in of.items()} for k, of in jobs.items()}


TABLES = ("makes", "recalls", "known", "texts", "likened")


@lru_cache(maxsize=None)
def tables(quality: str, topic: str) -> dict[str, Mapping[int, float]]:
    """What the crowd is held against: every single list of the memory that has an answer to the beginning. What the quality
    makes people think of, what makes them think of it, what they describe so, what texts call so, and what texts liken the
    topic to."""
    m = memory()
    about = liken.told(m, m.find(quality))
    return dict(zip(TABLES, (m.out("assoc", m.find(quality)), about["recalls"], about["known"], about["texts"], liken.likened(m, m.find(topic)))))


def marks_follow(part: str, starts: Sequence[Start]) -> dict:
    """Do people's marks go with what a likeness is worth? In differences from the means of the beginning, less what longer
    answers are marked higher by."""
    m, marked = memory(), []
    can = set(liken.nameable(m))
    for s in starts:
        quality, topic = asked(s)
        got = [(liken.far(m, topic, a[0]), liken.works(m, quality, a[0]), liken.worth(m, quality, topic, a[0]), y, float(n))
               for a, text, y in likened(part)[s] if y is not None and a and a[0] in can and (n := len(text.split())) <= SHORT]
        average = middle(got)
        marked.append([tuple(x - c for x, c in zip(r, average)) for r in got])
    if not any(marked):
        return {}
    longer = slope([(r[4], r[3]) for rs in marked for r in rs])
    of = lambda k: lambda groups: correlation([(r[k], r[3] - longer * r[4]) for g in groups for r in g])
    named = enumerate(("far from the topic", "goes with the quality", "what the engine goes by"))
    return {"L3 marks go with": {k: interval(marked, of(n)) for n, k in named}, "marked answers": sum(map(len, marked))}


def measure_likes(pool, part: str) -> dict:
    m, where = memory(), compared(part)
    starts = list(where)
    counts, can = answered(pool, asking(starts, True)), set(liken.nameable(m))
    rows = {k: [middle([as_people(c, where[s]) for c in of[s]]) for s in starts] for k, of in counts.items()}
    rows |= {k: [as_people({t: x for t, x in tables(*s)[k].items() if t in can}, where[s]) for s in starts] for k in TABLES}
    crossed = [mean(as_people(counts["crowd"][s][0], where[o])[0] for o in starts if o[0] != s[0] and o[1] != s[1]) for s in starts]
    less = {}
    for k in list(rows)[1:]:
        pairs = list(zip(rows["crowd"], rows[k]))
        less[k] = interval(pairs, lambda c: cosine([a for a, _ in c]) - cosine([b for _, b in c]))
    ideas = dict(zip(starts, pool.map(liked, starts)))
    hit = lambda s, o: mean([float(any(t in a for a in where[o])) for t in ideas[s]] or [0.0])
    had = [(hit(s, s), mean(hit(s, o) for o in starts if o[0] != s[0] and o[1] != s[1])) for s in starts]
    return {
        "beginnings, answers": [len(starts), sum(map(len, where.values()))], "answers that name a thing": sum(map(len, where.values())) / sum(map(len, likened(part).values())),
        "L1 likeness": {k: interval(r, cosine) for k, r in rows.items()}, "L1 the crowd, more than": less,
        "the same thing is said by the crowd and a person, by two people, by two of the crowd": list(middle(rows["crowd"])),
        "beginnings where its own is above the others": [sum(a[0] > b for a, b in zip(rows["crowd"], crossed)), len(starts)],
        **marks_follow(part, starts),
        "L4 the thinker's ideas that people had, of its own beginning, of another": [mean(a for a, _ in had), mean(b for _, b in had)],
        "L4 the difference": interval([a - b for a, b in had], mean),
        "ideas": {" ".join(s): [m.texts[t] for t in ideas[s]] for s in starts}, "ideas of the crowd": {" ".join(s): [m.texts[t] for t, _ in counts["crowd"][s][0].most_common(12)] for s in starts},
    }


# ---- likenesses people wrote one by one


def sentences(part: str) -> list[cr_figures.Likeness]:
    m = memory()
    if part in ("books", "left"):
        return cr_books.unread(m) if part == "left" else cr_books.books(m, False)
    return cr_unread.figures(m) if part == "unread" else cr_figures.likenesses(m, part == "fresh")


def figures(part: str) -> dict[Start, list[int]]:
    """By quality and topic what people wrote that is so. For Fig-QA four of five pairs are to choose on, the rest was fresh in
    the seventh round. What speakers of seven more languages wrote nobody had read before the eighth. There the beginnings that
    many people finished are held against the crowd together with these, every answer by itself. Out of books and exams are
    those of the ninth."""
    m, wrote = memory(), collections.defaultdict(set)
    for x in sentences(part):
        if x.so and x.topic:
            wrote[m.texts[x.quality], m.texts[x.topic]].add(x.thing)
    many = compared(part) if part == "unread" else {}
    return {s: sorted(wrote.get(s, ())) + [things[0] for things in many.get(s, ())] for s in sorted(wrote.keys() | many.keys())}


def sources(part: str) -> dict[str, set[Start]]:
    """The beginnings of books and those of exams and newer texts."""
    m, out = memory(), collections.defaultdict(set)
    for x in sentences(part) if part == "left" else ():
        out["exams and newer texts" if x.pair in cr_books.QUIZZES else "books"].add((m.texts[x.quality], m.texts[x.topic]))
    return dict(out)


def measure_figures(pool, part: str) -> dict:
    """How likely somebody of the crowd says of a topic just what a person wrote: "The train is as slow as a snail". It is
    held against the root of the chance that two of the crowd agree. How often two people would agree nobody knows here, but
    that is the same for everybody who is held against them."""
    m, written = memory(), figures(part)
    starts, can = list(written), set(liken.nameable(m))

    def agree(ours: Mapping[int, float], s: Start) -> tuple[float, float]:
        if not (whole := sum(ours.values())):
            return 0.0, 0.0
        two = twice(ours) if isinstance(ours, collections.Counter) else sum((x / whole) ** 2 for x in ours.values())
        return mean(ours.get(t, 0.0) for t in written[s]) / whole, two

    rows = {k: [middle([agree(c, s) for c in of[s]]) for s in starts] for k, of in answered(pool, asking(starts, False)).items()}
    rows |= {k: [agree({t: x for t, x in tables(*s)[k].items() if t in can}, s) for s in starts] for k in TABLES}
    near = lambda c: mean(a for a, _ in c) / math.sqrt(mean(b for _, b in c))
    ahead = lambda c: near([a for a, _ in c]) - near([b for _, b in c])
    ideas = dict(zip(starts, pool.map(liked, starts)))
    hit = lambda s, o: mean(float(t in ideas[s]) for t in written[o])
    had = [(hit(s, s), mean(hit(s, o) for o in starts if o[0] != s[0] and o[1] != s[1])) for s in starts]
    return {
        "beginnings, those whose thing the engine could say": [len(starts), sum(not can.isdisjoint(written[s]) for s in starts)],
        "the crowd says it, two of the crowd agree": [mean(r[k] for r in rows["crowd"]) for k in (0, 1)],
        "L1 likeness": {k: interval(r, near) for k, r in rows.items()},
        "L1 the crowd, more than": {k: interval(list(zip(rows["crowd"], rows[k])), ahead) for k in list(rows)[1:]},
        "by source, beginnings and how much more than with another topic": {
            k: [len(theirs), *interval([x for x, s in zip(zip(rows["crowd"], rows["with another topic"]), starts) if s in theirs], ahead)] for k, theirs in sources(part).items()
        },
        "L4 it is among the thinker's ideas, of its own beginning, of another": [mean(a for a, _ in had), mean(b for _, b in had)],
        "L4 the difference": interval([a - b for a, b in had], mean),
        "ideas": {" ".join(s): [m.texts[t] for t in ideas[s]] for s in starts},
    } | ({"two books liken it to the same thing": cr_books.agree(sentences(part))} if part in ("books", "left") else {})


# ---- one idea after the other, where it is known who wrote what in which order

ASKED = {"can": "Tin Cans", "box": "Cardboard Boxes"}


def written(part: str) -> dict[tuple[str, str], Line]:
    """By object and person. The marks of the Spanish set are two experts'. Those of the cans and boxes are no marks: a program
    counted how far every answer is from the one before. Nobody marked what the students of the fresh part wrote."""
    m, out = memory(), collections.defaultdict(list)
    if part == "lists":  # those nobody had read when the ways to a use were first drawn by chance, in the tenth round
        return NEW["tenth"].lists(m) | NEW["eleventh"].lists(m)
    if part in NEW and part != "fresh":
        return NEW[part].lists(m)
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


def rising(line: Sequence[tuple[int, float]]) -> tuple[float, float] | None:
    """What a list brings to the slope of the values on the places: the products and the squares, both of differences from the
    list's own means, so that who writes more or better does not count."""
    if len(line) < 3:
        return None
    x, y = mean(k for k, _ in line), mean(v for _, v in line)
    return math.fsum((k - x) * (v - y) for k, v in line), math.fsum((k - x) ** 2 for k, _ in line)


def anew(objects: Sequence[Sequence], f) -> list[float]:
    """The value for the lists of all objects, and the middle 95% when objects are drawn anew and lists within each."""
    over, rng = lambda groups: f([line for lines in groups for line in lines]), random.Random(0)
    drawn = (over([rng.choices(lines, k=len(lines)) for lines in rng.choices(objects, k=len(objects))]) for _ in range(DRAWS))
    got = sorted(v for v in drawn if v is not None)
    return [over(objects), *(round(got[int(len(got) * q)], 4) for q in (0.025, 0.975))]


def stood(part: str) -> dict[str, tuple[tuple[int, ...], ...]]:
    """By object, where the things stand in the lists of those people who named three or more."""
    out = collections.defaultdict(tuple)
    for (object, _), line in written(part).items():
        if len(at := tuple(k for k, t, _ in line if t is not None)) >= 3:
            out[object] += (at,)
    return dict(out)


def wrote(job: tuple[str, tuple[tuple[int, ...], ...]]) -> list[list[tuple[int, int, float]]]:
    """Twenty lists of simulated people for each of people's, as long as it is up to its last thing: place, thing, the engine's
    own estimate of how original it is. With five the draw alone moved O2 from 0.004 to 0.011. In one set of people's lists some
    numbers stand twice; there a list is at least as long as there are things."""
    object, places = job
    m, out = memory(), []
    for n, at in enumerate(places * 20):
        rng = random.Random(f"list {object} {n}")
        found = uses.imagine(m, m.find(object), person(rng), 10 * MINUTE, rng, max(at[-1], len(at)))
        out.append([(k, m.ids[x.thing], x.new) for k, x in enumerate(found, 1)])
    return out


def measure_order(pool, part: str) -> dict:
    """Do later ideas get more original, and does one idea bring the next? In people's lists and in those of simulated people,
    who write as many of the same length for every object.

    Every idea of a simulated person is a thing, and of people's answers many are none ("hit somebody with it"). They leave
    gaps in the numbers. So the simulated lists are held against people's in two ways: with as many ideas as the person named
    things, one after another, as in the sixth to the ninth round; and with the ideas at the very places where the person
    named a thing. Only the second is the same for both: over a list with gaps the same rise is a smaller one per place."""
    m, lines = memory(), written(part)
    objects = sorted({o for o, _ in lines})
    of = {o: [l for (q, _), l in lines.items() if q == o] for o in objects}
    wide = {o: statistics.stdev(marks) for o in objects if (marks := [y for l in of[o] for *_, y in l if y is not None])}  # nobody marked the others
    places = {o: () for o in objects} | stood(part)
    whole = {o: list(zip(places[o] * 20, lists)) for o, lists in zip(objects, pool.map(wrote, places.items()))}
    ours = {o: [l[: len(at)] for at, l in lists] for o, lists in whole.items()}
    there = {o: [[l[k - 1] for k in at if k <= len(l)] for at, l in lists] for o, lists in whole.items()}
    fresh = lambda o, t: uses.new(m, m.find(o), t)
    over = lambda lists: math.fsum(up for up, _ in lists) / math.fsum(down for _, down in lists)
    each = lambda row, among: {o: rows for o in objects if (rows := [r for l in among[o] if (r := row(o, l)) is not None])}  # those lists that tell something
    climbs = {
        "people, marks": each(lambda o, l: rising([(k, y / wide[o]) for k, _, y in l if y is not None]), of),
        "people, the engine's estimate": each(lambda o, l: rising([(k, fresh(o, t)) for k, t, _ in l if t]), of),
        "simulated people, the engine's estimate": each(lambda o, l: rising([(k, x) for k, _, x in l]), ours),
        "simulated people at people's places, the engine's estimate": each(lambda o, l: rising([(k, x) for k, _, x in l]), there),
    }
    apart = lambda o, l: one_after_another(l, m)
    chains = {"people": each(apart, of), "simulated people": each(apart, ours), "simulated people at people's places": each(apart, there)}
    both = lambda by, f: {
        "over objects": anew([*by.values()], f), "over lists": interval([r for rows in by.values() for r in rows], f),
        "objects, lists": [len(by), sum(map(len, by.values()))], "by object": {o: f(rows) for o, rows in by.items()},
    }
    return {
        "lists by object": {o: len(of[o]) for o in objects}, "answers, those that name a thing": [sum(map(len, lines.values())), sum(t is not None for l in lines.values() for _, t, _ in l)],
        "O1 change with every idea": {k: both(v, over) for k, v in climbs.items() if v},
        "O2 next to each other, more alike than farther apart": {k: both(v, mean) for k, v in chains.items() if v},
    }


MEASURES = {
    "uses": measure_uses, "thinker": measure_thinker, "likes": measure_likes, "figures": measure_figures, "order": measure_order,
    "stages": measure_stages, "readings": measure_readings, "draws": measure_draws, "scale": measure_scale,
}
AFTER = ("draws", "scale")  # what was asked after the eleventh round had been read, to say what its verdicts are worth
PEOPLE = ("uses", "order", "stages", "readings")  # what the simulated people make of an object
PARTS = {  # what is measured on it, and where the numbers go
    "choosing": (tuple(k for k in MEASURES if k not in AFTER), "fair_rehearsal.json"),
    "books": (("figures",), "fair_books.json"),
    "control": (PEOPLE, "fair_control.json"),
    "eleventh": (("thinker", "uses", "stages", "readings"), "fair_eleventh.json"),
    "lists": (("order",), "fair_eleventh_lists.json"),
    "confirming": (("uses", "order"), "fair_eleventh_confirming.json"),
    "fresh": (("uses", "order"), "fair_eleventh_fresh.json"),
    "unread": (("uses", "order"), "fair_eleventh_unread.json"),
    "left": (("uses", "order"), "fair_eleventh_left.json"),
    "tenth": (("uses",), "fair_eleventh_tenth.json"),
    "marked": (("thinker", "stages"), "fair_eleventh_marked.json"),
    "unheard": (("thinker",), "fair_eleventh_unheard.json"),
    "draws": (("draws",), "fair_eleventh_draws.json"),
    "scale": (("scale",), "fair_eleventh_scale.json"),
}
AGAIN = ("choosing", "books", "control")  # these may be measured as often as one likes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("measures", nargs="*", choices=[*MEASURES, []], help="all of the part when none is named")
    parser.add_argument("--part", choices=PARTS, default="choosing")
    parser.add_argument("--now", action="store_true", help="once more, with the engine as it is now")
    args = parser.parse_args()
    there, name = PARTS[args.part]
    path = OUT / ("again.json" if args.now else name)
    kept = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    out = kept.setdefault(args.part, {}) if args.now else kept
    wanted = args.measures or there
    if args.part not in AGAIN and not args.now and (done := [w for w in wanted if w in out]):
        print(f"already read once: {', '.join(done)}", file=sys.stderr)
        return 1
    if nothing := [w for w in wanted if w not in there]:
        print(f"the {args.part} part has nothing for: {', '.join(nothing)}", file=sys.stderr)
        return 1
    with ProcessPoolExecutor(4) as pool:
        for name in wanted:
            start = time.time()
            out[name] = rounded(MEASURES[name](pool, args.part))
            path.write_text(json.dumps(kept, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"== {name}, {time.time() - start:.0f} s")
            for k, v in out[name].items():
                if "ideas" not in k:
                    print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
