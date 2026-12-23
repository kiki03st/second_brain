"""Learn the numbers of creative thinking again from the choosing part and show them next to those in the code.

    python bench/creative_settings.py            all four
    python bench/creative_settings.py people     how far people are apart, from the scores of ten words
    python bench/creative_settings.py new        weights of originality, from people's ratings
    python bench/creative_settings.py suits      does an idea belong to the object, own answers against others'
    python bench/creative_settings.py sure       from fit to the chance that a word is the answer

Needs numpy, which the brain itself does not.
"""

import argparse
import collections
import itertools
import math
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
from build_creative import taste_sums
from creative_answers import ratings
from run_creative import memory

import ridge
from brain.calc.creative import apart, judge, link, people
from brain.calc.creative.think import Mind
from brain.calc.creative.words import tokens


def logistic(x: np.ndarray, y: np.ndarray, small: float = 1.0) -> np.ndarray:
    """Weights and, last, the start. `small` keeps the weights small, the start is free."""
    x = np.hstack([x, np.ones((len(x), 1))])
    keep = np.diag([small] * (x.shape[1] - 1) + [1e-9])
    w = np.zeros(x.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-(x @ w)))
        step = np.linalg.solve(x.T @ (x * (p * (1 - p))[:, None]) + keep, x.T @ (y - p) - keep @ w)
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


LEARN = {"people": learn_people, "new": learn_new, "suits": learn_suits, "sure": learn_sure}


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
