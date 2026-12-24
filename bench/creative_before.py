"""An engine of an earlier commit by the yardsticks of the sixth round, next to the one in use.

    python bench/creative_before.py              the engine of the fifth round, on the choosing part
    python bench/creative_before.py --confirm    on what bench/creative_fair.py has read to confirm on

The older engine runs in a process of its own, on the memory in use and with the same luck. It only has to say what comes to
mind, the measuring is that of `creative_fair`. Written to runs/creative/fair_before.json.
"""

import argparse
import collections
import json
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIFTH = "eeb6433"  # the commit of the engine that rounds four and five confirmed
KEPT = {  # what is held side by side
    "uses": ("U1 the difference", "U2 crowd, half of the people", "U2 part", "covers", "U3 both, more than the popular alone", "the crowd, more than the popular", "U4 likeness",
             "the same thing is said by the crowd and a person, by two people, by two of the crowd"),
    "thinker": ("share of the ideas", "U5 above any thing people named"),
    "likes": ("L1 likeness", "L1 the crowd, more than", "the same thing is said by the crowd and a person, by two people, by two of the crowd"),
}
Job = tuple[str, object, int, float, int]  # best, crowd or likes; what is asked; how many people, for how many turns, for how many ideas


@lru_cache(maxsize=1)
def remembered():
    from brain.calc.creative.memory import Memory

    return Memory(HERE.parent / ".cache" / "creative" / "memory.sqlite")


def speak(job: Job) -> list:
    """What the engine that comes first in `sys.path` says: things with how many of the crowd say them, or the thinker's things."""
    from brain.calc.creative import liken, uses
    from brain.calc.creative.people import person
    from brain.create import IDEAL

    kind, asked, people, turns, ideas = job
    m, out = remembered(), collections.Counter()
    if kind == "best":
        return [m.ids[x.thing] for x in uses.imagine(m, m.find(asked), IDEAL["uses"], enough=ideas)]
    start, *rest = asked if kind == "likes" else (asked,)
    for n in range(people):
        if kind == "crowd":
            rng = random.Random(f"crowd {start} {n}")
            out.update(m.ids[x.thing] for x in uses.imagine(m, m.find(start), person(rng), turns, rng, ideas))
        else:
            rng, topic = random.Random(f"like {tuple(start)} {n}"), rest[0]
            out.update(m.ids[x.thing] for x in liken.imagine(m, m.find(start[0]), m.find(topic) if topic else None, person(rng), turns, rng, ideas))
    return list(out.items())


def older(commit: str, jobs: list[Job]) -> dict[str, list]:
    """What the engine of a commit says, by the job written as JSON."""
    with tempfile.TemporaryDirectory() as folder:
        code = subprocess.run(["git", "archive", commit, "brain"], cwd=HERE.parent, check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", folder], input=code, check=True)
        got = subprocess.run([sys.executable, __file__, "--speak", folder], input=json.dumps(jobs), check=True, stdout=subprocess.PIPE, text=True).stdout
    return dict(zip(map(json.dumps, jobs), json.loads(got)))


class Here:
    """In place of a pool: everything has been said already."""

    map = staticmethod(map)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("commit", nargs="?", default=FIFTH)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--speak", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.speak:
        sys.path.insert(0, args.speak)
        with ProcessPoolExecutor(4) as pool:
            print(json.dumps(list(pool.map(speak, json.load(sys.stdin)))))
        return 0

    import creative_fair as fair
    from creative_crowd import TOP
    from run_creative import OUT, rounded

    if args.confirm and not (OUT / "fair_confirm.json").exists():
        print("bench/creative_fair.py --confirm comes first", file=sys.stderr)
        return 1
    crowd = lambda o: ("crowd", o, fair.CROWD, 10 * fair.MINUTE, fair.IDEAS)
    best = lambda o: ("best", o, 1, 0, TOP)
    likes = lambda job: ("likes", [list(job[0]), job[1]], fair.CROWD, fair.MINUTE, 1)
    objects, starts = sorted({o for _, o in fair.naming(args.confirm)}), list(fair.compared(args.confirm))
    topics = fair.other_topics(starts)
    said = older(args.commit, [f(o) for f in (crowd, best) for o in objects] + [likes((s, t)) for s in starts for t in (s[1], topics[s], None)])
    fair.crowd = lambda o: collections.Counter(dict(said[json.dumps(crowd(o))]))
    fair.likes = lambda job: collections.Counter(dict(said[json.dumps(likes(job))]))
    fair.best = lambda o: said[json.dumps(best(o))]
    path = OUT / "fair_before.json"
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    now = json.loads((OUT / ("fair_confirm.json" if args.confirm else "fair_rehearsal.json")).read_text(encoding="utf-8"))
    part = out.setdefault("confirming part" if args.confirm else "choosing part", {})
    for name, keep in KEPT.items():
        got = rounded(fair.MEASURES[name](Here, args.confirm))
        for k in keep:
            part.setdefault(name, {})[k] = {args.commit: got[k], "in use": now[name][k]}
            print(k, json.dumps(part[name][k], ensure_ascii=False))
    if args.commit == FIFTH:
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
