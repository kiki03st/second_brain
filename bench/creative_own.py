"""Third round of creative thinking: three ideas of our own, on the choosing part, and what a cut in the brain costs.

    python bench/creative_own.py            all four, written to runs/creative/own.json
    python bench/creative_own.py ways       is an idea that several ways lead to a better one?
    python bench/creative_own.py obscure    do traits hardly anybody names lead to more original uses?
    python bench/creative_own.py switching  how many things should come to mind before they are judged?
    python bench/creative_own.py cuts       what is lost when a connection of the role is missing?

Needs numpy. The guesses are in docs/bench/creativity_criteria.md.
"""

import argparse
import json
import math
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]

from creative_settings import logistic, marks, quality, show, traits
from run_creative import IDEAL, OUT, memory, rounded, under_curve

from brain.calc.creative import uses
from brain.calc.creative.think import Mind, Task, soft, think


def twenty(object: str, fields: dict, worth) -> list[str]:
    m = memory()
    task = Task(fields, worth, lambda a, b: uses.like(m, a, b))
    return [m.texts[f.word] for f in think(task, IDEAL, enough=20) if f.said]


def fields_of(object: str) -> dict:
    return uses.fields(memory(), memory().find(object))


# ---- two ways at once


def leads(object: str, thing: str) -> int:
    return sum(memory().ids[thing] in field for field in fields_of(object).values())


def ways(pool) -> dict:
    known = marks().known
    works = {k: float(w >= 0.75) for k, (w, _) in known.items()}

    def area(value) -> float:
        out = []
        for o in marks().objects:
            yes, no = ([value[k] for k in known if k[0] == o and works[k] == w] for w in (1.0, 0.0))
            if len(yes) > 2 and len(no) > 2:
                out.append(under_curve(yes, no))
        return statistics.fmean(out)

    x = {k: traits(*k) for k in known}
    count = {k: float(leads(*k)) for k in known}

    def left_out(extra: bool) -> dict:
        rows = np.array([x[k] + ([count[k]] if extra else []) for k in known])
        rows, y = (rows - rows.mean(0)) / rows.std(0), np.array([works[k] for k in known])
        owner, out = np.array([k[0] for k in known]), np.zeros(len(y))
        for o in marks().objects:
            b = logistic(rows[owner != o], y[owner != o], 3.0)
            out[owner == o] = rows[owner == o] @ b[:-1]
        return dict(zip(known, out))

    out = {
        "area alone": area(count), "area of the clues in use": area(left_out(False)), "area with it": area(left_out(True)),
        "share that works by number of ways": {n: statistics.fmean(works[k] for k in known if count[k] == n) for n in sorted(set(count.values()))},
        "lists": {},
    }
    m = memory()
    for weight in (0.0, 0.15, 0.3, 0.6):
        lists = {}
        for o in marks().objects:
            i, fields = m.find(o), fields_of(o)
            grade = lambda t: sum(t in f for f in fields.values())
            lists[o] = twenty(o, fields, lambda t: soft(math.log(w / (1 - w)) + 2 * weight * (grade(t) - 1)) if 0 < (w := uses.worth(m, i, t)) < 1 else w)
        out["lists"][f"weight {weight}"] = quality(lists)
    return out


# ---- obscure traits


def shares(object: str, power: float) -> dict[int, float]:
    """`uses.shares` with the strength of the object's trait to a power: 1 as in use, -1 the less named the better."""
    m, i, out = memory(), memory().find(object), {}
    for kind in ("made", "part", "prop"):
        for trait, w in m.out(kind, i).items():
            alike = m.into(kind, trait)
            for t, x in alike.items():
                if t in m.things and t != i:
                    out[t] = out.get(t, 0.0) + w**power * x / math.log(2 + len(alike))
    return uses.widest({t: s for t, s in out.items() if not uses.itself(m, i, t)})


def obscure(pool) -> dict:
    m, out = memory(), {}
    for power in (1.0, 0.0, -0.5, -1.0):
        alone, whole = {}, {}
        for o in marks().objects:
            i, field = m.find(o), shares(o, power)
            alone[o] = [m.texts[t] for t in list(field)[:20]]
            whole[o] = twenty(o, fields_of(o) | {"shares": field}, lambda t: uses.worth(m, i, t))
        out[f"power {power}"] = {"shares alone": quality(alone), "the whole": quality(whole)}
    return out


# ---- how often to switch

LONG = 120  # units of time: one for everything that comes to mind, and `cost` for every judging
BATCHES = (1, 2, 3, 5, 8, 12, 20, 40)


@lru_cache(maxsize=None)
def good(object: str, thing: str) -> tuple[float, float]:
    works, new = marks().of(object, thing)
    return works, works * (new > 0.3)


def alternate(job: tuple[str, int, int, int]) -> tuple[int, float, float]:
    """One simulated person: ideas said, how many of them work, how many work and are new."""
    object, batch, cost, seed = job
    m, rng = memory(), random.Random(f"switch {object} {seed}")
    ideas = uses.imagine(m, m.find(object), Mind(gain=1.4, reach=batch, strict=0.5, hold=0.5), LONG // (batch + cost), rng)
    got = [good(object, i.thing) for i in ideas]
    return len(ideas), sum(w for w, _ in got), sum(b for _, b in got)


def switching(pool) -> dict:
    out = {}
    for cost in (1, 2, 4, 8):
        rows = {}
        for batch in BATCHES:
            got = list(pool.map(alternate, [(o, batch, cost, s) for o in marks().objects for s in range(40)], chunksize=20))
            rows[batch] = {"switches": 2 * (LONG // (batch + cost)), **{k: statistics.fmean(g[n] for g in got) for n, k in enumerate(("ideas", "work", "new and work"))}}
        best = max(rows, key=lambda b: rows[b]["new and work"])
        top = rows[best]["new and work"]
        out[f"judging costs {cost}"] = {"best": best, "lost at 1": 1 - rows[1]["new and work"] / top, "lost at 40": 1 - rows[40]["new and work"] / top, "by things per judging": rows}
    return out


# ---- cuts in the structure

CUTS = {  # a connection of the role: what the calculation loses with it (tests/test_roles.py)
    "nothing": (), "ctx-10d - ctx-10v": ("value",), "ctx-10r - ctx-10d": ("judge", "value", "switch"),
}


def cuts(pool) -> dict:
    m = memory()
    return {"ideal thinker, first twenty": {
        name: quality({o: [i.thing for i in uses.imagine(m, m.find(o), IDEAL, enough=20, cut=cut)] for o in marks().objects})
        for name, cut in CUTS.items()
    }}


OWN = {"ways": ways, "obscure": obscure, "switching": switching, "cuts": cuts}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="*", choices=[*OWN, []], help="all when none is named")
    args = parser.parse_args()
    path = OUT / "own.json"
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    with ProcessPoolExecutor(4) as pool:
        for name in args.what or OWN:
            out[name] = rounded(OWN[name](pool))
            path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
            print(f"== {name}")
            for k, v in out[name].items():
                if isinstance(v, dict) and all(isinstance(x, dict) for x in v.values()):
                    print(f"   {k}")
                    for a, b in v.items():
                        print(f"      {a}: {show(b)}")
                elif isinstance(v, dict) and "by things per judging" in v:
                    print(f"   {k}: best {v['best']}, lost at 1 {v['lost at 1']}, lost at 40 {v['lost at 40']}")
                    for a, b in v["by things per judging"].items():
                        print(f"      {a}: {show(b)}")
                else:
                    print(f"   {k}: {json.dumps(v)}")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
