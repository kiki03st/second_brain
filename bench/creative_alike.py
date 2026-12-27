"""Would simulated people pass for one more group of people? The thirteenth reading of docs/bench/creativity_criteria.md, of the
engine of the eleventh round.

    python bench/creative_alike.py              by marks that had been read
    python bench/creative_alike.py --confirm    once, by the marks of two Dutch studies nobody had looked at, to runs/creative/alike.json
    python bench/creative_alike.py --now        by these once more, with the engine as it is now, to runs/creative/again.json

A brick, a fork, a paperclip and a towel were given to people in many studies, in English or in Dutch. Where the answers of one
study were marked for how useful and how original they are, these marks tell of what all the others said, too: a thing is worth
what the marked answers that name it are worth. So groups of people are compared by marks that none of them got. 300 simulated
people stand among them as one more group. Each names as many things as somebody of the marked study did.

* useful, original: the mean of the marks of what a group named, where somebody of the marked study had named it, too
* good: the share of it that is both at once, as in `creative_useful`
* known: the share of all that a group named that somebody of the marked study had named, too
* known and good: the two together. A thing that nobody there had named counts as not good, for every group alike

A group is held against the mean of the other groups of people by the same marks, object for object. How far off one more group
of people may be is told by how far off these are. Two lists that were made without thinking of the object stand beside them:
if one of them passes for people in all of this, the comparison says nothing. Those who wrote in other languages are left out.
Their answers are read through dictionaries, which find less, and that would make groups of people look farther apart than
they are.

What the twelfth reading asked is shown by the same marks, too. These four objects are the ones it was made on.
"""

import argparse
import collections
import json
import random
import statistics
import sys
from collections.abc import Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import cr_fresh
import cr_tenth
import cr_unread
from cr_fresh import Given, called
from creative_crowd import CUTS, MINUTE, Things, best
from creative_useful import FIRST, Marked, Named, by_thing, measure_judge, measure_own, measure_picks, on_one_scale, store, value
from run_creative import CROWD, OUT, commonest, memory, rounded

from brain.calc.creative import uses
from brain.calc.creative.people import person

DUTCH = {"bp2016": FIRST, "bp2017": FIRST, "tz2016": FIRST, "tz2017": ("brick", "paperclip"), "tz2019": ("brick", "paperclip")}  # studies by one laboratory, each answer marked by two raters
READ, UNREAD = ("bp2016", "bp2017", "tz2019", "nath"), ("tz2016", "tz2017")  # whose marks for use had been held against something
LEAST = 100  # things a group has to name for an object to count
OFTEN = 2  # objects a group has to speak about to tell how far apart people are
COMMON = 300  # words
MEASURES = ("useful", "original", "good", "known", "known and good")
WIDE = {2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179}  # Student's t: the middle 95%, by degrees of freedom
Cell = tuple[str, str]  # a study and an object
mean = statistics.fmean


# ---- what groups of people named


def study(name: str) -> Iterator[Given]:
    """A study whose answers were marked for use, with the marks."""
    if name == "nath":
        yield from (x for x in cr_fresh.given() if x.asked == "english")
    else:
        for object in DUTCH[name]:
            yield from cr_fresh.scored("dutch", *(f"dutch_{name}_{object}_{n}.csv" for n in (1, 2)))


def told() -> Iterator[tuple[str, Given]]:
    """Every answer to the four objects with the group it belongs to. No two groups share people."""
    for name, objects in DUTCH.items():
        for object in objects:
            yield from ((name, x) for x in cr_fresh.scored("dutch", f"dutch_{name}_{object}_1.csv"))
    yield from (("nath" if x.asked == "english" else "students 2016", x) for x in cr_fresh.given() if x.asked in ("english", "students"))
    yield from ((x.person.split()[0], x) for x in cr_unread.given() if x.asked == "english" and not x.person.startswith("muse"))
    yield from (("actors 2020", x) for x in cr_tenth.new() if x.asked == "english")
    yield from (("others 2020", x) for x in cr_tenth.old())


@lru_cache(maxsize=1)
def groups() -> dict[str, dict[str, dict[str, list[Things]]]]:
    """By object, group and person the things that were named besides the object itself."""
    m, out = memory(), {o: collections.defaultdict(lambda: collections.defaultdict(list)) for o in FIRST}
    for group, x in told():
        if (object := called(x.object, m)) in out:
            named = tuple(t for t in cr_fresh.names(x.answer, object, m) if not uses.itself(m, m.find(object), t))
            out[object][group][x.person] += [named] if named else []
    return {o: {g: dict(people) for g, people in by.items()} for o, by in out.items()}


def others(name: str, object: str) -> dict[str, list[Things]]:
    """What every other group named that named enough."""
    named = {g: [things for theirs in people.values() for things in theirs] for g, people in groups()[object].items() if g != name}
    return {g: things for g, things in named.items() if len(things) >= LEAST}


# ---- what simulated people name


def simulated(job: tuple[str, tuple[int, ...], str]) -> list[Things]:
    """Each names as many things as one of the people who are counted here did, when nothing or one stage is cut."""
    (object, lengths, cut), m, out = job, memory(), []
    for n in range(CROWD):
        rng, many = random.Random(f"crowd {object} {n}"), random.Random(f"length {object} {n}").choice(lengths)
        if many:
            out += [(m.ids[x.thing],) for x in uses.imagine(m, m.find(object), person(rng), 10 * MINUTE, rng, many, CUTS[cut])]
    return out


def thoughtless() -> dict[str, list[Things]]:
    """Two lists that are the same for every object."""
    m = memory()
    return {"what people make of anything": [(t,) for t in commonest()], "the commonest things": [(t,) for t in sorted(m.things, key=lambda t: -m.freq[t])[:COMMON]]}


# ---- what the marks of one study say of what others named


Row = Sequence[float | None]  # the five measures; nobody knows what things are worth that nobody of the marked study named


def by_marks(things: Sequence[Things], named: Named) -> Row:
    """Of an answer that can mean several things the first that somebody of the marked study named counts."""
    known = [t for answer in things if (t := next((t for t in answer if t in named), None)) is not None]
    count = collections.Counter(known)

    def middle(mark: str) -> float | None:
        marked = [(v, n) for t, n in count.items() if (v := value(named[t], mark)) is not None]
        return sum(v * n for v, n in marked) / sum(n for _, n in marked) if marked else None

    good, share = middle("good"), len(known) / len(things)
    return [middle("useful"), middle("new"), good, share, (good or 0.0) * share]


def columns(rows: Iterable[Row]) -> Row:
    """The mean of each measure over the rows that have it."""
    return [mean(known) if (known := [x for x in column if x is not None]) else None for column in zip(*rows)]


def off(own: Row, others: Iterable[Row]) -> Row:
    """How far a group is from the mean of others."""
    return [None if x is None else x - y for x, y in zip(own, columns(others))]


def over_objects(rows: Mapping[Cell, Row]) -> Row:
    """Every object counts once, however many studies marked it."""
    by = collections.defaultdict(list)
    for (_, object), row in rows.items():
        by[object].append(row)
    return columns(map(columns, by.values()))


def held(people: Mapping[Cell, Mapping[str, Row]], beside: Mapping[Cell, Mapping[str, Row]]) -> dict:
    """The five measures of the groups of people and of what stands beside them, each against the mean of the groups of people."""
    apart: dict[str, dict[Cell, Row]] = collections.defaultdict(dict)
    for cell, groups in people.items():
        for g, row in groups.items():
            if len(groups) > 1:
                apart[g][cell] = off(row, [r for h, r in groups.items() if h != g])
    counted = {g: over_objects(rows) for g, rows in apart.items() if len({object for _, object in rows}) >= OFTEN}
    stand = {name: over_objects({cell: off(rows[name], people[cell].values()) for cell, rows in beside.items()}) for name in next(iter(beside.values()))}
    out = {}
    for k, measure in enumerate(MEASURES):
        lie = {g: row[k] for g, row in counted.items()}
        reach = WIDE[len(lie) - 1] * statistics.stdev(lie.values())
        out[measure] = {
            "one more group of people": [-reach, reach], "lowest and highest group": [min(lie.values()), max(lie.values())],
            "beside people": {name: row[k] for name, row in stand.items()}, "groups": lie,
        }
    return out


def marked(names: Iterable[str]) -> dict[Cell, list[Marked]]:
    """By study and object the answers that were marked for use."""
    m, by = memory(), collections.defaultdict(list)
    for name in names:
        for x in study(name):
            if x.useful is not None:
                by[name, called(x.object, m)].append(x)
    return {cell: on_one_scale(("english" if cell[0] == "nath" else "dutch", cell[1]), given) for cell, given in by.items()}


def measure(pool, names: Iterable[str]) -> dict:
    given = marked(names)
    where = {cell: by_thing(theirs) for cell, theirs in given.items()}
    lengths = {(name, object): tuple(map(len, groups()[object][name].values())) for name, object in where}
    said = {cell: others(*cell) for cell in where}
    people = {cell: {g: by_marks(things, where[cell]) for g, things in by.items()} for cell, by in said.items()}
    jobs = [(cell, cut) for cell in where for cut in CUTS]
    crowds = dict(zip(jobs, pool.map(simulated, [(object, lengths[name, object], cut) for (name, object), cut in jobs])))
    called_so = {cut: "simulated people" if cut == "nothing" else f"simulated people without {cut}" for cut in CUTS}
    objects = sorted({object for _, object in where})
    ideas = dict(zip(objects, pool.map(best, objects)))
    beside = {
        (name, object): {k: by_marks(things, named) for k, things in (
            *((called_so[cut], crowds[(name, object), cut]) for cut in CUTS), ("the thinker's first twenty", [(t,) for t in ideas[object]]), *thoughtless().items(),
        )} for (name, object), named in where.items()
    }
    own = measure_own(pool, where, given)
    return {
        "answers marked for use, things named, people": {" ".join(c): [len(given[c]), len(where[c]), len(lengths[c])] for c in where},
        "things one of them named": {" ".join(c): mean(lengths[c]) for c in where},
        "things the groups named": {" ".join(c): {g: len(things) for g, things in said[c].items()} for c in where},
        "people, simulated people": {" ".join(c): {k: [mean(row[n] for row in people[c].values()), beside[c]["simulated people"][n]] for n, k in enumerate(MEASURES)} for c in where},
        **held(people, beside),
        "what the twelfth reading asked, judge": measure_judge(where),
        "what the twelfth reading asked, picks": {k: v for k, v in measure_picks(pool, where, given).items() if k != "ideas"},
        "what the twelfth reading asked, own ideas": {k: v for k, v in own.items() if k != "ideas"},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--confirm", action="store_true", help="by the marks nobody had looked at, once")
    parser.add_argument("--now", action="store_true", help="by these once more, with the engine as it is now")
    args = parser.parse_args()
    path = OUT / "alike.json"
    if args.confirm and path.exists():
        print(f"already read once: {path.name}", file=sys.stderr)
        return 1
    with ProcessPoolExecutor(4) as pool:
        out = rounded(measure(pool, UNREAD if args.confirm or args.now else READ))
    if args.confirm or args.now:
        store(path, args.now, out)
    for name, found in out.items():
        print(f"== {name}")
        for k, v in found.items():
            print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
