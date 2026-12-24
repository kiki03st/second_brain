"""Learn the numbers of creative thinking again from the choosing part and show them next to those in the code.

    python bench/creative_settings.py            all seven
    python bench/creative_settings.py people     how far people are apart, from the scores of ten words
    python bench/creative_settings.py shared     how much of it goes with a person from task to task, from the ties between three tasks
    python bench/creative_settings.py new        weights of originality, from people's ratings
    python bench/creative_settings.py suits      does an idea belong to the object, own answers against others'
    python bench/creative_settings.py sure       from fit to the chance that a word is the answer
    python bench/creative_settings.py uses       what works and what is worth saying, from the blind raters' marks
    python bench/creative_settings.py like       does it make sense that a thing has a quality, from the blind raters' marks

Needs numpy, which the brain itself does not.
"""

import argparse
import collections
import itertools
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

import cr_data
from build_creative import taste_sums
from creative_answers import ratings
from run_creative import IDEAL, OUT, life, memory, named, questions, three, under_curve

import ridge
from brain.calc.creative import apart, judge, liken, link, people, uses
from brain.calc.creative.think import Mind, soft
from brain.calc.creative.words import tokens


def logistic(x: np.ndarray, y: np.ndarray, small: float = 1.0, much: np.ndarray | float = 1.0) -> np.ndarray:
    """Weights and, last, the start. `small` keeps the weights small, the start is free. `much` is how much each row counts."""
    x = np.hstack([x, np.ones((len(x), 1))])
    keep = np.diag([small] * (x.shape[1] - 1) + [1e-9])
    w = np.zeros(x.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-(x @ w)))
        step = np.linalg.solve(x.T @ (x * (much * p * (1 - p))[:, None]) + keep, x.T @ (much * (y - p)) - keep @ w)
        w += step
        if np.abs(step).max() < 1e-9:
            break
    return w


# ---- people


def ten_words(seed: int) -> tuple[float, int, float | None]:
    """A mind from a grid much wider than people, and its score."""
    rng = random.Random(f"grid {seed}")
    mind = Mind(math.exp(rng.uniform(math.log(0.4), math.log(5))), max(1, round(math.exp(rng.uniform(0, math.log(people.MOST))))),
                min(0.9, max(0.1, rng.gauss(0.5, 0.1))), rng.random())
    return mind.gain, mind.reach, apart.score(memory(), apart.name(memory(), mind, rng=rng))


def learn_people(pool) -> None:
    """The population whose scores lie nearest to people's, the grid weighted to look like each population in turn."""
    rows = [r for r in pool.map(ten_words, range(6000), chunksize=20) if r[2] is not None]
    gain, reach, score = np.log([r[0] for r in rows]), np.array([float(r[1]) for r in rows]), np.array([r[2] for r in rows])
    points = np.linspace(0.05, 0.95, 19)
    goal = np.quantile([s for s, _ in cr_data.ten_words(False)], points)
    even = {k: math.log(min(people.MOST, k + 0.5) / max(1, k - 0.5)) for k in range(1, people.MOST + 1)}
    order = np.argsort(score)
    below = np.vectorize(lambda x, middle, spread: 0.5 * (1 + math.erf((math.log(x) - math.log(middle)) / spread / math.sqrt(2))))
    got = []
    for g, gs, r, rs in itertools.product((1.2, 1.3, 1.4, 1.5, 1.6), (0.25, 0.3, 0.35, 0.4), (1.5, 2.0, 2.5, 3.0), (0.7, 0.85, 1.0, 1.15)):
        low = np.where(reach <= 1, 0.0, below(np.maximum(reach - 0.5, 0.5), r, rs))
        high = np.where(reach >= people.MOST, 1.0, below(reach + 0.5, r, rs))
        w = np.exp(-0.5 * ((gain - math.log(g)) / gs) ** 2) * (high - low) / np.array([even[int(k)] for k in reach])
        share = np.cumsum(w[order]) / w.sum()
        got.append((float(np.sqrt(np.mean((np.interp(points, share, score[order]) - goal) ** 2))), g, gs, r, rs))
    now = (people.GAIN, people.GAIN_SPREAD, people.REACH, people.REACH_SPREAD)
    print("people in the code: gain {} {} reach {} {}".format(*now), *(f"scores {e:.2f} from people's on average" for e, *s in got if tuple(s) == now))
    got.sort()
    for error, *setting in got[:5]:
        print(f"   gain {setting[0]} {setting[1]} reach {setting[2]} {setting[3]}: scores {error:.2f} from people's on average")


# ---- judge


def life_at(job) -> tuple:
    """Somebody's three tasks when this much of what sets people apart is the same in all of them."""
    people.SHARED, one = job
    return life(one)


def learn_shared(pool) -> None:
    objects, problems, theirs = questions(False)
    print("people:", "  ".join(f"{k} {r:.3f} [{lo:.3f}, {hi:.3f}]" for k, (r, lo, hi) in theirs.items()))
    for share in (0.0, 0.1, 0.2, 0.25, 0.3, 0.4, 0.5):
        rows = list(pool.map(life_at, [(share, (seed, objects, problems)) for seed in range(1000)], chunksize=10))
        ties = {k: r for k, (r, _) in three(rows).items()}
        off = statistics.fmean(((ties[k] - r) / (hi - lo)) ** 2 for k, (r, lo, hi) in theirs.items())
        print(f"shared {share:.2f}{' *' if share == people.SHARED else '  '}", "  ".join(f"{k} {r:.3f}" for k, r in ties.items()), f"off by {off:.3f}")


def learn_new(pool) -> None:
    """Regression on the ratings, each object's put on one scale, an object weighing as the root of its answers. An
    object's answers get the taste learned from the other objects."""
    m = memory()
    told = collections.defaultdict(list)
    for object, answer, score in ratings():
        told[object].append((tokens(answer), score))
    parts = taste_sums(m)
    whole = ridge.total(parts.values())
    rows, goal, weight, owner = [], [], [], []
    for object, answers in told.items():
        (taste,), _ = ridge.fit(ridge.less(whole, parts[object]), 10.0)
        scores = [s for _, s in answers]
        middle, wide = statistics.fmean(scores), statistics.pstdev(scores)
        for words, score in answers:
            rows.append(list(judge.signals(m, m.find(object), words, taste).values()) + [1.0])
            goal.append((score - middle) / wide)
            weight.append(len(answers) ** -0.5)
            owner.append(object)
    x, y, w, o = np.array(rows), np.array(goal), np.array(weight), np.array(owner)

    def fit(use) -> np.ndarray:
        return np.linalg.solve(x[use].T @ (x[use] * w[use][:, None]) + 1e-6 * np.eye(x.shape[1]), x[use].T @ (y[use] * w[use]))

    b = fit(np.ones(len(y), bool))
    within = [np.corrcoef(x[o == k] @ fit(o != k), y[o == k])[0, 1] for k in told if len(told[k]) > 100]
    print("new in the code:", judge.WEIGHTS, "start", judge.START)
    print("   learned:", {k: round(float(v), 2) for k, v in zip(judge.WEIGHTS, b)}, "start", round(float(b[-1]), 2), f"r within objects left out {np.mean(within):.3f}")


def suit_rows(object: str) -> list[tuple[float, ...]]:
    """400 answers for the object and 400 for the others that name neither object."""
    m, rng = memory(), random.Random(object)
    told = collections.defaultdict(list)
    for o, answer, _ in ratings():
        told[o].append(answer)
    own = rng.sample(told[object], min(400, len(told[object])))
    others = [a for o in sorted(told) if o != object for a in told[o] if object not in a.lower() and o not in a.lower()]
    parts = lambda a: judge.belongs(m, m.find(object), a)
    return [(*p.values(), mine) for mine, answers in ((1.0, own), (0.0, rng.sample(others, 400))) for a in answers if (p := parts(a))]


def learn_suits(pool) -> None:
    objects = sorted({o for o, *_ in ratings()})
    rows = np.array([r for part in pool.map(suit_rows, objects) for r in part])
    b = logistic(rows[:, :-1], rows[:, -1])
    print("suits in the code:", judge.SUITS, "start", judge.SUITS_START)
    print("   learned:", {k: round(float(v), 2) for k, v in zip(judge.SUITS, b)}, "start", round(float(b[-1]), 2))


# ---- link


def fits(problem: cr_data.Problem) -> list[tuple[float, bool]]:
    m = memory()
    goes, skip = link.known(m, problem.cues)
    near = set().union(*(sorted(g, key=lambda w: (-g[w], w))[: link.WIDE] for g in goes)) - skip
    return [(math.log(link.fit(goes, w)), m.texts[w] == problem.answer) for w in near]


def learn_sure(pool) -> None:
    rows = np.array([r for part in pool.map(fits, cr_data.problems(False), chunksize=8) for r in part], float)
    b = logistic(rows[:, :1], rows[:, 1], 1e-6)
    print("sure in the code:", link.SURE)
    print("   learned:", tuple(round(float(v), 2) for v in b))


# ---- uses

SMALL = 10.0  # keeps the weights small, in marks
TIE = 0.4  # how much more than the marks say it counts that an idea belongs to the object (bench/creative_repair.py)
TIED = {"alike": 0.5, "able": 0.5, "usual": -1.0}  # the clues that show it
NEWER = 2.0  # how many times more than the marks say it counts that an idea is new: of the first twenty ideas .63 instead of .62 are good and new


def traits(object: str, thing: str) -> list[float]:
    """What the engine knows of an idea, and three things it does not use."""
    m = memory()
    i, t = m.find(object), m.ids[thing]
    return [*uses.clues(m, i, t).values(), m.near(i, t), m.doing(i)(m.vector(t), m.things[t]), -math.dist(m.body(i), m.body(t))]


class Marks:
    """What blind raters said of ideas for the choosing objects: does it work (0 to 1), how original is it (0 is the mean of
    people's answers, 1 their spread). An idea they never saw gets what the marks of the other objects let expect, and an
    object without marks what all of them do."""

    def __init__(self):
        rows = json.loads((OUT / "marks.json").read_text(encoding="utf-8"))
        self.known = {(o, t): (works, new) for o, t, works, new in rows if memory().ids.get(t) in memory().things}
        self.objects = sorted({o for o, _ in self.known})
        self.owner = np.array([o for o, _ in self.known])
        self.x = np.array([traits(o, t) for o, t in self.known])
        self.middle, self.wide = self.x.mean(0), self.x.std(0)
        works, new = np.array(list(self.known.values())).T
        self.works, self.new, self.both = (works >= 0.75).astype(float), new, ((works >= 0.75) & (new > 0)).astype(float)
        z = (self.x - self.middle) / self.wide
        self.rules = {}
        for o in (*self.objects, None):
            rest = np.array([owner != o for owner in self.owner])
            line = np.linalg.solve(z[rest].T @ z[rest] + SMALL * np.eye(z.shape[1]), z[rest].T @ (new[rest] - new[rest].mean()))
            self.rules[o] = logistic(z[rest], self.works[rest], SMALL), np.append(line, new[rest].mean()), logistic(z[rest], self.both[rest], SMALL)

    def of(self, object: str, thing: str) -> tuple[float, float, float]:
        """Works, originality, and works while more original than people's mean."""
        if got := self.known.get((object, thing)):
            return *got, float(got[0] == 1 and got[1] > 0)
        return self.guess(object, thing)

    def guess(self, object: str, thing: str) -> tuple[float, float, float]:
        """The same without a look at the marks of this idea."""
        z = np.append((np.array(traits(object, thing)) - self.middle) / self.wide, 1.0)
        works, new, both = (float(z @ b) for b in self.rules.get(object, self.rules[None]))
        return soft(works), new, soft(both)

    def learn(self, goal: np.ndarray, left: str | None = None) -> dict[str, float]:
        """Weights of the engine's clues per unit of each clue, without the marks of one object."""
        names = list(uses.WORKS)[1:]
        x, use = self.x[:, : len(names)], self.owner != left
        z = (x - x.mean(0)) / x.std(0)
        *b, start = logistic(z[use], goal[use], SMALL)
        if goal is self.both:
            for name, share in TIED.items():
                b[names.index(name)] += TIE * share
            b[names.index("new")] *= NEWER
        b = np.array(b) / x.std(0)
        return {"start": float(start - b @ x.mean(0))} | dict(zip(names, map(float, b)))


@lru_cache(maxsize=1)
def marks() -> Marks:
    return Marks()


@lru_cache(maxsize=1)
def people_said() -> dict:
    return named(False)


def quality(ideas: dict[str, list[str]]) -> dict[str, float]:
    """Of the first twenty ideas for every object: how many a person named, two people named, work, are new, are both."""
    m, told = memory(), people_said()
    who = [[len(told[o].get(m.ids[t], ())) for t in things] for o, things in ideas.items()]
    got = [marks().of(o, t) for o, things in ideas.items() for t in things]
    works, new, both = (statistics.fmean(c) for c in zip(*got))
    return {
        "hits": statistics.fmean(sum(n > 0 for n in w) / 20 for w in who), "named by two": statistics.fmean(sum(n > 1 for n in w) / 20 for w in who),
        "works": works, "original": new, "both": both,
        "marked": statistics.fmean((o, t) in marks().known for o, things in ideas.items() for t in things),
    }


def show(q: dict[str, float]) -> str:
    return " ".join(f"{k} {v:.3f}" for k, v in q.items())


def learn_uses(pool) -> None:
    got = marks()
    for name, goal, now in (("works", got.works, uses.WORKS), ("worth", got.both, uses.WORTH)):
        areas = []
        for o in got.objects:
            b, here = got.learn(goal, o), got.owner == o
            score = got.x[here][:, : len(b) - 1] @ np.array(list(b.values())[1:])
            if 0 < goal[here].sum() < here.sum():
                areas.append(under_curve(list(score[goal[here] == 1]), list(score[goal[here] == 0])))
        print(f"{name} in the code:", {k: round(v, 2) for k, v in now.items()})
        print("   learned:", {k: round(v, 2) for k, v in got.learn(goal).items()}, f"area on objects left out {statistics.fmean(areas):.3f}")
    m = memory()
    print("   first twenty:", show(quality({o: [i.thing for i in uses.imagine(m, m.find(o), IDEAL, enough=20)] for o in got.objects})))


# ---- like

LITTLE = 2.0  # keeps the weights small, in marks


def learn_like(pool) -> None:
    """Does it make sense that the thing has the quality? The marks are of blind raters, who were given things the engine had
    come up with for the choosing beginnings."""
    m, rows = memory(), json.loads((OUT / "marks_likes.json").read_text(encoding="utf-8"))
    names = list(liken.WORKS)[1:]
    x = np.array([[liken.clues(m, m.find(quality), m.ids[thing])[k] for k in names] for quality, _, thing, _ in rows])
    owner, y = np.array([" ".join(r[:2]) for r in rows]), np.array([r[3] for r in rows])
    middle, wide = x.mean(0), x.std(0)
    z = (x - middle) / wide
    chance = np.zeros(len(y))
    for one in set(owner):
        *b, start = logistic(z[owner != one], y[owner != one], LITTLE)
        chance[owner == one] = 1 / (1 + np.exp(-(z[owner == one] @ np.array(b) + start)))
    *b, start = logistic(z, y, LITTLE)
    b = np.array(b) / wide
    print("like in the code:", liken.WORKS)
    print("   learned:", {"start": round(float(start - b @ middle), 2)} | {k: round(float(v), 2) for k, v in zip(names, b)},
          f"area on beginnings left out {under_curve(list(chance[y > 0.5]), list(chance[y <= 0.5])):.3f}")
    print("   makes sense, of those it finds so sure:", {c: (round(float(y[chance >= c].mean()), 2), int((chance >= c).sum())) for c in (0.5, 0.6, 0.7, 0.8)})


LEARN = {"people": learn_people, "shared": learn_shared, "new": learn_new, "suits": learn_suits, "sure": learn_sure, "uses": learn_uses, "like": learn_like}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="*", choices=[*LEARN, []], help="all when none is named")
    args = parser.parse_args()
    with ProcessPoolExecutor(4) as pool:
        for name in args.what or LEARN:
            LEARN[name](pool)
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
