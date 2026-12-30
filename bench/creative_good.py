"""Are its ideas as good as people's? The sixteenth round of docs/bench/creativity_criteria.md, on twenty-four objects.

    python bench/creative_good.py draw --before OLD.sqlite         the list for the raters, and the one for the judge of originality
    python bench/creative_model.py MODEL.gguf --list good          for each of the raters
    python bench/cr_ocsai.py BASE ADD_ON LISTS/original.json LISTS/original.out.json        LISTS is .cache/creative/test/blind/good
    python bench/creative_good.py read                             once, to runs/creative/good.json

For these objects people's answers have marks for originality and none for use: nine of the collection of the published judge, fifteen of
one in several languages. No rater that counts had seen a line about them, and no teacher of the engine an answer. From people's marks for
five of them (`TAUGHT`) the engine learned what people find original, so whatever has to do with originality is asked of the other nineteen.
Each line of the list is a thing or an answer, and nobody can tell from it whose it is:

* the first twenty ideas of the thinker, and of the engine before; an idea each of twenty simulated people; ten of the fixed list;
* forty answers of people as they wrote them, spread over their marks; and every thing that anybody named.

Whether a line works is what the raters say, on the mean. How original it is says the judge, the same for the engine and for people, or,
of what people named, people themselves. The judge marks the same idea lower when there is nothing but a name than when it is a whole
answer, so it gets the names as "use it as a doorstop", whoever said them.
"""

import argparse
import collections
import json
import random
import re
import statistics
import sys
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import blind_rating
import cr_fresh
from creative_useful import ASKS, pick
from run_creative import OUT, commonest, correlation, memory, rounded, spread

import cr_data
from creative_answers import ratings

from brain.calc.creative import uses
from brain.calc.creative.people import person

JUDGED = "ball hat knife lightbulb paperclip pencil sock spoon toothbrush".split()  # of the published judge's collection
SEVERAL = "barrel basket belt brush bucket candle cardboard fence football hammer marble mirror napkin pen umbrella".split()
TAUGHT = frozenset("ball hat lightbulb spoon toothbrush".split())
PART, OBJECTS = "good", sorted(JUDGED + SEVERAL)
CLEAN = [object for object in OBJECTS if object not in TAUGHT]
FIRST, HEARD, CROWD, FIXED = 20, 40, 20, 10  # ideas of an engine, answers of people, simulated people, things of the fixed list
OWN = 10  # as many ideas of an engine are held against people's answers
MARGIN = 0.10  # as often as people is less often by no more than that
SOURCES = ("thinker", "the engine before", "simulated people", "the fixed list")
BOTH = "works and is more original than people's mean answer"
mean = statistics.fmean


@lru_cache(maxsize=1)
def told() -> dict[str, dict[str, float]]:
    """Object -> what people answered, with the mean of its marks from 1 to 5."""
    marks = collections.defaultdict(lambda: collections.defaultdict(list))
    for object, answer, mark in [*ratings(), *ratings(True)]:
        if object in JUDGED:
            marks[object][" ".join(answer.split())].append(mark)
    for use in cr_data.many(SEVERAL, memory().find):
        marks[use.object][" ".join(use.answer.split())].append(use.score)
    return {object: {a: mean(x) for a, x in sorted(marks[object].items()) if blind_rating.readable(a)} for object in OBJECTS}


def bare(object: str, answer: str) -> str | None:
    """The thing, where an answer is no more than its name."""
    m, plain = memory(), lambda text: re.sub(r"^(?:an?|the) |[^a-z]", "", text.lower())
    things = cr_fresh.names(answer, object, m)
    if len(things) == 1 and not uses.itself(m, m.find(object), things[0]) and plain(answer) == plain(name := m.texts[things[0]]):
        return name
    return None


def put(object: str, text: str, thing: str | None = None) -> str:
    """A line as the judge of originality gets it."""
    return f"use it as {blind_rating.phrase(thing)}" if (thing := thing or bare(object, text)) else text


def named(object: str) -> dict[str, list[tuple[str, float]]]:
    """Every thing that somebody named, and the answers that name it, with their marks."""
    m, out = memory(), collections.defaultdict(list)
    for answer, mark in told()[object].items():
        for t in cr_fresh.names(answer, object, m):
            if not uses.itself(m, m.find(object), t):
                out[m.texts[t]].append((answer, mark))
    return dict(out)


# ---- what the raters get


def draw(before: Path | None) -> None:
    m, lines, then = memory(), blind_rating.Lines(PART), blind_rating.former(before, OBJECTS, FIRST)
    fixed = [m.texts[t] for t in commonest()]
    for object in OBJECTS:
        i, luck = m.find(object), random.Random(f"good {object}")
        lines.name(object, "thinker", blind_rating.first(object, FIRST))
        lines.name(object, "the engine before", then.get(object, []))
        lines.name(object, "simulated people", [x.thing for _ in range(CROWD) for x in uses.imagine(m, i, person(luck), rng=luck, enough=1)])
        lines.name(object, "the fixed list", luck.sample([t for t in fixed if not uses.itself(m, i, m.ids[t])], FIXED))
        lines.name(object, "named", sorted(named(object)))
        for text, _ in blind_rating.spread_out(list(told()[object].items()), HEARD, lines.rng):
            lines.answer(object, text)
    lines.write()
    pairs = sorted({(object, put(object, text, line.get("thing"))) for (object, text), line in lines.items() if any(source != "named" for source, _ in line["from"])})
    (blind_rating.folder(PART) / "original.json").write_text(json.dumps([["uses", *pair] for pair in pairs], ensure_ascii=False), encoding="utf-8")
    print(len(pairs), "lines for the judge of originality")


# ---- what comes of it


def interval(rows: Mapping[str, object], measure: Callable[[Sequence], float | None]) -> list:
    """Over all objects, and the middle 95% when objects are drawn anew."""
    groups = [rows[o] for o in sorted(rows)]
    return [measure(groups), *spread(groups, measure)]


def works(raters: Sequence[Sequence[tuple[float, float]]], n: int) -> float:
    return mean(marks[n][0] for marks in raters)


def judged() -> dict[tuple[str, str], float]:
    return {(object, text): mark for _, object, text, mark in json.loads((blind_rating.folder(PART) / "original.out.json").read_text(encoding="utf-8"))}


def by_source(key: Sequence[dict], raters: Sequence, new: Mapping[tuple[str, str], float]) -> dict[str, dict[str, list[tuple[float, float, float]]]]:
    """Source -> object -> does it work, how original it is beside people's mean answer, and both at once. Of an engine its first ideas only,
    and where it has none for an object, as many that do not work."""
    mark = lambda k: new[k["object"], put(k["object"], k["text"], k.get("thing"))]
    middle = {o: mean(mark(k) for k in key if k["object"] == o and any(s == "people" for s, _ in k["from"])) for o in OBJECTS}
    out: dict = {s: {o: [] for o in OBJECTS} for s in (*SOURCES, "people")}
    for n, k in enumerate(key):
        o, does = k["object"], works(raters, n)
        for source in {s for s, place in k["from"] if s != "named" and (s not in SOURCES[:2] or place < OWN)}:
            ahead = mark(k) - middle[o]
            out[source][o].append((does, ahead, does * (ahead > 0)))
    for source in SOURCES[:2]:
        if any(out[source].values()):  # an engine that has no idea for an object has none there that works
            out[source] = {o: row or [(0.0, 0.0, 0.0)] * OWN for o, row in out[source].items()}
    return {s: {o: row for o, row in rows.items() if row} for s, rows in out.items()}


def measure_ideas(rows: Mapping[str, Mapping[str, Sequence[tuple[float, float, float]]]], objects: Sequence[str]) -> dict:
    rows = {s: {o: row for o, row in by.items() if o in objects} for s, by in rows.items()}
    flat = lambda n: lambda groups: mean(x[n] for g in groups for x in g)
    names = ("works", "more original than people's mean answer by", BOTH)

    def ahead(source: str) -> dict:
        pairs = {o: (row, rows["people"][o]) for o, row in rows[source].items()}
        return {name: interval(pairs, lambda c, n=n: flat(n)([a for a, _ in c]) - flat(n)([b for _, b in c])) for n, name in enumerate(names)}

    return {
        "by source": {s: {"lines": sum(map(len, by.values())), **{name: interval(by, flat(n)) for n, name in enumerate(names)}} for s, by in rows.items() if by},
        "minus people": {s: ahead(s) for s in SOURCES if rows[s]},
    }


def measure_named(pool, key: Sequence[dict], raters: Sequence) -> dict:
    """Of all that people named the thinker picks; and of its own ideas those that somebody had. A thing is worth as much as the share of
    answers that name it which work and which people found more original than the mean answer."""
    m, does = memory(), {(k["object"], k["thing"]): works(raters, n) for n, k in enumerate(key) if "thing" in k}
    where = {o: {t: got for t, got in named(o).items() if (o, t) in does} for o in CLEAN}
    middle = {o: mean(told()[o].values()) for o in CLEAN}
    good = {(o, t): does[o, t] * mean(mark > middle[o] for _, mark in got) for o, things in where.items() for t, got in things.items()}
    picks = dict(zip(CLEAN, pool.map(pick, [(o, tuple(sorted(m.ids[t] for t in where[o]))) for o in CLEAN])))
    lists = {k: {o: [good[o, m.texts[t]] for t in picks[o][k]] for o in CLEAN} for k in ASKS} | {"all things people named": {o: [good[o, t] for t in where[o]] for o in CLEAN}}
    own = {o: [good[o, k["thing"]] for k in key if k["object"] == o and k.get("thing") in where[o] and any(s == "thinker" for s, _ in k["from"])] for o in CLEAN}
    per_object = lambda rows: {o: mean(row) for o, row in rows.items() if row}
    share = {k: per_object(rows) for k, rows in lists.items()}
    less = lambda k: {o: x - share[k][o] for o, x in share["the thinker"].items() if o in share[k]}
    everything = share["all things people named"]
    return {
        "things named, objects": [sum(map(len, where.values())), len(where)],
        "good": {k: interval(row, mean) for k, row in share.items()},
        "the thinker's picks are good more often than": {k: interval(less(k), mean) for k in share if k != "the thinker"},
        "works": {k: interval(per_object({o: [does[o, m.texts[t]] for t in picks[o][k]] for o in CLEAN}), mean) for k in ASKS} | {"all things people named": interval({o: mean(does[o, t] for t in where[o]) for o in CLEAN}, mean)},
        "of its own twenty first ideas so many had somebody had": sum(map(len, own.values())) / (FIRST * len(CLEAN)),
        "these are good more often than what people named": interval({o: [x - everything[o] for x in row] for o, row in own.items() if row}, lambda c: mean(x for g in c for x in g)) if any(own.values()) else None,
    }


def read(by: Sequence[str] = ()) -> dict:
    key, raters = blind_rating.marked(PART, by)
    new, marks = judged(), told()
    checked = {o: correlation([(new[o, put(o, a)], mark) for a, mark in marks[o].items() if (o, put(o, a)) in new]) for o in OBJECTS}
    rows = by_source(key, raters, new)
    with ProcessPoolExecutor(4) as pool:
        picks = measure_named(pool, key, raters)
    names = by or blind_rating.asked(PART)
    return {
        "lines, objects, untaught": [len(key), len(OBJECTS), len(CLEAN)], "raters": list(names), "between raters": blind_rating.between(raters),
        "the judge of originality goes with people": interval({o: r for o, r in checked.items() if r is not None}, mean),
        "all objects": measure_ideas(rows, OBJECTS), "those it had learned nothing about from people": measure_ideas(rows, CLEAN), "named": picks,
        "by rater, works": {name: {s: mean(x[0] for row in of.values() for x in row) for s, of in by_source(key, [marks], new).items() if of} for name, marks in zip(names, raters)},
        "by object, works": {o: [mean(x[0] for x in rows[s][o]) for s in ("thinker", "people")] for o in OBJECTS},
    }


def criteria(got: dict) -> dict[str, bool | None]:
    """What the sixteenth round of docs/bench/creativity_criteria.md asks of the thinker's uses: met or not. What hangs on the judge of
    originality is None, open, unless its marks go with those that people gave their own answers."""
    beside = lambda part: got[part]["minus people"]["thinker"]
    knows, own = got["the judge of originality goes with people"][1] > 0, got["named"]["these are good more often than what people named"]
    return {
        "works as often as people's answers": beside("all objects")["works"][1] > -MARGIN,
        "works and is more original than people's mean answer, more often than people's answers": beside("those it had learned nothing about from people")[BOTH][1] > 0 if knows else None,
        "what it picks from people's is good more often than all of it, than without the judge and than without the value": all(x[1] > 0 for x in got["named"]["the thinker's picks are good more often than"].values()),
        "of its own ideas those that somebody had are good more often than what people named": own[1] > 0 if own else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("draw").add_argument("--before", type=Path, help="the memory file of the engine of the round before")
    steps.add_parser("read").add_argument("--by", nargs="+", default=[], metavar="NAME", help="the marks of these raters instead")
    args = parser.parse_args()
    if args.step == "draw":
        draw(args.before)
        return 0
    got = rounded(read(args.by))
    got["criteria"] = criteria(got)
    (OUT / "good.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        print(f"{k}: {json.dumps(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
