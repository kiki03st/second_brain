"""The crowd of simulated people against people: the fourth round of docs/bench/creativity_criteria.md.

    python bench/creative_crowd.py                     all of it on the choosing part, a rehearsal
    python bench/creative_crowd.py abroad stages       some of it
    python bench/creative_crowd.py --confirm           on the confirming part, once, to runs/creative/crowd_confirm.json

What the crowd turns an object into is what 300 simulated people say, three ideas each. People are those of `cr_abroad`:
answers in ten languages. The choosing part holds objects whose English answers were read in the rounds before, the
confirming part all others. Nobody had read an answer about these, except for "book", which had been read in English.
"""

import argparse
import collections
import json
import random
import statistics
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import cr_abroad
from cr_abroad import LEAST, Answer
from creative_own import order as later_ideas
from run_creative import CROWD, IDEAL, OUT, commonest, correlation, measure_free, measure_life, memory, named, own_and_other, rounded, slope, spread, things_in

import cr_data

from brain import load
from brain.calc.creative import free, uses
from brain.calc.creative.people import person
from brain.calc.creative.think import filled
from brain.create import ROLE

TOP = 20  # things in a list
IDEAS = 3  # of every simulated person
MINUTE = 32  # turns
LARGE = 100  # answers from which people's own twenty commonest things say something: of fifty people's things most were said once
SEEN = 400  # cues the fill by meaning was fitted to
CUTS = {"nothing": (), "search": ("text", "people", "broad"), "judge": ("judge",), "value": ("value",), "switch": ("switch",)}  # one way of searching is left
Cell = tuple[str, str]  # a language and an object
Things = tuple[int, ...]  # what an answer names, in up to three meanings
mean = statistics.fmean


# ---- what the crowd says and what people say


def crowd(job: tuple[str, str]) -> collections.Counter:
    """What the crowd turns an object into when one stage is cut, and how many say so."""
    object, cut = job
    m, out = memory(), collections.Counter()
    for n in range(CROWD):
        rng = random.Random(f"crowd {object} {n}")
        out.update(m.ids[x.thing] for x in uses.imagine(m, m.find(object), person(rng), 10 * MINUTE, rng, IDEAS, CUTS[cut]))
    return out


def top(count: collections.Counter) -> list[int]:
    return sorted(count, key=lambda t: (-count[t], t))[:TOP]


@lru_cache(maxsize=2)
def said(confirm: bool) -> dict[Cell, list[Answer]]:
    return cr_abroad.said(memory(), confirm)


def naming(confirm: bool) -> dict[Cell, list[Things]]:
    """The answers that name a thing, of every cell that has enough of them."""
    out = {cell: [a.things for a in answers if a.things] for cell, answers in said(confirm).items()}
    return {cell: things for cell, things in sorted(out.items()) if len(things) >= LEAST}


def first(answers: Sequence[Things]) -> list[int]:
    """The things most of the answers name, each by its likeliest meaning."""
    return top(collections.Counter(a[0] for a in answers))


def twice(count: collections.Counter) -> float:
    """The chance that two ideas are the same."""
    n = sum(count.values())
    return sum(k * (k - 1) for k in count.values()) / (n * (n - 1))


def by_object(rows: dict[Cell, object]) -> list[list]:
    out = collections.defaultdict(list)
    for (_, object), row in rows.items():
        out[object].append(row)
    return list(out.values())


# ---- do they turn an object into the same things: I1, I2, H1 again


def own_other(lists: dict[Cell, list[int]], where: dict[Cell, list[Things]]) -> dict[Cell, tuple[float, float]]:
    """Per cell the share of its list that people named there, in any meaning, and in the cells of other objects."""
    known = {c: {t for a in answers for t in a} for c, answers in where.items()}
    share = lambda things, c: sum(t in known[c] for t in things) / len(things)
    return {c: (share(things, c), mean(share(things, d) for d in where if d[1] != c[1])) for c, things in lists.items()}


def belongs(rows: dict[Cell, tuple[float, float]]) -> list[float]:
    """Own share, other share and the difference. Every object counts once."""
    own, other = (mean(mean(r[k] for r in cells) for cells in by_object(rows)) for k in (0, 1))
    return [own, other, own - other]


def measure_abroad(pool, confirm: bool) -> dict:
    where = naming(confirm)
    objects = sorted({o for _, o in where})
    counts = dict(zip(objects, pool.map(crowd, [(o, "nothing") for o in objects])))
    ours, fixed = {c: top(counts[c[1]]) for c in where}, {c: commonest() for c in where}
    rows = {"crowd": own_other(ours, where), "fixed list": own_other(fixed, where)}
    both = {}  # where another country gave enough answers about the object, too: its commonest looked up here
    for c in where:
        if others := [first(a) for d, a in where.items() if d[1] == c[1] and d != c and len(a) >= LARGE]:
            both[c] = tuple(mean(x) for x in zip(*(own_other({c: things}, where)[c] for things in others)))
    here = {k: belongs({c: r[c] for c in both}) for k, r in rows.items()} | {"another country": belongs(both)}
    people, model = [], []  # one half of the people looked up in the other, and the crowd looked up in the same half
    large = [c for c, a in where.items() if len(a) >= LARGE]
    for seed in range(10):
        rng = random.Random(f"half {seed}")
        mixed = {c: rng.sample(a, len(a)) for c, a in where.items()}
        rest = {c: a[len(a) // 2:] for c, a in mixed.items()}
        people.append(belongs(own_other({c: first(mixed[c][: len(mixed[c]) // 2]) for c in large}, rest)))
        model.append(belongs(own_other({c: ours[c] for c in large}, rest)))
    halves = {"other half of the people": [mean(x) for x in zip(*people)], "crowd": [mean(x) for x in zip(*model)]}
    above = by_object({c: rows["crowd"][c][0] - rows["fixed list"][c][0] for c in where})
    flat = lambda groups: mean(map(mean, groups))
    return {
        "cells, objects, answers": [len(where), len(objects), sum(map(len, where.values()))],
        "I1 cells, objects": [len(both), len({o for _, o in both})], "I1 own, other, difference": here,
        "I1 part": here["crowd"][2] / here["another country"][2],
        "I2 own, other, difference": {k: belongs(r) for k, r in rows.items()},
        "I2 above the fixed list": flat(above), "I2 95%": spread(above, flat), "I2 objects above it": sum(mean(a) > 0 for a in above),
        "by language": {l: {k: belongs({c: v for c, v in r.items() if c[0] == l}) for k, r in rows.items()} for l in sorted({l for l, _ in where})},
        "H1 cells, objects": [len(large), len({o for _, o in large})], "H1 own, other, difference": halves, "H1 part": halves["crowd"][2] / halves["other half of the people"][2],
        "two ideas are the same": {
            "crowd": mean(map(twice, counts.values())),
            "people": mean(map(mean, by_object({c: twice(collections.Counter(x[0] for x in a)) for c, a in where.items()}))),
        },
        "ideas": {o: [memory().texts[t] for t in top(c)] for o, c in counts.items()},
    }


# ---- what does every stage give, by people's own yardsticks: I3

GIVES = {"search": "overlap", "judge": "had", "value": "mark", "switch": "mark"}


def gifts(count: collections.Counter, answers: Sequence[Answer]) -> dict[str, float]:
    """What the crowd says, held against people: how much of it they say as often, the share of ideas that they had, too, and
    how original they find these, in spreads of the marks of all their answers."""
    naming, n = [a for a in answers if a.things], max(1, sum(count.values()))
    middle, wide = mean(a.mark for a in answers), statistics.stdev(a.mark for a in answers)
    marks = collections.defaultdict(list)
    for a in naming:
        for t in set(a.things):
            marks[t].append((a.mark - middle) / wide)
    had = {t: k for t, k in count.items() if t in marks}
    return {
        "overlap": sum(min(k / n, len(marks[t]) / len(naming)) for t, k in had.items()),
        "had": sum(had.values()) / n,
        "mark": sum(k * mean(marks[t]) for t, k in had.items()) / max(1, sum(had.values())),
    }


def two_minutes(job: tuple[str, str]) -> collections.Counter:
    """All that a hundred simulated people say in two minutes when one stage is cut."""
    object, cut = job
    m, out = memory(), collections.Counter()
    for n in range(100):
        rng = random.Random(f"long {object} {n}")
        out.update(m.ids[x.thing] for x in uses.imagine(m, m.find(object), person(rng), 2 * MINUTE, rng, cut=CUTS[cut]))
    return out


def measure_stages(pool, confirm: bool) -> dict:
    where = naming(confirm)
    objects = sorted({o for _, o in where})
    jobs = [(o, cut) for cut in CUTS for o in objects]
    counts = dict(zip(jobs, pool.map(two_minutes, jobs)))
    per = {cut: by_object({c: gifts(counts[c[1], cut], said(confirm)[c]) for c in where}) for cut in CUTS}
    table = {cut: {k: [mean(r[k] for r in cells) for cells in per[cut]] for k in ("overlap", "had", "mark")} for cut in CUTS}
    out = {"objects": len(objects), "table": {cut: {k: mean(v) for k, v in row.items()} for cut, row in table.items()}}
    for cut, k in GIVES.items():
        lost = [a - b for a, b in zip(table["nothing"][k], table[cut][k])]
        out[f"I3 {k} lost without {cut}"] = {"mean": mean(lost), "95%": spread(lost, mean), "objects": sum(x > 0 for x in lost)}
    return out


# ---- how original do people find the thinker's ideas: I4


def best(object: str) -> list[int]:
    m = memory()
    return [m.ids[x.thing] for x in uses.imagine(m, m.find(object), IDEAL, enough=TOP)]


def measure_marks(pool, confirm: bool) -> dict:
    """In spreads of the marks of all answers to the object in the same language."""
    where = naming(confirm)
    objects = sorted({o for _, o in where})
    ideas, rows = dict(zip(objects, pool.map(best, objects))), collections.defaultdict(list)
    for c in where:
        answers = said(confirm)[c]
        middle, wide = mean(a.mark for a in answers), statistics.stdev(a.mark for a in answers)
        marks = collections.defaultdict(list)
        for a in answers:
            for t in a.things:
                marks[t].append((a.mark - middle) / wide)
        naming_one = mean((a.mark - middle) / wide for a in answers if a.things)
        rows[c[1]] += [(mean(marks[t]), mean(marks[t]) - naming_one) for t in ideas[c[1]] if t in marks]
    groups = [r for r in rows.values() if r]
    above = [lambda g, k=k: mean(x[k] for r in g for x in r) for k in (0, 1)]
    return {
        "ideas people had, objects": [sum(map(len, groups)), len(groups)], "of": len(where) * TOP,
        "I4 above the average answer": above[0](groups), "I4 95%": spread(groups, above[0]),
        "I4 above answers that name a thing": above[1](groups), "I4 95% of these": spread(groups, above[1]),
    }


# ---- do later ideas get more original: I5


def measure_order(pool, confirm: bool) -> dict:
    """People: answers with the number they were written down under. Nothing says who wrote them, so the interval counts
    answers. Marks in spreads of the object's marks."""
    out, rows = {}, []
    for (language, object), answers in sorted(said(confirm).items()):
        placed = [(a.place, a.mark) for a in answers if a.place and a.place <= 12]
        if len(placed) >= 100:
            wide = statistics.stdev(y for _, y in placed)
            middle = [mean(c) for c in zip(*placed)]
            own = [(x - middle[0], (y - middle[1]) / wide) for x, y in placed]
            rows += own
            out[f"{language} {object}"] = {
                "answers": len(own), "slope": slope(own), "95%": spread(own, slope),
                "by place": {k: mean((y - middle[1]) / wide for x, y in placed if x == k) for k in range(1, 13) if any(x == k for x, _ in placed)},
            }
    return {"I5 people": slope(rows) if rows else None, "I5 people 95%": spread(rows, slope) if rows else None, "objects": out, "I5 model": later_ideas(pool, int(confirm))}


# ---- first words nobody was asked about: J1, and E1 again as J2


def cues(confirm: bool) -> list[tuple[int, dict[int, float]]]:
    """Cues of the norms with what people answered: the 400 the fill was fitted to, or the 1,000 after them."""
    m, out = memory(), []
    every = [a for a, in m.db.execute("select distinct a from edge where kind = 'assoc' order by a") if m.vector(a)]
    random.Random(0).shuffle(every)
    for c in every:
        answers = {w: s for w, s in m.out("assoc", c).items() if m.vector(w) and w != c}
        if sum(answers.values()) > 0.6 and len(answers) >= 5:
            out.append((c, answers))
        if len(out) == SEEN + 1000:
            break
    return out[SEEN:] if confirm else out[:SEEN]


def hidden(job: tuple[int, dict[int, float]]) -> tuple[float, float, float]:
    """What the fill does without the cue's links: people's mean distance, its own, and the share of answers in its first twenty."""
    m, (cue, answers) = memory(), job
    field, whole = free.by_meaning(m, cue), sum(answers.values())
    far = lambda f: sum(s * (1 - m.near(cue, w)) for w, s in f.items()) / sum(f.values())
    return far(answers), far(field), sum(answers.get(w, 0.0) for w in list(field)[:TOP]) / whole


def measure_fill(pool, confirm: bool) -> dict:
    rows = list(pool.map(hidden, cues(confirm), chunksize=10))
    theirs, ours, found = zip(*rows)
    return {
        "cues": len(rows), "J1 distance, people and fill": [mean(theirs), mean(ours)], "correlation": correlation(list(zip(theirs, ours))),
        "J1 answers in its first twenty": mean(found), "J1 95%": spread(found, mean),
    }


# ---- the sides of the dispute: K


def minute(job: tuple[str, float, tuple[str, ...]]) -> list[list[tuple[float, float]]]:
    """What sixty simulated people say in a minute: how far each idea is from the object, how original."""
    object, blank, cut = job
    m, out = memory(), []
    for n in range(60):
        rng, luck = random.Random(f"minute {object} {n}"), random.Random(f"empty turns {object} {n}")
        found = uses.imagine(m, i := m.find(object), person(rng), filled(MINUTE, blank, luck), rng, cut=cut)
        out.append([(1 - m.near(i, m.ids[x.thing]), x.new) for x in found])
    return out


def measure_readings(pool, confirm: bool) -> dict:
    objects = sorted({o for _, o in naming(confirm)})
    share = max(r.share for r in load().circuits[ROLE].readings)
    kinds = {"whole": (0.0, ()), "fewer": (share, ()), "plainer": (0.0, ("new",))}
    table, per = {}, {}
    for kind, (blank, cut) in kinds.items():
        got = list(pool.map(minute, [(o, blank, cut) for o in objects]))
        per[kind] = [(mean(map(len, people)), *(mean(x[k] for ideas in people for x in ideas) for k in (0, 1))) for people in got]
        table[kind] = dict(zip(("ideas", "distance", "originality"), map(mean, zip(*per[kind]))))
    out = {"objects": len(objects), "table": table}
    for kind in ("fewer", "plainer"):
        for k, name in enumerate(("ideas", "distance")):
            part = lambda pairs, k=k: mean(b[k] for _, b in pairs) / mean(a[k] for a, _ in pairs)
            pairs = list(zip(per["whole"], per[kind]))
            out[f"K {kind}, {name} left"] = [part(pairs), *spread(pairs, part)]
        pairs = [b[2] - a[2] for a, b in zip(per["whole"], per[kind])]
        out[f"K {kind}, originality lost"] = [-mean(pairs), *spread([-p for p in pairs], mean)]
    return out


# ---- the English answers once more: C1, H1 and H3 with the crowd, no test because the strengths were fitted to them


def measure_home(pool, confirm: bool) -> dict:
    m = memory()
    sets = {"C1 again, six objects": named(True), "H1 and H3 again, fifteen objects": things_in((u.object, u.person, u.answer) for u in cr_data.fifteen(m.find))}
    out = {}
    for name, told in sets.items():
        objects = sorted(told)
        ours = dict(zip(objects, map(top, pool.map(crowd, [(o, "nothing") for o in objects]))))
        lists = {"crowd": ours, "fixed list": {o: commonest() for o in objects}}
        lists |= {way: {o: list(uses.fields(m, m.find(o))[way])[:TOP] for o in objects} for way in uses.FINDERS}
        rows = {k: own_and_other(v, told) for k, v in lists.items()}
        out[name] = {k: [mean(a for a, _ in r), mean(b for _, b in r), mean(a - b for a, b in r)] for k, r in rows.items()}
        out[name]["objects above the fixed list"] = sum(a[0] > b[0] for a, b in zip(rows["crowd"], rows["fixed list"]))
    return out


MEASURES = {
    "abroad": measure_abroad, "stages": measure_stages, "marks": measure_marks, "order": measure_order, "fill": measure_fill,
    "free": measure_free, "ties": measure_life, "readings": measure_readings, "home": measure_home,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("measures", nargs="*", choices=[*MEASURES, []], help="all when none is named")
    parser.add_argument("--confirm", action="store_true", help="read the confirming part")
    args = parser.parse_args()
    path = OUT / ("crowd_confirm.json" if args.confirm else "crowd_rehearsal.json")
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    wanted = args.measures or list(MEASURES)
    if args.confirm and (done := [w for w in wanted if w in out]):
        print(f"already read once: {', '.join(done)}", file=sys.stderr)
        return 1
    with ProcessPoolExecutor(4) as pool:
        for name in wanted:
            start = time.time()
            out[name] = rounded(MEASURES[name](pool, args.confirm))
            path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"== {name}, {time.time() - start:.0f} s")
            for k, v in out[name].items():
                if k != "ideas":
                    print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
