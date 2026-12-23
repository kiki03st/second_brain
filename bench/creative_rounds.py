"""Creative thinking, first and second round on the choosing part: every technique alone, then every combination.

    python bench/creative_rounds.py link uses judge

Needs numpy, which the brain itself does not. Writes runs/creative/rounds.json.
"""

import collections
import itertools
import json
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
from creative_answers import ratings, thing
from run_creative import IDEAL, OUT, memory, rounded

from brain.calc.creative import judge, link, uses
from brain.calc.creative.think import Task, think
from brain.calc.creative.words import GRAMMAR, tokens


SLACKS = (0.3, 0.1, 0.03, 0.01)


def combinations(names):
    return [c for n in range(1, len(names) + 1) for c in itertools.combinations(names, n)]


def link_rounds() -> dict:
    """Right first and right in the first ten. Every combination gets the best of four slacks, and a technique the final
    model does not use the best of three weights."""
    m = memory()
    words = [i for i, t in m.texts.items() if " " not in t and m.vector(i)]
    place = {w: n for n, w in enumerate(words)}
    vectors = np.array([m.vector(i) for i in words], dtype=np.float32)
    relations = ("rel", "isa", "made", "part", "prop")
    tries = {"compound": (1.0,), "assoc": (1.0,), "pairs": (0.5,), "graph": (0.1, 0.3, 1.0), "vector": (0.1, 0.3, 1.0)}
    right = collections.Counter()
    problems = cr_data.problems(False)
    for p in problems:
        proof = {k: np.zeros((3, len(words)), dtype=np.float32) for k in tries}
        for n, cue in enumerate(p.cues):
            i = m.find(cue)
            if i is None:
                continue
            for name, kinds, (ahead, back) in (
                ("compound", ("comp",), (1.0, 1.0)), ("assoc", ("assoc",), (5.0, 3.0)), ("pairs", ("pair",), (1.0, 1.0)), ("graph", relations, (1.0, 1.0)),
            ):
                for kind in kinds:
                    for links, weight in ((m.out(kind, i), ahead), (m.into(kind, i), back)):
                        for w, s in links.items():
                            if w in place and w != i:
                                row = proof[name][n]
                                row[place[w]] = row[place[w]] + weight * s if name == "assoc" else max(row[place[w]], weight * s)
            if m.vector(i):
                proof["vector"][n] = np.maximum(vectors @ np.array(m.vector(i), dtype=np.float32), 0)
        skip = [place[i] for c in p.cues if (i := m.find(c)) in place]
        goal = place.get(m.find(p.answer) or 0)
        for combo in combinations(tries):
            for weights in itertools.product(*(tries[k] for k in combo)):
                both = sum(w * proof[k] for k, w in zip(combo, weights))
                for slack in SLACKS:
                    fit = np.log(slack + both).sum(0)
                    fit[skip] = -np.inf
                    if goal is not None:
                        ahead = int((fit > fit[goal]).sum()) + int((fit[:goal] == fit[goal]).sum())
                        right[combo, (*weights, slack), "first"] += ahead == 0
                        right[combo, (*weights, slack), "ten"] += ahead < 10
    rows = []
    for combo in combinations(tries):
        best = max(itertools.product(*(tries[k] for k in combo), SLACKS), key=lambda w: (right[combo, w, "first"], right[combo, w, "ten"]))
        rows.append([" + ".join(combo), right[combo, best, "first"] / len(problems), right[combo, best, "ten"] / len(problems), list(best)])
    return {"columns": ["techniques", "right first", "right in ten", "weights and slack"], "rows": rows}


def uses_rounds() -> dict:
    """Of the first 20 things: share a person also named, share two named, mean rating of those hits. Seven ways to search,
    each alone in the order of its own strength, then every combination with the judge of the final model."""
    m = memory()
    told = collections.defaultdict(lambda: collections.defaultdict(list))
    for object, answer, score in ratings():
        if (t := thing(answer, m.ids)) and t != object and object != "backpack":
            told[object][m.ids[t]].append(score)

    def shared(object: int, kinds) -> dict[int, float]:
        out: dict[int, float] = {}
        for kind in kinds:
            for trait, w in m.out(kind, object).items():
                alike = m.into(kind, trait)
                for t, x in alike.items():
                    if t in m.things and t != object:
                        out[t] = out.get(t, 0.0) + w * x / math.log(2 + len(alike))
        return out

    def broad(object: int) -> dict[int, float]:
        others = {o for o in m.objects if o != m.texts[object]}
        return {t: n for t, seen in m.turned.items() if t in m.things and t != object if (n := sum(o in others for o in seen))}

    ways = {
        "memory": lambda o: uses.comes(m, o), "property": lambda o: shared(o, ("prop",)), "material": lambda o: shared(o, ("made", "part")),
        "action": lambda o: uses.does(m, o), "broad": broad, "case": lambda o: uses.seen(m, o),
        "vector": lambda o: {t: max(m.near(o, t), 1e-3) ** 4 for t in m.things if t != o},
    }
    fields = {o: {k: uses.widest({t: s for t, s in f(m.find(o)).items() if not uses.itself(m, m.find(o), t)}) for k, f in ways.items()} for o in told}

    def worth(object: int, t: int) -> float:
        return uses.worth(m, object, t)

    def marks(picked) -> list[float]:
        hits, two, mean = [], [], []
        for o, things in picked.items():
            hit = [told[o][t] for t in things if t in told[o]]
            hits.append(len(hit) / 20)
            two.append(sum(len(h) > 1 for h in hit) / 20)
            mean += [statistics.fmean(h) for h in hit]
        return [statistics.fmean(hits), statistics.fmean(two), statistics.fmean(mean) if mean else 0.0]

    alone = [[k, *marks({o: list(fields[o][k])[:20] for o in told})] for k in ways]
    rows = []
    for combo in combinations(ways):
        picked = {}
        for o in told:
            i = m.find(o)
            task = Task({k: fields[o][k] for k in combo}, lambda t, i=i: worth(i, t), lambda a, b: uses.like(m, a, b))
            picked[o] = [f.word for f in think(task, IDEAL, enough=20) if f.said]
        rows.append([" + ".join(combo), *marks(picked)])
    return {"columns": ["ways", "hits", "named by two", "rating of the hits"], "alone": alone, "rows": rows}


def judge_rounds() -> dict:
    """Correlation with people, every object left out in turn: mean within objects, and all answers together."""
    m = memory()
    answers = ratings()
    y = np.array([s for *_, s in answers])
    owner = np.array([o for o, *_ in answers])
    objects = sorted(set(owner))
    size = {o: int((owner == o).sum()) for o in objects}
    weight = np.array([size[o] ** -0.5 for o in owner])
    z = np.zeros(len(y))
    for o in objects:
        z[owner == o] = (y[owner == o] - y[owner == o].mean()) / y[owner == o].std()
    words = [tokens(a) for _, a, _ in answers]
    own = [[w for w in t if w not in GRAMMAR] for t in words]
    named = [thing(a, m.ids) for _, a, _ in answers]
    given = collections.defaultdict(set)
    for o, t in zip(owner, named):
        given[t].add(o)
    rare = [[-(m.freq[i] if (i := m.find(w)) else 0.0) for w in t] or [-3.0] for t in own]
    base = [judge.signals(m, m.find(o), t) for o, t in zip(owner, words)]
    meaning = np.array([m.phrase(t, {o}) or [0.0] * 300 for o, t in zip(owner, words)])
    f = {
        "dist": [b["far"] for b in base], "known": [b["known"] for b in base], "content": [b["much"] for b in base],
        "conc": [b["solid"] for b in base], "fits": [b["fits"] for b in base], "long": [math.log1p(len(t)) for t in words],
        "broad": [math.log(1 + len(given[t] - {o})) if t else 0.0 for o, t in zip(owner, named)], "thing": [float(t is not None) for t in named],
        "rare": [statistics.fmean(r) for r in rare], "rarest": [max(r) for r in rare],
        "names it": [float(o in t or o + "s" in t) for o, t in zip(owner, words)],
    }
    near, ridge = np.zeros(len(y)), np.zeros(len(y))
    for o in objects:
        here, rest = owner == o, owner != o
        a, w, b = meaning[rest] * 300**0.5, weight[rest] / weight[rest].mean(), z[rest]
        middle = a.mean(0)
        fitted = np.linalg.solve((a - middle).T @ ((a - middle) * w[:, None]) + 3000 * np.eye(300), (a - middle).T @ (w * (b - np.average(b, weights=w))))
        ridge[here] = (meaning[here] * 300**0.5 - middle) @ fitted
        alike = meaning[here] @ meaning[rest].T
        top = np.argpartition(-alike, 30, 1)[:, :30]
        strong = np.maximum(np.take_along_axis(alike, top, 1), 0) ** 8
        near[here] = (strong * b[top]).sum(1) / (strong.sum(1) + 0.3)
    f |= {"near": near, "ridge": ridge}
    names = list(f)
    x = np.stack([np.asarray(f[n], float) for n in names], 1)
    x = np.hstack([(x - x.mean(0)) / x.std(0), np.ones((len(y), 1))])
    gram = {o: (x[owner == o].T @ x[owner == o]) * size[o] ** -0.5 for o in objects}
    cross = {o: x[owner == o].T @ z[owner == o] * size[o] ** -0.5 for o in objects}
    whole = sum(gram.values()), sum(cross.values())
    used = [o for o in objects if size[o] > 100]
    data = {o: (x[owner == o], y[owner == o]) for o in used}
    rows = []
    for combo in combinations(range(len(names))):
        ix = [*combo, len(names)]
        within, said, true = [], [], []
        for o in used:
            c = np.linalg.solve((whole[0] - gram[o])[np.ix_(ix, ix)] + 1e-3 * np.eye(len(ix)), (whole[1] - cross[o])[ix])
            p = data[o][0][:, ix] @ c
            within.append(np.corrcoef(p, data[o][1])[0, 1] if p.std() > 1e-9 else 0.0)
            said.append(p)
            true.append(data[o][1])
        rows.append([" + ".join(names[i] for i in combo), float(np.mean(within)), float(np.corrcoef(np.concatenate(said), np.concatenate(true))[0, 1])])
    return {"columns": ["signals", "within objects", "all answers together"], "rows": rows}


ROUNDS = {"link": (link_rounds, lambda r: r[1]), "uses": (uses_rounds, lambda r: r[1]), "judge": (judge_rounds, lambda r: r[1] + r[2])}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "rounds.json"
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for name in sys.argv[1:] or ROUNDS:
        start = time.time()
        make, order = ROUNDS[name]
        got = make()
        rows = got.pop("rows")
        singles = [r for r in rows if " + " not in r[0]]
        best = sorted(rows, key=order, reverse=True)[:10]
        out[name] = rounded({"columns": got.pop("columns"), "combinations": len(rows), "one at a time": got.pop("alone", singles), "ten best": best})
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"== {name}, {len(rows)} combinations, {time.time() - start:.0f} s", flush=True)
        for part in ("one at a time", "ten best"):
            print(part, *(" | ".join(map(str, r)) for r in out[name][part]), sep="\n   ", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
