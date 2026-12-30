"""Of all that people named for an object, does the thinker pick what is good? The seventeenth round of docs/bench/creativity_criteria.md.

    python bench/creative_pick.py draw                             the list for the raters
    python bench/creative_model.py MODEL.gguf --list picks         for each of the raters
    python bench/creative_pick.py read                             once, to runs/creative/picks.json

This was missed twice, on eleven objects by people's marks for use and on nineteen by those of raters. It is asked again of twenty-two
objects that no rater was asked about. What people named for them they said in German or Italian, and the things are read out of these
answers (`cr_abroad`).

Everything that anybody named for an object comes to the thinker's mind, each thing as easily as the others, and it says its best ten. A thing
is worth as much as the raters find that it works, times the share of the answers that name it which people found more original than the mean
answer to the object. Beside the thinker stand all things that were named, and the ten it says when it does not ask whether a thing works, or
whether it is new.
"""

import argparse
import collections
import json
import sys
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import blind_rating
import cr_abroad
from creative_good import interval, mean, works
from creative_useful import ASKS
from run_creative import IDEAL, OUT, memory, rounded

from brain.calc.creative import uses

PART = "picks"
OBJECTS = {  # by the language in which people were asked about them
    "german": ("bed", "bell pepper", "cucumber", "drum", "flute", "hair dryer", "pea", "plastic bag", "saw", "shovel", "table", "tomato", "trumpet", "violin", "wardrobe"),
    "italian": ("axe", "bag", "banana", "bicycle", "glove", "lighter", "vacuum cleaner"),
}
BEST = 10  # so many the thinker picks
EVERY = "all things people named"
Answers = Sequence[tuple[tuple[str, ...], float]]  # the things an answer names, none or one, and people's mark for it


@lru_cache(maxsize=1)
def told() -> dict[str, Answers]:
    """Object -> people's answers. What a foreign word can mean is said in the order of how likely it is, and the first is taken."""
    m, out = memory(), collections.defaultdict(list)
    called = {(language, foreign): name for language, objects in OBJECTS.items() for foreign, name in cr_abroad.objects(language).items() if name in objects}
    for language, foreign, answer, mark in cr_abroad.rows("Alternate Uses of Objects Task"):
        if object := called.get((language, foreign)):
            i = m.find(object)
            some = [t for t in cr_abroad.names(cr_abroad.CODES[language], answer, m)[:1] if not uses.itself(m, i, t)]
            out[object].append((tuple(m.texts[t] for t in some), mark))
    return dict(sorted(out.items()))


def named(answers: Answers) -> dict[str, float]:
    """Every thing that somebody named, and the share of the answers naming it that people found more original than the mean answer."""
    middle, by = mean(mark for _, mark in answers), collections.defaultdict(list)
    for things, mark in answers:
        for t in things:
            by[t].append(mark > middle)
    return {t: mean(above) for t, above in sorted(by.items())}


def draw() -> None:
    lines = blind_rating.Lines(PART)
    for object, answers in told().items():
        lines.name(object, "named", sorted(named(answers)))
    lines.write()
    print(len(lines), "lines about", len(told()), "objects")


def pick(job: tuple[str, tuple[str, ...]]) -> dict[str, list[str]]:
    """What the thinker says when just these come to its mind. Where it leaves something out of account it says as many, whatever they are worth."""
    (object, things), m = job, memory()
    among = tuple(sorted(m.ids[t] for t in things))
    say = lambda cut: [x.thing for x in uses.imagine(m, m.find(object), replace(IDEAL, strict=0.0), enough=BEST, cut=cut, among=among)]
    return {k: say(cut) for k, cut in ASKS.items()}


def measure(where: Mapping[str, Mapping[str, float]], does: Mapping[tuple[str, str], float], picks: Mapping[str, Mapping[str, Sequence[str]]]) -> dict:
    """`where`: object -> thing -> how often it was found original, `does`: whether it works in the eyes of the raters, `picks`: who says what."""
    values = {"good": lambda o, t: does[o, t] * where[o][t], "works": lambda o, t: does[o, t], "is more original than people's mean answer": lambda o, t: where[o][t]}
    lists = {k: {o: picks[o][k] for o in where} for k in ASKS} | {EVERY: {o: list(things) for o, things in where.items()}}
    share = {name: {k: {o: mean(value(o, t) for t in things) for o, things in rows.items()} for k, rows in lists.items()} for name, value in values.items()}
    good, best = share["good"], next(iter(ASKS))
    return {
        "objects, things named": [len(where), sum(map(len, where.values()))],
        **{name: {k: interval(row, mean) for k, row in rows.items()} for name, rows in share.items()},
        "the thinker's picks are good more often than": {k: interval({o: good[best][o] - row[o] for o in row}, mean) for k, row in good.items() if k != best},
        "the best picks there are": interval({o: mean(sorted((values["good"](o, t) for t in things), reverse=True)[:BEST]) for o, things in where.items()}, mean),
        "by object, good": {o: [good[best][o], good[EVERY][o]] for o in where},
    }


def read(by: Sequence[str] = ()) -> dict:
    key, raters = blind_rating.marked(PART, by)
    does = {(k["object"], k["thing"]): works(raters, n) for n, k in enumerate(key)}
    where = {o: {t: new for t, new in named(answers).items() if (o, t) in does} for o, answers in told().items()}
    with ProcessPoolExecutor(4) as pool:
        picks = dict(zip(where, pool.map(pick, [(o, tuple(things)) for o, things in where.items()])))
    got = measure(where, does, picks)
    each = {name: measure(where, {(k["object"], k["thing"]): marks[n][0] for n, k in enumerate(key)}, picks) for name, marks in zip(by or blind_rating.asked(PART), raters)}
    return {"raters": list(each), "between raters": blind_rating.between(raters), **got,
            "by rater, the thinker's picks are good more often than": {name: found["the thinker's picks are good more often than"] for name, found in each.items()}}


def criteria(got: Mapping) -> dict[str, bool]:
    return {"what it picks from people's is good more often than all of it, than without the judge and than without the value":
            all(low > 0 for _, low, _ in got["the thinker's picks are good more often than"].values())}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("draw")
    steps.add_parser("read").add_argument("--by", nargs="+", default=[], metavar="NAME", help="the marks of these raters instead")
    args = parser.parse_args()
    if args.step == "draw":
        draw()
        return 0
    got = rounded(read(args.by))
    got["criteria"] = criteria(got)
    (OUT / "picks.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        print(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
