"""Creative thinking checked again after two reviews: fair terms, plain baselines, and numbers the write-up had left out.

    python bench/creative_checks.py            everything, written to runs/creative/checks.json
    python bench/creative_checks.py belongs    a part

All of it looks at parts that had been read before, so these are checks of what was said and no tests. Needs numpy. The
first engine is the one of commit 8992aac; its first twenty ideas are kept in runs/creative/first_engine.json.
"""

import argparse
import collections
import json
import math
import random
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
import creative_like
import creative_own
import creative_repair
import creative_rounds
from blind_rating import marked, on_scale
from creative_answers import UNSEEN
from creative_settings import marks
from run_creative import (
    IDEAL, OUT, by_rank, centred, commonest, correlation, gain_for, gaps, half_and_half, measure_cut, measure_later, measure_life, measure_uses,
    memory, named, own_and_other, rate, rounded, slope, solve, spread, stream, things_in, under_curve,
)

from brain.calc.creative import free, link, uses
from brain.calc.creative.people import person
from brain.calc.creative.think import Mind

mean = statistics.fmean
JOBS = 4


def stored(name: str) -> dict:
    return json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))


def common(lists: dict[str, list[int]]) -> float:
    """Of twenty ideas, how many two lists share."""
    return mean(len(set(lists[a]) & set(lists[b])) / 20 for a in lists for b in lists if a < b)


# ---- H1 on fair terms


def belongs(pool) -> dict:
    """The people of every object are cut in two at random, again and again. One part gives people's lists, and every list, of
    people or not, is looked up in what the other part named, for its own object and for the other fourteen."""
    m = memory()
    said = cr_data.fifteen(m.find)
    told = things_in((u.object, u.person, u.answer) for u in said)
    score = {(u.object, u.person): u.score for u in said}  # one answer each: nobody is named in this set
    ids = lambda lists: {o: [m.ids[t] for t in lists[o]] for o in told}
    plain = {o: sorted(((t, n) for t, n in m.served("text", m.find(o)).items() if t in m.things), key=lambda x: (-x[1], x[0]))[:20] for o in told}
    machine = {
        "engine in use": ids(stored("confirm")["belongs"]["ideas"]), "first engine": ids(stored("first_engine")),
        "what most texts say of the object": {o: [t for t, _ in row] for o, row in plain.items()}, "the fixed list": {o: commonest() for o in told},
    }

    def cut(seed: int, part: float) -> dict[str, list[tuple[float, float]]]:
        rng, rest, lists = random.Random(seed), {}, {"people's commonest": {}, "people's best rated": {}, "any answers of people": {}}
        for o, things in told.items():
            who = sorted({w for s in things.values() for w in s})
            ask = set(rng.sample(who, round(len(who) * part)))
            mine = {t: s & ask for t, s in things.items() if s & ask}
            rest[o] = {t for t, s in things.items() if s - ask}
            lists["people's commonest"][o] = sorted(mine, key=lambda t: (-len(mine[t]), rng.random()))[:20]
            lists["people's best rated"][o] = sorted(mine, key=lambda t: (-mean(score[o, w] for w in mine[t]), rng.random()))[:20]
            lists["any answers of people"][o] = rng.sample([t for t, s in mine.items() for _ in s], min(20, len(ask)))
        share = lambda row, o: mean(t in rest[o] for t in row)
        return {k: [(share(row[o], o), mean(share(row[o], p) for p in told if p != o)) for o in sorted(told)] for k, row in (machine | lists).items()}

    def summed(part: float, seeds: int) -> tuple[dict, dict]:
        cuts = [cut(s, part) for s in range(seeds)]
        by = {k: [tuple(mean(c[k][n][i] for c in cuts) for i in (0, 1)) for n in range(len(told))] for k in cuts[0]}
        gap = lambda row: mean(a - b for a, b in row)
        people = [gap(c["people's commonest"]) for c in cuts]
        return by, {k: {
            "own": mean(a for a, _ in row), "other": mean(b for _, b in row), "belongs": gap(row), "belongs 95%": spread(row, gap),
            "part of people's commonest": gap(row) / mean(people), "cuts in which it reaches half of them": mean(gap(c[k]) >= p / 2 for c, p in zip(cuts, people)),
        } for k, row in by.items()}

    by, halves = summed(0.5, 200)
    minus = lambda a, b: [(x[0] - x[1]) - (y[0] - y[1]) for x, y in zip(by[a], by[b])]
    against = {f"engine in use minus {k}": minus("engine in use", k) for k in ("first engine", "what most texts say of the object")}
    now, first, fixed = (own_and_other(machine[k], told) for k in ("engine in use", "first engine", "the fixed list"))
    ahead = [(a - b) - (c - d) for (a, b), (c, d) in zip(now, first)]
    return {
        "halves": halves, **{k: [mean(d), *spread(d, mean)] for k, d in against.items()},
        "engine in use as a part of people's commonest, lists from": {str(p): summed(p, 60)[1]["engine in use"]["part of people's commonest"] for p in (0.5, 0.33, 0.2)},
        "in common": {k: common(v) for k, v in machine.items() if k != "the fixed list"},
        "first engine as H1 was measured": {
            "own": mean(a for a, _ in first), "other": mean(b for _, b in first), "belongs": mean(a - b for a, b in first),
            "95%": spread(first, lambda r: mean(a - b for a, b in r)), "the fixed list named": mean(a for a, _ in fixed),
            "engine in use minus first engine": [mean(ahead), *spread(ahead, mean)],
        },
    }


def flaw(pool) -> dict:
    """The table that showed the flaw of the first engine: named for the object, for the others, and what two lists share."""
    m, out = memory(), {}
    choosing, six = {o: t for o, t in named(False).items() if o != "backpack"}, named(True)
    count: collections.Counter = collections.Counter()
    for things in choosing.values():
        for t, who in things.items():
            count[t] += math.log1p(len(who))
    top = lambda c: [t for t, n in sorted(c.items(), key=lambda x: (-x[1], x[0])) if t in m.things and n > 1e-9][:20]
    for name, told in (("choosing objects", choosing), ("six confirming objects", six)):
        lists = {o: [m.ids[t] for t in stored("first_engine")[o]] for o in told}
        rows = own_and_other(lists, told)
        less = lambda o: count - collections.Counter({t: math.log1p(len(w)) for t, w in told[o].items()}) if name == "choosing objects" else count
        people, theirs = [half_and_half(told, seed) for seed in range(20)], []
        for seed in range(20):
            rng, tops = random.Random(seed), {}
            for o, things in told.items():
                who = sorted({w for s in things.values() for w in s})
                half = set(rng.sample(who, len(who) // 2))
                tops[o] = sorted((t for t, s in things.items() if s & half), key=lambda t: (-len(things[t] & half), rng.random()))[:20]
            theirs.append(common(tops))
        out[name] = {
            "own": mean(a for a, _ in rows), "other": mean(b for _, b in rows), "in common": common(lists),
            "the fixed list named": mean(mean(t in told[o] for t in top(less(o))) for o in told),
            "people, own and other": [mean(c) for c in zip(*people)], "people in common": mean(theirs),
        }
    return out


# ---- the second reading without what the memory knew of its objects


@contextmanager
def forgetting(objects):
    """The memory without what people said of these objects."""
    m = memory()
    everything = m.served_by["people"]
    m.served_by["people"] = tuple(i for i in everything if m.texts[i] not in objects)
    clear = lambda: [f.cache_clear() for f in (uses.likest, uses.carried, uses.fields, uses.clues, marks)]
    clear()
    try:
        with ProcessPoolExecutor(JOBS) as pool:  # its workers start here, with the smaller memory
            yield pool
    finally:
        m.served_by["people"] = everything
        clear()


def unseen(pool) -> dict:
    """C1, F1, F3 and G1 of the engine in use on the six objects of the first confirmation, when it has never heard of them."""
    keep = lambda got, *names: {n: got[n] for n in names}
    with forgetting(UNSEEN) as fresh:
        got = keep(measure_uses(fresh, True), "C1 hits", "best list hits", "objects above it") | keep(measure_later(fresh, True), "F1 model", "F1 model 95%")
        got |= keep(measure_cut(fresh, True), "F3 own measure hurt most") | keep(measure_life(fresh, True), "G1 model", "G1 model 95%")
        many = list(fresh.map(stream, [(o, s) for o in (*UNSEEN, "bowl") for s in range(400)], chunksize=20))
        got["F1 model, 400 people"] = by_object(many, 400)
        table = creative_repair.settings(creative_repair.Tables(fresh))
    got["the rule for the last settings picks"] = next(iter(table))
    return got


# ---- quality: who says it, and who is it compared with


def day(job: tuple[str, int]) -> list[tuple[str, str]]:
    object, seed = job
    m, rng = memory(), random.Random(f"quality {object} {seed}")
    return [(object, i.thing) for i in uses.imagine(m, m.find(object), person(rng), 60, rng, enough=20)]


def quality(pool) -> dict:
    """The good ideas are those of the thinker without limits. What do simulated people reach by the same marks? On the fifteen
    the raters' marks count where there are any, else what the marks for the choosing objects let expect."""
    m, out = memory(), {}
    key, raters = marked("fifteen")
    works, new = on_scale(key, raters, [i for i, k in enumerate(key) if "people" in k])
    rated = {(k["object"], k["thing"]): (w, n, float(w == 1 and n > 0)) for k, w, n in zip(key, works, new) if "from" in k}
    for part, objects, known in (("choosing objects", marks().objects, {}), ("the fifteen", cr_data.FIFTEEN, rated)):
        ideal = [(o, i.thing) for o in objects for i in uses.imagine(m, m.find(o), IDEAL, enough=20)]
        people = [x for ideas in pool.map(day, [(o, s) for o in objects for s in range(60)], chunksize=20) for x in ideas]
        for who, ideas in (("without limits", ideal), ("simulated people", people)):
            got = [known.get(x) or marks().of(*x) for x in ideas]
            out[f"{part}, {who}"] = dict(zip(("works", "original", "both"), map(mean, zip(*got)))) | {
                "marked by raters": mean(x in known or x in marks().known for x in ideas), "both, by the model of the marks": mean(marks().guess(*x)[2] for x in ideas),
            }
    return out


def sample(pool) -> dict:
    """The engine's twenty are its best, the answers of people in the blind lists an even sample. How good are people's better ones?"""
    out = {}
    for part in ("confirm", "fifteen"):
        key, raters = marked(part)
        told = collections.defaultdict(list)
        for i, k in enumerate(key):
            if "people" in k:
                told[k["object"]].append(i)
        works, new = on_scale(key, raters, [i for row in told.values() for i in row])
        row = lambda which: {"lines": len(which), "works": mean(works[i] for i in which), "original": mean(new[i] for i in which), "both": mean(works[i] == 1 and new[i] > 0 for i in which)}
        best = lambda share: [i for rows in told.values() for i in sorted(rows, key=lambda i: -key[i]["people"])[: max(1, round(len(rows) * share))]]
        engine = [i for i, k in enumerate(key) if any(s == "mind" for s, _ in k.get("from", ()))]
        out[part] = {"engine": row(engine)} | {f"people, best {share:.0%}": row(best(share)) for share in (1.0, 0.5, 0.25)}
        good = lambda i: float(works[i] == 1 and new[i] > 0)
        pairs = [([good(i) for i in engine if key[i]["object"] == o], [good(i) for i in rows]) for o, rows in sorted(told.items())]
        ahead = lambda c: mean(x for a, _ in c for x in a) - mean(x for _, b in c for x in b)
        out[part]["both, engine minus people"] = [ahead(pairs), *spread(pairs, ahead)]
    return out


def kept(pool) -> dict:
    """The search was changed after the fifteen objects had been rated blind. How many of the first twenty ideas for each are
    still among those that were marked, and what are their marks?"""
    m, (key, raters) = memory(), marked("fifteen")
    works, new = on_scale(key, raters, [i for i, k in enumerate(key) if "people" in k])
    line = {(k["object"], k["thing"]): i for i, k in enumerate(key) if any(source == "mind" for source, _ in k.get("from", ()))}
    ideas = [(o, idea.thing) for o in sorted({o for o, _ in line}) for idea in uses.imagine(m, m.find(o), IDEAL, enough=20)]
    had = [line[x] for x in ideas if x in line]
    return {
        "ideas": len(ideas), "marked then": len(had), "works": mean(works[i] for i in had), "original": mean(new[i] for i in had),
        "works and is new": mean(works[i] == 1 and new[i] > 0 for i in had),
    }


def likenesses(pool) -> dict:
    """The confirming half of the likenesses once more. After it had been read, ten more names of persons by sex, kin, people
    or faith were taken out of what can be said."""
    agree, stages = creative_like.measure_agree(pool, True), creative_like.measure_stages(pool, True)
    return {
        "L1": agree["L1"], "L2": creative_like.measure_judge(pool, True)["L2"], "L3": creative_like.measure_marks(pool, True)["L3 far from the topic"],
        "L4 lost": agree["L4 lost"], "L4 95%": agree["L4 95%"], **{k: v for k, v in stages.items() if k.startswith("had lost")},
    }


def carried(pool) -> dict:
    """The ideas for the fifteen that no text says of the object against the others, with intervals over the objects."""
    m, (key, raters) = memory(), marked("fifteen")
    works, new = on_scale(key, raters, [i for i, k in enumerate(key) if "people" in k])
    rows = collections.defaultdict(lambda: ([], []))
    for i, k in enumerate(key):
        if any(s == "mind" for s, _ in k.get("from", ())):
            told = m.served("text", m.find(k["object"])).get(m.ids[k["thing"]], 0)
            rows[k["object"]][bool(told)].append((works[i], new[i], float(works[i] == 1 and new[i] > 0)))
    gap = lambda n: lambda c: mean(x[n] for none, _ in c for x in none) - mean(x[n] for _, some in c for x in some)
    groups = list(rows.values())
    return {"ideas": sum(len(none) for none, _ in groups)} | {k: [gap(n)(groups), *spread(groups, gap(n))] for n, k in enumerate(("works", "original", "both"))}


def signals(pool) -> dict:
    """Where the six signals of the judge stand among all combinations. The ways for uses are in rounds.json."""
    rows, mine = creative_rounds.judge_rounds()["rows"], "dist + known + content + conc + fits + ridge"
    return {"combinations": len(rows), "the judge's six": next(r[1:] for r in rows if r[0] == mine)} | {
        f"best {name}": max(rows, key=lambda r: r[n]) for n, name in ((1, "within objects"), (2, "over all answers together"))
    }


def form(pool) -> dict:
    """How many lines of a blind list one sorts rightly into engine and people by a look at their form."""
    out = {}
    for part in ("confirm", "fifteen", "moved"):
        key, _ = marked(part)
        machine = [not ("people" in k or any(f[0] == "people" for f in k.get("from", ()))) for k in key]
        rules = {"a or an and up to two words": re.compile(r"an? \S+( \S+)?$"), "one word": re.compile(r"\S+$"), "up to two words": re.compile(r"\S+( \S+)?$")}
        right = {name: mean(bool(rule.match(k["text"])) == who for k, who in zip(key, machine)) for name, rule in rules.items()}
        out[part] = {"lines of engines and lists": mean(machine), **right}
    return out


# ---- the judge


def words(pool) -> dict:
    """What the number of words alone does for B1, B2, B3 and H5."""
    count = lambda text: float(len(text.split()))
    bowl = cr_data.bowl()
    suits = [s for _, s in pool.map(rate, [("bowl", a) for a, _ in bowl], chunksize=50)]
    rows = [(count(a), s, min(x) > 0, max(x) == 0) for (a, x), s in zip(bowl, suits)]

    def area(rows, which: int, wrong=lambda r: r[3]) -> list[float]:
        yes, no, rng = [r[which] for r in rows if r[2]], [r[which] for r in rows if wrong(r)], random.Random(0)
        curve = sorted(under_curve(rng.choices(yes, k=len(yes)), rng.choices(no, k=len(no))) for _ in range(500))
        return [under_curve(yes, no), curve[12], curve[487], len(yes), len(no)]

    single = [r for r in rows if r[0] == 1]
    rated = {"B1": [(count(u.answer), u.score) for u in cr_data.uses(True)], "B2": [(count(a), mean(x)) for a, x in bowl], "H5": [(count(u.answer), u.score) for u in cr_data.fifteen(memory().find)]}
    return {
        "correlation of people's rating with the number of words": {k: correlation(v) for k, v in rated.items()},
        "B3 the judge": area(rows, 1), "B3 the number of words": area(rows, 0), "B3 the judge, answers of one word": area(single, 1),
        "B3 the judge, one rater said invalid": area(rows, 1, lambda r: not r[2]),
        "one word, of the valid and of the invalid": [mean(r[0] == 1 for r in rows if r[which]) for which in (2, 3)],
    }


# ---- link


def wrong(pool) -> dict:
    """A3 when two commonest wrong answers tie."""
    problems = [p for p in cr_data.problems(True) if p.wrong]
    hit = [[w in g["guesses"] for w in p.wrong] for p, g in zip(problems, pool.map(solve, problems))]
    return {"problems": len(hit), "with a tie": sum(len(h) > 1 for h in hit), "any of the tied counts": mean(any(h) for h in hit), "each counts by its share": mean(map(mean, hit)), "without the ties": mean(h[0] for h in hit if len(h) == 1)}


TIMES = (4, 8, 16, 32, 64, 128)


def by_time(problem: cr_data.Problem) -> list[float]:
    m, right = memory(), [0] * len(TIMES)
    for n in range(100):
        rng = random.Random(f"clock {' '.join(problem.cues)} {n}")
        found = link.guess(m, problem.cues, person(rng), TIMES[-1], rng, 1)
        at = next((f.time for f in found if f.said and m.texts[f.word] == problem.answer), math.inf)
        for k, t in enumerate(TIMES):
            right[k] += at <= t
    return [r / 100 for r in right]


def clock(pool) -> dict:
    """How many problems simulated people solve in so many turns. 16 are half a minute, which was set on the choosing part."""
    return {name: dict(zip(map(str, TIMES), map(mean, zip(*pool.map(by_time, cr_data.problems(confirm), chunksize=8))))) for name, confirm in (("choosing", False), ("confirming", True))}


# ---- first words and ten words


def baselines(pool) -> dict:
    """E1 and D1 without any model: what the choosing half of people says of the confirming half."""
    learn, test = gaps(False), gaps(True)
    before, after = ({k: mean(v.values()) for k, v in part.items()} for part in (learn, test))
    model = {k: mean(free.farness(memory(), c, gain_for(before[k], list(learn[k]))) for c in test[k]) for k in test}
    asked = {q: mean(v for (_, a), v in before.items() if a == q) for q in {q for _, q in before}}
    row = lambda guess: {"mean error": mean(abs(guess[k] - after[k]) for k in after), "order": by_rank([(after[k], guess[k]) for k in sorted(after)])}
    ten = [[s for s, _ in cr_data.ten_words(confirm)] for confirm in (False, True)]
    return {
        "E1 the model": row(model), "E1 cells in which the model is too far": sum(model[k] > after[k] for k in after),
        "E1 the means of the choosing half as they are": row(before), "E1 one number for each question": row({k: asked[k[1]] for k in after}),
        "D1 mean and spread of the choosing half": [mean(ten[0]), statistics.stdev(ten[0])], "D1 of the confirming half": [mean(ten[1]), statistics.stdev(ten[1])],
    }


# ---- later ideas, one mind, and how often to judge


def flat(rows) -> float | None:
    return slope([p for r in rows for p in r])


def by_object(made: list, people: int) -> dict[str, float]:
    objects = (*UNSEEN, "bowl")
    rows = {o: [centred(r) for r in made[n * people:(n + 1) * people] if len(r) > 1] for n, o in enumerate(objects)}
    return {"all": flat([r for v in rows.values() for r in v])} | {o: flat(r) for o, r in rows.items()}


def later(pool) -> dict:
    """F1: people object by object, the model object by object, and where in the row of ideas the rise lies."""
    out = {}
    for part, confirm in (("choosing objects", False), ("confirming objects", True)):
        said = collections.defaultdict(lambda: collections.defaultdict(list))
        for u in cr_data.uses(confirm):
            if u.place and u.place <= 12 and u.object != "backpack":
                said[u.object][u.person].append((u.place, u.score))
        rows = {o: [centred(r) for r in p.values() if len(r) > 1] for o, p in said.items()}
        rest = [centred(late) for p in said.values() for r in p.values() if len(late := [x for x in r if x[0] >= 3]) > 1]
        lists = [r for v in rows.values() for r in v]
        out[f"people, {part}"] = {
            "lists": len(lists), "slope": flat(lists), "95% over people": spread(lists, flat),
            "95% over objects": spread(sorted(rows.items()), lambda c: flat([r for _, v in c for r in v])),
            "by object": {o: [len(v), flat(v)] for o, v in sorted(rows.items())}, "from the third idea on": [flat(rest), *spread(rest, flat)],
        }
    out["model, six objects"] = {str(n): by_object(list(pool.map(stream, [(o, s) for o in (*UNSEEN, "bowl") for s in range(n)], chunksize=20)), n) for n in (100, 400)}
    place = stored("own")["order"]["half 1"]["originality by place"]
    out["model, 153 objects"] = {
        "slope of the means": slope(centred(list(enumerate(place, 1)))), "from the third idea on": slope(centred(list(enumerate(place[2:], 3)))),
        "part of the rise between the second and the third idea": (place[2] - place[1]) / (place[-1] - place[0]),
    }
    return out


def traits(pool) -> dict:
    """G1 of people: how many they are and how sure the correlations."""
    out, rows = {}, {confirm: cr_data.traits(confirm) for confirm in (False, True)}
    for name, a, b in (("uses and apart", 1, 0), ("apart and link", 0, 2), ("uses and link", 1, 2)):
        for part, which in (("choosing half", rows[False]), ("confirming half", rows[True]), ("all", rows[False] + rows[True])):
            pairs = [(r[a], r[b]) for r in which if r[a] is not None and r[b] is not None]
            r, wide = correlation(pairs), 1.96 / math.sqrt(len(pairs) - 3)
            out.setdefault(name, {})[part] = [r, math.tanh(math.atanh(r) - wide), math.tanh(math.atanh(r) + wide), len(pairs)]
    return out


def alternate(job: tuple[str, int, float, int, int]) -> float:
    object, batch, cost, seed, long = job
    m, rng = memory(), random.Random(f"switch {object} {seed}")
    mind = Mind(gain=1.4, reach=batch, strict=0.5, hold=0.5)
    return sum(creative_own.good(object, i.thing)[1] for i in uses.imagine(m, m.find(object), mind, int(long // (batch + cost)), rng))


def balance(pool) -> dict:
    """The best share of the time for bringing things to mind, for dearer and cheaper judgings than those of the first look."""
    out = {}
    for cost, long in ((0.1, 60), (0.25, 60), (1, 120), (8, 120), (16, 240), (32, 480)):
        got = {b: mean(pool.map(alternate, [(o, b, cost, s, long) for o in marks().objects for s in range(15)], chunksize=15)) for b in creative_own.BATCHES}
        best = max(got, key=got.get)
        out[f"a judging costs {cost}"] = {"things per judging": best, "share of the time": best / (best + cost)} | {f"lost at {b}": 1 - got[b] / got[best] for b in (1, 40)}
    return out


CHECKS = {
    "belongs": belongs, "flaw": flaw, "unseen": unseen, "quality": quality, "sample": sample, "kept": kept, "carried": carried, "form": form, "signals": signals, "words": words, "wrong": wrong,
    "clock": clock, "baselines": baselines, "later": later, "traits": traits, "balance": balance, "likenesses": likenesses,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="*", choices=[*CHECKS, []], help="all when none is named")
    args = parser.parse_args()
    path = OUT / "checks.json"
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for name in args.what or CHECKS:
        start = time.time()
        with ProcessPoolExecutor(JOBS) as pool:
            out[name] = rounded(CHECKS[name](pool))
        path.write_text(json.dumps({k: out[k] for k in CHECKS if k in out}, indent=1) + "\n", encoding="utf-8")
        print(f"== {name}, {time.time() - start:.0f} s")
        for k, v in out[name].items():
            print(f"   {k}: {json.dumps(v)}")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
