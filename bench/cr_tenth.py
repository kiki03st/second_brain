"""What people turn objects into, the answers of the tenth round: nobody had read them, and they stand in the order they were
written in.

    python bench/cr_tenth.py    counts them, those that name a thing, and the lists

* English: 100 students of acting and 104 actors about ten objects (Dumas, Doherty and Organisciak 2020). Nobody marked single
  answers. The 92 people of the same study who do not act had been read in the first rounds: they are the part `control`, on
  which the reading is rehearsed.
* Chinese: 214 people, three minutes for each of five objects (Liu, Li, Zhou, Teng and Hao 2026). Five raters marked every
  different idea, how original it is and how useful. The answers are numbered through, person after person.

What an answer names is told as in the rounds before, by `cr_fresh` in English and by `cr_abroad` in Chinese. Data only,
nothing is committed.
"""

import collections
import csv
import io
import statistics
import sys
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_abroad
import cr_fresh
import cr_left
from cr_abroad import Answer
from cr_data import SRC
from cr_fresh import Cell, Given, called
from cr_left import in_spreads
from cr_unread import Line

from brain.calc.creative.memory import Memory

GROUP, CONTROL = "GROUP (1 = control, 2 = Student, 3 = Professional)", "1"
OBJECTS = ("book", "rope", "fork", "table", "pants", "bottle", "brick", "tire", "shovel", "shoe")
TASKS = {"AUT1": "balloon", "AUT2": "bottle", "AUT3": "credit card", "AUT4": "tape", "AUT5": "chopstick"}


def parted(text: str) -> list[str]:
    """What one person wrote about an object, line after line. A single line is parted at its commas when it has two or more."""
    lines = [x for line in text.splitlines() if (x := line.strip(" .,;-*\u2022\t"))]
    return [x for part in lines[0].split(",") if (x := part.strip(" ."))] if len(lines) == 1 and lines[0].count(",") > 1 else lines


def actors(control: bool) -> Iterator[Given]:
    with open(SRC / "actors.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            if (row[GROUP] == CONTROL) == control:
                for object in OBJECTS:
                    for place, answer in enumerate(parted(row[object.capitalize()]), 1):
                        yield Given("english", object, row["Participant ID"], place, answer)


def chinese() -> Iterator[Given]:
    """The marks are those of the idea an answer was counted as, the mean of the five raters."""
    whole = zipfile.ZipFile(SRC / "raters.zip")
    table = lambda name: csv.DictReader(io.StringIO(whole.read(f"Creativity_Study/data/{name}.csv").decode("utf-8-sig")))
    marks = {kind: collections.defaultdict(list) for kind in ("originality", "usefulness")}
    for r in table("human_ratings"):
        if r["rating"] != "NA":
            marks[r["dimension"]][r["idea_id"]].append(float(r["rating"]))
    wrote = collections.defaultdict(list)
    for r in table("responses"):
        if r["task_id"] in TASKS:
            wrote[r["task_id"], r["participant_id"]].append(r)
    middle = lambda kind, idea: statistics.fmean(rated) if (rated := marks[kind].get(idea)) else None
    for (task, person), rows in wrote.items():
        for place, r in enumerate(sorted(rows, key=lambda r: int(r["original_answer_id"])), 1):
            yield Given("chinese", TASKS[task], person, place, r["response_text"], middle("originality", r["idea_id"]), middle("usefulness", r["idea_id"]))


@lru_cache(maxsize=1)
def new() -> tuple[Given, ...]:
    by = collections.defaultdict(list)
    for x in chinese():
        by[x.object].append(x)
    return (*actors(False), *(x for rows in by.values() for x in in_spreads(rows)))


@lru_cache(maxsize=1)
def old() -> tuple[Given, ...]:
    return tuple(actors(True))


def names(x: Given, object: str, m: Memory) -> tuple[int, ...]:
    if x.asked == "english":
        return cr_fresh.names(x.answer, object, m)
    things = cr_abroad.names(cr_abroad.CODES[x.asked], x.answer, m)
    return () if m.find(object) in things else things


@dataclass(frozen=True)
class Part:
    given: Callable[[], tuple[Given, ...]]
    listed: Callable[[], tuple[Given, ...]] | None = None  # those whose order counts, when it is not all of them

    def fresh(self, m: Memory) -> dict[Cell, list[Answer]]:
        out = collections.defaultdict(list)
        for x in self.given():
            object = called(x.object, m)
            out[x.asked, object].append(Answer(names(x, object, m), x.mark, x.place))
        return dict(out)

    def said(self, m: Memory) -> dict[Cell, list[Answer]]:
        """These, and what people of the same language said of other objects, which had been read."""
        new = self.fresh(m)
        spoken = {asked for asked, _ in new}
        around = {c: a for c, a in cr_left.said(m).items() if c[0] == "english"} | {c: a for part in (False, True) for c, a in cr_abroad.said(m, part).items() if c[0] != "english"}
        return {c: a for c, a in around.items() if c[0] in spoken} | new

    def unread(self, cell: Cell, m: Memory) -> bool:
        return cell in {(asked, called(o, m)) for asked, o in {(x.asked, x.object) for x in self.given()}}

    def lists(self, m: Memory) -> dict[tuple[str, str], Line]:
        """By object and person, in the order it was written."""
        out = collections.defaultdict(list)
        for x in (self.listed or self.given)():
            object = called(x.object, m)
            out[object, f"{x.asked} {x.person}"].append((x.place, next(iter(names(x, object, m)), None), x.mark))
        return {who: sorted(line, key=lambda a: a[0]) for who, line in sorted(out.items())}


NEW, OLD = Part(new), Part(old)


def main() -> int:
    from run_creative import memory

    m = memory()
    for name, part in (("tenth", NEW), ("control", OLD)):
        for (asked, object), answers in sorted(part.fresh(m).items()):
            print(f"{name:8} {asked:8} {object:12} {len(answers):5} answers, {sum(bool(a.things) for a in answers):5} name a thing, {sum(a.mark is not None for a in answers):5} marked")
        lines = part.lists(m)
        print(f"{len(lines)} lists, {sum(sum(t is not None for _, t, _ in l) >= 3 for l in lines.values())} of them with three things or more")
    return 0


if __name__ == "__main__":
    sys.exit(main())
