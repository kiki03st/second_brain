"""What people turn objects into and liken things to: the answers of the eighth round. Nobody had read them.

    python bench/cr_unread.py    counts them, those that name a thing, and the lists whose order is known

* English, three studies: 109 people and a tire, a button, a key, a pencil and a shoe (SocialMuse, in the files of Bangash 2025);
  241 people and a brick, a bucket, a knife, a pencil and a sock (simulacrea); 279 people and a book, a fork and a tin can (in the
  files of a thesis on language models, by their name and objects the answers of Stevenson 2022).
* Dutch, put into English: three studies of Stevenson 2020 and a brick, a fork, a paperclip and a towel, each answer marked by
  two raters.
* Likenesses: 236 people who finish ten sentences like "The strong wind is" (simulacrea), and sentences like "The house is as cold
  as a cave" that people wrote in Hindi, Indonesian, Javanese, Kannada, Sundanese, Swahili and Yoruba (Kabra 2023), in English.

These people are new, the objects are not: what others say of them had been read, and of the ten sentences, too. So this tells
whether the engine matches people and not only those it was made after. Neither what works nor what is original was learned
from marks for these fourteen objects (`creative_answers.KEPT`), nor what makes sense from marks for the ten qualities.

In which order somebody wrote is told by the numbers of the answers. SocialMuse is left out there, because its people may have
seen what others wrote. Of some studies the answers had been read, but not in which order they came: `ORDER_ONLY` and those
of `cr_fresh` beside the students. Data only, nothing is committed.
"""

import collections
import csv
import sys
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_figures
import cr_fresh
from cr_abroad import Answer
from cr_data import SRC
from cr_fresh import Cell, Given, called, names, scored
from creative_like import Start, vehicle

from brain.calc.creative.memory import Memory

MUSE = ("button", "key", "pencil", "shoe", "tire")
DUTCH = {"bp2016": ("brick", "fork", "paperclip", "towel"), "bp2017": ("brick", "fork", "paperclip", "towel"), "tz2019": ("brick", "paperclip")}
ORDER_ONLY = {"tz2016": ("brick", "fork", "paperclip", "towel"), "tz2017": ("brick", "paperclip")}
TONGUES = ("hi", "id", "jv", "kn", "su", "sw", "yo")
Line = list[tuple[int, int | None, float | None]]  # the place in somebody's list, the thing the answer names, its mark where people gave one


def table(name: str) -> list[dict[str, str]]:
    with open(SRC / name, encoding="utf-8-sig", errors="replace", newline="") as f:
        return list(csv.DictReader(f))


def in_turn(study: str, name: str, person: str, object: str, answer: str, id: str) -> Iterator[Given]:
    """The rows of a file, numbered as each person wrote them down for an object."""
    wrote = collections.Counter()
    for r in sorted(table(name), key=lambda r: int(r[id])):
        wrote[who := (r[person], r[object].lower())] += 1
        yield Given("english", who[1], f"{study} {who[0]}", wrote[who], r[answer])


@lru_cache(maxsize=1)
def given() -> tuple[Given, ...]:
    muse = [Given("english", object, f"muse {r['for_user_id']}", None, r["idea_content"]) for object in MUSE for r in table(f"muse_{object}.csv")]
    uses = in_turn("prolific", "prolific_uses.csv", "participant_id", "item_unified", "response", "id")
    known = in_turn("benchmark", "benchmark_uses.csv", "participantnr", "item_clean", "response", "AUT-response_id")
    dutch = [x for study, objects in DUTCH.items() for o in objects for x in scored("dutch", f"dutch_{study}_{o}_1.csv", f"dutch_{study}_{o}_2.csv")]
    return (*muse, *uses, *known, *dutch)


def fresh(m: Memory) -> dict[Cell, list[Answer]]:
    """By language and object, whatever the study."""
    out = collections.defaultdict(list)
    for x in given():
        out[x.asked, called(x.object, m)].append(Answer(names(x.answer, called(x.object, m), m), x.mark, x.place))
    return dict(out)


def said(m: Memory) -> dict[Cell, list[Answer]]:
    """These, and what people of the same language said of other objects, which had been read. A tin can is no other object
    than a can."""
    new = fresh(m)
    same = {(asked, object.split()[-1]) for asked, object in new if " " in object}
    return {cell: answers for cell, answers in cr_fresh.said(m).items() if cell not in same} | new


def unread(cell: Cell, m: Memory) -> bool:
    asked, object = cell
    return any(asked == a and object == called(o, m) for a, o in {(x.asked, x.object) for x in given()})


def lists(m: Memory) -> dict[tuple[str, str], Line]:
    """By object and person, where it is known in which order somebody wrote and nobody had looked at it."""
    more = [x for study, objects in ORDER_ONLY.items() for o in objects for x in scored("dutch", f"dutch_{study}_{o}_1.csv")]
    out = collections.defaultdict(list)
    for x in (*given(), *more, *(x for x in cr_fresh.given() if x.asked != "students")):
        if x.place:
            object = called(x.object, m)
            out[object, f"{x.asked} {x.person}"].append((x.place, next(iter(names(x.answer, object, m)), None), x.mark))
    return {who: sorted(line, key=lambda a: a[0]) for who, line in sorted(out.items())}


def likened(m: Memory) -> dict[Start, list[tuple[tuple[int, ...], str]]]:
    """By quality and topic what people finished the sentence with, and the thing it names."""
    out = collections.defaultdict(list)
    for r in table("prolific_likes.csv"):
        _, quality, topic, _ = r["Prompt"].lower().split()
        thing = vehicle(m, r["Response"], quality, topic)
        out[quality, topic].append(((thing,) if thing else (), r["Response"]))
    return dict(sorted(out.items()))


def figures(m: Memory) -> list[cr_figures.Likeness]:
    return [x for tongue in TONGUES for x in cr_figures.told(m, cr_figures.rows(tongue))]


def main() -> int:
    from run_creative import memory

    m = memory()
    for (asked, object), answers in sorted(fresh(m).items()):
        named = [a.things[0] for a in answers if a.things]
        print(f"{asked:8} {object:10} {len(answers):5} answers, {len(named):5} name a thing, {len(set(named)):4} different ones, {sum(a.mark is not None for a in answers):5} marked")
    count = collections.Counter(object for (object, _), line in lists(m).items())
    print("lists whose order is known:", ", ".join(f"{object} {n}" for object, n in count.items()))
    for (quality, topic), answers in likened(m).items():
        print(f"The {quality} {topic} is: {len(answers)} answers, {sum(bool(things) for things, _ in answers)} name a thing")
    found = figures(m)
    print(f"likenesses of sentences like \"as cold as\": {len(found)}, {sum(x.so for x in found)} of something that is so, {len({(x.quality, x.topic) for x in found if x.so and x.topic})} beginnings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
