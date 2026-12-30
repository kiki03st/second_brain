"""What people answered in other tests of creativity than those of the first fifteen rounds, with how original others found it.

    python bench/cr_kinds.py          the kinds, their questions, and which part each belongs to: how many answers there are

They come out of the same collection as the uses in ten languages (`cr_abroad`), MuCE, whose release says that the terms of its
sources go on applying. So nothing of it is in this repository, neither an answer nor a mark. The questions of every kind were
parted by chance before any answer to any of them was read (those of the last four German kinds later, before the seventeenth round): by those of the one part the engine was built (`confirm` False), those
of the other were read once.
"""

import argparse
import collections
import gzip
import json
import random
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data

KINDS = {  # by our name what the collection calls it, the language, and the part of its questions that is built by
    "things that are so": ("Instances of Common Concepts", "english", 0.4),
    "first thoughts": ("Associations", "english", 0.4),
    "what if": ("Consequences", "english", 0.4),
    "questions": ("Question Asking", "english", 0.4),
    "how it goes on": ("Sentence Completion", "english", 0.4),
    "designs": ("Design Solutions", "english", 0.4),
    "why": ("Hypothesis Generation", "english", 0.4),
    "what to find out": ("Research Questions", "english", 0.4),
    "how to test it": ("Experiment Design", "english", 0.4),
    "what to do": ("Real-Life Creative Problem Solving", "english", 0.4),
    "stories": ("Stories", "english", 0.4),
    "poems": ("Poems", "english", 0.4),
    "two things for a goal": ("Combining Objects", "german", 0.4),
    "nicknames": ("Invent Nicknames", "german", 0.4),
    "titles of a plot": ("Plot Titles Generation", "german", 0.4),
    "other titles": ("Alternate Titles Generation", "italian", 0.4),
    "words for a feeling": ("Composites", "german", 0.4),
    "another view": ("Situation Redescription", "german", 0.4),
    "feelings": ("Emotions in Everyday Situations", "german", 0.4),
    "moving people": ("Evoking Emotional Responses from People", "german", 0.4),
    "trials": ("Emotional Trials", "german", 0.4),
    "drawings": ("Drawing from Incomplete Shapes", "NoLanguage", 0.4),
    "what if, English": ("Consequences", "English", 0.0),  # these are only read, in the seventeenth round
    "what if, German": ("Consequences", "german", 0.0),
    "what if, Russian": ("Consequences", "russian", 0.0),
    "what to do, German": ("Real-Life Creative Problem Solving", "german", 0.0),
    "what to do, Italian": ("Real-Life Creative Problem Solving", "italian", 0.0),
    "what to do, Russian": ("Real-Life Creative Problem Solving", "russian", 0.0),
}
OF = {kind: kind.partition(",")[0] for kind in KINDS}  # the kind it belongs to, whatever the language
FEWEST = 40  # answers a question has to have
NO_TEXT = ("NA",)  # drawings that nobody knows the beginning of


@dataclass(frozen=True)
class Said:
    question: str
    answer: str  # of a drawing the name of its file
    mark: float  # how original people found it


@lru_cache(maxsize=1)
def rows() -> dict[str, dict[str, list[Said]]]:
    """By kind and question the answers."""
    names = {(task, language): kind for kind, (task, language, _) in KINDS.items()}
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for part in ("train", "validation", "test"):
        with gzip.open(cr_data.SRC / f"muce_{part}.jsonl.gz", "rt", encoding="utf-8") as lines:
            for line in lines:
                row = json.loads(line)
                kind = names.get((row["TasksNamesFull"], row["Language"]))
                if kind and row["Prompt"] not in NO_TEXT and row["facsco_grm_scaled"] is not None:
                    out[kind][row["Prompt"]].append(Said(row["Prompt"], answer(row["messages"]), float(row["facsco_grm_scaled"])))
    return {kind: {q: said for q, said in sorted(theirs.items()) if len(said) >= FEWEST} for kind, theirs in out.items()}


def answer(messages: list[dict]) -> str:
    """What the person wrote, or the file of what was drawn. It comes last, after what the raters were asked."""
    said = messages[-1]["content"]
    return said if isinstance(said, str) else said[0].get("path") or said[0]["text"]


def questions(kind: str, confirm: bool) -> list[str]:
    """The questions of the part."""
    every = sorted(rows()[kind])
    built = set(random.Random(f"sixteenth {kind}").sample(every, max(1, round(KINDS[kind][2] * len(every))) if KINDS[kind][2] else 0))
    return [q for q in every if (q not in built) == confirm]


def said(kind: str, confirm: bool) -> Iterator[Said]:
    for question in questions(kind, confirm):
        yield from rows()[kind][question]


@lru_cache(maxsize=1)
def wordings() -> dict[str, dict[str, str | None]]:
    """By kind and a piece of the question how it is put here: in English, by hand; "" where it stands so already, None where it is left out."""
    path = cr_data.SRC / "english" / "questions.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def asked(kind: str, question: str) -> str | None:
    """The question in English, or None where it is not asked."""
    put = next((english for piece, english in wordings().get(kind, {}).items() if piece in question), "")
    return question if put == "" else put


@lru_cache(maxsize=1)
def translated() -> dict[str, str]:
    path = cr_data.SRC / "english" / "answers.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def in_english(kind: str, answer: str) -> str | None:
    """What the person wrote, in English: as `cr_english` had it translated, or None where that has not been done yet."""
    return answer if KINDS[kind][1].lower() == "english" else translated().get(f"{KINDS[kind][1]} {answer}")


def main() -> int:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    for kind in KINDS:
        for confirm in (False, True):
            print(f"{kind}, {'read once' if confirm else 'built by'}:")
            for q in questions(kind, confirm):
                print(f"    {len(rows()[kind][q]):5d}  {q[:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
