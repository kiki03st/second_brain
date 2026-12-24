"""Ideas that belong to the object: every repair of the uses engine alone, all their combinations, and ideas of our own.

    python bench/creative_repair.py            everything, written to runs/creative/repair.json
    python bench/creative_repair.py own        a part: before, alone, together, own, settings

Needs numpy. The guesses are in docs/bench/creativity_criteria.md. Works on tables of all clues for the choosing objects,
because the engine itself would take hours for all combinations. "The engine" is that of the third round (e239318): `before`
checked then that the tables give its lists. The rounds after it search by another rule, so today that share is lower.

The measure is fair to both objects of a pair: the two lists are made without what people said about either.
"""

import argparse
import collections
import itertools
import json
import math
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]

from creative_settings import SMALL, TIE, TIED, logistic, marks, show
from run_creative import IDEAL, OUT, memory, named, rounded

from brain.calc.creative import judge, uses

BEFORE = {"told before": 1.0, "doing": 1.0, "body": 0.1, "larger": -0.2, "common": -0.2, "new": 1.25}  # and start 0.9, all times 2
OLD_WAYS = ("seen", "does", "comes", "traits")
REPAIRS = {  # name: the clues it adds, the way it adds
    "served": (("served",), "own"), "alike": (("alike",), "others"), "usual": (("usual",), None),
    "suits": (("suits",), None), "trait": (("trait",), None), "hubs": (("near z", "doing z", "body z"), None),
}
THEN = {"strict": 0.6, "always": True}  # judge and rule for switching when the ideas were tried
EVERYDAY = 400


def objects() -> list[str]:
    return marks().objects


# ---- the tables


@lru_cache(maxsize=1)
def everyday() -> list[int]:
    """Common solid things with known actions, to compare an object's ties with."""
    m = memory()
    known = [i for i in m.things if m.conc[i] >= 4.5 and m.noun[i] >= 0.5 and m.freq[i] >= 3 and m.out("act", i)]
    return sorted(known, key=lambda i: (-m.freq[i], i))[:EVERYDAY]


def shown(profile: np.ndarray) -> np.ndarray:
    return profile / (np.linalg.norm(profile, axis=-1, keepdims=True) + 1e-9)


def comes(object: int) -> dict[int, float]:
    """What the object makes people think of. A way of the engine before the repair."""
    m, out = memory(), {}
    for kind, weight in (("assoc", 5.0), ("comp", 0.3), ("rel", 0.1)):
        for links in (m.out(kind, object), m.into(kind, object)):
            for t, w in links.items():
                out[t] = out.get(t, 0.0) + weight * w
    return out


def by_meaning(object: int, source: str, power: float = uses.LIKE) -> dict[int, float]:
    """`uses.carried` where only the meaning makes two things alike."""
    m, out = memory(), {}
    near = sorted(((m.near(object, x), x) for x in m.served_by[source] if x != object), key=lambda k: (-k[0], k[1]))[: uses.NEAREST]
    whole = sum(math.exp(power * s) for s, _ in near)
    for s, x in near:
        for t, n in m.served(source, x).items():
            out[t] = out.get(t, 0.0) + math.exp(power * s) / whole * math.log1p(n)
    return out


def parts(object: int) -> dict[int, float]:
    """What the stuff and the parts of the object served as: the idea `taken apart`."""
    m, out = memory(), {}
    links = [(t, w) for kind in ("made", "part") for t, w in m.out(kind, object).items() if m.vector(t)]
    for part, w in links:
        for t, s in uses.text(m, part).items():
            out[t] = out.get(t, 0.0) + w * math.log1p(s) / len(links)
    return out


def gather(name: str) -> dict:
    """All that is known about one object."""
    m = memory()
    i = m.find(name)
    strong = {"others": by_meaning(i, "text"), "job": uses.carried(m, i, "text"), "parts": parts(i), "comes": comes(i), "traits": uses.traits(m, i)}
    said = {x: math.exp(uses.LIKE * m.near(i, x)) for x in m.served_by["people"] if x != i}
    jobs = m.jobs(i)
    return {
        "strong": strong, "said before": said, "said": {x: w * math.exp(uses.LIKE * jobs.get(x, 0.0)) for x, w in said.items()},
        "own": dict(m.served("text", i)),
    }


class Tables:
    """Clues and fields as arrays: objects by things."""

    def __init__(self, pool):
        m = memory()
        self.objects = objects()
        ids = [m.find(o) for o in self.objects]
        got = list(pool.map(gather, self.objects))
        told = {**named(False), **named(True)}
        told.pop("backpack", None)
        can = {t for g in got for field in g["strong"].values() for t in sorted(field, key=lambda t: -field[t])[:400]}
        can |= {t for g in got for t in g["own"]} | {t for x in m.served_by["people"] for t in m.served("people", x)} | {t for o in self.objects for t in told[o]}
        can |= {m.ids[t] for _, t in marks().known}
        self.things = sorted(t for t in can if t in m.things)
        place = {t: n for n, t in enumerate(self.things)}
        shape = len(ids), len(self.things)

        def spread(fields) -> np.ndarray:
            out = np.zeros(shape)
            for a, field in enumerate(fields):
                for t, v in field.items():
                    if t in place:
                        out[a, place[t]] = v
            return out

        self.fields = {k: spread([g["strong"][k] for g in got]) for k in got[0]["strong"]} | {"own": np.log1p(spread([g["own"] for g in got]))}
        self.people = list(m.served_by["people"])
        self.said = np.zeros((len(self.people), len(self.things)))
        for a, x in enumerate(self.people):
            for t, n in m.served("people", x).items():
                if t in place:
                    self.said[a, place[t]] = math.log1p(n)
        self.pull = {k: np.array([[g[k].get(x, 0.0) for x in self.people] for g in got]) for k in ("said", "said before")}
        vectors, mine = np.array([m.vector(t) for t in self.things]), np.array([m.vector(i) for i in ids])
        others = np.array([m.vector(i) for i in everyday()])
        skills, middle = np.array(list(m.skills.values())), np.array(m.about["middle"])
        do = lambda v: (v - middle) @ skills.T
        bodies = lambda which: np.array([m.body(i) for i in which])
        apart = lambda a, b: -np.linalg.norm(a[:, None] - b[None], axis=2)
        theirs = bodies(self.things)
        clue = {"near": mine @ vectors.T, "doing": shown(do(mine)) @ shown(do(vectors)).T, "body": apart(bodies(ids), theirs)}
        rest = {"near": others @ vectors.T, "doing": shown(do(others)) @ shown(do(vectors)).T, "body": apart(bodies(everyday()), theirs)}
        for k, v in rest.items():
            clue[f"{k} z"] = (clue[k] - v.mean(0)) / (v.std(0) + 1e-6)
        average, wide = do(others).mean(0), do(others).std(0)
        able, theirs_able = (do(mine) - average) / wide, (do(vectors) - average) / wide
        clue["trait"] = np.array([np.sort(np.minimum(a, theirs_able), 1)[:, -3:].mean(1) for a in able])
        same = lambda values: np.repeat(np.array(values, float)[None], len(ids), 0)
        clue |= {
            "served": self.fields["own"], "alike": np.log(0.001 + self.fields["others"]), "job": np.log(0.001 + self.fields["job"]),
            "parts": np.log(0.001 + self.fields["parts"]), "usual": same([math.log1p(m.usual[t]) for t in self.things]),
            "common": same([m.freq[t] for t in self.things]), "solid": same([m.conc[t] for t in self.things]),
            "able": np.array([[m.able(i, t) for t in self.things] for i in ids]),
            "larger": np.maximum(0, bodies(self.things)[None, :, 0] - bodies(ids)[:, None, 0]),
        }
        names = [m.texts[t] for t in self.things]
        jobs = [(o, names) for o in self.objects]
        clue["new"], clue["suits"], self.itself = (np.array(x) for x in zip(*pool.map(judged, jobs)))
        self.clue = clue
        self.like = np.maximum(0, (vectors @ vectors.T - 0.6) / 0.4)
        self.named = np.zeros(shape, bool)
        for a, o in enumerate(self.objects):
            for t in told[o]:
                if t in place:
                    self.named[a, place[t]] = True
        self.marks = [(self.objects.index(o), place[m.ids[t]], w, n) for (o, t), (w, n) in marks().known.items()]
        self.names = names

    def told(self, a: int, kind: str = "said", without: int | None = None) -> np.ndarray:
        """How much people turned things like this one into each thing, without what they said about a second object."""
        weight = self.pull[kind][a].copy()
        if without is not None and (x := memory().find(self.objects[without])) in self.people:
            weight[self.people.index(x)] = 0.0
        return weight @ self.said / weight.sum()


def judged(job: tuple[str, list[str]]) -> tuple[list[float], list[float], list[bool]]:
    object, names = job
    m = memory()
    i = m.find(object)
    chance = [judge.suits(m, i, t) for t in names]
    return [judge.new(m, i, t) for t in names], [math.log((c + 1e-6) / (1 - c + 1e-6)) for c in chance], [m.ids[t] == i or uses.itself(m, i, m.ids[t]) for t in names]


# ---- an engine out of a choice of clues and ways


class Engine:
    """Learns what works and what is worth saying from the marks of the other objects, as the real one does. `always` takes
    another way every turn."""

    def __init__(self, tables: Tables, clues, ways, told: str = "said", tie: float = 0.0, strict: float = IDEAL.strict, always: bool = False):
        self.t, self.clues, self.ways, self.kind, self.strict, self.always = tables, list(clues), ways, told, strict, always
        owner, thing, works, new = (np.array(c) for c in zip(*tables.marks))
        values = [np.log(0.01 + np.array([tables.told(a, told) for a in range(len(tables.objects))])) if c == "told" else tables.clue[c] for c in self.clues]
        x = np.stack(values, -1)
        rows = x[owner, thing]
        self.middle, self.wide = rows.mean(0), rows.std(0)
        self.x = (x - self.middle) / self.wide
        z = (rows - self.middle) / self.wide
        good, both = (works >= 0.75).astype(float), ((works >= 0.75) & (new > 0)).astype(float)
        self.rules = [(logistic(z[owner != a], good[owner != a], SMALL), logistic(z[owner != a], both[owner != a], SMALL)) for a in range(len(tables.objects))]
        for _, b in self.rules:
            for name, share in TIED.items() if tie else ():
                b[self.clues.index("job" if name == "alike" and "job" in self.clues else name)] += tie * share

    def field(self, way: str, a: int, told: np.ndarray) -> np.ndarray:
        """Which things the way brings to mind."""
        t = self.t
        strength = {
            "seen": told, "people": told, "does": np.exp(5 * (t.clue["doing"][a] - 1)), "text": t.fields["own"][a] + t.fields["job"][a],
            "own": t.fields["own"][a], "own and others": t.fields["own"][a] + t.fields["others"][a],
        }.get(way)
        strength = np.where(t.itself[a], 0.0, t.fields[way][a] if strength is None else strength)
        out = np.zeros(len(strength), bool)
        order = np.argsort(-strength, kind="stable")[: uses.WIDE]
        out[order[strength[order] > 0]] = True
        return out

    def weigh(self, a: int, told: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        x = self.x[a]
        if "told" in self.clues:
            n = self.clues.index("told")
            x = x.copy()
            x[:, n] = (np.log(0.01 + told) - self.middle[n]) / self.wide[n]
        return tuple(1 / (1 + np.exp(-(x @ b[:-1] + b[-1]))) for b in self.rules[a])

    def twenty(self, a: int, without: int | None = None) -> list[int]:
        """The first twenty ideas of the ideal thinker."""
        told = self.t.told(a, self.kind, without)
        works, worth = self.weigh(a, told)
        fields = [self.field(w, a, told) for w in self.ways]
        close, said = np.zeros(len(told)), []
        turn, paid = 0, 0.0
        for now in range(60):
            fresh = 1 - IDEAL.hold * close
            value = np.where(fields[turn % len(fields)] & (works * fresh >= self.strict), worth * fresh, 0.0)
            value[said] = 0.0
            best = int(np.argmax(value))
            if value[best] > 0:
                said.append(best)
                close = np.maximum(close, self.t.like[best])
            if len(said) == 20:
                break
            turn += self.always or value[best] <= paid / max(1, now)
            paid += value[best]
        return said


class Before(Engine):
    """The engine before the repair: one value for everything, four ways, what sixteen objects were turned into."""

    def __init__(self, tables: Tables):
        self.t, self.ways, self.kind, self.strict, self.always = tables, OLD_WAYS, "said before", 0.3, True

    def weigh(self, a: int, told: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        clue = self.t.clue | {"told before": np.repeat(np.log(0.01 + told)[None], a + 1, 0)}
        value = 1 / (1 + np.exp(-2 * (0.9 + sum(w * clue[k][a] for k, w in BEFORE.items()))))
        return value, value


# ---- measures


def belongs(e: Engine) -> dict[str, float]:
    """H1 and H2 on the choosing objects: named by people for this object, for another one, and what two lists share."""
    t, own, other, shared = e.t, [], [], []
    for a, b in itertools.combinations(range(len(t.objects)), 2):
        lists = {a: e.twenty(a, b), b: e.twenty(b, a)}
        for x, y in ((a, b), (b, a)):
            own.append(t.named[x, lists[x]].sum() / 20)
            other.append(t.named[y, lists[x]].sum() / 20)
        shared.append(len(set(lists[a]) & set(lists[b])) / 20)
    return {"own": statistics.fmean(own), "other": statistics.fmean(other), "belongs": statistics.fmean(own) - statistics.fmean(other), "in common": statistics.fmean(shared)}


def measured(e: Engine) -> dict[str, float]:
    """With what the marks say or let expect of the twenty ideas."""
    got = [marks().of(o, e.t.names[t]) + ((o, e.t.names[t]) in marks().known,) for a, o in enumerate(e.t.objects) for t in e.twenty(a)]
    works, new, both, marked = (statistics.fmean(c) for c in zip(*got))
    return belongs(e) | {"works": works, "original": new, "both": both, "marked": marked}


def which_object(t: Tables, value: np.ndarray) -> float:
    """One thing, two objects: how often the one it was named for has the higher value. Even odds are 0.5."""
    out = []
    for n in np.flatnonzero(t.named.any(0)):
        yes, no = value[t.named[:, n] & ~t.itself[:, n], n], value[~t.named[:, n] & ~t.itself[:, n], n]
        if len(yes) and len(no):
            out.append((yes[:, None] > no[None]).mean() + 0.5 * (yes[:, None] == no[None]).mean())
    return float(np.mean(out))


# ---- the parts of the bench

OLD = ("told", "doing", "body", "larger", "common", "new")
NEW = tuple(list(uses.WORKS)[1:])  # the engine as it is; its `alike` is the clue `job` here
CLUES = tuple("job" if c == "alike" else c for c in NEW)
WAYS = ("text", "people", "traits")  # those of the third round


def before(t: Tables) -> dict:
    """The old engine, the new one, the commonest things, and whether the tables do what the engine does."""
    m, now = memory(), Engine(t, CLUES, WAYS, tie=TIE)
    count = collections.Counter({n: int(k) for n, k in enumerate(t.named.sum(0))})
    fixed = {a: [n for n, _ in (count - collections.Counter({x: 1 for x in np.flatnonzero(t.named[a])})).most_common(20)] for a in range(len(t.objects))}
    return {
        "before": measured(Before(t)), "now": measured(now),
        "the commonest things": {"own": statistics.fmean(t.named[a, things].mean() for a, things in fixed.items())},
        "same as the engine": statistics.fmean(
            len({t.names[n] for n in now.twenty(a)} & {i.thing for i in uses.imagine(m, m.find(o), IDEAL, enough=20)}) / 20 for a, o in enumerate(t.objects)
        ),
    }


def combined(t: Tables, names) -> Engine:
    clues, ways = [*OLD], [*OLD_WAYS]
    for name in names:
        clues += REPAIRS[name][0]
    way = "own and others" if {"served", "alike"} <= set(names) else "own" if "served" in names else "others" if "alike" in names else None
    return Engine(t, clues, ways + [way] if way else ways, told="said before", **THEN)


def alone(t: Tables) -> dict:
    return {"nothing": measured(combined(t, ()))} | {name: measured(combined(t, (name,))) for name in REPAIRS}


def together(t: Tables) -> dict:
    rows = {" + ".join(c): measured(combined(t, c)) for n in range(1, 7) for c in itertools.combinations(REPAIRS, n)}
    return dict(sorted(rows.items(), key=lambda r: -r[1]["belongs"]))


def low_rank(t: Tables, rank: int) -> np.ndarray:
    """The idea `gaps`: what a table of low rank expects each object to serve as."""
    m = memory()
    rows, columns = {x: n for n, x in enumerate(m.served_by["text"])}, {y: n for n, y in enumerate(sorted(m.things))}
    table = np.zeros((len(rows), len(columns)), np.float32)
    for x, y, n in m.db.execute("select thing, use, n from served where source = 'text'"):
        if x in rows:
            table[rows[x], columns[y]] = math.log1p(n)
    basis = np.linalg.qr(table.T @ np.random.default_rng(0).standard_normal((len(rows), rank + 20), np.float32))[0]
    for _ in range(4):
        basis = np.linalg.qr(table.T @ (table @ basis))[0]
    small, sizes, right = np.linalg.svd(table @ basis, full_matrices=False)
    right = right[:rank] @ basis.T
    mine = [rows.get(m.find(o)) for o in t.objects]
    full = np.array([(small[r, :rank] * sizes[:rank]) @ right if r is not None else np.zeros(len(columns)) for r in mine])
    return full[:, [columns[x] for x in t.things]]


def lent(object: int) -> dict[int, float]:
    return uses.carried(memory(), object, "text")


def contrast(t: Tables) -> np.ndarray:
    """The idea `contrast`: what is passed on to this object, against what is passed on to everyday things."""
    place, others = {name: n for n, name in enumerate(t.things)}, [i for i in everyday() if memory().texts[i] not in t.objects]
    table = np.zeros((len(others), len(t.things)))
    with ProcessPoolExecutor(4) as pool:
        for row, given in zip(table, pool.map(lent, others, chunksize=5)):
            for thing, s in given.items():
                if thing in place:
                    row[place[thing]] = s
    table = np.log(0.001 + table)
    return (t.clue["job"] - table.mean(0)) / (table.std(0) + 0.1)


def own(t: Tables) -> dict:
    """The ideas of our own: which object was the thing named for, and what they do to the engine. No extra pull here."""
    z = lambda *names: sum((t.clue[n] - t.clue[n].mean()) / t.clue[n].std() for n in names)
    t.clue |= {"gaps": low_rank(t, 50), "contrast": contrast(t)}
    unsaid = np.where(t.clue["served"] > 0, 0.0, np.exp(t.clue["gaps"]) - 1)
    t.fields["gaps"] = np.maximum(unsaid, 0.0)
    basis = [c for c in CLUES if c not in ("job", "able")]
    by = lambda *clues, ways=WAYS: measured(Engine(t, [*basis, *clues], ways, **THEN))
    return {
        "which object": {
            "alike by meaning": which_object(t, t.clue["alike"]), "same job": which_object(t, t.clue["job"]), "taken apart": which_object(t, t.clue["parts"]),
            "gaps": which_object(t, t.clue["gaps"]), "what it takes": which_object(t, t.clue["able"]), "contrast": which_object(t, t.clue["contrast"]),
            "alike by meaning and taken apart": which_object(t, z("alike", "parts")), "same job and gaps": which_object(t, z("job", "gaps")),
            "same job and what it takes": which_object(t, z("job", "able")), "contrast and what it takes": which_object(t, z("contrast", "able")),
        },
        "engine": {
            "alike by meaning": measured(Engine(t, [*basis, "alike"], ("own and others", "people", "traits"), told="said before", **THEN)),
            "same job": by("job"), "same job, taken apart a clue": by("job", "parts"), "same job, taken apart a way": by("job", ways=(*WAYS, "parts")),
            "same job, gaps a clue": by("job", "gaps"), "same job, gaps a way": by("job", ways=(*WAYS, "gaps")),
            "same job, what it takes": by("job", "able"), "contrast, what it takes": by("contrast", "able"),
        },
        "lists of the gaps": {o: [t.names[n] for n in np.argsort(-np.where(t.itself[a], 0, t.fields["gaps"][a]))[:20]] for a, o in enumerate(t.objects)},
    }


def settings(t: Tables) -> dict:
    """How much belonging to the object counts beyond what the marks say, how sure the judge must be, when a way is left, and
    which ways there are. The rule for the first two: of all within 0.02 of the best share of ideas that work and are new,
    the one whose ideas belong most to the object."""
    grid = {(x, s): measured(Engine(t, CLUES, WAYS, tie=x, strict=s)) for x in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5) for s in (0.5, 0.6, 0.7)}
    near = [k for k in grid if grid[k]["both"] >= max(r["both"] for r in grid.values()) - 0.02]
    x, s = max(near, key=lambda k: grid[k]["belongs"])
    ways = [w for n in (1, 2, 3, 5) for w in itertools.combinations((*WAYS, "does", "comes"), n) if n < 3 or set(WAYS) <= set(w)]
    return (
        {f"by the rule: pull {x}, strict {s}": grid[x, s]} | {f"pull {x}, strict {s}": row for (x, s), row in grid.items()}
        | {"always the next way": measured(Engine(t, CLUES, WAYS, tie=TIE, always=True))}
        | {" + ".join(w): measured(Engine(t, CLUES, w, tie=TIE)) for w in ways}
    )


PARTS = {"before": before, "alone": alone, "together": together, "own": own, "settings": settings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="*", choices=[*PARTS, []], help="all when none is named")
    args = parser.parse_args()
    path = OUT / "repair.json"
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    with ProcessPoolExecutor(4) as pool:
        start = time.time()
        tables = Tables(pool)
    print(f"tables of {len(tables.objects)} objects and {len(tables.things)} things, {time.time() - start:.0f} s", flush=True)
    for name in args.what or PARTS:
        start = time.time()
        out[name] = rounded(PARTS[name](tables))
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"== {name}, {time.time() - start:.0f} s")
        for k, v in itertools.islice(out[name].items(), 10 if name == "together" else None):
            if isinstance(v, dict) and all(isinstance(x, dict) for x in v.values()):
                print(f"   {k}")
                for a, b in v.items():
                    print(f"      {a:34s} {show(b)}")
            elif isinstance(v, dict) and "lists" not in k:
                print(f"   {k:34s} {show(v)}")
            elif "lists" not in k:
                print(f"   {k}: {v}")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
