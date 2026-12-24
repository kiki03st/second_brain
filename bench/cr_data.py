"""The data of people that creative thinking is checked against, each split into a part to choose on and a part to
confirm on. Read as data only, from what `tools/fetch_creative.py --tests` downloads. Nothing of it is committed.
"""

import collections
import csv
import functools
import gzip
import hashlib
import io
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Collection, Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from creative_answers import UNSEEN
from emit import CACHE

from brain.calc.creative.words import GRAMMAR

SRC = CACHE.parent / "creative" / "test"
SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NO_ANSWER = {"", "na", "none", "idk", "i dont know", "dont know"}
FIFTEEN = tuple("barrel basket belt brush bucket candle cardboard fence football hammer marble mirror napkin pen umbrella".split())
ASKED = re.compile(r"alternative use for the object (.+?) is: (.*)\. Only respond with a whole number 10 to 50\.$", re.S)
FOREIGN = frozenset(  # small words of the other languages in the same files, those that English has too left out below
    "der die das und ein eine als zum zur fur von mit den dem auf im ist zu para de el la los las un una como con por del en il di per da "
    "che come le les des du pour une avec dans sur et au op het een van voor om te als bij met aan na do sie się jako w z i oder um".split()
) - GRAMMAR


@dataclass(frozen=True)
class Problem:
    """Three cues and the word that goes with all of them."""

    cues: tuple[str, ...]
    answer: str
    solved: dict[int, float] = field(default_factory=dict)  # seconds: share of people who had it by then
    wrong: tuple[str, ...] = ()  # the wrong answer most people typed, several when they tie; at least two people


@dataclass(frozen=True)
class Use:
    object: str
    person: str
    place: int | None  # the person's first answer for the object is 1; not every study kept it
    answer: str
    score: float  # originality, mean of the raters


def rdata(path: Path) -> dict:
    """The data frames of an .rdata file as columns (R's portable binary format, versions 2 and 3)."""
    data, at, seen = gzip.decompress(path.read_bytes()), 7, []

    def take(form: str, n: int = 1) -> tuple:
        nonlocal at
        out = struct.unpack_from(f">{n}{form}", data, at)
        at += struct.calcsize(f">{n}{form}")
        return out

    def text(n: int) -> str:
        nonlocal at
        at += n
        return data[at - n : at].decode("utf-8", "replace")

    def item():
        flags = take("i")[0]
        kind, attributes, tag = flags & 255, flags & 0x200, flags & 0x400
        if kind == 1:
            seen.append(item())
            return seen[-1]
        if kind == 255:
            return seen[(flags >> 8 or take("i")[0]) - 1]
        if kind == 2:
            out = {}
            while kind == 2:
                extra = item() if attributes else None
                name = item() if tag else extra or len(out)
                out[name] = item()
                flags = take("i")[0]
                kind, attributes, tag = flags & 255, flags & 0x200, flags & 0x400
            return out
        if kind == 9:
            n = take("i")[0]
            return None if n < 0 else text(n)
        if kind == 238:
            _, state, _ = item(), item(), item()
            return state
        if kind in (10, 13, 14):
            n = take("i")[0]
            value = list(take("d" if kind == 14 else "i", n))
        elif kind in (16, 19):
            value = [item() for _ in range(take("i")[0])]
        elif kind in (242, 251, 253, 254):
            return None
        else:
            raise ValueError(f"{path.name}: R type {kind} is not supported")
        names = (item() if attributes else {}).get("names")
        return dict(zip(names, value)) if kind == 19 and names else value

    if data[5:7] != b"X\n":
        raise ValueError(f"{path.name}: not in R's portable format")
    if take("i", 3)[0] == 3:
        text(take("i")[0])
    return item()


def sheet(path: Path, number: int = 1) -> list[dict[int, str]]:
    """The rows of a workbook's sheet, by the numbers of the columns from 1."""
    with zipfile.ZipFile(path) as z:
        texts = "xl/sharedStrings.xml"
        shared = ["".join(t.text or "" for t in s.iter(SHEET + "t")) for s in ET.fromstring(z.read(texts))] if texts in z.namelist() else []
        out = []
        for row in ET.fromstring(z.read(f"xl/worksheets/sheet{number}.xml")).iter(SHEET + "row"):
            cells = {}
            for c in row:
                v = c.find(SHEET + "v")
                text = "".join(t.text or "" for t in c.iter(SHEET + "t")) if c.get("t") == "inlineStr" else None if v is None else shared[int(v.text)] if c.get("t") == "s" else v.text
                if text and text.strip():
                    cells[functools.reduce(lambda n, letter: 26 * n + ord(letter) - 64, re.match("[A-Z]+", c.get("r"))[0], 0)] = text.strip()
            out.append(cells)
        return out


def table(path: Path, number: int = 1) -> list[dict[str, str]]:
    """The rows by the names in the first of them."""
    names, *rows = sheet(path, number)
    return [{name: r.get(k, "") for k, name in names.items()} for r in rows]


def halves(names: Iterator[str]) -> tuple[list[str], list[str]]:
    """Every other name in the order of their sha256: a split nobody chose."""
    order = sorted(set(names), key=lambda n: hashlib.sha256(n.encode()).hexdigest())
    return order[::2], order[1::2]


def typed_wrong() -> dict[str, collections.Counter]:
    out: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    with open(SRC / "problems_typed.csv", encoding="utf-8", errors="replace", newline="") as f:
        for r in csv.DictReader(f):
            for column, value in r.items():
                if m := re.match(r"q_(\d+)_CRAT?_open\d+unscored$", column or ""):
                    out[m[1]][re.sub(r"[^a-z ]", "", (value or "").lower()).strip()] += 1
    return out


def problems(confirm: bool) -> list[Problem]:
    """To confirm on, the 144 of Bowden and Jung-Beeman, with the share of people who solved them. To choose on, the
    others, without those that share two cues with one of the 144."""
    with open(SRC / "problems_144.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        old = [
            (tuple(r[f"cue{i}"].strip().lower() for i in (1, 2, 3)), r["solution"].strip().lower(),
             {s: float(m[1]) / 100 for s in (2, 7, 15, 30) if (m := re.match(r"\s*([\d.]+)\s*$", r[f"{s}sec_pct_solving"] or ""))})
            for r in csv.DictReader(f)
        ]
    table = next(iter(rdata(SRC / "problems.rdata").values()))
    typed, number, new, seen = typed_wrong(), {}, [], set()
    for *cues, stem, item in zip(*(table[k] for k in ("prompt1", "prompt2", "prompt3", "stem", "item num"))):
        cues = tuple(c.strip().lower() for c in cues)
        key = frozenset(cues)
        number[key] = str(int(item))
        if key not in seen and all(len(key & set(c)) < 2 for c, _, _ in old):
            new.append((cues, stem.strip().lower(), {}))
        seen.add(key)
    out = []
    for cues, answer, solved in old if confirm else new:
        said = typed.get(number.get(frozenset(cues)), collections.Counter())
        wrong = {w: n for w, n in said.items() if w not in NO_ANSWER and w != answer and w not in cues and not (len(w) < 3 and answer.startswith(w))}
        most = max(wrong.values(), default=0)
        if not confirm and (n := sum(said.values()) - said[""]):
            solved = {0: said[answer] / n}  # of those who typed something; that study had no clock
        out.append(Problem(cues, answer, solved, tuple(sorted(w for w, n in wrong.items() if n == most)) if most > 1 else ()))
    return out


def uses(confirm: bool) -> list[Use]:
    """Rated uses in the order people gave them. To confirm on, five objects nothing was learned from."""
    folder = "evaluation/gt_byprompt/" if confirm else "evaluation/gt_main2/"
    z = zipfile.ZipFile(SRC / "published.zip")
    name = min(n for n in z.namelist() if n.startswith(folder) and n.endswith(".csv"))
    out = []
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8", errors="replace")):
        if (r["prompt"] in UNSEEN) == confirm:
            place = int(float(r["response_num"])) if r["response_num"] else None
            out.append(Use(r["prompt"], r["participant"], place, r["response"], float(r["target"])))
    return out


def published(name: str) -> list[tuple[float, float]]:
    """(people, a published judge) on the five unseen objects. The judge's file starts with the name."""
    z = zipfile.ZipFile(SRC / "published.zip")
    file = next(n for n in z.namelist() if n.startswith(f"evaluation/gt_byprompt/{name}"))
    rows = csv.DictReader(io.TextIOWrapper(z.open(file), encoding="utf-8", errors="replace"))
    return [(float(r["target"]), float(r["predicted"])) for r in rows if r["predicted"]]


def bowl() -> list[tuple[str, tuple[float, ...]]]:
    """Uses of a bowl from another laboratory, each with the marks of two of three raters: 0 no use at all, 1 common,
    4 very original. To confirm on only."""
    return [
        (r["Responses"], tuple(float(r[k]) for k in ("rater1", "rater2", "rater3") if r[k]))
        for r in table(SRC / "bowl.xlsx") if r["Responses"].strip()
    ]


def fifteen(known: Callable[[str], object]) -> list[Use]:
    """Rated uses of fifteen things nothing was learned from, to confirm on only."""
    return many(FIFTEEN, known)


def many(objects: Collection[str], known: Callable[[str], object]) -> list[Use]:
    """Rated uses out of a set in several languages. English answers: every word is one the memory knows and none a small
    word of another language."""
    out = []
    for part in ("train", "test", "validation"):
        lines = [json.loads(line) for line in (SRC / f"many_{part}.jsonl").read_text(encoding="utf-8").splitlines()]
        for asked, rated in zip(lines[::2], lines[1::2]):
            object, answer = ASKED.search(asked["content"]).groups()
            words = re.findall(r"[a-z']+", answer.lower()) if answer.isascii() else []
            if object.lower() in objects and words and not FOREIGN & set(words) and all(w in GRAMMAR or known(w) for w in words):
                out.append(Use(object.lower(), str(len(out)), None, answer, float(rated["content"]) / 10))
    return out


def ten_words(confirm: bool) -> list[tuple[float, list[str]]]:
    """(published score, the ten words) of people asked for words as different as possible."""
    with open(SRC / "ten_words.tsv", encoding="utf-8", errors="replace", newline="") as f:
        rows = {r["id"]: r for r in csv.DictReader(f, delimiter="\t")}
    return [
        (float(r["dat"]), [r[f"word.{i}"].strip().lower() for i in range(1, 11) if r[f"word.{i}"] not in ("NA", "")])
        for r in (rows[i] for i in halves(rows)[confirm]) if r["dat"] not in ("NA", "")
    ]


def traits(confirm: bool) -> list[tuple[float | None, float | None, float | None]]:
    """(ten words, originality of uses, share of remote associates solved) of the same people."""
    with open(SRC / "ten_words.tsv", encoding="utf-8", errors="replace", newline="") as f:
        rows = {r["id"]: r for r in csv.DictReader(f, delimiter="\t")}
    number = lambda v: None if v in ("NA", "") else float(v)
    return [tuple(number(rows[i][k]) for k in ("dat", "aut.originality", "problems.cra")) for i in halves(rows)[confirm]]


def first_words(confirm: bool) -> list[tuple[str, str, str, str]]:
    """(group, what was asked for, cue, answer) of artists, scientists and others."""
    with open(SRC / "first_words.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = list(csv.DictReader(f))
    cues = set(halves(r["item"] for r in rows)[confirm])
    return [(r["group"], r["condition"], r["item"].lower(), r["response"].strip().lower()) for r in rows if r["item"] in cues]
