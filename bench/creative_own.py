"""Third round of creative thinking, on the choosing part: an idea of our own, and what a cut in the brain costs.

    python bench/creative_own.py            both, written to runs/creative/own.json
    python bench/creative_own.py switching  how many things should come to mind before they are judged?
    python bench/creative_own.py cuts       what is lost when a connection of the role is missing?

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

from creative_settings import marks, quality, show
from run_creative import IDEAL, OUT, memory, rounded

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


OWN = {"switching": switching, "cuts": cuts}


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
