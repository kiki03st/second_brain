"""The blind rating of likenesses: do they make sense? B3 and B4.

    python bench/blind_likes.py make fresh --before old.sqlite    writes list.tsv, anchors.tsv and key.json
    python bench/blind_likes.py read fresh                        reads rater1.tsv and rater2.tsv, writes runs/creative/
    python bench/blind_likes.py make trial                        the same for sixty beginnings that were read, to learn from
    python bench/blind_likes.py make second                       and for all the others, once the engine had learned from those
    python bench/blind_likes.py marks                             the older lists as marks to learn from, runs/creative/marks_likes.json

For every beginning ("The slow train is...") the list mixes, in random order and without saying which is which, the first
ideas of the engine, those of simulated people and, with `--before`, those of the sixth round's engine, and two things out of
Fig-QA: what somebody found as slow as the train, and what somebody took for the opposite. The last kind shows whether a
rater can tell sense from nonsense. All of them are worded alike. The forty beginnings of `fresh` are ones nobody had read. The
two trials have things the engine is less sure of in the place of the simulated people.

The lists of the rounds before were made and read by the code of commit 9cb62e4.
"""

import argparse
import collections
import json
import random
import statistics
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

from blind_rating import FEW, RUDE, folder, marked
from blind_rating import write as write_down
from cr_figures import likenesses
from creative_before import SIXTH, older
from creative_fair import interval
from creative_like import Start, asked, metaphors
from run_creative import OUT, correlation, memory, rounded

from brain.calc.creative import liken
from brain.calc.creative.people import person
from brain.calc.creative.words import singulars
from brain.create import IDEAL

mean = statistics.fmean
FIRST = 6  # ideas of the engine
PARTS = {"trial": (False, slice(60)), "second": (False, slice(60, None)), "fresh": (True, slice(40))}  # nobody had read it, and which beginnings
WORDED = {"": 324, "a": 260, "like": 181, "as": 25}  # how often people put this before the thing, of the choosing half
MASS = frozenset(  # said without "a"
    "blood brine butter charcoal cheddar cheese chocolate chrome cream dew dirt drool dusk evidence filth fudge garlic gas gloss gold heat ink ivory jelly laundry light mahogany "
    "marble marrow meat medicine metal mildew moisture molasses money perfume peroxide plastic polyester popcorn rain saline saliva sandpaper satin shampoo silk skin soap space speed "
    "steel string suede sweat tape toffee toothpaste traffic varnish vinegar vodka water wine winter freezing running dripping detergent snow ice sugar salt mud glue honey tar milk "
    "grass sand cotton wool velvet coal garbage trash wood paper iron lightning thunder sunshine sunlight air fire smoke steam dust rust mold bacon rice bread beer coffee tea poison "
    "furniture music art jewelry death hell heaven love war work poverty hunger pain sleep darkness daylight cement concrete leather fur ham jam syrup".split()
)


def worded(thing: str, quality: str, rng: random.Random) -> str:
    last = thing.split()[-1]
    name = thing if last in MASS or (last.endswith("s") and not last.endswith(("ss", "us"))) else ("an " if thing[0] in "aeiou" else "a ") + thing
    lead = rng.choices(list(WORDED), list(WORDED.values()))[0]
    return {"": thing, "a": name, "like": f"like {name}", "as": f"as {quality} as {name}"}[lead]


def opening(start: Start) -> str:
    many = start[1] != "news" and any(one in memory().ids for one in singulars(start[1]))
    return f"The {start[0]} {start[1]} {'are' if many else 'is'}..."


def engine(start: Start) -> list[str]:
    return [x.thing for x in liken.imagine(memory(), *asked(start), IDEAL["like"], enough=FIRST)]


def simulated(start: Start) -> list[str]:
    m, mind = memory(), random.Random(f"blind {start}")
    return [x.thing for _ in range(FEW) for x in liken.imagine(m, *asked(start), person(mind), rng=mind, enough=1)]


def less_sure(start: Start) -> list[str]:
    """Things that come to mind, and that the engine finds too little or barely enough sense in."""
    m, first, (quality, topic) = memory(), engine(start), asked(start)
    field = sorted({t for way in liken.fields(m, quality, topic).values() for t in way if 0.35 <= liken.works(m, quality, t) <= 0.75 and m.texts[t] not in first})
    return [m.texts[t] for t in random.Random(f"less sure {start}").sample(field, min(3, len(field)))]


class Lines(dict):
    """(beginning, text): what it is. A thing gets one line per beginning, whoever named it."""

    def __init__(self, rng: random.Random):
        self.rng = rng

    def name(self, start: Start, thing: str, source: str, place: int = 0) -> None:
        text = opening(start)
        line = next((k for (o, _), k in self.items() if o == text and k.get("thing") == thing), None)
        if line is None:
            line = self.setdefault((text, worded(thing, start[0], self.rng)), {})
            line |= {"thing": thing, "from": [], "sure": liken.works(memory(), asked(start)[0], memory().ids[thing])}
        line["from"].append([source, place])

    def speak(self, start: Start, **sources) -> None:
        for source, things in sources.items():
            for place, thing in enumerate(things(start)):
                self.name(start, thing, source.replace("_", " "), place)


def beginnings(confirm: bool, some: slice) -> list[tuple[Start, str, str]]:
    """Each with another quality, with what somebody found so and what somebody took for the opposite."""
    m, by = memory(), collections.defaultdict(lambda: (set(), set()))
    for x in likenesses(m, confirm):
        by[m.texts[x.quality], m.texts[x.topic]][x.so].add(m.texts[x.thing])
    rng, out = random.Random("fresh beginnings"), {}
    order = sorted(s for s, (not_so, so) in by.items() if so - not_so and not_so - so and not RUDE.search(" ".join([*s, *so, *not_so])))
    for start in rng.sample(order, len(order)):
        not_so, so = by[start]
        out.setdefault(start[0], (start, rng.choice(sorted(so - not_so)), rng.choice(sorted(not_so - so))))
    return list(out.values())[some]


def make(part: str, before: Path | None) -> None:
    rng, lines = random.Random(f"blind likes {part}"), Lines(random.Random(f"blind likes {part}, how they are worded"))
    others = {"simulated_people": simulated} if part == "fresh" else {"less_sure": less_sure}
    chosen = beginnings(*PARTS[part])
    if before:
        jobs = [("liked", list(start), 1, 0, FIRST) for start, _, _ in chosen]
        then = {tuple(job[1]): said for job, said in zip(jobs, older(SIXTH, before.resolve(), jobs).values())}
        others["the_sixth_round's_engine"] = then.__getitem__
    for start, right, wrong in chosen:
        lines.speak(start, engine=engine, **others)
        lines.name(start, right, "people's things")
        lines.name(start, wrong, "the opposite")
    write_down(f"likes {part}", lines, (folder("likes confirm") / "anchors.tsv").read_text(encoding="utf-8"), rng)


def read(part: str) -> dict:
    """The share that makes sense by who said it. A rater counts who tells people's things from the opposite."""
    key, raters = marked(f"likes {part}")
    fits = [mean(r[i][0] for r in raters) for i in range(len(key))]
    groups = collections.defaultdict(lambda: collections.defaultdict(list))  # source, beginning: does it make sense
    alone = [collections.defaultdict(list) for _ in raters]  # the same for one rater
    surer = collections.defaultdict(list)  # beginning: how sure the engine was of an idea, less whether it makes sense
    for i, k in enumerate(key):
        for source in dict.fromkeys(s for s, _ in k["from"]):
            groups[source][k["object"]].append(fits[i])
            for r, by in zip(raters, alone):
                by[source].append(r[i][0])
        if any(s == "engine" for s, _ in k["from"]):
            surer[k["object"]].append(k["sure"] - fits[i])
    flat = lambda c: mean(x for g in c for x in g)
    ahead = lambda c: flat([a for a, _ in c]) - flat([b for _, b in c])
    return {
        "lines": len(key), "beginnings": len({k["object"] for k in key}),
        "each rater tells people's things from the opposite": [(mean(by["people's things"]) + 1 - mean(by["the opposite"])) / 2 for by in alone],
        "between raters": {"fits": correlation([(a[0], b[0]) for a, b in zip(*raters)]), "original": correlation([(a[1], b[1]) for a, b in zip(*raters)])},
        "makes sense": {s: [sum(map(len, by.values())), *interval(list(by.values()), flat)] for s, by in groups.items()},
        "by rater": {s: [mean(by[s]) for by in alone] for s in groups},
        "the engine minus": {s: interval([(x, groups[s][o]) for o, x in groups["engine"].items() if o in groups[s]], ahead) for s in groups if s != "engine"},
        "how sure the engine is of its ideas, minus how many make sense": interval(list(surer.values()), flat),
        "marks": [[k["object"], k["thing"], k["from"], *(r[i] for r in raters)] for i, k in enumerate(key)],
    }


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
    parser.add_argument("part", nargs="?", choices=PARTS, default="fresh")
    parser.add_argument("--before", type=Path, help="the memory file of the sixth round's engine")
    args = parser.parse_args()
    if args.step == "make":
        make(args.part, args.before)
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
