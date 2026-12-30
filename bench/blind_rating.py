"""The blind ratings of uses: do the model's ideas work, and are they as original as people's?

    python bench/blind_rating.py make unasked --before old.sqlite    writes list.tsv, anchors.tsv and key.json
    python bench/blind_rating.py read unasked                        reads the marks of the raters, writes runs/creative/
    python bench/blind_rating.py read actors --by NAME NAME          the same list by other raters, each alone (bench/creative_model.py)

`unasked` and `unasked_again` (B1 of the ninth and of the eleventh round) are twenty-five objects each that no idea had been
rated for. In `left` and `actors` (B2 of the two) the thinker stands against people's answers that no rater had seen, for the
objects of the published judge (`cr_judge`) that have any: four in the one, ten in the other. `unmet` and `both` are the same
two kinds of list for the fifteenth round, for raters that had taught the engine nothing: all seventy objects that were left, and
the eleven of `left` and `actors`. `trial` and `trial_again` are ideas for thirty other objects each, for the engine to learn
from. The lists of the rounds before the ninth were made and read by the code of the commits 9cb62e4, 3ccdf11 (the seventh
round) and d22c81c (the eighth), those of the ninth by that of 1fd8861, those of the eleventh by that of cf67943.

A list mixes, in random order and without saying which is which, ideas of the model, things of a simple list, and answers of
people. The model's ideas are worded as people word theirs, so that the form of a line does not tell where it comes from. A
rater gets the list and fifteen rated answers as an example of the scale, and gives every line two marks: works (0 or 1) and
original (1 to 5). The second counts only for a rater who agrees with people's own marks by 0.60 or more, which none did
since the third round. So the raters say whether a line works, and the published judge says how original it is. With `--before`
the ideas of the engine of the round before are in the list as well.
"""

import argparse
import collections
import itertools
import json
import random
import re
import statistics
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tools"), str(Path(__file__).resolve().parent)]

import count_turned
import cr_abroad
import cr_data
import cr_judge
import cr_left
import cr_tenth
from build_creative import RATED_MORE, noun_senses
from creative_answers import KEPT, ratings
from creative_before import BEFORE, older
from creative_crowd import NEW, said
from run_creative import IDEAL, OUT, commonest, correlation, memory, rounded, spread

from brain.calc.creative import uses
from brain.calc.creative.people import person
from brain.calc.creative.words import PERSONS, UNSAID

RUDE = re.compile(r"sex|masturb|penis|dildo|vagin|porn|butt ?plug|anal\b|anus|suicid|murder|kill")  # some answers are; raters need not see them
TOLD, FEW = 8, 4  # ideas of the thinker per object; things it is less sure of
HANDLED = {"instrumentality", "covering", "commodity"}  # WordNet's things to use, to wear and to buy, not its buildings and places
CONFIRMS = {"unasked": (25, 4), "unasked_again": (25, 4), "unmet": (70, 8)}  # the lists of B1: how many objects they have, how many lines the fixed list and simulated people have for each
TRIAL = 30  # objects of each list to learn from
TEACHERS = ("gemma-4-E4B_q4_0-it", "Ministral-3-8B-Instruct-2512-Q4_K_M")  # the small models of brain/data/creative/rated_more.tsv
AGAINST = {"left": (cr_left.given, 24, 48), "actors": (cr_tenth.NEW.given, 10, 20), "both": (lambda: (*cr_left.given(), *cr_tenth.NEW.given()), 10, 40)}  # of B2: who answered, and how many ideas of the thinker and answers of people each object gets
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


def read_before(part: str) -> set[str]:
    """Every object whose answers were read or whose ideas were rated, by the raters of some list but this one or by those who teach."""
    about = [o for part in (False, True) for o, *_ in ratings(part)] + [u.object for u in cr_data.fifteen(memory().find)] + ["bowl", "box", "newspaper"]
    abroad = {name for language in cr_abroad.OBJECTS for name in cr_abroad.objects(language).values()}
    taught = {line.partition("\t")[0] for line in RATED_MORE.read_text(encoding="utf-8").splitlines()}
    return rated(part) | taught | set(about) | abroad | {object for name in NEW for _, object in said(name)}


def handled() -> set[str]:
    """What is by its first meaning a thing to use, to wear or to buy."""
    first, senses = noun_senses(zipfile.ZipFile(cr_data.SRC.parent / "src" / "wordnet.zip"))

    def above(sense: str) -> set[str]:
        return {sense}.union(*(above(kind) for how, kind in senses[sense][1] if how == "@"))

    top = {k for k, (names, *_) in senses.items() if names[0] in HANDLED}
    return {name for name, theirs in first.items() if not top.isdisjoint(above(theirs[0]))}


def objects(part: str) -> list[str]:
    """Solid made things whose uses nobody had read or rated. Those of B1 out of the two parts of ATOMIC that the engine does not
    know, the others out of those it was not told any use of by people either, and of which it has read as much. Their names are
    one word. Of those in ATOMIC only sixteen were left for `unasked_again`, so it takes names of two, too, and only a few for
    `unmet`, so it takes every one the engine was not told a use of."""
    m, read = memory(), read_before(part) | KEPT
    held = {i for name in ("validation", "test") for thing, _ in count_turned.uses(name) if (i := m.find(count_turned.plain(thing)))}
    untold = lambda i: i not in m.served_by["people"] and len(m.served("text", i)) >= 30
    fits = untold if part == "unmet" else lambda i: i in held if part in CONFIRMS else i not in held and untold(i)
    good = {m.texts[i] for i in m.things if solid(i) and fits(i)} & handled() - read - UNSAID - PERSONS
    named = lambda o: " " not in o or part == "unasked_again" and o.replace(" ", "") not in read
    names = sorted(o for o in good if named(o) and not RUDE.search(o))
    return sorted(random.Random(part).sample(names, CONFIRMS[part][0] if part in CONFIRMS else TRIAL))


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
                line |= {"thing": thing, "sure": uses.sure(m, m.find(object), m.ids[thing])}
            line["from"].append([source, place])

    def answer(self, object: str, text: str) -> None:
        self.setdefault((object, text), {"from": []})["from"].append(["people", 0])

    def write(self) -> None:
        write(self.part, self, scale(), self.rng)


def former(before: Path | None, objects: list[str], n: int = TOLD) -> dict[str, list[str]]:
    """The first ideas of the engine of the round before."""
    jobs = [("best", o, 1, 0, n) for o in objects] if before else []
    return {job[1]: said for job, said in zip(jobs, older(BEFORE, before.resolve(), jobs).values())} if jobs else {}


def first(object: str, n: int = TOLD) -> list[str]:
    """What the thinker says first."""
    return [x.thing for x in uses.imagine(memory(), memory().find(object), IDEAL, enough=n)]


def make_unasked(part: str, before: Path | None) -> None:
    m, lines, asked, few = memory(), Lines(part), objects(part), CONFIRMS[part][1]
    fixed, then = [m.texts[t] for t in commonest()], former(before, asked)
    for object in asked:
        i, mind = m.find(object), random.Random(f"blind {object}")
        lines.name(object, "thinker", first(object))
        lines.name(object, "simulated people", [x.thing for _ in range(few) for x in uses.imagine(m, i, person(mind), rng=mind, enough=1)])
        lines.name(object, "the engine before", then.get(object, []))
        lines.name(object, "the fixed list", mind.sample([t for t in fixed if not uses.itself(m, i, m.ids[t])], few))
    lines.write()


def make_trial(part: str) -> None:
    """What the thinker says first, and things it is less sure of."""
    m, lines = memory(), Lines(part)
    for object in objects(part):
        i, said = m.find(object), first(object)
        lines.name(object, "thinker", said)
        field = {t for way in uses.fields(m, i).values() for t in way} - {m.ids[t] for t in said}
        rest = sorted(t for t in field if 0.4 <= uses.works(m, i, t) <= 0.95 and uses.new(m, i, t) > 0 and m.texts[t] not in UNSAID)
        lines.name(object, "less sure", [m.texts[t] for t in random.Random(f"{part} {object}").sample(rest, min(FEW, len(rest)))])
    lines.write()


def between(raters: list[list[tuple[float, float]]]) -> dict:
    """How far the raters agree on the first mark and on the second, every two of them, on the mean."""
    two = list(itertools.combinations(raters, 2))
    return {name: statistics.fmean(correlation([(a[n], b[n]) for a, b in zip(*pair)]) for pair in two) for n, name in enumerate(("works", "original")) if two}


def works_by(part: str, by: Sequence[str] = ()) -> dict:
    """The share of the lines that work by who said it, how sure the engine was of them, and by how much the thinker is ahead."""
    key, raters = marked(part, by)
    rows = collections.defaultdict(lambda: collections.defaultdict(list))  # source, object: does it work, how sure was the engine
    for i, k in enumerate(key):
        for source in dict.fromkeys(s for s, _ in k["from"]):
            rows[source][k["object"]].append((statistics.fmean(r[i][0] for r in raters), k.get("sure", 0.0)))
    flat = lambda n: lambda groups: statistics.fmean(x[n] for g in groups for x in g)
    interval = lambda c, f: [f(c), *spread(c, f)]
    ahead = lambda c: flat(0)([a for a, _ in c]) - flat(0)([b for _, b in c])
    return {
        "lines": len(key), "objects": len({k["object"] for k in key}), "between raters": between(raters),
        "works": {s: [sum(map(len, by.values())), *interval(list(by.values()), flat(0))] for s, by in rows.items()},
        "by rater": {s: [statistics.fmean(r[i][0] for i, k in enumerate(key) if any(f == s for f, _ in k["from"])) for r in raters] for s in rows},
        "how sure the engine is of its ideas, minus how many work": {s: interval(list(by.values()), lambda c: flat(1)(c) - flat(0)(c)) for s, by in rows.items() if s != "people"},
        "the thinker minus": {s: interval([(x, by[o]) for o, x in rows["thinker"].items() if o in by], ahead) for s, by in rows.items() if s != "thinker"},
        "marks": [[k["object"], k["thing"], [f for f in k["from"] if f[0] != "people"], *(r[i] for r in raters)] for i, k in enumerate(key) if "thing" in k],
    }


def told_by_people(part: str) -> dict[str, list[str]]:
    """What people answered whom no rater had seen, for every object of the published judge that has such answers in English."""
    known, out = {object for object, *_ in cr_judge.answers("test")}, collections.defaultdict(set)
    for x in AGAINST[part][0]():
        if x.asked == "english" and x.object in known and readable(a := " ".join(x.answer.split())):
            out[x.object].add(a)
    return {object: sorted(theirs) for object, theirs in sorted(out.items())}


def make_against(part: str, before: Path | None) -> None:
    (_, ours, heard), lines, told = AGAINST[part], Lines(part), told_by_people(part)
    then, judged = former(before, list(told), ours), cr_judge.scores([(o, a) for o, theirs in told.items() for a in theirs])
    for object, theirs in told.items():
        lines.name(object, "thinker", first(object, ours))
        lines.name(object, "the engine before", then.get(object, []))
        for text, _ in spread_out([(a, judged[object, a]) for a in theirs], heard, lines.rng):
            lines.answer(object, text)
    lines.write()


def read_against(part: str, by: Sequence[str] = ()) -> dict:
    """B2. The raters say what works, the published judge how original it is: 0 is the mean of all of people's answers to the
    object that are at hand, 1 their spread within the objects."""
    (key, raters), told = marked(part, by), told_by_people(part)
    judged = cr_judge.scores([(o, a) for o, theirs in told.items() for a in theirs] + [(k["object"], k["text"]) for k in key])
    middle = {o: statistics.fmean(judged[o, a] for a in theirs) for o, theirs in told.items()}
    unit = statistics.pstdev(judged[o, a] - middle[o] for o, theirs in told.items() for a in theirs)
    rows = collections.defaultdict(lambda: collections.defaultdict(list))  # source, object: does it work, how original is it, does it work and is more original than people's mean
    for i, k in enumerate(key):
        works, new = statistics.fmean(r[i][0] for r in raters), (judged[k["object"], k["text"]] - middle[k["object"]]) / unit
        for source in dict.fromkeys(s for s, _ in k["from"]):
            rows[source][k["object"]].append((works, new, works * (new > 0) if part == "both" else float(works == 1 and new > 0)))  # the two larger raters both had to say so
    names = ("works", "original", "works and more original than people's mean")
    flat = lambda n: lambda groups: statistics.fmean(x[n] for g in groups for x in g)
    interval = lambda c, f: [f(c), *spread(c, f)]

    def ahead(source: str) -> dict:
        pairs = [(x, rows["people"][o]) for o, x in rows[source].items()]
        return {k: interval(pairs, lambda c, n=n: flat(n)([x for x, _ in c]) - flat(n)([y for _, y in c])) for n, k in enumerate(names)}

    return {
        "lines": len(key), "objects": len(told), "people's answers at hand": sum(map(len, told.values())), "the published judge": cr_judge.checked(),
        "between raters": between(raters),
        "by source": {s: {"lines": sum(map(len, by.values())), **{k: interval(list(by.values()), flat(n)) for n, k in enumerate(names)}} for s, by in rows.items()},
        "minus people": {s: ahead(s) for s in rows if s != "people"},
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


def counting() -> list[str]:
    """The small models whose word counts: what they say goes with how useful people find things (creative_model.py --check), and the
    engine did not learn from them."""
    checked = json.loads((OUT / "raters.json").read_text(encoding="utf-8"))
    return sorted(name for name, found in checked.items() if name not in TEACHERS and found["goes with people's marks for use"][1] > 0)


def asked(part: str) -> list[str]:
    """Those of them that were asked about this list."""
    return [name for name in counting() if (folder(part) / f"rater_{name}.tsv").exists()]


def marked(part: str, by: Sequence[str] = ()) -> tuple[list[dict], list[list[tuple[float, float]]]]:
    """What the lines are, and per rater the marks of every line: the two larger models, or where they were not asked the small ones
    that count, or those named."""
    path = folder(part)
    key = json.loads((path / "key.json").read_text(encoding="utf-8"))
    raters, two = [], [] if by else sorted(path.glob("rater[12].tsv"))
    for file in two or [path / f"rater_{name}.tsv" for name in by or asked(part)]:
        rows = [line.split("\t") for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
        marks = {int(r[0]): (float(r[1]), float(r[2])) for r in rows}
        if set(marks) != set(range(1, len(key) + 1)):
            raise SystemExit(f"{file.name}: {len(marks)} marks for {len(key)} lines")
        raters.append([marks[i] for i in range(1, len(key) + 1)])
    if not raters:
        raise SystemExit(f"{part}: nobody that counts was asked")
    return key, raters


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["make", "read"])
    parser.add_argument("part", choices=[*CONFIRMS, *AGAINST, "trial", "trial_again"])
    parser.add_argument("--before", type=Path, help="the memory file of the engine of the round before")
    parser.add_argument("--by", nargs="+", default=[], metavar="NAME", help="read the marks of these raters instead, each alone")
    args = parser.parse_args()
    if args.step == "make":
        if args.part in AGAINST:
            make_against(args.part, args.before)
        elif args.part in CONFIRMS:
            make_unasked(args.part, args.before)
        else:
            make_trial(args.part)
        return 0
    read = read_against if args.part in AGAINST else works_by
    got = {name: {k: v for k, v in read(args.part, [name]).items() if k not in ("marks", "between raters")} for name in args.by} or read(args.part)
    (OUT / f"{'rerated' if args.by else 'rating'}_{args.part}.json").write_text(json.dumps(got := rounded(got), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in got.items():
        if k != "marks":
            print(f"{k}: {json.dumps(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
