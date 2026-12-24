"""The blind rating of likenesses: do they make sense, and are they as original as people's?

    python bench/blind_likes.py make choosing     writes list.tsv, anchors.tsv and key.json
    python bench/blind_likes.py read choosing     reads rater1.tsv and rater2.tsv, writes runs/creative/
    python bench/blind_likes.py make drawn        the second list, once the first one is marked
    python bench/blind_likes.py marks             both lists as marks to learn from, runs/creative/marks_likes.json

For every beginning ("The slow train is...") the list mixes, in random order and without saying which is which, the engine's
first ideas, short answers of people that name a thing, and these things alone, worded like the engine's. On the choosing
half the engine speaks in several ways: how sure it must be that a thing goes with the quality, and what it goes by.
The second list is there to learn from what the engine never says.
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
from blind_rating import folder, marked, on_scale, readable, spread_out
from creative_like import SHORT, Start, asked, metaphors, said
from creative_settings import logistic
from run_creative import OUT, correlation, memory, rounded, spread

from brain.calc.creative import liken, uses
from brain.calc.creative.think import Task, soft, think
from brain.create import IDEAL

mean = statistics.fmean
FIRST = 6  # ideas of every way to speak
PEOPLE = 6  # answers of people per beginning
WORDED = {"": 324, "a": 260, "like": 181, "as": 25}  # how often people put this before the thing, of the choosing half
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
    return f"The {start[0]} {start[1]} {'are' if start[1] == 'shoes' else 'is'}..."


def write(part: str, items: dict[tuple[str, str], dict], anchors: list[tuple[str, str, float]], rng: random.Random) -> None:
    """The lines in random order for the raters, and for us what each of them is."""
    order = list(items)
    rng.shuffle(order)
    path = folder(f"likes {part}")
    (path / "list.tsv").write_text("".join(f"{n}\t{o}\t{items[o, t].get('text', t)}\n" for n, (o, t) in enumerate(order, 1)), encoding="utf-8")
    (path / "anchors.tsv").write_text("".join(f"{o}\t{a}\t{s / 10:.1f}\n" for o, a, s in sorted(anchors, key=lambda x: x[2])), encoding="utf-8")
    (path / "key.json").write_text(json.dumps([{"object": o, "text": t, **items[o, t]} for o, t in order], ensure_ascii=False), encoding="utf-8")
    print(path, len(order), "lines,", sum("people" in items[k] for k in order), "answers of people")


def make(part: str) -> None:
    m, rng = memory(), random.Random(f"blind likes {part}")
    items: dict[tuple[str, str], dict] = {}
    left = []
    for start in metaphors(part != "choosing"):
        text = opening(start)
        for way in WAYS:
            for place, thing in enumerate(ideas(start, way)):
                if not any(o == text and k.get("thing") == thing for (o, _), k in items.items()):
                    items[text, worded(thing, start[0], rng)] = {"thing": thing, "from": []}
                next(k for (o, _), k in items.items() if o == text and k.get("thing") == thing)["from"].append([way, place])
        answers = [(" ".join(a.split()), mark, t) for t, a, mark in said(part != "choosing")[start] if t and len(a.split()) <= SHORT and readable(a)]
        chosen = spread_out([(a, mark) for a, mark, _ in answers], PEOPLE, rng)
        things = {a: m.texts[t] for a, _, t in answers}
        for answer, mark in dict.fromkeys(chosen):
            items.setdefault((text, answer), {}).setdefault("people", mark)
            named = next((k for (o, _), k in items.items() if o == text and k.get("thing") == things[answer]), None)
            if named is None:
                named = items[text, worded(things[answer], start[0], rng)] = {"thing": things[answer], "from": []} | items.get((text, worded(things[answer], start[0], rng)), {})
            named.setdefault("from", []).append(["people's thing", 0])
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
        out += [(*starts[k["object"]], k["thing"], mean(r[i][0] for r in raters)) for i, k in enumerate(key) if any(f != "people's thing" for f, _ in k.get("from", ()))]
    return sorted(out)


def read(part: str) -> dict:
    key, raters = marked(f"likes {part}")
    told = [i for i, k in enumerate(key) if "people" in k]
    works, new = on_scale(key, raters, told)
    agree = [correlation([(r[i][1], key[i]["people"]) for i in told]) for r in raters]
    sources = {"people": told} | {s: [i for i, k in enumerate(key) if any(f == s for f, _ in k.get("from", ()))] for s in (*WAYS, "people's thing")}
    rows = {s: collections.defaultdict(list) for s in sources}  # by beginning: does it fit, how original is it, is it both and more original than people's mean
    for s, which in sources.items():
        for i in which:
            rows[s][key[i]["object"]].append((works[i], new[i], float(works[i] == 1 and new[i] > 0)))
    flat = lambda n: lambda groups: mean(x[n] for g in groups for x in g)
    names = ("fits", "original", "fits and more original than people's mean")
    ahead = lambda a, b, n: ([(x, rows[b][o]) for o, x in rows[a].items() if o in rows[b]], lambda c: flat(n)([x for x, _ in c]) - flat(n)([y for _, y in c]))
    interval = lambda c, f: [f(c), *spread(c, f)]
    between = lambda n: correlation([(a[n], b[n]) for a, b in zip(*raters)])
    return {
        "lines": len(key), "answers of people": len(told), "agreement with people": agree, "agreement of the mean": correlation([(mean(r[i][1] for r in raters), key[i]["people"]) for i in told]),
        "between raters": {"fits": between(0), "original": between(1)}, "void": min(agree) < 0.60,
        **{s: {"lines": sum(map(len, g.values())), **{k: interval(list(g.values()), flat(n)) for n, k in enumerate(names)}} for s, g in rows.items()},
        "minus people's thing": {s: {k: interval(*ahead(s, "people's thing", n)) for n, k in enumerate(names)} for s in WAYS if rows[s]},
        "marks": [[k["object"], k["thing"], [f for f in k["from"] if f[0] in WAYS], *(r[i] for r in raters)] for i, k in enumerate(key) if any(f in WAYS for f, _ in k.get("from", ()))],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["make", "read", "marks"])
    parser.add_argument("part", nargs="?", choices=["choosing", "drawn"], default="choosing")
    args = parser.parse_args()
    if args.step == "make":
        make_drawn() if args.part == "drawn" else make(args.part)
        return 0
    if args.step == "marks":
        (OUT / "marks_likes.json").write_text("[\n" + ",\n".join(json.dumps(row, ensure_ascii=False) for row in marks()) + "\n]\n", encoding="utf-8")
        return 0
    got = rounded(read(args.part))
    (OUT / f"rating_likes_{args.part}.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        if k != "marks":
            print(f"{k}: {json.dumps(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
