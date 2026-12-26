"""What people turn objects into, the answers of the eleventh round: nobody had read them.

    python bench/cr_eleventh.py unpack    make one table out of the children's file, once (needs pyreadstat)
    python bench/cr_eleventh.py           counts them, those that name a thing, and the lists

* A frisbee, English: 150 pairs who sat together or met by video, and 85 groups of two or four who met by video (Brucks and
  Levav 2022). Two judges marked every idea from 1 to 7.
* Bubble wrap, English: 151 pairs of the same article, marked by two judges.
* A hanger, English: 571 people of three studies (Toubia and Berger). Nobody marked single answers.
* A can, Polish: some 3,300 children of seven to eleven, most of them asked twice (Zielińska, Karwowski and others 2026,
  10.1016/j.cedpsych.2026.102512). Not marked.

A list counts for the order of ideas when one person wrote it. The pairs and groups made theirs together. Of the children as
many lists are drawn as there are of the hanger, or one object would outweigh all others. What an answer names is told as in
the rounds before, by `cr_fresh` in English and by `cr_abroad` in Polish. Data only, nothing is committed.
"""

import collections
import csv
import io
import random
import re
import statistics
import sys
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
from cr_data import SRC
from cr_fresh import Given
from cr_tenth import Part

NUMBER = re.compile(r"^\s*\d{1,2}\s*[.):]\s*")  # some wrote one before the idea
TIMES = (1, 2)  # most children were asked twice


def table(archive: str, name: str) -> list[dict[str, str]]:
    raw = zipfile.ZipFile(SRC / archive).read(name)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def in_spreads(marks: Sequence[str]) -> list[float | None]:
    """What one judge gave, in spreads of all of it. A question mark is no mark."""
    given = [float(x) if x.strip() not in ("", "?") else None for x in marks]
    known = [x for x in given if x is not None]
    middle, wide = statistics.fmean(known), statistics.stdev(known)
    return [None if x is None else (x - middle) / wide for x in given]


def judged(study: str, ideas: Sequence[tuple[str, int, str]], original: Sequence[Sequence[str]], useful: Sequence[Sequence[str]], object: str) -> Iterator[Given]:
    """The ideas of a study, (group, place, text), with the mean of what its judges gave."""
    middle = lambda marks: statistics.fmean(known) if (known := [x for x in marks if x is not None]) else None
    news = zip(*map(in_spreads, original))
    works = zip(*([float(x) if x.strip() not in ("", "?") else None for x in marks] for marks in useful))
    for (group, place, text), new, work in zip(ideas, news, works):
        yield Given("english", object, f"{study} {group}", place, NUMBER.sub("", text), middle(new), middle(work))


def pairs() -> Iterator[Given]:
    """A frisbee: every idea was marked where it stands."""
    first, second = ({(r["Group.Number"], int(r["Idea.Number"])): r for r in table("pairs.zip", f"ResearchBox 568/Data/study1_judge{x}.csv")} for x in "AB")
    where = sorted(first, key=lambda k: (int(k[0]), k[1]))
    if first.keys() != second.keys():
        raise ValueError("the judges did not mark the same ideas")
    yield from judged("pair", [(*k, first[k]["ideas"]) for k in where], [[r[k][c] for k in where] for r, c in ((first, "novelA"), (second, "novelB"))],
                      [[r[k][c] for k in where] for r, c in ((first, "funcA"), (second, "funcB"))], "frisbee")


def by_text(rows: Sequence[Mapping[str, str]], text: str, mark: str) -> dict[str, str]:
    return {r[text].strip(): r[mark] for r in rows if r[text].strip()}


def groups() -> Iterator[Given]:
    """A frisbee again: what several groups wrote was marked once."""
    rows = sorted(table("pairs.zip", "ResearchBox 568/Data/all_ideas.csv"), key=lambda r: (int(r["Group.Number"]), int(r["Idea.Number"])))
    marks = lambda kind: [[by[r["idea"].strip()] for r in rows] for x in "AB" if (by := by_text(table("pairs.zip", f"ResearchBox 568/Data/judge{x}.csv"), "idea", f"{kind}_{x.lower()}"))]
    yield from judged("group", [(r["Group.Number"], int(r["Idea.Number"]), r["idea"]) for r in rows], marks("create"), marks("func"), "frisbee")


def wrap() -> Iterator[Given]:
    """Bubble wrap. The first judge left out fourteen ideas."""
    ideas = [(r["Group.Number"], int(k.removeprefix("idea_")), text) for r in table("wrap.zip", "ResearchBox 282/ Data/study2_ideas.csv") for k, x in r.items()
             if k.startswith("idea_") and (text := (x or "").strip()) not in ("", "NA")]
    marks = lambda kind: [[by.get(text, "") for *_, text in ideas] for x in "AB" if (by := by_text(table("pairs.zip", f"ResearchBox 568/Data/study2_judge{x}_{kind}.csv"), "ideas", f"{kind}{x}"))]
    yield from judged("pair", ideas, marks("novel"), marks("func"), "bubble wrap")


def hangers() -> Iterator[Given]:
    for study in (1, 2, 3):
        for row in cr_data.table(SRC / f"hanger_{study}.xlsx"):
            for k in range(1, 31):
                if text := row.get(f"{k}_Q9", ""):
                    yield Given("english", "hanger", f"{study} {row['resp_ID']}", k, NUMBER.sub("", text))


def children() -> Iterator[Given]:
    with open(SRC / "children.tsv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            yield Given("polish", "can", r["child"], int(r["place"]), r["answer"])


def unpack() -> None:
    import pyreadstat

    rows, _ = pyreadstat.read_sav(SRC / "children.sav", usecols=["IDucznia", *(f"AUT{k}_{time}" for time in TIMES for k in range(1, 21))])
    with open(SRC / "children.tsv", "w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, delimiter="\t", lineterminator="\n")
        out.writerow(("child", "place", "answer"))
        for n, r in enumerate(rows.to_dict("records"), 1):
            for time in TIMES:
                for k in range(1, 21):
                    if isinstance(text := r[f"AUT{k}_{time}"], str) and text.strip():
                        out.writerow((f"{n} {time}", k, " ".join(text.split())))


@lru_cache(maxsize=1)
def new() -> tuple[Given, ...]:
    return (*pairs(), *groups(), *wrap(), *hangers(), *children())


@lru_cache(maxsize=1)
def alone() -> tuple[Given, ...]:
    """The answers of those who wrote by themselves, and of the children as many lists as there are of the hanger."""
    lists = {o: collections.defaultdict(list) for o in ("hanger", "can")}
    for x in new():
        if x.object in lists:
            lists[x.object][x.person].append(x)
    drawn = random.Random("children").sample(sorted(lists["can"]), min(len(lists["can"]), len(lists["hanger"])))
    return tuple(x for answers in (*lists["hanger"].values(), *(lists["can"][who] for who in drawn)) for x in answers)


NEW = Part(new, alone)


def main() -> int:
    if sys.argv[1:] == ["unpack"]:
        unpack()
        return 0
    from run_creative import memory

    m = memory()
    for (asked, object), answers in sorted(NEW.fresh(m).items()):
        print(f"{asked:8} {object:12} {len(answers):5} answers, {sum(bool(a.things) for a in answers):5} name a thing, {sum(a.mark is not None for a in answers):5} marked")
    lines = NEW.lists(m)
    print(f"{len(lines)} lists of one person, {sum(sum(t is not None for _, t, _ in l) >= 3 for l in lines.values())} of them with three things or more")
    return 0


if __name__ == "__main__":
    sys.exit(main())
