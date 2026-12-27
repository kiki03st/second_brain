"""What two small open language models teach the judge of use, brain/data/creative/rated_more.tsv.

    python bench/creative_teachers.py more 250 --any 80    draws 250 further objects with what the engine would say of them, and 80 with things of all kinds
    python bench/creative_teachers.py mark MODEL.gguf      a model marks what it has not marked yet, what is in the table and what was drawn
    python bench/creative_teachers.py table                writes the table anew from the marks of all models: build the memory again

The judge had learned from two larger language models. Whoever picks the best out of hundreds by a judge picks the mistakes of the
judge, too, and raters who had taught it nothing saw them (the fourteenth round of docs/bench/creativity_criteria.md). So most of
what the small ones are asked is what the thinker itself would say, easy to please or strict, and what simulated people would say.
Nobody had been asked about these objects, and no test has them.

Needs numpy, and `mark` llama-cpp-python. What the models said stays in .cache/creative/test/model.
"""

import argparse
import collections
import dataclasses
import json
import random
import statistics
import sys
import time
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import blind_rating
import cr_data
import creative_model
from build_creative import RATED_MORE
from creative_answers import KEPT
from run_creative import IDEAL, memory

from brain.calc.creative import uses
from brain.calc.creative.people import person
from brain.calc.creative.think import soft
from brain.calc.creative.words import UNSAID

ASKED = "works, the idea last"  # what stands before the idea is the same for all things of an object and is read once
STRICT, FIRST = (0.6, 0.75, 0.8, 0.85, 0.9), 9  # how sure the thinker has to be, and how many ideas it is asked for each time
PEOPLE, EACH = 6, 2  # simulated people, and how many ideas each of them has
ANY, BEST, DRAWN, AROUND = 40, 12, 14, 8  # things of all kinds: how many, of these from the best sixty, as they come to mind, from all that could come to mind
MADE, GROWN = ({6}, 4.2), ({13, 17, 20, 27}, 4.6)  # WordNet's fields of artifacts, and of food, natural things, plants and substances, and how clearly one pictures them
WIDE = 2.0  # the spread of a model's odds once they are on one scale
NOTICE = (
    "# Marks of two small language models, Gemma 4 E4B and Ministral 3 8B, from bench/creative_teachers.py: how sure they are on the mean that the object\n"
    "# would do as the thing, each on a scale of its own on which half of its marks are a yes.\n"
)
Marks = dict[str, dict[str, float]]  # object, thing: how sure a model is, in odds


def folder() -> Path:
    path = cr_data.SRC / "model"
    path.mkdir(parents=True, exist_ok=True)
    return path


def kept(name: str) -> dict:
    path = folder() / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def keep(name: str, what: dict) -> None:
    (folder() / f"{name}.json").write_text(json.dumps(what, ensure_ascii=False), encoding="utf-8")


def in_table() -> dict[str, list[str]]:
    """The objects of the table and the things they were asked about for."""
    lines = (line.partition("\t") for line in RATED_MORE.read_text(encoding="utf-8").splitlines() if not line.startswith("#")) if RATED_MORE.exists() else ()
    return {object: [idea.rpartition(" ")[0] for idea in ideas.split(", ")] for object, _, ideas in lines}


# ---- what they are asked


def objects(n: int, no: Iterable[str]) -> list[str]:
    """Things one can picture that nobody was asked about, seven made by people for each that was not."""
    m, seen = memory(), blind_rating.read_before("") | KEPT | UNSAID | {*no}
    of = lambda fields, clear: sorted(m.texts[t] for t in m.things if m.cat[t] in fields and (m.conc[t] or 0) >= clear and m.noun[t] >= 0.7 and m.texts[t] not in seen)
    rng = random.Random(f"teach {len(seen)}")
    return rng.sample(of(*MADE), n - n // 8) + rng.sample(of(*GROWN), n // 8)


def said(object: str) -> list[str]:
    """What the thinker would say, and what simulated people would."""
    m, out = memory(), []
    o = m.find(object)
    for strict in STRICT:
        out += uses.imagine(m, o, dataclasses.replace(IDEAL, strict=strict), enough=FIRST)
    for n in range(PEOPLE):
        rng = random.Random(f"policy {object} {n}")
        out += uses.imagine(m, o, person(rng), rng=rng, enough=EACH)
    return [t for t in dict.fromkeys(x.thing for x in out) if t not in UNSAID]


def anything(object: str) -> list[str]:
    """Things of all kinds, good ones and bad ones."""
    m, rng, out = memory(), random.Random(f"teach {object}"), []
    o = m.find(object)
    fields = uses.fields(m, o)
    every = sorted({t for field in fields.values() for t in field})

    def take(things: Iterable[int], most: int) -> None:
        fit = [t for t in things if t not in out and m.texts[t] not in UNSAID and not uses.itself(m, o, t)]
        out.extend(dict.fromkeys(fit[:most]))

    best = sorted((t for t in every if uses.works(m, o, t) >= 0.5), key=lambda t: -uses.worth(m, o, t))[:60]
    take(rng.sample(best, len(best)), BEST)
    drawn = []
    for _ in range(ANY * 10):
        if field := fields[rng.choices(list(uses.OFTEN), list(uses.OFTEN.values()))[0]]:
            drawn += rng.choices(list(field), list(field.values()))
    take(drawn, DRAWN)
    take(rng.sample(every, len(every)), AROUND)
    take(rng.sample(sorted(m.things), ANY * 5), ANY - len(out))
    return [m.texts[t] for t in out]


def more(n: int, any: int) -> None:
    waiting = kept("teach")
    new = objects(n + any, {*in_table(), *waiting})
    with ProcessPoolExecutor(4) as pool:
        waiting |= dict(zip(new[any:], pool.map(said, new[any:], chunksize=4))) | dict(zip(new[:any], pool.map(anything, new[:any], chunksize=4)))
    keep("teach", waiting)
    print(f"{len(waiting)} objects with {sum(map(len, waiting.values()))} things wait to be marked")


def mark(path: Path) -> None:
    name, asked = f"teach {path.stem}", in_table() | kept("teach")
    marks: Marks = kept(name)
    left = [object for object, things in asked.items() if marks.get(object, {}).keys() < {*things}]
    model, began, done = creative_model.Model(path) if left else None, time.time(), 0
    for some in (left[k : k + 40] for k in range(0, len(left), 40)):
        pairs = [(object, thing) for object in some for thing in asked[object]]
        for (object, thing), expects in zip(pairs, model.marks(ASKED, pairs)):
            marks.setdefault(object, {})[thing] = round(creative_model.odds(expects), 3)
        keep(name, marks)
        done += len(pairs)
        print(f"{len(marks)} of {len(asked)} objects, {(time.time() - began) / done:.3f} s a pair", flush=True)


# ---- what comes of it


def together(marks: list[Marks]) -> Marks:
    """How sure the models are on the mean, 0 to 1, of what all of them were asked. One of them may say yes to a third of it and
    another to half, so each is put on a scale of its own first."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for theirs in marks:
        every = [y for things in theirs.values() for y in things.values()]
        middle, wide = statistics.median(every), statistics.pstdev(every)
        for object, things in theirs.items():
            for thing, y in things.items():
                out[object][thing].append(soft(WIDE * (y - middle) / wide))
    means = {object: {thing: statistics.fmean(y) for thing, y in things.items() if len(y) == len(marks)} for object, things in out.items()}
    return {object: things for object, things in means.items() if things}


def table() -> None:
    marks = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder().glob("teach *.json"))]
    got = together(marks)
    RATED_MORE.write_text(NOTICE + "".join(f"{o}\t{', '.join(f'{t} {y:.2f}' for t, y in sorted(got[o].items()))}\n" for o in sorted(got)), encoding="utf-8")
    print(f"{RATED_MORE.name}: {len(marks)} models, {len(got)} objects, {sum(map(len, got.values()))} things")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    draw = steps.add_parser("more")
    draw.add_argument("n", type=int, help="how many objects with what the engine would say")
    draw.add_argument("--any", type=int, default=0, help="how many with things of all kinds")
    steps.add_parser("mark").add_argument("model", type=Path)
    steps.add_parser("table")
    args = parser.parse_args()
    if args.step == "more":
        more(args.n, args.any)
    elif args.step == "mark":
        mark(args.model)
    else:
        table()
    return 0


if __name__ == "__main__":
    sys.exit(main())
