"""Creative thinking against people: every measure of docs/bench/creativity_criteria.md.

    python bench/run_creative.py                     all of them on the choosing part, a rehearsal
    python bench/run_creative.py link judge          some of them
    python bench/run_creative.py --confirm           on the confirming part, written to runs/creative/confirm.json
    python bench/run_creative.py --again uses        the confirming part once more after a repair, to confirm_again.json

On the choosing part the numbers are too good wherever the model learned from that part. The confirming part is meant to
be read once: the run refuses to replace a result that is already there.
"""

import argparse
import collections
import json
import math
import random
import statistics
import sys
import time
import zipfile
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "bench")]

import cr_data
from build_creative import noun_senses
from creative_answers import SRC, ratings, thing
from emit import CACHE

from brain.calc.creative import apart, free, judge, link, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.people import nature, person
from brain.create import IDEAL as THINKERS

IDEAL = THINKERS["uses"]
SECOND = 8 / 15  # turns in a second, set on the choosing part
CROWD = 300  # simulated people per question
DRAWS = 2000
OUT = ROOT / "runs" / "creative"


@lru_cache(maxsize=1)
def memory() -> Memory:
    return Memory(CACHE.parent / "creative" / "memory.sqlite")


def spread(clusters: Sequence, measure: Callable[[Sequence], float | None]) -> list[float]:
    """The middle 95% of the measure when whole clusters are drawn anew."""
    rng = random.Random(0)
    got = sorted(v for _ in range(DRAWS) if (v := measure(rng.choices(clusters, k=len(clusters)))) is not None)
    return [round(got[int(len(got) * q)], 4) for q in (0.025, 0.975)]


def correlation(pairs: Sequence[tuple[float, float]]) -> float | None:
    a, b = zip(*pairs) if pairs else ((), ())
    return statistics.correlation(a, b) if len(set(a)) > 1 and len(set(b)) > 1 else None


def ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    out, i = [0.0] * len(values), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def by_rank(pairs: Sequence[tuple[float, float]]) -> float | None:
    return correlation(list(zip(*map(ranks, zip(*pairs))))) if len(pairs) > 2 else None


def slope(pairs: Sequence[tuple[float, float]]) -> float | None:
    """Of the second on the first, both already centred."""
    down = math.fsum(x * x for x, _ in pairs)
    return math.fsum(x * y for x, y in pairs) / down if down else None


def under_curve(yes: Sequence[float], no: Sequence[float]) -> float:
    r = ranks([*yes, *no])
    return (sum(r[: len(yes)]) - len(yes) * (len(yes) - 1) / 2) / (len(yes) * len(no))


def rounded(value):
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, dict):
        return {str(k): rounded(v) for k, v in value.items()}
    return [rounded(v) for v in value] if isinstance(value, (list, tuple)) else value


# ---- link: A1, A2, A3


def solve(problem: cr_data.Problem, times: Sequence[float] = (2, 7, 15, 30)) -> dict:
    """What the ideal thinker and a crowd make of one problem."""
    m = memory()
    best = [w for w, _ in link.answers(m, problem.cues)]
    solved, typed = dict.fromkeys(times, 0), collections.Counter()
    for n in range(CROWD):
        rng = random.Random(f"{' '.join(problem.cues)} {n}")
        found = link.guess(m, problem.cues, person(rng), round(30 * SECOND), rng, 1)
        for t in times:
            early = [f for f in found if f.time <= t * SECOND]
            solved[t] += any(f.said and m.texts[f.word] == problem.answer for f in early)
        typed[link.typed(m, [f for f in found if f.time <= 15 * SECOND])] += 1
    guesses = [w for w, _ in typed.most_common(12) if w and w != problem.answer][:10]
    return {"best": best, "solved": {t: n / CROWD for t, n in solved.items()}, "guesses": guesses}


def measure_link(pool, confirm: bool) -> dict:
    problems = cr_data.problems(confirm)
    got = list(pool.map(solve, problems, chunksize=4))
    first = [float(g["best"][:1] == [p.answer]) for p, g in zip(problems, got)]
    ten = [float(p.answer in g["best"]) for p, g in zip(problems, got)]
    clock = 15 if confirm else 0  # the choosing part has no clock
    ease = [(g["solved"][15], p.solved[clock]) for p, g in zip(problems, got) if clock in p.solved]
    wrong = [float(any(w in g["guesses"] for w in p.wrong)) for p, g in zip(problems, got) if p.wrong]
    return {
        "problems": len(problems),
        "A1 right first": statistics.fmean(first), "A1 95%": spread(first, statistics.fmean),
        "right in ten": statistics.fmean(ten),
        "A2 ease": by_rank(ease), "A2 95%": spread(ease, by_rank), "A2 problems": len(ease),
        "A3 wrong": statistics.fmean(wrong), "A3 95%": spread(wrong, statistics.fmean), "A3 problems": len(wrong),
        "crowd solved": {t: statistics.fmean(g["solved"][t] for g in got) for t in got[0]["solved"]},
        "people solved": {t: statistics.fmean(p.solved[t] for p in problems if t in p.solved) for t in sorted({t for p in problems for t in p.solved})},
        "detail": [[list(p.cues), p.answer, g["best"][:3], g["solved"][15]] for p, g in zip(problems, got)],
    }


# ---- judge: B1, B2, B3


def rate(job: tuple[str, str]) -> tuple[float, float]:
    m = memory()
    i = m.find(job[0])
    return judge.new(m, i, job[1]), judge.suits(m, i, job[1])


def measure_judge(pool, confirm: bool) -> dict:
    said = cr_data.uses(confirm)
    marks = [new for new, _ in pool.map(rate, [(u.object, u.answer) for u in said], chunksize=50)]
    people, objects = collections.defaultdict(list), collections.defaultdict(list)
    for u, new in zip(said, marks):
        people[u.person].append((new, u.score))
        objects[u.object].append((new, u.score))
    out = {
        "answers": len(said),
        "B1 correlation": correlation([(new, u.score) for u, new in zip(said, marks)]),
        "B1 95%": spread(list(people.values()), lambda c: correlation([p for x in c for p in x])),
        "within objects": {o: correlation(p) for o, p in sorted(objects.items())},
    }
    if not confirm:
        return out
    bowl = cr_data.bowl()
    both = list(pool.map(rate, [("bowl", a) for a, _ in bowl], chunksize=50))
    pairs = [(new, statistics.fmean(marks)) for (new, _), (_, marks) in zip(both, bowl)]
    fits = lambda want: [suits for (_, suits), (_, marks) in zip(both, bowl) if want(marks)]
    valid, invalid, doubted = fits(lambda x: min(x) > 0), fits(lambda x: max(x) == 0), fits(lambda x: min(x) == 0)
    rng = random.Random(0)
    curve = sorted(under_curve(rng.choices(valid, k=len(valid)), rng.choices(invalid, k=len(invalid))) for _ in range(DRAWS // 4))
    return out | {
        "bowl answers": len(bowl), "B2 correlation": correlation(pairs), "B2 95%": spread(pairs, correlation),
        "B3 area": under_curve(valid, invalid), "B3 95%": [curve[int(len(curve) * q)] for q in (0.025, 0.975)],
        "B3 valid and invalid": [len(valid), len(invalid)],
        "area when one rater said invalid": under_curve(valid, doubted),
        "published judges": {n: correlation(cr_data.published(n)) for n in ("SemDis_MEAN", "ocs-main", "t5-base", "gpt-ft-ada", "gpt-ft-babbage", "gpt-ft-curie")},
    }


# ---- uses: C1 (C2, the blind rating, is bench/blind_rating.py)


def named(confirm: bool) -> dict[str, dict[int, set[str]]]:
    """For every object the things people turned it into, with who said so. Where nobody is named every answer counts
    as another person's."""
    if confirm:
        answers = [(u.object, u.person, u.answer) for u in cr_data.uses(True)]
        answers += [("bowl", str(i), a) for i, (a, _) in enumerate(cr_data.bowl())]
    else:
        answers = [(o, str(i), a) for i, (o, a, _) in enumerate(ratings())]
    return things_in(answers)


def things_in(answers) -> dict[str, dict[int, set[str]]]:
    m = memory()
    out: dict[str, dict[int, set[str]]] = collections.defaultdict(lambda: collections.defaultdict(set))
    for object, who, answer in answers:
        got = thing(answer, m.ids)
        if got and got != object:
            out[object][m.ids[got]].add(who)
    return {o: dict(t) for o, t in out.items()}


def first_ideas(object: str) -> dict[str, list[str]]:
    m = memory()
    i = m.find(object)
    lists = {way: [m.texts[t] for t in list(field)[:20]] for way, field in uses.fields(m, i).items()}
    return lists | {"mind": [x.thing for x in uses.imagine(m, i, IDEAL, enough=20)]}


def measure_uses(pool, confirm: bool) -> dict:
    m = memory()
    told = {o: t for o, t in named(confirm).items() if confirm or o != "backpack"}  # seven answers only
    ideas = dict(zip(told, pool.map(first_ideas, told)))
    share = lambda o, words, least=1: sum(len(told[o].get(m.ids[w], ())) >= least for w in words) / 20
    hits = {o: {k: share(o, words) for k, words in lists.items()} for o, lists in ideas.items()}
    mean = {k: statistics.fmean(h[k] for h in hits.values()) for k in next(iter(hits.values()))}
    best = max((k for k in mean if k != "mind"), key=mean.__getitem__)
    own = [float(len(who) > 1) for o in told for who in told[o].values() for _ in who]
    return {
        "C1 hits": mean["mind"], "C1 95%": spread([h["mind"] for h in hits.values()], statistics.fmean),
        "best list": best, "best list hits": mean[best], "objects above it": sum(h["mind"] > h[best] for h in hits.values()),
        "objects": len(hits), "named by two": statistics.fmean(share(o, ideas[o]["mind"], 2) for o in told),
        "a person's things that another person named": statistics.fmean(own),
        "hits": hits, "ideas": {o: i["mind"] for o, i in ideas.items()},
    }


# ---- do the ideas belong to the object: H1, H2, H3, H5 (H4 is bench/blind_rating.py)


@lru_cache(maxsize=1)
def commonest() -> list[int]:
    """The fixed list: the twenty things people named most for the twenty-one objects that were read first."""
    count: collections.Counter = collections.Counter()
    for told in (named(False), named(True)):
        for things in told.values():
            for t, who in things.items():
                count[t] += math.log1p(len(who))
    m = memory()
    return [t for t, _ in sorted(count.items(), key=lambda x: (-x[1], x[0])) if t in m.things][:20]


def own_and_other(lists: dict[str, list[int]], told: dict[str, dict[int, set[str]]]) -> list[tuple[float, float]]:
    """Per object the share of its list that people named for it, and for the other objects."""
    share = lambda things, o: sum(t in told[o] for t in things) / len(things)
    return [(share(things, o), statistics.fmean(share(things, p) for p in lists if p != o)) for o, things in lists.items()]


def half_and_half(told: dict[str, dict[int, set[str]]], seed: int) -> tuple[float, float]:
    """The same of people: the twenty things one half of them named most, looked up in what the other half named for this
    object and in what everybody named for the others."""
    rng, rows = random.Random(seed), []
    for o, things in told.items():
        who = sorted({w for s in things.values() for w in s})
        half = set(rng.sample(who, len(who) // 2))
        count = {t: len(s & half) for t, s in things.items()}
        top = sorted((t for t in count if count[t]), key=lambda t: (-count[t], rng.random()))[:20]
        rest = {t for t, s in things.items() if s - half}
        rows.append((sum(t in rest for t in top) / len(top), statistics.fmean(sum(t in told[p] for t in top) / len(top) for p in told if p != o)))
    return tuple(statistics.fmean(c) for c in zip(*rows))


def measure_belongs(pool, confirm: bool) -> dict:
    """On the fifteen things nobody read before, or on the choosing objects. There the measure leans against the engine,
    which knows what people said about the other objects; bench/creative_repair.py does without."""
    m = memory()
    said = cr_data.fifteen(m.find) if confirm else [cr_data.Use(o, str(i), None, a, s) for i, (o, a, s) in enumerate(ratings()) if o != "backpack"]
    told = things_in((u.object, u.person, u.answer) for u in said)
    objects = sorted(told)
    ideas = {o: [m.ids[t] for t in i["mind"]] for o, i in zip(objects, pool.map(first_ideas, objects))}
    rows = own_and_other(ideas, told)
    people = [half_and_half(told, seed) for seed in range(20)]
    difference = lambda r: statistics.fmean(a - b for a, b in r)
    shared = [len(set(ideas[a]) & set(ideas[b])) / 20 for a in objects for b in objects if a < b]
    fixed = own_and_other({o: commonest() for o in objects}, told)
    marks = list(pool.map(rate, [(u.object, u.answer) for u in said], chunksize=50))
    pairs = [(new, u.score) for u, (new, _) in zip(said, marks)]
    return {
        "answers": len(said), "objects": len(objects),
        "H1 belongs": difference(rows), "H1 95%": spread(rows, difference), "own and other": [statistics.fmean(c) for c in zip(*rows)],
        "people belong": difference(people), "people, own and other": [statistics.fmean(c) for c in zip(*people)],
        "H2 in common": statistics.fmean(shared),
        "H3 fixed list named": statistics.fmean(a for a, _ in fixed), "objects above it": sum(r[0] > f[0] for r, f in zip(rows, fixed)),
        "H5 correlation": correlation(pairs), "H5 95%": spread(pairs, correlation),
        "within objects": {o: correlation([p for p, u in zip(pairs, said) if u.object == o]) for o in objects},
        "by object": {o: [*r, f[0]] for o, r, f in zip(objects, rows, fixed)}, "ideas": {o: [m.texts[t] for t in things] for o, things in ideas.items()},
    }


# ---- apart: D1


def ten(seed: int) -> list[str]:
    rng = random.Random(f"apart {seed}")
    return apart.name(memory(), person(rng), rng=rng)


def measure_apart(pool, confirm: bool) -> dict:
    m = memory()
    people = cr_data.ten_words(confirm)
    lists = list(pool.map(ten, range(2000), chunksize=50))
    scores = [s for words in lists if (s := apart.score(m, words)) is not None]
    used = {w for _, words in people for w in words}
    said = [w for words in lists for w in words]
    real = [s for s, _ in people]
    return {
        "people": len(real), "people mean and spread": [statistics.fmean(real), statistics.stdev(real)],
        "D1 mean and spread": [statistics.fmean(scores), statistics.stdev(scores)], "D1 mean 95%": spread(scores[:500], statistics.fmean),
        "D1 words people use": sum(w in used for w in said) / len(said), "simulated": len(scores),
        "deciles": [[round(x, 1) for x in statistics.quantiles(v, n=10)] for v in (real, scores)],
    }


# ---- free: E1


def gaps(confirm: bool) -> dict[tuple[str, str], dict[int, float]]:
    """Mean distance between cue and answer, for every group and question and cue."""
    m, out = memory(), collections.defaultdict(lambda: collections.defaultdict(list))
    for group, asked, cue, answer in cr_data.first_words(confirm):
        c, w = m.find(cue), m.find(answer)
        if c and w and m.vector(c) and m.vector(w):
            out[group, asked][c].append(1.0 - m.near(c, w))
    return {k: {c: statistics.fmean(v) for c, v in sorted(cues.items())} for k, cues in out.items()}


def gain_for(goal: float, cues: Sequence[int]) -> float:
    grid = [g / 20 for g in range(-40, 81)]
    return min(grid, key=lambda g: abs(statistics.fmean(free.farness(memory(), c, g) for c in cues) - goal))


def measure_free(pool, confirm: bool) -> dict:
    learn = gaps(False)
    if confirm:
        test = gaps(True)
    else:  # one half of the choosing cues for the other
        cues = sorted(next(iter(learn.values())))
        test = {k: {c: v[c] for c in cues[1::2]} for k, v in learn.items()}
        learn = {k: {c: v[c] for c in cues[::2]} for k, v in learn.items()}
    cells = {}
    for k, cues in sorted(learn.items()):
        gain = gain_for(statistics.fmean(cues.values()), list(cues))
        cells[" ".join(k)] = {
            "gain": gain, "people": statistics.fmean(test[k].values()),
            "model": statistics.fmean(free.farness(memory(), c, gain) for c in test[k]),
        }
    pairs = [(c["people"], c["model"]) for c in cells.values()]
    return {
        "E1 mean error": statistics.fmean(abs(a - b) for a, b in pairs), "largest error": max(abs(a - b) for a, b in pairs),
        "E1 order": by_rank(pairs), "cells": cells,
    }


# ---- later ideas: F1


def centred(rows: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    a, b = (statistics.fmean(c) for c in zip(*rows))
    return [(x - a, y - b) for x, y in rows]


def stream(job: tuple[str, int]) -> list[tuple[float, float]]:
    """One simulated person's ideas for an object: place, originality."""
    object, seed = job
    m, rng = memory(), random.Random(f"later {object} {seed}")
    ideas = uses.imagine(m, m.find(object), person(rng), 60, rng, enough=12)
    return [(n, i.new) for n, i in enumerate(ideas, 1)]


def measure_later(pool, confirm: bool) -> dict:
    said = collections.defaultdict(list)
    for u in cr_data.uses(confirm):
        if u.place and u.place <= 12:
            said[u.object, u.person].append((u.place, u.score))
    objects = sorted({o for o, _ in said} - {"backpack"}) + (["bowl"] if confirm else [])
    made = pool.map(stream, [(o, s) for o in objects for s in range(100)], chunksize=20)
    people, model = ([centred(r) for r in rows if len(r) > 1] for rows in (said.values(), made))
    flat = lambda c: slope([p for x in c for p in x])
    return {
        "people": len(people), "F1 people": flat(people), "F1 people 95%": spread(people, flat),
        "simulated": len(model), "F1 model": flat(model), "F1 model 95%": spread(model, flat),
    }


# ---- a break after a wrong start: F2


def misled(problem: cr_data.Problem) -> tuple[int, ...]:
    """For every cue the word it brings to mind most easily that is not the answer."""
    m = memory()
    ways = link.problem(m, problem.cues).ways.values()
    return tuple(next((w for w in field if m.texts[w] != problem.answer), 0) for field in ways)


def with_break(problem: cr_data.Problem) -> list[float]:
    """Share of 100 people who solve it: straight, straight with a break, misled, misled with a break."""
    m, wrong, out = memory(), misled(problem), []
    for held, rest in (((), math.inf), ((), 8), (wrong, math.inf), (wrong, 8)):
        right = 0
        for n in range(100):
            rng = random.Random(f"break {' '.join(problem.cues)} {n}")
            found = link.guess(m, problem.cues, person(rng), 16, rng, 1, held=held, rest=rest)
            right += any(f.said and m.texts[f.word] == problem.answer for f in found)
        out.append(right / 100)
    return out


def measure_break(pool, confirm: bool) -> dict:
    rows = list(pool.map(with_break, cr_data.problems(confirm), chunksize=4))
    names = ("straight", "straight, break", "misled", "misled, break")
    gain = lambda r: statistics.fmean(x[3] - x[2] for x in r)
    return {
        "solved": dict(zip(names, map(statistics.fmean, zip(*rows)))),
        "F2 gain misled": gain(rows), "F2 gain misled 95%": spread(rows, gain),
        "F2 gain straight": statistics.fmean(x[1] - x[0] for x in rows),
    }


# ---- cutting a stage: F3

CUTS = {"nothing": (), "search": ("text", "people", "broad"), "judge": ("judge",), "switch": ("switch",)}  # one way is left, or there is nothing to count


@lru_cache(maxsize=1)
def senses() -> tuple[dict, dict]:
    return noun_senses(zipfile.ZipFile(SRC / "wordnet.zip"))


@lru_cache(maxsize=None)
def kind(thing: str) -> str:
    """What kind of thing it is: its class seven steps down WordNet's tree, such as container, furnishing, weapon."""
    first, synsets = senses()
    path = [first[thing][0]] if thing in first else []
    while path and (up := next((b for a, b in synsets[path[-1]][1] if a in ("@", "@i")), None)):
        path.append(up)
    return synsets[path[::-1][min(6, len(path) - 1)]][0][0] if path else thing


def after_cut(job: tuple[str, str, int]) -> tuple[int, list[int]]:
    object, cut, seed = job
    m, rng = memory(), random.Random(f"cut {object} {seed}")
    found = uses.imagine(m, m.find(object), person(rng), 20, rng, cut=CUTS[cut])
    return len(found), [m.ids[i.thing] for i in found]


def measure_cut(pool, confirm: bool) -> dict:
    """In 20 turns: how many ideas, how many of them another person named, how many kinds of thing in the first four."""
    m, told = memory(), named(confirm)
    objects = [o for o in told if o != "backpack"]
    table = {}
    for cut in CUTS:
        got = list(pool.map(after_cut, [(o, cut, s) for o in objects for s in range(60)], chunksize=20))
        whose = [o for o in objects for _ in range(60)]
        ideas = [(o, t) for o, (_, things) in zip(whose, got) for t in things]
        kinds = [len({kind(m.texts[t]) for t in things[:4]}) for _, things in got if len(things) >= 4]
        table[cut] = {
            "ideas": statistics.fmean(n for n, _ in got),
            "works": sum(t in told[o] for o, t in ideas) / len(ideas),
            "kinds in four": statistics.fmean(kinds) if kinds else 0.0,
        }
    lost = {c: {k: 1 - table[c][k] / table["nothing"][k] for k in table["nothing"]} for c in CUTS if c != "nothing"}
    own = {"search": "ideas", "judge": "works", "switch": "kinds in four"}
    hurt = {c: lost[c][k] > 0 and max(lost, key=lambda d: lost[d][k]) == c for c, k in own.items()}
    return {"table": table, "F3 lost": lost, "F3 own measure hurt most": hurt}


# ---- one mind for everything: G1


def life(job: tuple[int, tuple[str, ...], tuple[cr_data.Problem, ...]]) -> tuple[float | None, float | None, float]:
    """One simulated person takes the three tests: originality of uses, ten words, share of problems solved."""
    seed, objects, problems = job
    m, rng = memory(), random.Random(f"life {seed}")
    known = nature(rng)
    at_uses, at_apart, at_link = (person(rng, known) for _ in range(3))
    rng = random.Random(f"day {seed}")
    new = [i.new for o in objects for i in uses.imagine(m, m.find(o), at_uses, 40, rng)]
    words = apart.name(m, at_apart, rng=rng)
    right = sum(any(f.said and m.texts[f.word] == p.answer for f in link.guess(m, p.cues, at_link, round(30 * SECOND), rng, 1)) for p in problems)
    return (statistics.fmean(new) if new else None), apart.score(m, words), right / len(problems)


def three(rows) -> dict[str, tuple[float | None, int]]:
    out = {}
    for name, a, b in (("uses and apart", 0, 1), ("apart and link", 1, 2), ("uses and link", 0, 2)):
        pairs = [(r[a], r[b]) for r in rows if r[a] is not None and r[b] is not None]
        out[name] = correlation(pairs), len(pairs)
    return out


def sure(r: float, n: int) -> tuple[float, float]:
    """The 95% interval of a correlation of n pairs."""
    low, high = (math.tanh(math.atanh(r) + side * 1.96 / math.sqrt(n - 3)) for side in (-1, 1))
    return low, high


def questions(confirm: bool) -> tuple[tuple[str, ...], tuple[cr_data.Problem, ...], dict[str, tuple[float, float, float]]]:
    """The objects and problems for the simulated people, and how three tasks go together in people, with 95%."""
    objects = tuple(sorted({u.object for u in cr_data.uses(confirm)} - {"backpack"})[:2])
    problems = tuple(random.Random("questions").sample(cr_data.problems(confirm), 20))
    real = [(uses, dat, cra) for dat, uses, cra in cr_data.traits(confirm)]
    return objects, problems, {k: (r, *sure(r, n)) for k, (r, n) in three(real).items()}


def measure_life(pool, confirm: bool) -> dict:
    objects, problems, theirs = questions(confirm)
    rows = list(pool.map(life, [(s, objects, problems) for s in range(1000)], chunksize=10))
    model = {k: r for k, (r, _) in three(rows).items()}
    return {
        "objects": objects, "problems": len(problems), "people, 95%": theirs, "G1 model": model,
        "G1 model 95%": {k: spread(rows, lambda c, k=k: three(c)[k][0]) for k in model},
        "J3 inside": sum(low <= model[k] <= high for k, (_, low, high) in theirs.items()),
    }


MEASURES = {
    "link": measure_link, "judge": measure_judge, "uses": measure_uses, "belongs": measure_belongs, "apart": measure_apart, "free": measure_free,
    "later": measure_later, "break": measure_break, "cut": measure_cut, "life": measure_life,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("measures", nargs="*", choices=[*MEASURES, []], help="all when none is named")
    read = parser.add_mutually_exclusive_group()
    read.add_argument("--confirm", action="store_true", help="read the confirming part")
    read.add_argument("--again", action="store_true", help="read the confirming part again, after a repair")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    path = OUT / ("confirm.json" if args.confirm else "confirm_again.json" if args.again else "rehearsal.json")
    confirm = args.confirm or args.again
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    wanted = args.measures or list(MEASURES)
    if confirm and (done := [w for w in wanted if w in out]):
        print(f"already read once: {', '.join(done)}", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        for name in wanted:
            start = time.time()
            out[name] = rounded(MEASURES[name](pool, confirm))
            if detail := out[name].pop("detail", None):  # names test problems, which may not go into the repository
                (cr_data.SRC / f"{name}_{path.name}").write_text(json.dumps(detail, ensure_ascii=False), encoding="utf-8")
            path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"== {name}, {time.time() - start:.0f} s")
            for k, v in out[name].items():
                if k not in ("ideas", "hits"):
                    print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
