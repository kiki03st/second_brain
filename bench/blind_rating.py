"""The blind ratings of uses: do the model's ideas work, and are they as original as people's?

    python bench/blind_rating.py make strangers --before old.sqlite    writes list.tsv, anchors.tsv and key.json
    python bench/blind_rating.py read strangers                        reads rater1.tsv and rater2.tsv, writes runs/creative/

`strangers` (B1) are twenty-five objects no idea had been rated for. In `judged` (B2) the thinker stands against people's
answers for twenty objects of the published judge (`cr_judge`). `drawn` are ideas for sixty objects nobody was asked about,
for the engine to learn from. The lists of the rounds before were made and read by the code of commit 9cb62e4.

A list mixes, in random order and without saying which is which, ideas of the model, things of a simple list, and answers of
people. The model's ideas are worded as people word theirs, so that the form of a line does not tell where it comes from. A
rater gets the list and fifteen rated answers as an example of the scale, and gives every line two marks: works (0 or 1) and
original (1 to 5). The second counts only for a rater who agrees with people's own marks by 0.60 or more, which none did
since the third round. So the raters say whether a line works, and the published judge says how original it is. With `--before`
the ideas of the sixth round's engine are in the list as well.
"""

import argparse
import collections
import json
import random
import re
import statistics
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tools"), str(Path(__file__).resolve().parent)]

import count_turned
import cr_abroad
import cr_data
import cr_fresh
import cr_judge
from build_creative import noun_senses, original
from creative_answers import ratings
from creative_before import SIXTH, older
from run_creative import IDEAL, OUT, commonest, correlation, memory, rounded, spread

from brain.calc.creative import uses
from brain.calc.creative.people import person
from brain.calc.creative.words import PERSONS, UNSAID

RUDE = re.compile(r"sex|masturb|penis|dildo|vagin|porn|butt ?plug|anal\b|anus|suicid|murder|kill")  # some answers are; raters need not see them
TOLD, FEW = 8, 4  # ideas of the thinker, and answers of people for B1, per object; lines of the other sources
FIRST = 6  # ideas of the thinker for a drawn object
KEPT = {"brick", "paperclip", "belt", "book", "stick", "can"}  # objects to confirm the seventh round on
NEVER_ASKED = ("carrot", "sandal", "stick")  # the objects of `cr_fresh` that nobody had read an answer or rated an idea for in any language
HANDLED = {"instrumentality", "covering", "commodity"}  # WordNet's things to use, to wear and to buy, not its buildings and places
STRANGERS, TWELVE = 25, 12  # objects of B1; answers of people for each object of B2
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


def solid(object: int) -> bool:
    """A thing people made that everybody can picture."""
    m = memory()
    return m.cat[object] == 6 and (m.conc[object] or 0) >= 4.6 and m.noun[object] >= 0.7


def rated(part: str) -> set[str]:
    """The objects of all lists but this one."""
    return {o for path in OUT.glob("rating_*.json") if path.stem != f"rating_{part}" for o, *_ in json.loads(path.read_text(encoding="utf-8"))["marks"]}


def drawn() -> list[str]:
    """Sixty objects nobody was asked about: solid made things people would turn into something. The ones kept to confirm are left out."""
    m = memory()
    known = {i: sum(m.served("people", i).values()) for i in m.served_by["people"]}
    good = sorted(m.texts[i] for i, n in known.items() if n >= 3 and solid(i) and len(m.served("text", i)) >= 30)
    return sorted(random.Random("sixty objects").sample([o for o in good if " " not in o and o not in rated("drawn") | KEPT | UNSAID | PERSONS], 60))


def make_drawn() -> None:
    """What the thinker says first for these, and as much again that it is less sure of. To learn from."""
    m, rng, items = memory(), random.Random("the drawn list"), {}
    for object in drawn():
        i, dice = m.find(object), random.Random(f"drawn {object}")
        first = [m.ids[x.thing] for x in uses.imagine(m, i, IDEAL, enough=12)][:FIRST]
        field = {t for way in uses.fields(m, i).values() for t in way} - set(first)
        rest = sorted(t for t in field if 0.4 <= uses.works(m, i, t) <= 0.95 and uses.new(m, i, t) > 0 and m.texts[t] not in UNSAID)
        for source, things in (("thinker", first), ("less sure", dice.sample(rest, min(FEW, len(rest))))):
            for place, t in enumerate(things):
                if not RUDE.search(name := m.texts[t]):
                    items[object, name] = {"thing": name, "text": worded(name, rng), "from": [[source, place]], "sure": uses.works(m, i, t)}
    write("drawn", items, scale(), rng)


def read_before() -> set[str]:
    """Every object whose answers were read or whose ideas were rated in some round."""
    about = [o for part in (False, True) for o, *_ in ratings(part)] + [u.object for u in cr_data.fifteen(memory().find)] + ["bowl", "box", "newspaper"]
    return rated("strangers") | set(about) | {name for language in cr_abroad.OBJECTS for name in cr_abroad.objects(language).values()}


def handled() -> set[str]:
    """What is by its first meaning a thing to use, to wear or to buy."""
    first, senses = noun_senses(zipfile.ZipFile(cr_data.SRC.parent / "src" / "wordnet.zip"))

    def above(sense: str) -> set[str]:
        return {sense}.union(*(above(kind) for how, kind in senses[sense][1] if how == "@"))

    top = {k for k, (names, *_) in senses.items() if names[0] in HANDLED}
    return {name for name, theirs in first.items() if not top.isdisjoint(above(theirs[0]))}


def strangers() -> list[str]:
    """Twenty-five objects whose answers nobody had read and whose ideas nobody had rated: three that people were asked about, and
    solid made things out of the two parts of ATOMIC the engine does not know. What it knows about them plays no part."""
    m = memory()
    told = {m.find(count_turned.plain(name)) for part in ("validation", "test") for name, _ in count_turned.uses(part)}
    good = {m.texts[i] for i in told if i in m.things and solid(i)} & handled() - read_before() - KEPT - UNSAID - PERSONS
    names = sorted(o for o in good if " " not in o and not RUDE.search(o))
    return sorted([*NEVER_ASKED, *random.Random("strangers").sample(names, STRANGERS - len(NEVER_ASKED))])


class Lines(dict):
    """(object, text): what it is. A thing gets one line per object, whoever named it."""

    def __init__(self, part: str):
        self.part, self.rng = part, random.Random(f"blind {part}")

    def name(self, object: str, source: str, things: list[str]) -> None:
        m = memory()
        for place, thing in enumerate(things):
            if RUDE.search(thing):
                continue
            line = next((k for (o, _), k in self.items() if o == object and k.get("thing") == thing), None)
            if line is None:
                line = self.setdefault((object, worded(thing, self.rng)), {"from": []})
                line |= {"thing": thing, "sure": uses.works(m, m.find(object), m.ids[thing])}
            line["from"].append([source, place])

    def answer(self, object: str, text: str, **known) -> None:
        self.setdefault((object, text), {"from": []})["from"].append(["people", 0])
        self[object, text] |= known

    def write(self) -> None:
        write(self.part, self, scale(), self.rng)


def sixth(before: Path | None, objects: list[str]) -> dict[str, list[str]]:
    """The first eight ideas of the engine of the sixth round."""
    jobs = [("best", o, 1, 0, TOLD) for o in objects] if before else []
    return {job[1]: said for job, said in zip(jobs, older(SIXTH, before.resolve(), jobs).values())} if jobs else {}


def make_strangers(before: Path | None) -> None:
    m, lines, objects = memory(), Lines("strangers"), strangers()
    fixed, then, told = [m.texts[t] for t in commonest()], sixth(before, objects), collections.defaultdict(set)
    for x in cr_fresh.given():
        if readable(a := " ".join(x.answer.split())):
            told[cr_fresh.called(x.object, m)].add(a)
    for object in objects:
        i, mind = m.find(object), random.Random(f"blind {object}")
        lines.name(object, "thinker", [x.thing for x in uses.imagine(m, i, IDEAL, enough=TOLD)])
        lines.name(object, "simulated people", [x.thing for _ in range(FEW) for x in uses.imagine(m, i, person(mind), rng=mind, enough=1)])
        lines.name(object, "the sixth round's engine", then.get(object, []))
        lines.name(object, "the fixed list", mind.sample([t for t in fixed if not uses.itself(m, i, m.ids[t])], FEW))
        for text in mind.sample(sorted(told[object]), TOLD) if object in NEVER_ASKED else ():
            lines.answer(object, text)
    lines.write()


def works_by(part: str) -> dict:
    """The share of the lines that work by who said it, how sure the engine was of them, and by how much the thinker is ahead."""
    key, raters = marked(part)
    rows = collections.defaultdict(lambda: collections.defaultdict(list))  # source, object: does it work, how sure was the engine
    for i, k in enumerate(key):
        for source in dict.fromkeys(s for s, _ in k["from"]):
            rows[source][k["object"]].append((statistics.fmean(r[i][0] for r in raters), k.get("sure", 0.0)))
    flat = lambda n: lambda groups: statistics.fmean(x[n] for g in groups for x in g)
    interval = lambda c, f: [f(c), *spread(c, f)]
    ahead = lambda c: flat(0)([a for a, _ in c]) - flat(0)([b for _, b in c])
    between = lambda n: correlation([(a[n], b[n]) for a, b in zip(*raters)])
    return {
        "lines": len(key), "objects": len({k["object"] for k in key}), "between raters": {"works": between(0), "original": between(1)},
        "works": {s: [sum(map(len, by.values())), *interval(list(by.values()), flat(0))] for s, by in rows.items()},
        "by rater": {s: [statistics.fmean(r[i][0] for i, k in enumerate(key) if any(f == s for f, _ in k["from"])) for r in raters] for s in rows},
        "how sure the engine is of its ideas, minus how many work": {s: interval(list(by.values()), lambda c: flat(1)(c) - flat(0)(c)) for s, by in rows.items() if s != "people"},
        "the thinker minus": {s: interval([(x, by[o]) for o, x in rows["thinker"].items() if o in by], ahead) for s, by in rows.items() if s != "thinker"},
        "marks": [[k["object"], k["thing"], [f for f in k["from"] if f[0] != "people"], *(r[i] for r in raters)] for i, k in enumerate(key) if "thing" in k],
    }


def told_by_people() -> dict[str, list[tuple[str, float | None, float | None]]]:
    """For every object of the published judge people's answers it was not trained on, with their marks and how useful they were
    found. Where there are answers nobody had read, those. Objects with fewer than twenty are left out."""
    m, unread, held = memory(), collections.defaultdict(list), collections.defaultdict(list)
    for x in cr_fresh.given():
        if x.asked != "dutch" and cr_fresh.unread((x.asked, object := cr_fresh.called(x.object, m)), m):
            unread[object].append((x.answer, x.mark, x.useful))
    for object, answer, mark in cr_judge.answers("test"):
        held[object].append((answer, mark, None))
    out = {o: [(" ".join(a.split()), *marks) for a, *marks in unread.get(o, theirs)] for o, theirs in sorted(held.items())}
    return {o: kept for o, theirs in out.items() if len(kept := [x for x in theirs if readable(x[0])]) >= 20}


def unmarked(object: str) -> list[str]:
    """What the thinker says first when its sense of what is new was learned without any mark for this object."""
    m = memory()
    m.about["new"] = original(m, object)
    return [x.thing for x in uses.imagine(m, m.find(object), IDEAL, enough=TOLD)]


def make_judged(before: Path | None) -> None:
    lines, told, shown = Lines("judged"), told_by_people(), scale()
    then, judged = sixth(before, list(told)), cr_judge.scores([(o, a) for o, theirs in told.items() for a, *_ in theirs])
    with ProcessPoolExecutor(3) as pool:
        for object, ideas in zip(told, pool.map(unmarked, told)):
            lines.name(object, "thinker", ideas)
            lines.name(object, "the sixth round's engine", then.get(object, []))
            marks = {a: known for a, *known in told[object]}
            for text, _ in spread_out([(a, judged[object, a]) for a in marks if f"{object}\t{a}\t" not in shown], TWELVE, lines.rng):
                lines.answer(object, text, mark=marks[text][0], useful=marks[text][1])
    lines.write()


def read_judged() -> dict:
    """B2. The raters say what works, the published judge how original it is: 0 is the mean of all of people's answers to the
    object that are at hand, 1 their spread within the objects."""
    (key, raters), told, held = marked("judged"), told_by_people(), {(o, a) for o, a, _ in cr_judge.answers("test")}
    judged = cr_judge.scores([(o, a) for o, theirs in told.items() for a, *_ in theirs] + [(k["object"], k["text"]) for k in key])
    middle = {o: statistics.fmean(judged[o, a] for a, *_ in theirs) for o, theirs in told.items()}
    unit = statistics.pstdev(judged[o, a] - middle[o] for o, theirs in told.items() for a, *_ in theirs)
    rows = collections.defaultdict(lambda: collections.defaultdict(list))  # source, object: does it work, how original is it, does it work and is more original than people's mean
    for i, k in enumerate(key):
        works, new = statistics.fmean(r[i][0] for r in raters), (judged[k["object"], k["text"]] - middle[k["object"]]) / unit
        for source in dict.fromkeys(s for s, _ in k["from"]):
            rows[source][k["object"]].append((works, new, float(works == 1 and new > 0)))
    names = ("works", "original", "works and more original than people's mean")
    flat = lambda n: lambda groups: statistics.fmean(x[n] for g in groups for x in g)
    interval = lambda c, f: [f(c), *spread(c, f)]
    unread = {o for o, theirs in told.items() if not any((o, a) in held for a, *_ in theirs)}

    of = {"minus people": set(told), "minus people, where nobody had read their answers": unread, "minus people, elsewhere": set(told) - unread}

    def ahead(source: str, objects: set[str]) -> dict:
        pairs = [(x, rows["people"][o]) for o, x in rows[source].items() if o in objects]
        return {k: interval(pairs, lambda c, n=n: flat(n)([x for x, _ in c]) - flat(n)([y for _, y in c])) for n, k in enumerate(names)}

    known = lambda what: [i for i, k in enumerate(key) if k.get(what) is not None]
    return {
        "lines": len(key), "objects": len(told), "of these with answers nobody had read": sorted(unread), "the published judge": cr_judge.checked(),
        "between raters": {n: correlation([(a[j], b[j]) for a, b in zip(*raters)]) for j, n in enumerate(("works", "original"))},
        "the raters' own marks for originality agree with people's": [correlation([(r[i][1], key[i]["mark"]) for i in known("mark")]) for r in raters],
        "what works for a rater was found useful by people": [correlation([(r[i][0], key[i]["useful"]) for i in known("useful")]) for r in raters],
        "by source": {s: {"lines": sum(map(len, by.values())), **{k: interval(list(by.values()), flat(n)) for n, k in enumerate(names)}} for s, by in rows.items()},
        **{name: {s: ahead(s, objects) for s in rows if s != "people"} for name, objects in of.items() if objects},
        "marks": [[k["object"], k["thing"], [f for f in k["from"] if f[0] != "people"], *(r[i] for r in raters)] for i, k in enumerate(key) if "thing" in k],
    }


def scale() -> str:
    """What shows the raters the scale: three answers for each of the marks 1 to 5."""
    rng, by, out = random.Random("blind fifteen"), collections.defaultdict(list), []
    for o, answer, mark in ratings():
        if readable(a := " ".join(answer.split())):
            by[o].append((a, mark))
    for level in (1, 2, 3, 4, 5):
        near = sorted((abs(mark - level), rng.random(), o, a, mark) for o, answers in by.items() for a, mark in answers)
        out += [(o, a, mark) for _, _, o, a, mark in near[:3]]
    return "".join(f"{o}\t{a}\t{mark:.1f}\n" for o, a, mark in sorted(out, key=lambda x: x[2]))


def write(part: str, items: dict[tuple[str, str], dict], anchors: str, rng: random.Random) -> None:
    """The lines in random order for the raters, and for us what each of them is."""
    order = list(items)
    rng.shuffle(order)
    path = folder(part)
    (path / "list.tsv").write_text("".join(f"{n}\t{o}\t{items[o, t].get('text', t)}\n" for n, (o, t) in enumerate(order, 1)), encoding="utf-8")
    (path / "anchors.tsv").write_text(anchors, encoding="utf-8")
    (path / "key.json").write_text(json.dumps([{"object": o, "text": t, **items[o, t]} for o, t in order], ensure_ascii=False), encoding="utf-8")
    print(path, len(order), "lines:", dict(collections.Counter(source for k in order for source in {s for s, _ in items[k]["from"]})))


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["make", "read"])
    parser.add_argument("part", choices=["strangers", "judged", "drawn"])
    parser.add_argument("--before", type=Path, help="the memory file of the sixth round's engine")
    args = parser.parse_args()
    if args.step == "make":
        {"strangers": lambda: make_strangers(args.before), "judged": lambda: make_judged(args.before), "drawn": make_drawn}[args.part]()
        return 0
    got = rounded(read_judged() if args.part == "judged" else works_by(args.part))
    (OUT / f"rating_{args.part}.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        if k != "marks":
            print(f"{k}: {json.dumps(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
