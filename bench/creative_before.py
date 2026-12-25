"""An engine of an earlier commit by the yardsticks of `creative_fair`, next to the one in use.

    python bench/creative_before.py --memory old.sqlite                 the engine of the ninth round, on the choosing part
    python bench/creative_before.py --memory old.sqlite --part tenth    on another part, after creative_fair has read it

The older engine runs in a process of its own, on the memory that `tools/build_creative.py` of its commit made, and with the
same luck. The memory of the ninth round is the one in use, .cache/creative/memory.sqlite. The engine only has to say what
comes to mind, the measuring is that of `creative_fair`. Written to runs/creative/fair_before.json, where every round has what
was said then of the engine before.
"""

import argparse
import collections
import functools
import json
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
BEFORE, ROUND = "1fd8861", "tenth round"  # the commit of the engine that the ninth round confirmed, and who asks
KEPT = {  # what is held side by side
    "uses": ("U1 the difference", "U2 crowd, half of the people", "U2 part", "covers", "U3 both, more than the popular alone", "the crowd, more than the popular", "U4 likeness",
             "the same thing is said by the crowd and a person, by two people, by two of the crowd"),
    "thinker": ("share of the ideas", "U5 above any thing people named"),
    "likes": ("L1 likeness", "L1 the crowd, more than", "the same thing is said by the crowd and a person, by two people, by two of the crowd",
              "L4 the thinker's ideas that people had, of its own beginning, of another", "L4 the difference"),
    "figures": ("the crowd says it, two of the crowd agree", "L1 likeness", "L1 the crowd, more than",
                "L4 it is among the thinker's ideas, of its own beginning, of another", "L4 the difference"),
    "order": ("O1 change with every idea", "O2 next to each other, more alike than farther apart"),
}
Job = tuple[str, object, int, float, int]  # best, crowd, wrote, liked or likes; what is asked; how many people, for how many turns, for how many ideas


@lru_cache(maxsize=1)
def remembered(path: str):
    from brain.calc.creative.memory import Memory

    return Memory(path)


def speak(path: str, job: Job) -> list:
    """What the engine that comes first in `sys.path` says: names of things with how many of the crowd say them, or the
    thinker's things. Its numbers for them are its own."""
    from brain.calc.creative import liken, uses
    from brain.calc.creative.people import person
    from brain.create import IDEAL

    kind, asked, people, turns, ideas = job
    m, out = remembered(path), collections.Counter()
    if kind == "best":
        return [x.thing for x in uses.imagine(m, m.find(asked), IDEAL["uses"], enough=ideas)]
    if kind == "liked":
        return [x.thing for x in liken.imagine(m, *map(m.find, asked), IDEAL["like"], enough=ideas)]
    if kind == "wrote":  # as in `creative_fair.wrote`
        object, places = asked
        luck = [(random.Random(f"list {object} {n}"), at) for n, at in enumerate(places * people)]
        return [[(x.thing, x.new) for x in uses.imagine(m, m.find(object), person(rng), turns, rng, max(at[-1], len(at)))] for rng, at in luck]
    start, *rest = asked if kind == "likes" else (asked,)
    for n in range(people):
        if kind == "crowd":
            rng = random.Random(f"crowd {start} {n}")
            out.update(x.thing for x in uses.imagine(m, m.find(start), person(rng), turns, rng, ideas))
        else:
            rng, topic = random.Random(f"like {tuple(start)} {n}"), rest[0]
            out.update(x.thing for x in liken.imagine(m, m.find(start[0]), m.find(topic) if topic else None, person(rng), turns, rng, ideas))
    return list(out.items())


def older(commit: str, memory: Path, jobs: list[Job]) -> dict[str, list]:
    """What the engine of a commit says on its memory, by the job written as JSON."""
    with tempfile.TemporaryDirectory() as folder:
        code = subprocess.run(["git", "archive", commit, "brain"], cwd=HERE.parent, check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", folder], input=code, check=True)
        got = subprocess.run([sys.executable, __file__, "--speak", folder, "--memory", str(memory)], input=json.dumps(jobs), check=True, stdout=subprocess.PIPE, text=True).stdout
    return dict(zip(map(json.dumps, jobs), json.loads(got)))


class Here:
    """In place of a pool: everything has been said already."""

    map = staticmethod(map)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("commit", nargs="?", default=BEFORE)
    parser.add_argument("--memory", type=Path, required=True, help="the memory file of that commit")
    parser.add_argument("--part", choices=["choosing", "control", "tenth", "confirming", "fresh", "unread", "left", "marked"], default="choosing")
    parser.add_argument("--speak", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.speak:
        sys.path.insert(0, args.speak)
        with ProcessPoolExecutor(4) as pool:
            print(json.dumps(list(pool.map(functools.partial(speak, str(args.memory)), json.load(sys.stdin)))))
        return 0

    import creative_fair as fair
    from creative_crowd import TOP
    from creative_like import TOP as FEW
    from run_creative import OUT, memory, rounded

    there, name = fair.PARTS[args.part]
    if not (OUT / name).exists():
        print(f"bench/creative_fair.py --part {args.part} comes first", file=sys.stderr)
        return 1
    crowd = lambda o: ("crowd", o, fair.CROWD, 10 * fair.MINUTE, fair.IDEAS)
    best = lambda o: ("best", o, 1, 0, TOP)
    liked = lambda start: ("liked", list(start), 1, 0, FEW)
    likes = lambda job: ("likes", [list(job[0]), job[1]], job[2], fair.MINUTE, 1)
    wrote = lambda job: ("wrote", list(job), 20, 10 * fair.MINUTE, 0)
    objects = sorted({o for _, o in fair.counted(args.part)})
    jobs = [f(o) for kind, f in (("uses", crowd), ("thinker", best)) if kind in there for o in objects]
    jobs += [wrote(job) for job in fair.stood(args.part).items()] if "order" in there else []
    for kind, beginnings in (("likes", fair.compared), ("figures", fair.figures)):
        starts = list(beginnings(args.part)) if kind in there else []
        jobs += [liked(s) for s in starts] + [likes(job) for of in fair.asking(starts, kind == "likes").values() for each in of.values() for job in each]
    said, ids = older(args.commit, args.memory.resolve(), jobs), memory().ids
    fair.crowd = lambda o: collections.Counter({ids[t]: n for t, n in said[json.dumps(crowd(o))]})
    fair.likes = lambda job: collections.Counter({ids[t]: n for t, n in said[json.dumps(likes(job))]})
    fair.best = lambda o: [ids[t] for t in said[json.dumps(best(o))]]
    fair.liked = lambda start: [ids[t] for t in said[json.dumps(liked(start))]]
    fair.wrote = lambda job: [[(k, ids[t], new) for k, (t, new) in enumerate(line, 1)] for line in said[json.dumps(wrote(job))]]
    path = OUT / "fair_before.json"
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    now = json.loads((OUT / name).read_text(encoding="utf-8"))
    part = out.setdefault(f"{ROUND}, {args.part} part", {})
    for name, keep in KEPT.items():
        if name in there:
            got = rounded(fair.MEASURES[name](Here, args.part))
            for k in keep:
                part.setdefault(name, {})[k] = {args.commit: got[k], "in use": now[name][k]}
                print(k, json.dumps(part[name][k], ensure_ascii=False))
    if args.commit == BEFORE:
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
