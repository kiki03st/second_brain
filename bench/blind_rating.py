"""C2 and H4, the blind rating: do the model's ideas work, and are they as original as people's?

    python bench/blind_rating.py make rehearsal    writes list.tsv, anchors.tsv and key.json
    python bench/blind_rating.py read rehearsal    reads rater1.tsv and rater2.tsv, writes runs/creative/

The parts are `rehearsal` (the choosing objects), `confirm` (the six unseen ones, C2) and `fifteen` (H4).

The list mixes, in random order and without saying which is which, the model's first twenty ideas for every object, ten
things of a simple list, and answers of people. For C2 the simple list is the one that got the most hits, and ten things
picked at random are in it too; for H4 it is ten of the fixed list, the same for every object. A rater gets the list and
fifteen rated answers for other objects as an example of the scale, and gives every line two marks: works (0 or 1) and
original (1 to 5). C2 is void when a rater agrees with people's own ratings of those answers less than 0.60.
"""

import argparse
import collections
import json
import random
import re
import statistics
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
from creative_answers import ratings
from run_creative import OUT, commonest, correlation, first_ideas, memory, rounded, spread

from brain.calc.creative import uses

RUDE = re.compile(r"sex|masturb|penis|dildo|vagin|porn|butt ?plug|anal\b|anus|suicid|murder|kill")  # some answers are; raters need not see them
PEOPLE = {"rehearsal": 10, "confirm": 30, "fifteen": 20}  # answers of people per object
MASS = frozenset("art decor clothing furniture wood paper fire jewelry yarn artwork armor music firewood jewellery".split())


def folder(part: str) -> Path:
    path = cr_data.SRC / "blind" / part
    path.mkdir(parents=True, exist_ok=True)
    return path


def phrase(thing: str) -> str:
    if thing in MASS or thing.split()[-1] in MASS or thing.endswith("s"):
        return thing
    return ("an " if thing[0] in "aeiou" else "a ") + thing


def spread_out(answers: list[tuple[str, float]], n: int, rng: random.Random) -> list[tuple[str, float]]:
    """One answer from each of n equal parts of the answers sorted by rating: the same mean, less chance."""
    order = sorted(answers, key=lambda x: (x[1], x[0]))
    return [order[min(len(order) - 1, int((i + rng.random()) * len(order) / n))] for i in range(n)]


def readable(answer: str) -> bool:
    return 2 <= len(answer) <= 60 and re.search("[a-z]", answer) is not None and not RUDE.search(answer.lower())


def make(part: str) -> None:
    m, rng = memory(), random.Random(f"blind {part}")
    choosing = collections.defaultdict(list)
    for o, a, s in ratings():
        if readable(a := " ".join(a.split())):
            choosing[o].append((a, s))
    people = collections.defaultdict(list)
    for u in {"rehearsal": lambda: (), "confirm": lambda: cr_data.uses(True), "fifteen": lambda: cr_data.fifteen(m.find)}[part]():
        if readable(a := " ".join(u.answer.split())):
            people[u.object].append((a, u.score))
    if part == "confirm":
        people["bowl"] = [(a, statistics.fmean(marks)) for a, marks in cr_data.bowl() if readable(a)]
    if part == "rehearsal":
        people |= {o: a for o, a in choosing.items() if o != "backpack"}
    anchors = []
    for level in (1, 2, 3, 4, 5):
        near = sorted((abs(s - level), rng.random(), o, a, s) for o, answers in choosing.items() for a, s in answers)
        anchors += [(o, a, s) for _, _, o, a, s in near[:3]]
    known = {(o, a) for o, a, _ in anchors}
    things = sorted(t for t in m.things if m.freq[t] >= 3 and m.conc[t] >= 4)
    items: dict[tuple[str, str], dict] = {}
    for object in sorted(people):
        lists = first_ideas(object)
        if part == "fifteen":
            fixed = [m.texts[t] for t in commonest() if not uses.itself(m, m.find(object), t)]
            lists = {"mind": lists["mind"], "list": rng.sample(fixed, 10)}
        else:
            lists = {"mind": lists["mind"], "list": lists["people"][:10], "random": [m.texts[t] for t in rng.sample(things, 10)]}
        for source, words in lists.items():
            for place, word in enumerate(words):
                items.setdefault((object, phrase(word)), {"thing": word, "from": []})["from"].append([source, place])
        for answer, score in spread_out([x for x in people[object] if (object, x[0]) not in known], PEOPLE[part], rng):
            items.setdefault((object, answer), {"people": score})
    order = list(items)
    rng.shuffle(order)
    path = folder(part)
    (path / "list.tsv").write_text("".join(f"{n}\t{o}\t{t}\n" for n, (o, t) in enumerate(order, 1)), encoding="utf-8")
    (path / "anchors.tsv").write_text("".join(f"{o}\t{a}\t{s:.1f}\n" for o, a, s in sorted(anchors, key=lambda x: x[2])), encoding="utf-8")
    (path / "key.json").write_text(json.dumps([{"object": o, "text": t, **items[o, t]} for o, t in order], ensure_ascii=False), encoding="utf-8")
    print(path, len(order), "lines", sum("people" in items[k] for k in order), "of people")


def read(part: str) -> dict:
    path = folder(part)
    key = json.loads((path / "key.json").read_text(encoding="utf-8"))
    raters = []
    for n in (1, 2):
        rows = [line.split("\t") for line in (path / f"rater{n}.tsv").read_text(encoding="utf-8").splitlines() if line.strip()]
        marks = {int(r[0]): (float(r[1]), float(r[2])) for r in rows}
        if set(marks) != set(range(1, len(key) + 1)):
            raise SystemExit(f"rater {n}: {len(marks)} marks for {len(key)} lines")
        raters.append([marks[i] for i in range(1, len(key) + 1)])
    works = [statistics.fmean(r[i][0] for r in raters) for i in range(len(key))]
    new = [statistics.fmean(r[i][1] for r in raters) for i in range(len(key))]
    told = [i for i, k in enumerate(key) if "people" in k]
    checked = [i for i in told if key[i]["object"] != "bowl"]  # the bowl was rated on another scale
    agree = [correlation([(r[i][1], key[i]["people"]) for i in checked]) for r in raters]
    average = {o: statistics.fmean(new[i] for i in told if key[i]["object"] == o) for o in {key[i]["object"] for i in told}}
    unit = statistics.stdev(new[i] - average[key[i]["object"]] for i in told)

    def row(which: list[int]) -> dict:
        groups = collections.defaultdict(list)
        for i in which:
            groups[key[i]["object"]].append((works[i], (new[i] - average[key[i]["object"]]) / unit))
        flat = lambda c, n: statistics.fmean(x[n] for g in c for x in g)
        both = lambda c: statistics.fmean(float(w == 1 and o > 0) for g in c for w, o in g)
        rows = list(groups.values())
        return {
            "lines": len(which), "works": flat(rows, 0), "works 95%": spread(rows, lambda c: flat(c, 0)),
            "original": flat(rows, 1), "original 95%": spread(rows, lambda c: flat(c, 1)), "works and more original than people's mean": both(rows),
            "by object": {o: [flat([g], 0), flat([g], 1)] for o, g in sorted(groups.items())},
        }

    source = lambda name: [i for i, k in enumerate(key) if any(s == name for s, _ in k.get("from", ()))]
    against = {}  # by object, the model minus the simple list: works, original, both
    for i, k in enumerate(key):
        for s in {s for s, _ in k.get("from", ())} & {"mind", "list"}:
            n = (new[i] - average[k["object"]]) / unit
            against.setdefault(k["object"], {}).setdefault(s, []).append((works[i], n, float(works[i] == 1 and n > 0)))
    ahead = [[a - b for a, b in zip(*(map(statistics.fmean, zip(*x[s])) for s in ("mind", "list")))] for x in against.values()]
    pairs = lambda n: [(a[n], b[n]) for a, b in zip(*raters)]
    m, by_texts = memory(), collections.defaultdict(list)  # how many texts say that the object itself served so
    for i in source("mind"):
        n = m.served("text", m.find(key[i]["object"])).get(m.ids[key[i]["thing"]], 0)
        by_texts["none" if not n else "one" if n == 1 else "2 to 9" if n < 10 else "10 or more"].append(i)
    return {
        "agreement with people": agree, "agreement of the mean": correlation([(new[i], key[i]["people"]) for i in checked]),
        "people's answers checked": len(checked), "between raters": {"works": correlation(pairs(0)), "original": correlation(pairs(1))},
        "void": min(agree) < 0.60, "model": row(source("mind")), "people": row(told), "simple list": row(source("list")),
        "model by texts that say it of the object": {k: {a: v for a, v in row(which).items() if a != "by object"} for k, which in sorted(by_texts.items())},
        "model minus simple list": {
            k: [statistics.fmean(a[n] for a in ahead), *spread(ahead, lambda c, n=n: statistics.fmean(a[n] for a in c))]
            for n, k in enumerate(("works", "original", "works and more original than people's mean"))
        },
        **({"random things": row(random_things)} if (random_things := source("random")) else {}),
        "marks": [[key[i]["object"], key[i]["thing"], key[i]["from"], *(r[i] for r in raters)] for i in range(len(key)) if "from" in key[i]],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["make", "read"])
    parser.add_argument("part", choices=list(PEOPLE))
    args = parser.parse_args()
    if args.step == "make":
        make(args.part)
        return 0
    got = rounded(read(args.part))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"rating_{args.part}.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        if k != "marks":
            print(f"{k}: {json.dumps(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
