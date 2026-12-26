"""What people turn objects into, the answers of the seventh round: nobody had read them.

    python bench/cr_fresh.py    counts them, and those that name a thing

* `students`: ten objects, two minutes each, 201 students in two studies (Dumas and Dunbar 2016). They wrote as themselves, as
  a poet or as a librarian, and nobody marked it.
* `english`: a brick and a paperclip, 220 people, marked by one rater (Nath 2024).
* `dutch`: a belt, a book, a stick and a tin can, 34 people, and a tin can once more, 304 people, each marked by two raters and put
  into English (Stevenson 2020).

The marks are in spreads of what the rater gave to that question. How the students' answers are parted was made on those
to the fork, so it does not count. That the Dutch ones are read in their translation was decided on a brick, a fork and
a paperclip, read in earlier rounds. Data only, nothing is committed.
"""

import collections
import csv
import re
import statistics
import sys
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_abroad
import cr_data
from cr_abroad import Answer
from cr_data import SRC
from creative_answers import AS, LEAD, MAKE, lexicon, ratings, singular, thing

from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR
from brain.create import spelled, subject

SEEN = {("students", "fork")}  # it is only there as one of the other objects
DUTCH = {"belt": ("belt",), "book": ("book",), "stick": ("stick",), "can": ("can", "cans")}  # an object's files
SOLID = frozenset(("05", "06", "13", "17", "18", "20", "27"))  # WordNet's files of animals, artifacts, food, objects, persons, plants and substances
Cell = tuple[str, str]  # who was asked, and about which object


@dataclass(frozen=True)
class Given:
    asked: str
    object: str
    person: str
    place: int | None  # the person's first answer for the object is 1; None where nobody knows
    answer: str
    mark: float | None = None  # originality, in spreads of the rater's marks, mean of the raters
    useful: float | None = None  # how useful the raters found it, 0 to 5


def parted(text: str) -> list[str]:
    """What one person wrote down for an object: line after line, which the file joins by slashes, or with commas."""
    lines = [x for line in re.split(r"(?:^|\s+)/\s*|\s*/(?:\s+|$)", text) if (x := line.strip(" /.,-"))]
    return [x for part in lines[0].split(",") if (x := part.strip(" .-"))] if len(lines) == 1 else lines


def students() -> Iterator[Given]:
    for study in (1, 2):
        for n, row in enumerate(cr_data.table(SRC / "students.xlsx", study)):
            for object, text in row.items():
                for place, answer in enumerate(parted(text), 1):
                    yield Given("students", object.lower(), f"{study}.{n}", place, answer)


def scored(asked: str, *files: str) -> Iterator[Given]:
    """A study's answers. Each file holds all of them with the marks of one rater, where a zero says that it is no use. The
    answers were numbered as they came in, and the parts of one that was split once more after a dot: "817", "817.1".

    What belongs together is told by the numbers and not by the rows: in the second file for one brick the column with the
    English text was sorted apart from the rest. So the text is that of the first file. One file for a towel lost the dots.
    Where several answers have one number nobody can tell whose marks are whose, and they get none. A field without a mark for
    use is no mark, and neither is a 9, which stands in two of them where the scale ends at 5."""
    tables, use = [], lambda text: float(text) if text and float(text) <= 5 else None
    for n, name in enumerate(files, 1):
        with open(SRC / name, encoding="utf-8", errors="replace", newline="") as f:
            tables.append([(r, float(r[f"originality_rater0{n}"] or 0), use(r[f"utility_rater0{n}"])) for r in csv.DictReader(f)])
    spreads = []
    for rows in tables:
        marks = collections.defaultdict(list)
        for r, mark, _ in rows:
            if mark:
                marks[r["object"]].append(mark)
        spreads.append({o: (statistics.fmean(v), statistics.stdev(v)) for o, v in marks.items()})
    digits = lambda r: r["response_id"].replace(".", "")
    dotted = {digits(r): r["response_id"] for rows in tables for r, *_ in rows if "." in r["response_id"]}
    given = [{digits(r): (mark, useful) for r, mark, useful in rows} for rows in tables]
    if any(marked.keys() != given[0].keys() for marked in given):
        raise ValueError(f"{files}: not the same answers")
    rows, place, wrote = [r for r, *_ in tables[0]], {}, collections.Counter()
    many = collections.Counter(map(digits, rows))
    for n in sorted(range(len(rows)), key=lambda n: tuple(map(int, dotted.get(digits(rows[n]), rows[n]["response_id"]).split(".")))):
        wrote[who := (rows[n]["respondent_id"], rows[n]["object"])] += 1
        place[n] = wrote[who]
    for n, r in enumerate(rows):
        both = [marked[digits(r)] for marked in given] if many[digits(r)] == 1 else []
        marks = [(mark - s[r["object"]][0]) / s[r["object"]][1] for (mark, _), s in zip(both, spreads) if mark]
        useful = [u for _, u in both if u is not None]
        yield Given(asked, r["object"], r["respondent_id"], place[n], r["translated_response"], statistics.fmean(marks) if marks else None, statistics.fmean(useful) if useful else None)


@lru_cache(maxsize=1)
def given() -> tuple[Given, ...]:
    dutch = [x for files in DUTCH.values() for name in files for x in scored("dutch", f"dutch_{name}_1.csv", f"dutch_{name}_2.csv")]
    return (*students(), *scored("english", "nath.csv"), *dutch)


@lru_cache(maxsize=1)
def doings() -> frozenset[str]:
    """Words like "eating" and "whistling": made of a verb, and by their first meaning in WordNet nothing one can touch."""
    count, _ = lexicon()
    made = lambda w: any((stem, "2") in count for stem in (w[:-3], w[:-3] + "e", w[:-4] if w[-4:-3] == w[-5:-4] else w[:-3]))
    out = set()
    for line in zipfile.ZipFile(cr_data.SRC.parent / "src" / "wordnet.zip").read("wordnet/index.sense").decode().splitlines():
        key, _, number, _ = line.split(" ")
        word, meaning = key.split("%")
        if word.endswith("ing") and len(word) > 5 and meaning[0] == "1" and number == "1" and meaning[2:4] not in SOLID and made(word):
            out.add(word)
    return frozenset(out)


def names(answer: str, object: str, m: Memory) -> tuple[int, ...]:
    """The thing an answer names, read as in all rounds. But who only says what one does names none: "eating" and "popping
    balloons" do not, "eating utensil" does."""
    got = thing(answer, m.ids)
    if not got or got == object or m.ids[got] not in m.things:
        return ()
    words = re.findall("[a-z]+", LEAD.sub("", re.split("[/,;.]", answer.lower())[0].strip(), count=1))
    if words and words[0] in doings() and not AS.search(answer.lower()) and not MAKE.search(answer.lower()):
        if len(words) == 1 or words[1] in GRAMMAR or singular(words[-1]) != words[-1]:
            return ()
    return () if got in doings() else (m.ids[got],)


@lru_cache(maxsize=None)
def called(object: str, m: Memory) -> str:
    """The thing that was asked about, by the word it has in all rounds. Where the memory knows no such thing it goes by the
    word the command finds, so "sandals" by the sandal."""
    i = m.find(object)
    return m.texts[i if i in m.things else spelled(m, object, subject(m, "uses"))]


def fresh(m: Memory) -> dict[Cell, list[Answer]]:
    out = collections.defaultdict(list)
    for x in given():
        out[x.asked, called(x.object, m)].append(Answer(names(x.answer, called(x.object, m), m), x.mark, x.place))
    return dict(out)


def said(m: Memory) -> dict[Cell, list[Answer]]:
    """These, and what people of the same language said of other objects, which had been read."""
    around = {c: a for c, a in (cr_abroad.said(m, False) | cr_abroad.said(m, True)).items() if c[0] in ("dutch", "english")}
    read = [(o, answer, y) for part in (False, True) for o, answer, y in ratings(part)] + [(u.object, u.answer, u.score) for u in cr_data.fifteen(m.find)]
    english = collections.defaultdict(list)
    for o, answer, y in read:
        english["english", o].append(Answer(names(answer, o, m), y, None))
    return around | dict(english) | fresh(m)


def unread(cell: Cell, m: Memory) -> bool:
    asked, object = cell
    return cell not in SEEN and any(asked == a and object == called(o, m) for a, o in {(x.asked, x.object) for x in given()})


def main() -> int:
    from run_creative import memory

    m = memory()
    for (asked, object), answers in sorted(fresh(m).items()):
        named = [a.things[0] for a in answers if a.things]
        print(f"{asked:8} {object:10} {len(answers):5} answers, {len(named):5} name a thing, {len(set(named)):4} different ones, {sum(a.mark is not None for a in answers):5} marked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
