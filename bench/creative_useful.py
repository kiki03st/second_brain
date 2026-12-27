"""Do the ideas work in the eyes of people? The twelfth reading of docs/bench/creativity_criteria.md, of the engine of the eleventh round.

    python bench/creative_useful.py              on what was looked at first: a brick, a fork, a paperclip and a towel
    python bench/creative_useful.py --confirm    once, on eleven other objects, to runs/creative/useful.json
    python bench/creative_useful.py --now        on these once more, with the engine as it is now, to runs/creative/again.json

Whether an idea works only two language models had said. Yet many of the answers at hand were marked by people for how useful they
are as well, and nobody had held these marks against the engine:

* a brick, a fork, a paperclip and a towel, a belt, a book, a stick and a can in Dutch, by two raters, from 1 to 5 or 0 for what is
  no use at all (Stevenson 2020), and a brick and a paperclip in English, by one (Nath 2024);
* a balloon, a bottle, a chopstick, a credit card and tape in Chinese, by five raters, from 1 to 5, where 3 stands for "it can be
  used this way" (Liu and others 2026);
* a frisbee and bubble wrap in English, by two judges, from 1 to 7 (Brucks and Levav 2022).

A good answer is useful and original at once: it has the middle of the scale for use or more, and it is more original than the
mean answer to the object. One that both raters gave no use has no mark for originality. It counts, and it is not good. What a
thing is worth to people is the share of good answers among those that name it.

Whether people find useful what the language models said works can only be asked of the first four objects. For the eleven others
people named 81 things that these had marked, and of only two had they said that they do not work.
"""

import argparse
import collections
import json
import math
import statistics
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import blind_rating
import cr_eleventh
import cr_fresh
import cr_tenth
import cr_unread
from cr_fresh import Cell, Given, called
from creative_crowd import TOP, Things, best, by_object
from run_creative import IDEAL, OUT, centred, correlation, memory, rounded, slope, spread

import cr_data

from brain.calc.creative import uses
from brain.calc.creative.think import Mind, Task, think

FIRST = ("brick", "fork", "paperclip", "towel")  # what was looked at before the criteria were written
TO_SEVEN = ("frisbee", "bubble wrap")  # the scale of these goes up to 7, that of all others up to 5
HEARD = ("belt", "stick", "tape")  # of these the judge had learned what the two language models said, of the twelve others not
ASKS = {  # how sure the thinker has to be that an idea works, and whether it notices how new it is
    "the thinker": (IDEAL, True), "without asking whether it works": (replace(IDEAL, strict=0.0), True), "without asking whether it is new": (IDEAL, False),
}
mean = statistics.fmean


@dataclass(frozen=True)
class Marked:
    things: Things  # what the answer names besides the object itself
    useful: float  # how useful people found it, in spreads of all answers to the object
    new: float | None  # and how original
    good: bool  # both at once
    above: bool  # the same when "useful" means more than the mean answer, too


def on_one_scale(cell: Cell, given: Sequence[Given]) -> list[Marked]:
    """Where only the mark for originality is missing nobody knows whether the answer is good, and it is left out."""
    m, (asked, object) = memory(), cell
    o, half = m.find(object), 4 if object in TO_SEVEN else 3
    middle = lambda values: (mean(values), statistics.pstdev(values))
    (useful, far), (new, wide) = middle([x.useful for x in given]), middle([x.mark for x in given if x.mark is not None])
    names = lambda x: cr_tenth.names(x, object, m) if asked == "chinese" else cr_fresh.names(x.answer, object, m)  # the Dutch ones are read in English
    out = []
    for x in given:
        if x.mark is not None or x.useful < half:
            things, fresh = tuple(t for t in names(x) if not uses.itself(m, o, t)), x.mark is not None and x.mark > new
            out.append(Marked(things, (x.useful - useful) / far, None if x.mark is None else (x.mark - new) / wide, fresh and x.useful >= half, fresh and x.useful > useful))
    return out


def answers(confirm: bool) -> dict[Cell, list[Marked]]:
    """By language and object every answer that people marked for use."""
    by = collections.defaultdict(list)
    for x in (*cr_fresh.given(), *cr_unread.given(), *cr_tenth.chinese(), *cr_eleventh.pairs(), *cr_eleventh.groups(), *cr_eleventh.wrap()):
        if x.useful is not None and (x.object in FIRST) != confirm:
            by[x.asked, called(x.object, memory())].append(x)
    return {cell: on_one_scale(cell, given) for cell, given in sorted(by.items())}


Named = dict[int, list[Marked]]  # by thing the answers that name it


def by_thing(given: Sequence[Marked]) -> Named:
    out = collections.defaultdict(list)
    for a in given:
        for t in a.things:
            out[t].append(a)
    return dict(out)


def value(given: Sequence[Marked], mark: str) -> float | None:
    known = [x for a in given if (x := getattr(a, mark)) is not None]
    return mean(known) if known else None


def over(things: Collection[int], named: Named, mark: str) -> float:
    """The mean mark of the things, every one counting the same."""
    return mean(v for t in things if (v := value(named[t], mark)) is not None)


def interval(rows: Mapping[Cell, object], f: Callable[[Sequence], float | None]) -> list:
    """The value over all cells, and the middle 95% when objects are drawn anew."""
    objects = by_object(rows)
    whole = lambda groups: f([row for cells in groups for row in cells])
    return [whole(objects), *spread(objects, whole)]


# ---- does the judge know what people find useful: W1


def measure_judge(where: Mapping[Cell, Named], more: Mapping[str, Callable[[int, int, Sequence[Marked]], float]] = {}) -> dict:
    """Over the things people named for an object: does the chance the engine gives them go with how useful people found them?
    And what do `more` judges say?"""
    m = memory()
    judges = {
        "the engine": lambda o, t, got: uses.works(m, o, t),
        "how near the two are in meaning": lambda o, t, got: m.near(o, t),
        "how common the word is": lambda o, t, got: m.freq[t],
        "how often people name it": lambda o, t, got: math.log(len(got)),
        **more,
    }

    def agree(judge: Callable[[int, int, Sequence[Marked]], float], least: int = 1) -> dict[Cell, float]:
        """By object, over what was named so often. Where a judge finds all the same there is nothing to compare."""
        r = {c: correlation([(judge(m.find(c[1]), t, got), value(got, "useful")) for t, got in named.items() if len(got) >= least]) for c, named in where.items()}
        return {c: x for c, x in r.items() if x is not None}

    rows = {k: agree(judge) for k, judge in judges.items()}
    rows["the engine, things named three times or more"] = agree(judges["the engine"], 3)
    rows["the engine, without belt, stick and tape"] = {c: r for c, r in rows["the engine"].items() if c[1] not in HEARD}
    return {
        "W1 agreement with people about use": {k: interval(row, mean) for k, row in rows.items() if row},
        "the engine, by object": {" ".join(c): r for c, r in rows["the engine"].items()},
    }


# ---- do the raters say what people say: only on the first four objects


def heard() -> dict[tuple[str, int], float]:
    """By object and thing how many of the two raters' marks say that it works, over all blind lists of uses."""
    m, marks = memory(), collections.defaultdict(list)
    for part in sorted(p.name for p in (cr_data.SRC / "blind").iterdir() if not p.name.startswith("likes")):
        key, raters = blind_rating.marked(part)
        for n, line in enumerate(key):
            object = called(line["object"], m)
            for t in cr_fresh.names(line["text"], object, m):
                marks[object, t] += [marks[n][0] for marks in raters]
    return {pair: mean(works) for pair, works in marks.items()}


def measure_raters(where: Mapping[Cell, Named]) -> dict:
    """By how much more useful people find what the raters say works than what they say does not, in spreads of all answers."""
    said = heard()
    rows = {c: [(said[c[1], t], mean(a.useful for a in got)) for t, got in named.items() if (c[1], t) in said] for c, named in where.items()}
    rows = {c: row for c, row in rows.items() if len({works for works, _ in row}) > 1}  # where all is one there is nothing to compare
    return {
        "things marked by both, objects": [sum(map(len, rows.values())), len({object for _, object in rows})],
        "of them work, do not": [sum(works > 0.5 for row in rows.values() for works, _ in row), sum(works < 0.5 for row in rows.values() for works, _ in row)],
        "more useful to people": interval({c: centred(row) for c, row in rows.items()}, lambda cells: slope([pair for cell in cells for pair in cell])),
        "by object": {" ".join(c): [len(row), slope(centred(row))] for c, row in rows.items()},
    }


# ---- of all that people thought of, does the thinker pick what they find good: W2


def pick(job: tuple[str, tuple[int, ...]]) -> dict[str, list[int]]:
    """What it says when just these come to its mind, each as easily as the others."""
    (object, things), m = job, memory()
    o = m.find(object)

    def says(mind: Mind, notices: bool) -> list[int]:
        task = Task({"told": dict.fromkeys(things, 1.0)}, lambda t: uses.worth(m, o, t, notices), lambda a, b: uses.like(m, a, b), works=lambda t: uses.works(m, o, t))
        return [x.word for x in think(task, mind, enough=TOP) if x.said]

    return {k: says(*asks) for k, asks in ASKS.items()}


def measure_picks(pool, where: Mapping[Cell, Named], given: Mapping[Cell, Sequence[Marked]]) -> dict:
    lists = dict(zip(where, pool.map(pick, [(object, tuple(named)) for (_, object), named in where.items()])))
    worth = {mark: {k: {c: over(lists[c][k], named, mark) for c, named in where.items()} for k in ASKS} for mark in ("good", "above", "useful", "new")}
    for mark, rows in worth.items():
        rows["all things people named"] = {c: over(named, named, mark) for c, named in where.items()}
        rows["a person's answer"] = {c: value(given[c], mark) for c in where}
    good = worth["good"]
    ahead = lambda rows: {k: interval({c: rows["the thinker"][c] - rows[k][c] for c in where}, mean) for k in rows if k != "the thinker"}
    return {
        "good": {k: interval(row, mean) for k, row in good.items()},
        "useful, original": {k: [mean(map(mean, by_object(worth[mark][k]))) for mark in ("useful", "new")] for k in good},
        "W2 the thinker's picks are good more often than": ahead(good),
        "the same when useful means more than the mean answer": ahead(worth["above"]),
        "by object": {" ".join(c): {k: row[c] for k, row in good.items()} for c in where},
        "ideas": {" ".join(c): [memory().texts[t] for t in lists[c]["the thinker"]] for c in where},
    }


# ---- and what comes to its own mind: W3


def measure_own(pool, where: Mapping[Cell, Named], given: Mapping[Cell, Sequence[Marked]]) -> dict:
    """Its own twenty best ideas, those that somebody had, too."""
    objects = sorted({object for _, object in where})
    ideas = dict(zip(objects, pool.map(best, objects)))
    had = {c: [t for t in ideas[c[1]] if t in named] for c, named in where.items()}
    some = {c: ts for c, ts in had.items() if ts}

    def ahead(mark: str, against: Callable[[Cell], float]) -> list:
        rows = {c: [v - against(c) for t in ts if (v := value(where[c][t], mark)) is not None] for c, ts in some.items()}
        return interval(rows, lambda cells: mean(x for cell in cells for x in cell))

    things, person = lambda mark: lambda c: over(where[c], where[c], mark), lambda mark: lambda c: value(given[c], mark)
    return {
        "ideas people had, objects": [sum(map(len, some.values())), len({object for _, object in some})], "of": len(where) * TOP,
        "W3 good more often than what people named": ahead("good", things("good")), "than a person's answer": ahead("good", person("good")),
        "the same when useful means more than the mean answer": [ahead("above", things("above")), ahead("above", person("above"))],
        "more useful, more original than what people named": [ahead(mark, things(mark)) for mark in ("useful", "new")],
        "than a person's answer, both": [ahead(mark, person(mark)) for mark in ("useful", "new")],
        "ideas": {" ".join(c): [[memory().texts[t], len(where[c][t]), *(value(where[c][t], mark) for mark in ("useful", "new", "good"))] for t in ts] for c, ts in some.items()},
    }


def store(path: Path, now: bool, found: dict) -> None:
    """What a reading found goes into a file of its own, and what is measured once more into the one of all that is."""
    again = path.with_name("again.json")
    out = (json.loads(again.read_text(encoding="utf-8")) if again.exists() else {}) | {path.stem: found} if now else found
    (again if now else path).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--confirm", action="store_true", help="the eleven others, once")
    parser.add_argument("--now", action="store_true", help="the eleven others once more, with the engine as it is now")
    args = parser.parse_args()
    path = OUT / "useful.json"
    if args.confirm and path.exists():
        print(f"already read once: {path.name}", file=sys.stderr)
        return 1
    others = args.confirm or args.now
    given = answers(others)
    where = {c: by_thing(theirs) for c, theirs in given.items()}
    with ProcessPoolExecutor(4) as pool:
        out = rounded({
            "answers, those that name a thing, things": {" ".join(c): [len(given[c]), sum(bool(a.things) for a in given[c]), len(where[c])] for c in where},
            "judge": measure_judge(where), **({} if others else {"raters": measure_raters(where)}),
            "picks": measure_picks(pool, where, given), "own": measure_own(pool, where, given),
        })
    if others:  # which things people named and how they marked each of them is only shown: the answers are not ours to pass on
        store(path, args.now, {name: {k: v for k, v in found.items() if k != "ideas"} for name, found in out.items()})
    for name, found in out.items():
        print(f"== {name}")
        for k, v in found.items():
            print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
