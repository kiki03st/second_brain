"""Third round of creative thinking, on the choosing part: an idea of our own, and what a cut in the brain costs.

    python bench/creative_own.py            both, written to runs/creative/own.json
    python bench/creative_own.py switching  how many things should come to mind before they are judged?
    python bench/creative_own.py cuts       what is lost when a connection of the role is missing?
    python bench/creative_own.py order      are later ideas more original, on objects nobody has used so far?

Needs numpy. The guesses are in docs/bench/creativity_criteria.md. The results `ways` and `obscure` in that file are of the
first engine and were made at commit e7a719b; the ideas for the engine in use are in bench/creative_repair.py.
"""

import argparse
import json
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

from cr_data import FIFTEEN, halves
from creative_settings import marks, quality, show
from run_creative import IDEAL, OUT, centred, memory, rounded, slope, spread, stream

from brain.calc.creative import uses
from brain.calc.creative.think import Mind


# ---- how often to switch

LONG = 120  # units of time: one for everything that comes to mind, and `cost` for every judging
BATCHES = (1, 2, 3, 5, 8, 12, 20, 40)


@lru_cache(maxsize=None)
def good(object: str, thing: str) -> tuple[float, float]:
    works, _, both = marks().of(object, thing)
    return works, both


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
    "no single connection": ("switch",),  # the way back to the search is the way there
}


def cuts(pool) -> dict:
    m = memory()
    return {"ideal thinker, first twenty": {
        name: quality({o: [i.thing for i in uses.imagine(m, m.find(o), IDEAL, enough=20, cut=cut)] for o in marks().objects})
        for name, cut in CUTS.items()
    }}


# ---- later ideas on many objects

USED = {*"backpack ball book bottle bowl box brick fork hat knife lightbulb pants paperclip pencil rope shoe shovel sock spoon table tire toothbrush".split(), *FIFTEEN}
MADE = 6  # WordNet's field of nouns for things that are made
PEOPLE = 40


def everyday() -> list[str]:
    """Made things the memory knows about as well as the objects in use, and none of these."""
    m = memory()
    made = {i for i, in m.db.execute("select id from word where cat = ? and noun >= 0.5", (MADE,))}
    return [
        m.texts[t] for t in m.things.keys() & made if " " not in m.texts[t] and m.texts[t] not in USED
        and m.freq[t] >= 2 and m.conc[t] >= 4.7 and m.body(t)[0] <= 1.4 and len(m.served("text", t)) >= 60
    ]


def order(pool, half: int = 0) -> dict:
    objects = halves(everyday())[half]
    made = list(pool.map(stream, [(o, s) for o in objects for s in range(PEOPLE)], chunksize=20))
    rows = [[centred(r) for r in made[n:n + PEOPLE] if len(r) > 1] for n in range(0, len(made), PEOPLE)]
    flat = lambda c: slope([p for people in c for r in people for p in r])
    alone = sorted((flat([r]), o) for r, o in zip(rows, objects))
    place = [[x for r in made for n, x in r if n == k] for k in range(1, 13)]
    return {f"half {half + 1}": {
        "objects": len(objects), "slope": flat(rows), "95% over objects": spread(rows, flat), "objects above 0": sum(s > 0 for s, _ in alone) / len(alone),
        "originality by place": [statistics.fmean(x) for x in place], "lowest": alone[:5], "highest": alone[-5:],
    }}


OWN = {"switching": switching, "cuts": cuts, "order": order}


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
