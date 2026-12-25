"""Likenesses people wrote for Fig-QA (Liu 2022): "The train is as slow as a snail", and which of two endings follows from it,
"it is slow" or "it is fast". Both endings also stand with a second likeness, "as slow as a rocket", from which the other follows.

To learn from, four of five pairs of the largest file. The fifth, and the pairs of `dev`, are to confirm on. The sha256 of the
two endings says which pair is which. Read as data only, nothing of it is committed.
"""

import csv
import hashlib
import re
from dataclasses import dataclass

from cr_data import SRC
from creative_like import OPENS, vehicle

from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR

IS = "is|was|are|were|'s|had been|has been|have been|feels|felt|seems|seemed|looks|looked|smells|smelled|tastes|tasted|sounds|sounded|became|got|will be|can be|would be"
FORM = re.compile(rf"(.*?) (?:{IS}) (?:about |almost |just |nearly |only )?as (\w+) as (.+)")
INSIDE = frozenset("of in on with that which who from at for".split())  # the name of the topic ends before these
NOT = re.compile(r"\b(not|no|never|isn't|wasn't|aren't|weren't|doesn't|didn't|don't|isnt|wasnt|barely|hardly|lacks|lacked|un|cannot|can't|couldn't|nothing|less|little)\b")
UNSAID = re.compile("un|in|im|dis")


@dataclass(frozen=True)
class Likeness:
    pair: str  # its two endings
    topic: int | None
    quality: int
    thing: int  # what it is likened to
    so: bool  # the thing has the quality


def plain(text: str) -> str:
    return " ".join(re.sub("[^a-z' ]", " ", text.lower().replace("’", "'")).split())


def says(ending: str, quality: str) -> int:
    """1 when the ending says that it is so, -1 when it says that it is not, 0 when its words do not tell."""
    words, stem = plain(ending).split(), quality[: max(4, len(quality) - 2)] if len(quality) > 4 else quality
    at = next((i for i, w in enumerate(words) if w == quality or w.startswith(stem) and len(w) <= len(quality) + 3), None)
    if at is not None:
        return -1 if NOT.search(" ".join(words[:at])) else 1
    return -1 if any(w.endswith(quality) and UNSAID.fullmatch(w.removesuffix(quality)) for w in words) else 0


def topic(m: Memory, subject: str) -> int | None:
    head = []
    for word in subject.replace("'s", " 's").split():
        if word in INSIDE:
            break
        head += [word] * (word not in OPENS)
    for n in (2, 1):
        if len(head) >= n and (i := m.find(" ".join(head[-n:]))) and (n == 1 or " " in m.texts[i]) and m.noun[i] >= 0.4 and m.texts[i] not in GRAMMAR:
            return i
    return None


def taken(m: Memory, row: dict[str, str]) -> Likeness | None:
    """The likeness of one row, where its words tell which quality is meant, what is likened, and which ending says that it is so."""
    if not (found := FORM.fullmatch(plain(row["startphrase"].strip().rstrip(".")))) or not (quality := m.find(found[2])):
        return None
    about, first, second = topic(m, found[1]), *(says(row[k], m.texts[quality]) for k in ("ending1", "ending2"))
    thing = vehicle(m, f"as {found[2]} as {found[3]}", m.texts[quality], m.texts.get(about, ""))
    if not thing or first == second:
        return None
    return Likeness(f"{row['ending1']}|{row['ending2']}", about, quality, thing, (int(row["labels"]) == 0) == (first > second))


def rows(name: str) -> list[dict[str, str]]:
    with open(SRC / f"figqa_{name}.csv", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def likenesses(m: Memory, confirm: bool) -> list[Likeness]:
    kept = lambda x: (int(hashlib.sha256(x.pair.encode()).hexdigest(), 16) % 5 == 0) == confirm
    out = [x for row in rows("train_xl") if (x := taken(m, row)) and kept(x)]
    return out + [x for row in rows("dev") if (x := taken(m, row))] if confirm else out
