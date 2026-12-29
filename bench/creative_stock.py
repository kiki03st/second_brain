"""What three small open language models say of the ideas for the commonest objects, one by one: brain/data/creative/tried.tsv.

    python bench/creative_stock.py pairs [N]             which ideas for the N commonest objects deserve a mark of their own
    python bench/creative_stock.py mark MODEL.gguf       a model marks all of them, or with --own only what the thinker would say or might
    python bench/creative_stock.py mark MODEL.gguf --of FIRST    each of the others those that the first says yes to
    python bench/creative_stock.py table                 writes the table anew: build the memory again
    python bench/creative_stock.py people LIST           where people's own answers in a blind list lie beside it, to runs/creative/stock.json: PEOPLES and FRESH in `uses`
    python bench/creative_stock.py pairs --again         and what else then? `mark` with --again asks that, the first of all, the others
                                                         of what the first says a clear yes to; then `table` and the memory once more

The judge of use learned from marks for other objects, and what it finds best out of hundreds holds its mistakes, too (the fifteenth
round of docs/bench/creativity_criteria.md). People know from handling a brick what it does as. So for common objects the engine has it by
heart: for each what the thinker might say, what the judge is surest of, and what simulated people say. The objects are chosen by how many
texts say that they served as something, and no test had a say in it. The judge learns from these marks and is a better one then. So it
is asked again, for things nobody was asked about that it is sure of and that people would find more original than what they say themselves.

Needs numpy, and `mark` llama-cpp-python. What the models said stays in .cache/creative/test/model until `table`.
"""

import argparse
import collections
import json
import math
import random
import statistics
import sys
import time
import zipfile
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import numpy as np

import blind_rating
import cr_data
import creative_model
from build_creative import TRIED, noun_senses, said_of, together
from creative_answers import KEPT, ratings
from creative_answers import thing as named_by
from creative_good import OBJECTS
from creative_teachers import ASKED, keep, kept
from run_creative import OUT, memory, rounded

import brain.create as create
from brain.calc.creative import uses
from brain.calc.creative.people import person
from brain.calc.creative.think import soft
from brain.calc.creative.words import PERSONS, UNSAID

PLACES = frozenset("""person;animal;body part;location;building;room;facility;geological formation;body of water;region;area;establishment;structure;institution;social group;organization;way;weather;
    phenomenon;sound;time period;event;act""".replace("\n    ", "").split(";"))  # nobody asks what else one could use it as
HANDLED = frozenset("""instrumentality;covering;commodity;food;foodstuff;material;fabric;natural object;plant;plant part;strip;article;decoration;cord;sheet;block;substance;cushion;fastener;line;paper;creation;card;
    coin;currency;toy;ware;padding""".replace("\n    ", "").split(";"))
THINGS = frozenset(("hanger", "ruler", "nail"))  # first of all a person or a part of the body to WordNet
TOLD, CLEAR = 40, 4.4  # texts that say what it served as, and how clearly one pictures it
STRICT, LOOSE = 0.8, 0.55  # how sure the judge is of what the thinker says, and of what it might say
BEST, NEXT, SUREST, SAID, CROWD, EACH = 14, 18, 14, 44, 40, 5  # so many of each kind, the last from so many simulated people with so many ideas each
OWN = BEST + NEXT  # what the thinker would say and what it might stands first in a pool, and is no more than this
YES, CLEARLY = 0.0, 3.0  # the odds from which on the first model is said to approve, and to approve clearly
MORE = 40  # things a second round asks about that the first did not
RATERS = ("gemma-4-E4B_q4_0-it", "Ministral-3-8B-Instruct-2512-Q4_K_M", "SmolLM3-Q4_K_M")
NOTICE = (
    "# How sure three small language models are that the object would do as the thing, in odds: Gemma 4 E4B, and Ministral 3 8B and SmolLM3 3B of\n"
    "# what the first says yes to. All are published under the Apache License 2.0. Made by bench/creative_stock.py. object, then every thing with the marks.\n"
)


def objects(n: int) -> list[str]:
    """The commonest things one can handle: those of which the most texts say that they served as something."""
    m, (first, senses) = memory(), noun_senses(zipfile.ZipFile(cr_data.SRC.parent / "src" / "wordnet.zip"))

    @lru_cache(None)
    def above(s: str) -> frozenset[str]:
        return frozenset({s}).union(*(above(k) for how, k in senses[s][1] if how == "@"))

    def handled(s: str) -> bool:
        over = {senses[a][0][0] for a in above(s)}
        return bool(over & HANDLED) and not over & PLACES

    def stands_for_a_thing(name: str) -> bool:
        meant = first.get(name, [])[:3]
        return bool(meant) and (handled(meant[0]) or any(map(handled, meant)) and (name in THINGS or not {senses[a][0][0] for a in above(meant[0])} & PLACES))

    no, out = PERSONS | UNSAID | create.LANDS | create.PEOPLES | create.NO_OBJECTS, []
    for name, i in m.ids.items():
        clear = m.conc[i] or 0
        told = sum(m.served("text", i).values()) if name not in no and (clear >= CLEAR or not clear and " " in name) else 0
        if told >= TOLD and stands_for_a_thing(name):
            out.append((told, name))
    return [name for _, name in sorted(out, reverse=True)][:n]


def pool(object: str) -> list[str]:
    """What the thinker would say, what it might if the judge were wrong, what the judge is surest of, and what simulated people say."""
    m = memory()
    o = m.find(object)
    every = {t for field in uses.fields(m, o).values() for t in field if m.texts[t] not in UNSAID}
    works, worth = ({t: of(m, o, t) for t in every} for of in (lambda *use: soft(uses.odds(*use)), uses.worth))
    dear, sure = sorted(every, key=lambda t: -worth[t]), sorted(every, key=lambda t: -works[t])
    crowd: collections.Counter = collections.Counter()
    for n in range(CROWD):
        rng = random.Random(f"stock {object} {n}")
        crowd.update({x.thing for x in uses.imagine(m, o, person(rng), rng=rng, enough=EACH)})
    own = [t for t in dear if works[t] >= STRICT][:BEST] + [t for t in dear if LOOSE <= works[t] < STRICT][:NEXT] + sure[:SUREST]
    return list(dict.fromkeys([m.texts[t] for t in own] + [thing for thing, _ in crowd.most_common(SAID)]))


def anew(object: str, before: Sequence[str]) -> list[str]:
    """Of what people would find more original than their mean answer: what the judge is surest of by now and nobody was asked about,
    and what stood in the pool before but was not for the thinker."""
    m = memory()
    o = m.find(object)
    original = {t for field in uses.fields(m, o).values() for t in field if m.texts[t] not in UNSAID and uses.new(m, o, t) > 0}
    others = sorted((t for t in original if t not in m.tried(o)), key=lambda t: -uses.guessed(m, o, t))[:MORE]
    return list(dict.fromkeys([m.texts[t] for t in others] + [thing for thing in before[OWN:] if m.ids.get(thing) in original]))


def pairs(n: int, again: bool) -> None:
    before = kept("stock")
    names = list(before) if again else objects(n)
    with ProcessPoolExecutor(4) as workers:
        out = dict(zip(names, workers.map(anew, names, before.values(), chunksize=5) if again else workers.map(pool, names, chunksize=5)))
    keep("stock again" if again else "stock", out)
    print(f"{len(out)} objects with {sum(map(len, out.values()))} things wait to be marked")


def mark(path: Path, of: str | None, own: bool, again: bool = False) -> None:
    name, asked = f"tried {path.stem}", {object: things[:OWN] if own else things for object, things in kept("stock again" if again else "stock").items()}
    if of:
        first, least = kept(f"tried {of}"), CLEARLY if again else YES
        asked = {object: [t for t in things if first[object].get(t, least) > least] for object, things in asked.items() if object in first}
    marks = kept(name)
    asked = {object: [t for t in things if t not in marks.get(object, {})] for object, things in asked.items()}
    left = [object for object, things in asked.items() if things]
    model, began, done = creative_model.Model(path) if left else None, time.time(), 0
    for some in (left[k : k + 5] for k in range(0, len(left), 5)):
        both = [(object, thing) for object in some for thing in asked[object]]
        for (object, thing), expects in zip(both, model.marks(ASKED, both)):
            marks.setdefault(object, {})[thing] = round(creative_model.odds(expects), 3)
        keep(name, marks)
        done += len(both)
        print(f"{done} of {sum(map(len, asked.values()))} pairs, {(time.time() - began) / done:.3f} s a pair", flush=True)


def table(first: str, *others: str) -> None:
    ours, theirs = kept(f"tried {first}"), [kept(f"tried {name}") for name in others]
    rows, all_ = [], 0
    for object in sorted(ours):
        said = {t: [y, *(marks[object][t] for marks in theirs if t in marks.get(object, {}))] for t, y in sorted(ours[object].items())}
        if half := [t for t, marks in said.items() if 1 < len(marks) <= len(others)]:
            raise SystemExit(f"{object} as {half[0]} is not marked by all yet")
        all_ += sum(len(marks) > 1 for marks in said.values())
        rows.append(f"{object}\t" + "\t".join(f"{t}:" + "/".join(f"{y:.1f}" for y in marks) for t, marks in said.items()) + "\n")
    TRIED.write_text(NOTICE + "".join(rows), encoding="utf-8")
    print(f"{TRIED.name}: {len(rows)} objects, {sum(map(len, ours.values()))} things, {all_} marked by all")


def beside_people(part: str) -> dict:
    """The odds of the judge that people's own answers in a blind list have by the marks of the three, and how steeply the share of them rises
    that is less sure: that of a logistic curve as wide as they are."""
    (key, raters), (start, steep) = blind_rating.marked(part, RATERS), memory().about["tried"]
    of, by = together(list(said_of(memory()).values())), collections.defaultdict(lambda: collections.defaultdict(list))
    for n, k in enumerate(key):
        for source in {s for s, _ in k["from"]}:
            by[source][k["object"]].append((of([marks[n][1] for marks in raters]) - start) / steep)
    theirs = [x for row in by["people"].values() for x in row]
    return {
        "a mark of the three on one scale, for a guess of nothing and for one more in its odds": [start, steep], "objects, answers of people": [len(by["people"]), len(theirs)],
        "their odds on the mean, and how steeply the share of them rises that is less sure": [statistics.fmean(theirs), math.pi / math.sqrt(3) / statistics.pstdev(theirs)],
        "odds on the mean by who said it": {s: statistics.fmean(x for row in rows.values() for x in row) for s, rows in by.items()},
        "people, by object": {o: statistics.fmean(row) for o, row in sorted(by["people"].items())},
    }


def beside_the_mean() -> dict:
    """How often people found a thing that they named more original than their mean answer, by what the judge of that says. Told by objects from
    whose marks it did not learn, and not by those of the sixteenth round."""
    m, named = memory(), collections.defaultdict(lambda: collections.defaultdict(list))
    middle = collections.defaultdict(list)
    for object, answer, mark in [*ratings(), *ratings(True)]:
        if object in KEPT and object not in OBJECTS:
            middle[object].append(mark)
            if (t := m.ids.get(named_by(answer, m.ids))) in m.things and m.texts[t] != object:
                named[object][t].append(mark)
    rows = [(uses.new(m, m.find(o), t), statistics.fmean(marks) > statistics.fmean(middle[o])) for o, things in named.items() for t, marks in things.items()]
    steep, start = creative_model.weights(np.array([[x] for x, _ in rows]), np.array([float(y) for _, y in rows]))
    return {"objects, things": [len(named), len(rows)], "above the mean": statistics.fmean(y for _, y in rows), "odds where the judge says 0, and how steeply they rise": [start, steep]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    lists = steps.add_parser("pairs")
    lists.add_argument("n", type=int, nargs="?", default=800)
    lists.add_argument("--again", action="store_true", help="for the same objects what the judge, taught by the first marks, is sure of")
    asks = steps.add_parser("mark")
    asks.add_argument("model", type=Path)
    asks.add_argument("--of", metavar="FIRST", help="only what this model says yes to, by its file's name without .gguf")
    asks.add_argument("--own", action="store_true", help="only what the thinker would say or might say")
    asks.add_argument("--again", action="store_true", help="the second list")
    writes = steps.add_parser("table")
    writes.add_argument("raters", nargs="*", default=RATERS, metavar="RATER", help="the first and the others, by their files' names without .gguf")
    steps.add_parser("people").add_argument("list", help="a blind list with answers of people that the three have marked")
    args = parser.parse_args()
    if args.step == "pairs":
        pairs(args.n, args.again)
    elif args.step == "mark":
        mark(args.model, args.of, args.own, args.again)
    elif args.step == "table":
        table(*args.raters)
    else:
        got = rounded({"works": beside_people(args.list), "original": beside_the_mean()})
        (OUT / "stock.json").write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(got, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
