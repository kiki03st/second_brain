"""What people turn objects into, the answers of the ninth round: what nobody had read of large collections, or not in its order.

    python bench/cr_left.py unpack    make one table out of the four Polish files, once (needs pyreadstat)
    python bench/cr_left.py           count the answers, those that name a thing, and the lists whose order is known

* A box and a rope, English: the answers of MuCE whose words stand in no collection that had been read. MuCE holds every text
  only once and the commonest had been read elsewhere, so these are the rarer uses. They were marked by several people.
* A bottle and a brick, English: 42 of the 114 lists of Hass 2017, those that share less than half of their answers with any
  list read before.
* In which order somebody wrote is told by the numbers of the answers: five studies that somebody put into one file to look at the
  order effect, and four Polish studies of a brick, a can and a rope (Zielińska 2023). Many of the answers had been read, in what
  order they came had not. The five objects whose order had been read are left out, but for the lists of a bottle named above.

Neither what works nor what is original was learned from marks for any of these objects (`creative_answers.KEPT`). Data only,
nothing is committed.
"""

import collections
import csv
import gzip
import json
import statistics
import sys
from collections.abc import Iterable, Iterator
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_abroad
import cr_data
import cr_fresh
import cr_unread
from cr_abroad import Answer
from cr_data import SRC
from cr_fresh import Cell, Given, called
from cr_unread import Line
from creative_answers import KEPT, ratings

from brain.calc.creative.memory import Memory

RARER = ("box", "rope")
LISTS = {"hass17": ("bottle", "brick")}
IN_ORDER = {"bottle", "pants", "paperclip", "shovel", "spoon"}  # the choosing part of the order effect
POLISH = {  # file: the object, the columns of the person and the answer
    "polish_brick": ("brick", "ticket", "USE1"), "polish_can": ("can", "ticket", "USE2"), "polish_rope": ("rope", "ticket", "USE3"), "polish_brick_long": ("brick", "ResponseId", "response"),
}
MARKS = ("mk", "il", "az")  # the columns of the three raters


def plain(text: str) -> str:
    return " ".join("".join(c if c.isalnum() else " " for c in text.lower()).split())


def unpack() -> None:
    import pyreadstat

    with open(SRC / "polish_lists.tsv", "w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, delimiter="\t", lineterminator="\n")
        out.writerow(("study", "object", "person", "place", "answer", "mark"))
        for study, (object, person, answer) in POLISH.items():
            table, _ = pyreadstat.read_sav(SRC / f"{study}.sav")
            for r in table.to_dict("records"):
                marks = [r[k] for k in MARKS if r[k] == r[k] and r[k] is not None]
                out.writerow((study, object, r[person], int(r["Indeks1"]), " ".join(str(r[answer]).split()), statistics.fmean(marks) if marks else ""))


@lru_cache(maxsize=1)
def merged() -> tuple[dict[str, str], ...]:
    with open(SRC / "in_order.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        return tuple(r for r in csv.DictReader(f) if r["type"] == "uses")


def in_spreads(rows: Iterable[Given]) -> Iterator[Given]:
    """With the marks of one study and object in spreads of what it gave."""
    rows = list(rows)
    marks = [x.mark for x in rows if x.mark is not None]
    middle, wide = (statistics.fmean(marks), statistics.stdev(marks)) if len(marks) > 1 else (0.0, 1.0)
    for x in rows:
        yield Given(x.asked, x.object, x.person, x.place, x.answer, None if x.mark is None else (x.mark - middle) / (wide or 1.0))


@lru_cache(maxsize=1)
def in_order() -> tuple[Given, ...]:
    """Every list of the two sources, numbered as each person wrote."""
    rows = collections.defaultdict(list)
    for r in merged():
        rows["english", r["src"], r["prompt"].lower()].append((r["participant"], r["response_num"], r["response"], r["target"]))
    with open(SRC / "polish_lists.tsv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            rows["polish", r["study"], r["object"]].append((r["person"], r["place"], r["answer"], r["mark"]))
    out: list[Given] = []
    for (asked, study, object), answers in rows.items():
        out += in_spreads(Given(asked, object, f"{study} {person}", int(float(place)), text, float(mark) if mark else None) for person, place, text, mark in answers if place)
    return tuple(out)


@lru_cache(maxsize=1)
def read() -> dict[str, tuple[list[collections.Counter], set[str]]]:
    """By object the lists that had been read, and the words of all answers."""
    lists, texts = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(set)
    for confirm in (False, True):
        for use in cr_data.uses(confirm):
            lists[use.object][use.person].append(plain(use.answer))
        for object, answer, _ in ratings(confirm):
            texts[object].add(plain(answer))
    for x in (*cr_fresh.given(), *cr_unread.given()):
        texts[x.object].add(plain(x.answer))
    for object, theirs in lists.items():
        texts[object] |= {a for answers in theirs.values() for a in answers}
    return {o: ([collections.Counter(a) for a in lists[o].values()], texts[o]) for o in texts}


def known(answers: Iterable[str], object: str) -> bool:
    """Whether half of the list or more stands in one that had been read."""
    mine = collections.Counter(map(plain, answers))
    return any(2 * (mine & theirs).total() >= min(mine.total(), theirs.total()) for theirs in read()[object][0])


@lru_cache(maxsize=1)
def new_lists() -> frozenset[tuple[str, str]]:
    """Object and person of those whose answers nobody had read."""
    lists = collections.defaultdict(list)
    for x in in_order():
        if x.object in LISTS.get(x.person.split()[0], ()):
            lists[x.object, x.person].append(x.answer)
    return frozenset(who for who, answers in lists.items() if not known(answers, who[0]))


@lru_cache(maxsize=1)
def given() -> tuple[Given, ...]:
    rarer = collections.defaultdict(list)
    for path in sorted(SRC.glob("muce_*.jsonl.gz")):
        for row in map(json.loads, gzip.open(path, "rt", encoding="utf-8")):
            if row["Language"].lower() == "english" and row["TasksNamesFull"] == "Alternate Uses of Objects Task" and row["Prompt"] in RARER:
                text = row["messages"][1]["content"]
                text = text if isinstance(text, str) else text[0]["text"]
                if plain(text) not in read()[row["Prompt"]][1]:
                    rarer[row["Prompt"]].append(Given("english", row["Prompt"], "muce", None, text, row["facsco_grm_scaled"]))
    return (*(x for o in RARER for x in in_spreads(rarer[o])), *(x for x in in_order() if (x.object, x.person) in new_lists()))


def names(x: Given, object: str, m: Memory) -> tuple[int, ...]:
    return cr_abroad.names("pl", x.answer, m) if x.asked == "polish" else cr_fresh.names(x.answer, object, m)


def fresh(m: Memory) -> dict[Cell, list[Answer]]:
    out = collections.defaultdict(list)
    for x in given():
        object = called(x.object, m)
        out[x.asked, object].append(Answer(names(x, object, m), x.mark, x.place))
    return dict(out)


def said(m: Memory) -> dict[Cell, list[Answer]]:
    """These, and what English speakers said of other objects, which had been read."""
    return {cell: answers for cell, answers in cr_unread.said(m).items() if cell[0] == "english"} | fresh(m)


def unread(cell: Cell, m: Memory) -> bool:
    return cell in {("english", called(o, m)) for o in {x.object for x in given()}}


def lists(m: Memory) -> dict[tuple[str, str], Line]:
    """By object and person, where nobody had looked at the order."""
    out = collections.defaultdict(list)
    for x in in_order():
        if x.object in KEPT - IN_ORDER or (x.object, x.person) in new_lists():
            object = called(x.object, m)
            out[object, f"{x.asked} {x.person}"].append((x.place, next(iter(names(x, object, m)), None), x.mark))
    return {who: sorted(line, key=lambda a: a[0]) for who, line in sorted(out.items())}


def main() -> int:
    if sys.argv[1:] == ["unpack"]:
        unpack()
        return 0
    from run_creative import memory

    m = memory()
    for (asked, object), answers in sorted(fresh(m).items()):
        named = [a.things[0] for a in answers if a.things]
        print(f"{asked:8} {object:10} {len(answers):5} answers, {len(named):5} name a thing, {len(set(named)):4} different ones, {sum(a.mark is not None for a in answers):5} marked")
    print("people whose lists nobody had read:", dict(collections.Counter(o for o, _ in new_lists())))
    count = collections.Counter((object, who.split()[0]) for object, who in lists(m))
    print("lists whose order is known:", ", ".join(f"{object} {asked} {n}" for (object, asked), n in sorted(count.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
