"""C2, H4, H6 and B1, the blind rating: do the model's ideas work, are they as original as people's, and do they still work
when they are moved to another object?

    python bench/blind_rating.py make rehearsal    writes list.tsv, anchors.tsv and key.json
    python bench/blind_rating.py read rehearsal    reads rater1.tsv and rater2.tsv, writes runs/creative/

The parts are `rehearsal` (the choosing objects), `confirm` (the six unseen ones, C2), `fifteen` (H4), `moved` (H6) and
`abroad` (B1).

The list mixes, in random order and without saying which is which, the model's first twenty ideas for every object, ten
things of a simple list, and answers of people. For C2 the simple list is the one that got the most hits, and ten things
picked at random are in it too; for H4 it is ten of the fixed list, the same for every object. A rater gets the list and
fifteen rated answers for other objects as an example of the scale, and gives every line two marks: works (0 or 1) and
original (1 to 5). C2 is void when a rater agrees with people's own ratings of those answers less than 0.60.

For H6 and B1 the model's ideas are worded as people word theirs, so that the form of a line tells less about its source.
B1 asks about objects of the fourth round. Their answers are in nine languages, so the first `make abroad` writes the ones
it drew to foreign.tsv, and once somebody has written them in English to english.tsv, number and text, the second makes the list.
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

import cr_abroad
import cr_data
from creative_answers import ratings
from run_creative import IDEAL, OUT, commonest, correlation, first_ideas, memory, rounded, spread

from brain.calc.creative import uses
from brain.calc.creative.people import person

RUDE = re.compile(r"sex|masturb|penis|dildo|vagin|porn|butt ?plug|anal\b|anus|suicid|murder|kill")  # some answers are; raters need not see them
PEOPLE = {"rehearsal": 10, "confirm": 30, "fifteen": 20}  # answers of people per object
MOVED = 8  # ideas per object and source for H6
ABROAD, TOLD, FEW = 25, 8, 4  # objects of B1; answers of people and ideas of the model for each; lines of the other sources
SHORT = {"chinese": 12}  # letters of an answer that is put into English, elsewhere 50
WORDED = {"": 843, "as": 43, "a": 31, "use it as": 14, "make": 11, "use as": 10}  # how often people put this before the thing, of the fifteen objects
MASS = frozenset("art decor clothing furniture wood paper fire jewelry yarn artwork armor music firewood jewellery".split())


def folder(part: str) -> Path:
    path = cr_data.SRC / "blind" / part
    path.mkdir(parents=True, exist_ok=True)
    return path


def phrase(thing: str) -> str:
    if thing in MASS or thing.split()[-1] in MASS or thing.endswith("s"):
        return thing
    return ("an " if thing[0] in "aeiou" else "a ") + thing


def worded(thing: str, rng: random.Random) -> str:
    """The idea as people write theirs: mostly the bare name, now and then "use it as a hat"."""
    lead = rng.choices(list(WORDED), list(WORDED.values()))[0]
    return f"{lead} {phrase(thing)}" if lead not in ("", "a") else phrase(thing) if lead else thing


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


def make_moved() -> None:
    """Ideas for the fifteen objects from three sources, each as a use of its own object and of another one, drawn so that
    every object gets as many as it gives."""
    m, rng = memory(), random.Random("blind moved")
    said = collections.defaultdict(list)
    for u in cr_data.fifteen(m.find):
        if readable(a := " ".join(u.answer.lower().split())) and u.object not in a:
            said[u.object].append((a, u.score))
    engines = {
        "engine": json.loads((OUT / "confirm.json").read_text(encoding="utf-8"))["belongs"]["ideas"],
        "first engine": json.loads((OUT / "first_engine.json").read_text(encoding="utf-8")),
    }
    objects, items = sorted(said), {}
    for source in (*engines, "people"):
        ideas = {}
        for o in objects:
            if source == "people":
                while len(set(ideas.setdefault(o, []))) < MOVED:
                    ideas[o] = [a for a, _ in spread_out(said[o], MOVED, rng)]
            else:
                ideas[o] = [worded(t, rng) for t in rng.sample(engines[source][o], MOVED)]
        for n in range(MOVED):
            while True:
                others = rng.sample(objects, len(objects))
                if all(p != o and p not in ideas[o][n] for o, p in zip(objects, others)):
                    break
            for o, p in zip(objects, others):
                for where, place in ((o, "own"), (p, "moved")):
                    items.setdefault((where, ideas[o][n]), {"from": []})["from"].append([source, place, o, n])
    order = list(items)
    rng.shuffle(order)
    path = folder("moved")
    (path / "list.tsv").write_text("".join(f"{n}\t{o}\t{t}\n" for n, (o, t) in enumerate(order, 1)), encoding="utf-8")
    (path / "anchors.tsv").write_text((folder("fifteen") / "anchors.tsv").read_text(encoding="utf-8"), encoding="utf-8")
    (path / "key.json").write_text(json.dumps([{"object": o, "text": t, **items[o, t]} for o, t in order], ensure_ascii=False), encoding="utf-8")
    print(path, len(order), "lines")


def write(part: str, items: dict[tuple[str, str], dict], anchors: str, rng: random.Random) -> None:
    """The lines in random order for the raters, and for us what each of them is."""
    order = list(items)
    rng.shuffle(order)
    path = folder(part)
    (path / "list.tsv").write_text("".join(f"{n}\t{o}\t{items[o, t].get('text', t)}\n" for n, (o, t) in enumerate(order, 1)), encoding="utf-8")
    (path / "anchors.tsv").write_text(anchors, encoding="utf-8")
    (path / "key.json").write_text(json.dumps([{"object": o, "text": t, **items[o, t]} for o, t in order], ensure_ascii=False), encoding="utf-8")
    print(path, len(order), "lines,", sum("people" in items[k] for k in order), "answers of people")


def drawn_abroad() -> list[dict]:
    """For 25 of the objects the short answers of the language that has most of them, eight as different in their marks as all
    of them are, and four more that name a thing."""
    m, rng = memory(), random.Random("blind abroad")
    called = {(language, foreign): name for language in cr_abroad.OBJECTS for foreign, name in cr_abroad.objects(language).items()}
    said = collections.defaultdict(lambda: collections.defaultdict(dict))
    for language, foreign, answer, mark in cr_abroad.rows("Alternate Uses of Objects Task"):
        name = called.get((language, foreign))
        text = " ".join(cr_abroad.PLACE.sub("", answer).split())
        if name and name not in cr_abroad.READ and 1 < len(text) <= SHORT.get(language, 50):
            said[name][language][text] = mark
    most = {o: max(by.items(), key=lambda x: (len(x[1]), x[0])) for o, by in said.items()}
    out = []
    for object in sorted(rng.sample(sorted(o for o, (_, answers) in most.items() if len(answers) >= 5 * TOLD), ABROAD)):
        language, answers = most[object]
        chosen = spread_out(sorted(answers.items()), TOLD, rng)
        things = {a: t[0] for a in answers if (t := cr_abroad.names(cr_abroad.CODES[language], a, m)) and m.find(object) not in t}
        out += [{"object": object, "language": language, "answer": a, "people": mark} for a, mark in chosen]
        out += [{"object": object, "thing": m.texts[things[a]]} for a, _ in spread_out([(a, answers[a]) for a in things], FEW, rng)]
    return out


def make_abroad() -> None:
    m, rng, path = memory(), random.Random("blind abroad, the list"), folder("abroad")
    drawn = drawn_abroad()
    foreign = [d for d in drawn if "answer" in d]
    if not (path / "english.tsv").exists():
        (path / "foreign.tsv").write_text("".join(f"{n}\t{d['language']}\t{d['object']}\t{d['answer']}\n" for n, d in enumerate(foreign, 1)), encoding="utf-8")
        print(path / "foreign.tsv", len(foreign), "answers to put into English")
        return
    english = dict(line.split("\t") for line in (path / "english.tsv").read_text(encoding="utf-8").splitlines())
    items: dict[tuple[str, str], dict] = {}
    for n, d in enumerate(foreign, 1):
        if readable(text := " ".join(english[str(n)].split())):
            items.setdefault((d["object"], text), {"people": d["people"], "from": [["people", 0]]})
    fixed = [m.texts[t] for t in commonest()]
    for object in sorted({d["object"] for d in drawn}):
        i, mind = m.find(object), random.Random(f"blind {object}")
        lists = {
            "engine": [x.thing for x in uses.imagine(m, i, IDEAL, enough=TOLD)],
            "simulated people": [x.thing for _ in range(FEW) for x in uses.imagine(m, i, person(mind), rng=mind, enough=1)],
            "people's things": [d["thing"] for d in drawn if d["object"] == object and "thing" in d],
            "the fixed list": rng.sample([t for t in fixed if not uses.itself(m, i, m.ids[t])], FEW),
        }
        form = {t: worded(t, rng) for things in lists.values() for t in dict.fromkeys(things)}  # one line for a thing, whoever named it
        for source, things in lists.items():
            for place, t in enumerate(things):
                items.setdefault((object, form[t]), {}).setdefault("thing", t)
                items[object, form[t]].setdefault("from", []).append([source, place])
                items[object, form[t]]["sure"] = uses.works(m, i, m.ids[t])
    write("abroad", items, (folder("fifteen") / "anchors.tsv").read_text(encoding="utf-8"), rng)


def marked(part: str) -> tuple[list[dict], list[list[tuple[float, float]]]]:
    """What the lines are, and per rater the marks of every line."""
    path = folder(part)
    key = json.loads((path / "key.json").read_text(encoding="utf-8"))
    raters = []
    for file in sorted(path.glob("rater*.tsv")):
        rows = [line.split("\t") for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
        marks = {int(r[0]): (float(r[1]), float(r[2])) for r in rows}
        if set(marks) != set(range(1, len(key) + 1)):
            raise SystemExit(f"{file.name}: {len(marks)} marks for {len(key)} lines")
        raters.append([marks[i] for i in range(1, len(key) + 1)])
    return key, raters


def on_scale(key: list[dict], raters: list[list[tuple[float, float]]], told: list[int]) -> tuple[list[float], list[float]]:
    """The mean of the raters for every line: does it work, and its originality, 0 for the mean of what people `told` for the
    object and 1 for their spread."""
    works, new = ([statistics.fmean(r[i][n] for r in raters) for i in range(len(key))] for n in (0, 1))
    average = {o: statistics.fmean(new[i] for i in told if key[i]["object"] == o) for o in {key[i]["object"] for i in told}}
    unit = statistics.stdev(new[i] - average[key[i]["object"]] for i in told)
    return works, [(x - average[k["object"]]) / unit for x, k in zip(new, key)]


def by_source(part: str, works_is: str = "works") -> dict:
    """What the raters say of the lines of every source, and what each source is ahead of people's answers and of the things
    people named, worded like the model's. Zero is the mean originality of people's answers to the object, one their spread.
    How sure the engine is of its own ideas is in the key where the list was made with it."""
    key, raters = marked(part)
    told = [i for i, k in enumerate(key) if "people" in k]
    works, new = on_scale(key, raters, told)
    rows = collections.defaultdict(lambda: collections.defaultdict(list))  # source, object: does it work, how original is it, is it both and more original than people's mean
    for i, k in enumerate(key):
        for source in dict.fromkeys(["people"] * ("people" in k) + [s for s, _ in k.get("from", ())]):
            rows[source][k["object"]].append((works[i], new[i], float(works[i] == 1 and new[i] > 0)))
    names = (works_is, "original", f"{works_is} and more original than people's mean")
    flat = lambda n: lambda groups: statistics.fmean(x[n] for g in groups for x in g)
    interval = lambda c, f: [f(c), *spread(c, f)]

    def ahead(a: str, b: str) -> dict:
        pairs = [(x, rows[b][o]) for o, x in rows[a].items() if o in rows[b]]
        return {k: interval(pairs, lambda c, n=n: flat(n)([x for x, _ in c]) - flat(n)([y for _, y in c])) for n, k in enumerate(names)}

    agree = [correlation([(r[i][1], key[i]["people"]) for i in told]) for r in raters]
    between = lambda n: correlation([(a[n], b[n]) for a, b in zip(*raters)])
    said = collections.defaultdict(list)  # object: how sure the engine is of an idea, does it work
    for i, k in enumerate(key):
        if "sure" in k and any(s == "engine" for s, _ in k["from"]):
            said[k["object"]].append((k["sure"], works[i]))
    sure = {"how sure the engine is of its ideas, minus how many the raters find good": interval(list(said.values()), lambda c: flat(0)(c) - flat(1)(c))} if said else {}
    return {
        "lines": len(key), "answers of people": len(told), "agreement with people": agree, "agreement of the mean": correlation([(statistics.fmean(r[i][1] for r in raters), key[i]["people"]) for i in told]),
        "between raters": {works_is: between(0), "original": between(1)}, "void": min(agree) < 0.60, **sure,
        "by source": {s: {"lines": sum(map(len, g.values())), **{k: interval(list(g.values()), flat(n)) for n, k in enumerate(names)}} for s, g in rows.items()},
        **{f"minus {b}": {a: ahead(a, b) for a in rows if a not in ("people", "people's things")} for b in ("people", "people's things")},
        "marks": [[k["object"], k["thing"], [f for f in k["from"] if not f[0].startswith("people")], *(r[i] for r in raters)]
                  for i, k in enumerate(key) if any(not s.startswith("people") for s, _ in k.get("from", ()))],
    }


def read_moved() -> dict:
    """Per source: how many ideas work for their own object and for another one, and what the move costs."""
    key, raters = marked("moved")
    works, new = on_scale(key, raters, [i for i, k in enumerate(key) if any(f[:2] == ["people", "own"] for f in k["from"])])
    ideas = collections.defaultdict(lambda: collections.defaultdict(dict))  # source, object it was meant for: number of the idea: line by place
    for i, k in enumerate(key):
        for source, place, o, n in k["from"]:
            ideas[source][o].setdefault(n, {})[place] = i
    flat = lambda n: lambda c: statistics.fmean(x[n] for g in c for x in g)
    out, lost = {}, {}
    for source, by_object in ideas.items():
        rows = []
        for o, got in sorted(by_object.items()):
            both = lambda i: float(works[i] == 1 and new[i] > 0)
            rows.append([(works[x["own"]], works[x["moved"]], works[x["own"]] - works[x["moved"]], new[x["own"]], both(x["own"]), both(x["moved"])) for x in got.values()])
        lost[source] = rows
        out[source] = {
            "ideas": sum(map(len, rows)), "works": flat(0)(rows), "works 95%": spread(rows, flat(0)), "works when moved": flat(1)(rows),
            "lost": flat(2)(rows), "lost 95%": spread(rows, flat(2)), "original": flat(3)(rows), "original 95%": spread(rows, flat(3)),
            "works and more original than people's mean": flat(4)(rows), "the same when moved": flat(5)(rows),
        }
    pairs = list(zip(lost["engine"], lost["people"]))
    part = lambda c: flat(2)([a for a, _ in c]) / flat(2)([b for _, b in c])
    agree = lambda n: correlation([(a[n], b[n]) for a, b in zip(*raters)])
    score = {(u.object, " ".join(u.answer.lower().split())): u.score for u in cr_data.fifteen(memory().find)}
    theirs = [i for i, k in enumerate(key) if any(f[:2] == ["people", "own"] for f in k["from"])]
    minus = lambda n: lambda c: flat(n)([a for a, _ in c]) - flat(n)([b for _, b in c])
    ahead = lambda source, n: [minus(n)(c := list(zip(lost["engine"], lost[source]))), *spread(c, minus(n))]
    return {
        "lines": len(key), "agreement with people": [correlation([(r[i][1], score[key[i]["object"], key[i]["text"]]) for i in theirs]) for r in raters],
        "between raters": {"works": agree(0), "original": agree(1)}, **out,
        "H6 the engine's loss as a part of people's": part(pairs), "H6 95%": spread(pairs, part),
        "the engine's loss minus the first engine's": ahead("first engine", 2),
        "works and more original than people's mean, minus people": ahead("people", 4), "the same, minus the first engine": ahead("first engine", 4),
        "marks": [[k["object"], k["text"], k["from"], *(r[i] for r in raters)] for i, k in enumerate(key) if all(source != "people" for source, *_ in k["from"])],
    }


def read(part: str) -> dict:
    key, raters = marked(part)
    told = [i for i, k in enumerate(key) if "people" in k]
    works, new = on_scale(key, raters, told)
    checked = [i for i in told if key[i]["object"] != "bowl"]  # the bowl was rated on another scale
    agree = [correlation([(r[i][1], key[i]["people"]) for i in checked]) for r in raters]

    def row(which: list[int]) -> dict:
        groups = collections.defaultdict(list)
        for i in which:
            groups[key[i]["object"]].append((works[i], new[i]))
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
            against.setdefault(k["object"], {}).setdefault(s, []).append((works[i], new[i], float(works[i] == 1 and new[i] > 0)))
    ahead = [[a - b for a, b in zip(*(map(statistics.fmean, zip(*x[s])) for s in ("mind", "list")))] for x in against.values()]
    pairs = lambda n: [(a[n], b[n]) for a, b in zip(*raters)]
    m, by_texts = memory(), collections.defaultdict(list)  # how many texts say that the object itself served so
    for i in source("mind"):
        n = m.served("text", m.find(key[i]["object"])).get(m.ids[key[i]["thing"]], 0)
        by_texts["none" if not n else "one" if n == 1 else "2 to 9" if n < 10 else "10 or more"].append(i)
    return {
        "agreement with people": agree, "agreement of the mean": correlation([(statistics.fmean(r[i][1] for r in raters), key[i]["people"]) for i in checked]),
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
    parser.add_argument("part", choices=[*PEOPLE, "moved", "abroad"])
    args = parser.parse_args()
    if args.step == "make":
        {"moved": make_moved, "abroad": make_abroad}.get(args.part, lambda: make(args.part))()
        return 0
    got = rounded({"moved": read_moved, "abroad": lambda: by_source("abroad")}.get(args.part, lambda: read(args.part))())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"rating_{args.part}.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        if k != "marks":
            print(f"{k}: {json.dumps(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
