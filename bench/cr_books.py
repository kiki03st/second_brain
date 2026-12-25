"""Likenesses people wrote one by one, those of the ninth round: "her hand was as cold as a stone".

    python bench/cr_books.py fetch    read the books once and keep the sentences (needs pyarrow; 7 GB come in, one of them stays at a time)
    python bench/cr_books.py          count the likenesses

* Books: every "is as so as" in the 28,752 books of PG-19, all printed before 1919 (Rae 2019). A book belongs to the choosing or to
  the confirming half by the sha256 of its title. The rules below were made on the choosing half.
* Exams and newer texts: the two tables of He 2022, one out of English exercises, one out of a corpus. In each row a sentence, what is
  likened, what it is likened to, and which of four qualities is meant.

To confirm on, a beginning ("cold hand") that anybody had read is left out: those of the choosing half, those of the older
collection of similes in books that the seventh round read (SPGC, in the same place as the exams), and all of Fig-QA in eight
languages. Data only, nothing is committed.
"""

import collections
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_figures
from cr_data import SRC
from cr_figures import Likeness
from cr_unread import TONGUES
from creative_like import vehicle

from brain.calc.creative import liken, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR

PG19 = "https://huggingface.co/{}datasets/emozilla/pg19/{}/d2f3c93e25bc848bd62bec2aa27a6bec14f4faf4/"
BOOKS = SRC / "books.tsv"  # book, the words before, the quality, the words after
QUIZZES = ("similes_exams.csv", "similes_corpus.csv")

# ---- a sentence: "her hand was as cold as a stone in the snow"

IS = frozenset("is was are were be been being feels felt seems seemed looks looked smells smelled tastes tasted sounds sounded became grew got lay stood remained".split())
STILL = frozenset("about almost just nearly only quite now always still ever fully".split())  # may stand between the verb and "as"
FORM = re.compile(r" as ([a-z]+) as ([a-z]+\b[^.;:!?\"\u201c\u201d()\[\]]{0,70})")
END = re.compile(r"[.;:!?\"\u201c\u201d()\[\]]")

# ---- what is likened to what

THE = frozenset("the a an my your his her its our their this that these those every each no".split())
OF = frozenset("of in on with from at by to about under over into upon through between among against near like than or nor".split())
AND = frozenset("and but for so then when while where as though although if because since till until that which yet therefore indeed perhaps now here there".split())
HERS = frozenset("mine yours hers theirs ours".split())
AMOUNTS = frozenset("well soon far much many little few".split())  # "as well as" is no likeness
WORD = re.compile("[a-z]+")
BACK = 3  # words that may stand between "the" and the noun


def sentences(text: str) -> Iterator[tuple[str, str, str]]:
    """What stands before the first "as", the quality, and what stands after the second."""
    text = re.sub(r"\s+", " ", text)
    for found in FORM.finditer(text):
        before = END.split(text[max(0, found.start() - 110) : found.start()])[-1].split()
        verb = before[-2:-1] if before and before[-1].lower() in STILL and len(before) > 1 else before[-1:]
        if verb and verb[0].lower() in IS:
            yield " ".join(before), found[1], found[2]


def shard(name: str) -> str:
    import pyarrow.parquet

    out = []
    with tempfile.TemporaryDirectory(dir=SRC) as folder:
        path = os.path.join(folder, "books.parquet")
        urllib.request.urlretrieve(PG19.format("", "resolve") + name, path)
        for batch in pyarrow.parquet.ParquetFile(path).iter_batches(batch_size=16):
            for row in batch.to_pylist():
                book = hashlib.sha256(row["short_book_title"].encode()).hexdigest()[:10]
                out += ["\t".join((book, *words)) + "\n" for words in sentences(row["text"])]
    return "".join(out)


def fetch() -> None:
    names = sorted(x["path"] for x in json.load(urllib.request.urlopen(PG19.format("api/", "tree") + "data")))
    with ProcessPoolExecutor(3) as pool:
        BOOKS.write_text("".join(pool.map(shard, names)), encoding="utf-8")
    print(BOOKS, hashlib.sha256(BOOKS.read_bytes()).hexdigest())


def about(m: Memory, before: str) -> int | None:
    """The noun right before the verb, where the clause is about it: "the old man was", "when night was", but not "the colour of
    the sky was"."""
    words = before.lower().replace("\u2019", "'").split()
    words = words[: -2 if words[-1] in STILL else -1]
    if not words or not WORD.fullmatch(words[-1]) or not (noun := m.find(words[-1])) or m.noun[noun] < 0.4 or m.texts[noun] in GRAMMAR:
        return None
    k = len(words) - 2
    while k >= 0 and len(words) - 2 - k < BACK and WORD.fullmatch(words[k]) and words[k] not in THE | OF | AND:
        k -= 1
    if k >= 0 and words[k] in THE:
        return None if k and words[k - 1] in OF else noun
    return noun if k < 0 or words[k] in AND or words[k].endswith(",") else None


def is_name(text: str, m: Memory, thing: int) -> bool:
    return next((w[0].isupper() for w in re.findall("[A-Za-z]+", text) if m.find(w.lower()) == thing), False)


def books(m: Memory, confirm: bool, why: collections.Counter | None = None) -> list[Likeness]:
    """Every likeness of one half, a sentence that is printed twice counted once. `why` gets what the others lack."""
    why, can, seen, out = collections.Counter() if why is None else why, set(liken.nameable(m)), set(), []
    for line in BOOKS.read_text(encoding="utf-8").splitlines():
        book, before, quality, after = line.split("\t")
        if (int(book, 16) % 2 == 0) != confirm or (once := (before[-40:], quality, after[:30])) in seen:
            continue
        seen.add(once)
        so = m.find(quality)
        if not so or m.texts[so] in GRAMMAR or quality in AMOUNTS:
            why["no quality"] += 1
        elif not (topic := about(m, before)):
            why["no topic"] += 1
        elif (thing := vehicle(m, f"as {quality} as {after}", m.texts[so], m.texts[topic])) not in can:
            why["no thing"] += 1
        elif is_name(after, m, thing) or [w for w in before.split() if w.lower().strip(",") not in STILL][-2][0].isupper():
            why["a name"] += 1
        elif after.split()[0].lower() in HERS or uses.itself(m, topic, thing):
            why["the same"] += 1
        else:
            why["a likeness"] += 1
            out.append(Likeness(book, topic, so, thing, True))
    return out


def quizzes(m: Memory) -> list[Likeness]:
    can, out = set(liken.nameable(m)), []
    for name in QUIZZES:
        with open(SRC / name, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                right, thing = row["ans_idx"].strip(), row["vehicle"].strip().lower()
                so = m.find(row[f"option{int(float(right))}"].strip().lower()) if right else None
                topic = cr_figures.topic(m, row["topic"].strip().lower())
                like = m.find(thing) or (m.find(thing.split()[-1]) if thing else None)
                if so and topic and like in can and not uses.itself(m, topic, like):
                    out.append(Likeness(name, topic, so, like, True))
    return out


@lru_cache(maxsize=1)
def read(m: Memory) -> frozenset[tuple[int, int]]:
    """Quality and topic of all likenesses that had been read."""
    figures = [x for name in ("train_xl", "dev", *TONGUES) for x in cr_figures.told(m, cr_figures.rows(name))]
    older = [line.split("\t") for line in (SRC / "similes_books.tsv").read_text(encoding="utf-8").splitlines()]
    return frozenset((x.quality, x.topic) for x in (*books(m, False), *figures)) | {(m.find(r[2]), m.find(r[1])) for r in older if len(r) == 4}


def unread(m: Memory) -> list[Likeness]:
    return [x for x in (*books(m, True), *quizzes(m)) if (x.quality, x.topic) not in read(m)]


def agree(likenesses: list[Likeness]) -> dict[str, float]:
    """How often two books that call something so liken it to the same thing: when both speak of the same topic, and when they
    speak of two."""
    by, pairs = collections.defaultdict(list), {True: [0, 0], False: [0, 0]}  # the same topic? the same thing, all pairs
    for x in likenesses:
        if x.pair not in QUIZZES:
            by[x.quality].append(x)
    for theirs in by.values():
        for i, x in enumerate(theirs):
            for y in theirs[i + 1:]:
                if x.pair != y.pair:
                    of = pairs[x.topic == y.topic]
                    of[0] += x.thing == y.thing
                    of[1] += 1
    return {name: same / max(1, every) for name, (same, every) in zip(("the same topic", "another topic"), (pairs[True], pairs[False]))}


def main() -> int:
    if sys.argv[1:] == ["fetch"]:
        fetch()
        return 0
    from run_creative import memory

    m, count = memory(), lambda found: f"{len(found)} likenesses, {len({(x.quality, x.topic) for x in found})} beginnings, {len({x.quality for x in found})} qualities, {len({x.topic for x in found})} topics"
    for confirm in (False, True):
        why = collections.Counter()
        print(f"books, the {'confirming' if confirm else 'choosing'} half: {count(books(m, confirm, why))}; {dict(why)}")
    print("exams and newer texts:", count(quizzes(m)))
    print("nobody had read:", count(new := unread(m)), "; of books", sum(x.pair not in QUIZZES for x in new))
    return 0


if __name__ == "__main__":
    sys.exit(main())
