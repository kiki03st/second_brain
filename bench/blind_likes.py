"""The blind rating of likenesses: do they make sense, and are they as original as people's? B2 of the sixth round.

    python bench/blind_likes.py make choosing     writes list.tsv, anchors.tsv and key.json
    python bench/blind_likes.py read choosing     reads rater1.tsv and rater2.tsv, writes runs/creative/
    python bench/blind_likes.py make drawn        the second list, once the first one is marked
    python bench/blind_likes.py marks             both lists as marks to learn from, runs/creative/marks_likes.json
    python bench/blind_likes.py make confirm      on the confirming half and the three English beginnings nobody had read

For every beginning ("The slow train is...") the list mixes, in random order and without saying which is which, the engine's
first ideas, short answers of people that name a thing, and these things alone, worded like the engine's. On the choosing
half the engine speaks in several ways: how sure it must be that a thing goes with the quality, and what it goes by.
The second list is there to learn from what the engine never says. To confirm, simulated people speak next to the engine.
"""

import argparse
import collections
import json
import math
import random
import statistics
import sys
from dataclasses import replace
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import numpy as np
from blind_rating import FEW, by_source, folder, marked, readable, spread_out
from blind_rating import write as write_down
from creative_fair import ENGLISH, likened
from creative_like import SHORT, Start, asked, metaphors, said
from creative_settings import logistic
from run_creative import OUT, memory, rounded

from brain.calc.creative import liken, uses
from brain.calc.creative.people import person
from brain.calc.creative.think import Task, soft, think
from brain.create import IDEAL

mean = statistics.fmean
FIRST = 6  # ideas of every way to speak
PEOPLE = 6  # answers of people per beginning
WORDED = {"": 324, "a": 260, "like": 181, "as": 25}  # how often people put this before the thing, of the choosing half
MANY = frozenset("shoes jeans ruins".split())  # what "are"
MASS = frozenset(  # said without "a"
    "blood brine butter charcoal cheddar cheese chocolate chrome cream dew dirt drool dusk evidence filth fudge garlic gas gloss gold heat ink ivory jelly laundry light mahogany "
    "marble marrow meat medicine metal mildew moisture molasses money perfume peroxide plastic polyester popcorn rain saline saliva sandpaper satin shampoo silk skin soap space speed "
    "steel string suede sweat tape toffee toothpaste traffic varnish vinegar vodka water wine winter freezing running dripping detergent snow ice sugar salt mud glue honey tar milk "
    "grass sand cotton wool velvet coal garbage trash wood paper iron lightning thunder sunshine sunlight air fire smoke steam dust rust mold bacon rice bread beer coffee tea poison "
    "furniture music art jewelry death hell heaven love war work poverty hunger pain sleep darkness daylight cement concrete leather fur ham jam syrup".split()
)
WAYS = {  # how sure it must be, what it goes by
    "far": (0.7, lambda fits, far: far), "far, surer": (0.9, lambda fits, far: far),
    "fits and far": (0.7, lambda fits, far: fits * far), "fits": (0.7, lambda fits, far: fits),
}


def ideas(start: Start, way: str, n: int = FIRST) -> list[str]:
    m, (quality, topic) = memory(), asked(start)
    strict, goes = WAYS[way]
    fits, far = lambda t: liken.works(m, quality, t), lambda t: liken.far(m, topic, t)
    task = Task(liken.fields(m, quality, topic), lambda t: goes(fits(t), far(t)), lambda a, b: uses.like(m, a, b), lambda t: m.out("assoc", t), fits)
    return [m.texts[f.word] for f in think(task, replace(IDEAL["like"], strict=strict), math.inf, None, n) if f.said]


def worded(thing: str, quality: str, rng: random.Random) -> str:
    last = thing.split()[-1]
    name = thing if last in MASS or (last.endswith("s") and not last.endswith(("ss", "us"))) else ("an " if thing[0] in "aeiou" else "a ") + thing
    lead = rng.choices(list(WORDED), list(WORDED.values()))[0]
    return {"": thing, "a": name, "like": f"like {name}", "as": f"as {quality} as {name}"}[lead]


def opening(start: Start) -> str:
    return f"The {start[0]} {start[1]} {'are' if start[1] in MANY else 'is'}..."


def answered(part: str) -> dict[Start, list[tuple[int | None, str, float]]]:
    """By beginning the thing an answer names, the answer and its mark."""
    if part != "confirm":
        return {s: said(False)[s] for s in metaphors(False)}
    others = {s: [(things[0] if things else None, text, mark) for things, text, mark in likened(True)[s]] for s in (tuple(e.split()) for e in ENGLISH)}
    return {s: said(True)[s] for s in metaphors(True)} | others


def speakers(part: str, start: Start) -> dict[str, list[str]]:
    """What the engine says, by way of speaking or, to confirm, by who speaks."""
    if part != "confirm":
        return {way: ideas(start, way) for way in WAYS}
    m, mind = memory(), random.Random(f"blind {start}")
    return {
        "engine": [x.thing for x in liken.imagine(m, *asked(start), IDEAL["like"], enough=FIRST)],
        "simulated people": [x.thing for _ in range(FEW) for x in liken.imagine(m, *asked(start), person(mind), rng=mind, enough=1)],
    }


def write(part: str, items: dict[tuple[str, str], dict], anchors: list[tuple[str, str, float]], rng: random.Random) -> None:
    write_down(f"likes {part}", items, "".join(f"{o}\t{a}\t{s / 10:.1f}\n" for o, a, s in sorted(anchors, key=lambda x: x[2])), rng)


def make(part: str) -> None:
    m, rng = memory(), random.Random(f"blind likes {part}")
    items: dict[tuple[str, str], dict] = {}
    left = []
    for start, told in answered(part).items():
        text = opening(start)
        for way, things in speakers(part, start).items():
            for place, thing in enumerate(things):
                if not any(o == text and k.get("thing") == thing for (o, _), k in items.items()):
                    items[text, worded(thing, start[0], rng)] = {"thing": thing, "from": [], "sure": liken.works(m, asked(start)[0], m.ids[thing])}
                next(k for (o, _), k in items.items() if o == text and k.get("thing") == thing)["from"].append([way, place])
        answers = [(" ".join(a.split()), mark, t) for t, a, mark in told if t and len(a.split()) <= SHORT and readable(a)]
        chosen = spread_out([(a, mark) for a, mark, _ in answers], PEOPLE, rng)
        things = {a: m.texts[t] for a, _, t in answers}
        for answer, mark in dict.fromkeys(chosen):
            items.setdefault((text, answer), {}).setdefault("people", mark)
            named = next((k for (o, _), k in items.items() if o == text and k.get("thing") == things[answer]), None)
            if named is None:
                named = items[text, worded(things[answer], start[0], rng)] = {"thing": things[answer], "from": []} | items.get((text, worded(things[answer], start[0], rng)), {})
            named.setdefault("from", []).append(["people's things", 0])
        left += [(text, a, mark) for a, mark, _ in answers if (text, a) not in items]
    anchors = []
    for level in (1, 2, 3, 4, 5):
        anchors += sorted(left, key=lambda x: (abs(x[2] / 10 - level), rng.random()))[:3]
    write(part, items, anchors, rng)


def drawn_from(fields: dict[str, dict[int, float]], quality: int, rng: random.Random) -> list[int]:
    """Things out of all that comes to mind: five that neither people nor books tie to the quality, five that one of them does, four that both do."""
    m, kinds = memory(), collections.defaultdict(list)
    for t in sorted({t for way in fields.values() for t in way}):
        kinds[(m.into("prop", quality).get(t, 0) > 0) + (m.out("as", quality).get(t, 0) > 0)].append(t)
    return [t for ties, n in ((0, 5), (1, 5), (2, 4)) for t in rng.sample(kinds[ties], min(n, len(kinds[ties])))]


def make_drawn() -> None:
    """Things drawn from all that comes to mind, the first ideas of a judge learned from the first list, and two answers of people."""
    m, rng = memory(), random.Random("likes second list")
    starts = {opening(s): s for s in metaphors(False)}
    key, raters = marked("likes choosing")

    def clues(quality: int, t: int) -> list[float]:
        c = liken.clues(m, quality, t)
        return [c["known"], c["books"], near := m.near(quality, t), near**2, m.conc[t] or 3.0]

    rated = {(k["object"], k["thing"]): mean(r[i][0] for r in raters) for i, k in enumerate(key) if "thing" in k}
    x, y = [clues(asked(starts[o])[0], m.ids[t]) for o, t in rated], list(rated.values())
    things = [t for t in liken.nameable(m) if (m.conc[t] or 3) >= 3 and m.freq[t] >= 2.5]
    for start in starts.values():  # hardly any thing at all fits
        x += [clues(asked(start)[0], t) for t in rng.sample(things, 15)]
        y += [0.1] * 15
    *b, first = logistic(np.array(x), np.array(y))
    items: dict[tuple[str, str], dict] = {}
    for text, start in starts.items():
        quality, topic = asked(start)
        fields = liken.fields(m, quality, topic)
        task = Task(fields, lambda t: liken.far(m, topic, t), lambda a, b: uses.like(m, a, b), lambda t: m.out("assoc", t), lambda t: soft(first + float(np.dot(b, clues(quality, t)))))
        said_first = [f.word for f in think(task, replace(IDEAL["like"], strict=0.6), math.inf, None, 8) if f.said]
        for source, found in (("judge", said_first), ("drawn", drawn_from(fields, quality, rng))):
            for thing in (m.texts[t] for t in found):
                if (text, thing) not in rated:
                    items.setdefault((text, thing), {"thing": thing, "text": worded(thing, start[0], rng), "from": []})["from"].append([source, 0])
        answers = [(" ".join(a.split()), mark) for t, a, mark in said(False)[start] if t and len(a.split()) <= SHORT and readable(a)]
        for answer, mark in spread_out(answers, 2, rng):
            items.setdefault((text, answer), {"people": mark})
    anchors = [line.split("\t") for line in (folder("likes choosing") / "anchors.tsv").read_text(encoding="utf-8").splitlines()]
    write("drawn", items, [(o, a, 10 * float(mark)) for o, a, mark in anchors], rng)


def marks() -> list[tuple[str, str, str, float]]:
    """Does it make sense? What the engine came up with in both lists, with its quality, its topic and the mean of its raters.
    What only people named is no lesson: the engine never has to judge it. The second list had one rater."""
    starts, out = {opening(s): s for s in metaphors(False)}, []
    for part in ("likes choosing", "likes drawn"):
        key, raters = marked(part)
        out += [(*starts[k["object"]], k["thing"], mean(r[i][0] for r in raters)) for i, k in enumerate(key) if any(f != "people's things" for f, _ in k.get("from", ()))]
    return sorted(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["make", "read", "marks"])
    parser.add_argument("part", nargs="?", choices=["choosing", "drawn", "confirm"], default="choosing")
    args = parser.parse_args()
    if args.step == "make":
        make_drawn() if args.part == "drawn" else make(args.part)
        return 0
    if args.step == "marks":
        (OUT / "marks_likes.json").write_text("[\n" + ",\n".join(json.dumps(row, ensure_ascii=False) for row in marks()) + "\n]\n", encoding="utf-8")
        return 0
    got = rounded(by_source(f"likes {args.part}", "fits"))
    (OUT / f"rating_likes_{args.part}.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        if k != "marks":
            print(f"{k}: {json.dumps(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
