"""Learn the numbers of creative thinking again from the choosing part and show them next to those in the code.

    python bench/creative_settings.py            all six
    python bench/creative_settings.py people     how people search and how far they are apart, from their lists of ten words
    python bench/creative_settings.py shared     how much of it goes with a person from task to task, from the ties between three tasks
    python bench/creative_settings.py new        how original people find an idea, from their marks
    python bench/creative_settings.py sure       from fit to the chance that a word is the answer
    python bench/creative_settings.py uses       does an object do as a thing, from the blind raters' marks
    python bench/creative_settings.py like       does it make sense that a thing has a quality, from the same and from Fig-QA

Needs numpy, which the brain itself does not.
"""

import argparse
import collections
import hashlib
import json
import math
import random
import statistics
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
from build_creative import marked, original
from cr_figures import likenesses
from creative_answers import thing
from creative_crowd import twice
from run_creative import OUT, correlation, life, memory, questions, three, under_curve

from brain.calc.creative import apart, judge, liken, link, people, think, uses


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

Setting = tuple[float, ...]  # gain and its spread, reach and its spread, how fast search spreads out, what a word pulls
STEPS = (0.1, 0.05, 0.1, 0.15, 0.02, 4.0)
CLOSE = (0.1, 0.1, 0.5)  # far enough off to matter: a tenth of how often two people agree or a word brings the next, half a point of the score
POINTS = np.linspace(0.05, 0.95, 19)


@lru_cache(maxsize=1)
def nouns() -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[int, int]]:
    """The words of `apart`, the logarithm of how easily they come to mind, their meanings, and where each of them stands."""
    easy = apart.nouns(memory())
    return np.array(list(easy)), np.log(list(easy.values())), np.array([memory().vector(i) for i in easy], np.float32), {i: k for k, i in enumerate(easy)}


@lru_cache(maxsize=None)
def leads(word: int) -> tuple[list[int], np.ndarray]:
    """Where the words stand that a word reminds people of, and how many people."""
    words, _, _, at = nouns()
    goes = {at[w]: share for w, share in memory().out("assoc", int(words[word])).items() if w in at}
    return list(goes), np.array(list(goes.values()))


def ten_words(job: tuple[Setting, int]) -> list[int]:
    """`apart.name` for one simulated person, by numpy and so some forty times as fast."""
    (people.GAIN, people.GAIN_SPREAD, people.REACH, people.REACH_SPREAD, wider, pull), n = job
    mind, rng = people.person(random.Random(f"ten {n}")), np.random.default_rng([7, n])
    words, easy, meaning, _ = nouns()
    easy, said, last, now, turn, paid = easy.copy(), [], None, 0, 0, 0.0
    while len(said) < 10 and (many := min(mind.reach, int(np.isfinite(easy).sum()))):
        now, strong = now + 1, easy
        if last is not None:
            goes, share = leads(last)
            strong = easy.copy()
            strong[goes] += np.log1p(pull * share)
        keys = mind.gain * (1 + turn) ** -wider * strong - np.log(-np.log(rng.random(len(strong))))
        batch = np.argpartition(-keys, many - 1)[:many]
        batch = batch[np.argsort(-keys[batch])]
        fresh = 1 - mind.hold * np.maximum(0, (meaning[batch] @ meaning[said].T).max(1)) if said else np.ones(len(batch))
        good = fresh >= mind.strict
        best = int(np.argmax(np.where(good, fresh, -1) if good.any() else fresh))
        last, got = int(batch[best]), float(fresh[best]) if good[best] else 0.0
        if got:
            said.append(last)
            easy[last] = -np.inf
        easy[batch[~good]] = -np.inf
        paid += got
        turn += got <= paid / now
    return [int(words[k]) for k in said]


def shows(lists: Sequence[Sequence[int]], scores: Sequence[float]) -> tuple[np.ndarray, float, np.ndarray]:
    """How likely two people say the same at each of the ten places, what share of people a word reminds of the next one, how
    the scores are spread."""
    m = memory()
    alike = [twice(collections.Counter(l[k] for l in lists if l[k])) for k in range(10)]
    return np.array(alike), statistics.fmean(m.out("assoc", a).get(b, 0.0) for l in lists for a, b in zip(l, l[1:]) if a and b and a != b), np.quantile(scores, POINTS)


def learn_people(pool) -> None:
    """Six numbers from three things that people's lists show: down the hill from those in the code."""
    m, told = memory(), cr_data.ten_words(False)
    goal = shows([[m.find(w) for w in words] for _, words in told], [s for s, _ in told])
    tried: dict[Setting, tuple[float, ...]] = {}

    def off(setting: Setting) -> tuple[float, ...]:
        if setting not in tried:
            lists = list(pool.map(ten_words, [(setting, n) for n in range(3000)], chunksize=25))
            got = shows(lists, [s for l in lists if (s := apart.score(m, [m.texts[i] for i in l])) is not None])
            each = float(np.sqrt(np.mean(np.log(got[0] / goal[0]) ** 2))), abs(math.log(got[1] / goal[1])), float(np.sqrt(np.mean((got[2] - goal[2]) ** 2)))
            tried[setting] = sum((x / c) ** 2 for x, c in zip(each, CLOSE)), *each
        return tried[setting]

    say = lambda name, s: print(f"{name} gain {s[0]:g} {s[1]:g} reach {s[2]:g} {s[3]:g} wider {s[4]:g} pull {s[5]:g}: off by {off(s)[0]:.1f};",
                                "two people the same {:.0%}, what a word brings {:.0%}, scores {:.2f}".format(*off(s)[1:]))
    best = now = (people.GAIN, people.GAIN_SPREAD, people.REACH, people.REACH_SPREAD, think.WIDER, think.PULL)
    say("people in the code:", now)
    for part in (1.0, 0.5):
        better = True
        while better:
            tries = (tuple(round(x + side * part * step * (k == d), 4) for k, (x, step) in enumerate(zip(best, STEPS))) for d in range(6) for side in (1, -1))
            better = next((t for t in tries if min(t) > 0 and off(t)[0] < off(best)[0]), None)
            best = better or best
    say("   learned:", best)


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


def by_the_others(object: str) -> tuple[float, float, dict]:
    """How well the marks of the other rated objects foretell those of this one: of all answers, of the things they name."""
    m = memory()
    m.about["new"] = mark = original(m, object)
    rows = [(judge.scored(mark, signs, v), y, name) for signs, v, y, name in marked(m)[object]]
    of = collections.defaultdict(list)
    for _, y, name in rows:
        if name:
            of[name].append(y)
    i = m.find(object)
    return correlation([(x, y) for x, y, _ in rows]), correlation([(judge.new(m, i, t), statistics.fmean(y)) for t, y in of.items()]), mark["signs"]


def learn_new(pool) -> None:
    m = memory()
    whole, things, weights = zip(*pool.map(by_the_others, marked(m)))
    now = m.about["new"]
    print("new in the memory:", {k: round(v, 3) for k, v in now["signs"].items()}, "start", round(now["start"], 2))
    print("   learned without one object:", {k: [round(f(w[k] for w in weights), 3) for f in (min, max)] for k in now["signs"]})
    print(f"   r with the marks of that object: answers {statistics.fmean(whole):.3f}, things they name {statistics.fmean(things):.3f}")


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
LAST = ("rating_strangers", "rating_judged", "rating_likes_fresh")  # the blind lists that confirm the numbers in the code; nothing is learned from them


def judged() -> dict[tuple[str, int], float]:
    """Would the object do as the thing, 0 to 1: the mean of the blind raters, for every idea of an engine and of the lists it
    was held against, in all rounds."""
    m, got = memory(), collections.defaultdict(list)
    rows = [(o, t, works) for o, t, works, _ in json.loads((OUT / "marks.json").read_text(encoding="utf-8"))]
    for path in sorted(OUT.glob("rating_*.json")):
        if "likes" not in path.name and path.stem not in LAST:
            for o, text, _, *raters in json.loads(path.read_text(encoding="utf-8"))["marks"]:
                rows.append((o, text if text in m.ids else thing(text, m.ids), statistics.fmean(works for works, _ in raters)))
    for o, t, works in rows:
        if m.ids.get(t) in m.things:
            got[o, m.ids[t]].append(works)
    return {k: statistics.fmean(v) for k, v in got.items()}


def learn_uses(pool) -> None:
    m, marks = memory(), judged()
    names = list(uses.WORKS)[1:]
    x = np.array([[uses.clues(m, m.find(o), t)[k] for k in names] for o, t in marks])
    owner, y = np.array([o for o, _ in marks]), np.array([float(w >= 0.75) for w in marks.values()])
    middle, wide = x.mean(0), x.std(0)
    z = (x - middle) / wide
    chance, areas = np.zeros(len(y)), []
    for o in sorted(set(owner)):
        here = owner == o
        *b, start = logistic(z[~here], y[~here], SMALL)
        chance[here] = 1 / (1 + np.exp(-(z[here] @ np.array(b) + start)))
        if 2 < y[here].sum() < here.sum() - 2:
            areas.append(under_curve(list(chance[here & (y == 1)]), list(chance[here & (y == 0)])))
    *b, start = logistic(z, y, SMALL)
    b = np.array(b) / wide
    print("works in the code:", uses.WORKS)
    print("   learned:", {"start": round(float(start - b @ middle), 2)} | {k: round(float(v), 2) for k, v in zip(names, b)}, f"from {len(y)} ideas for {len(set(owner))} objects")
    print(f"   area on objects left out {under_curve(list(chance[y == 1]), list(chance[y == 0])):.3f}, within an object {statistics.fmean(areas):.3f}")
    print("   works, of those it finds so sure:", {c: (round(float(y[chance >= c].mean()), 2), int((chance >= c).sum())) for c in (0.5, 0.6, 0.7, 0.8, 0.9)})


# ---- like

LITTLE = 2.0  # keeps the weights small, in marks
FAR = 0.3  # what a likeness out of Fig-QA counts, a mark being one: they are easier, the thing has the quality or its opposite


def likes() -> list[tuple[str, str, str, float]]:
    """A quality, what has it, a thing, and whether it makes sense that it is a likeness, 0 to 1: the mean of the blind raters,
    for all that an engine or people came up with."""
    rows = [tuple(r) for r in json.loads((OUT / "marks_likes.json").read_text(encoding="utf-8"))]
    for path in sorted(OUT.glob("rating_likes_*.json")):
        if "choosing" not in path.name and path.stem not in LAST:  # the choosing ones are in the first file
            for beginning, name, _, *raters in json.loads(path.read_text(encoding="utf-8"))["marks"]:
                quality, _, topic = beginning.removeprefix("The ").rpartition(" ")[0].partition(" ")
                rows.append((quality, topic, name, statistics.fmean(fits for fits, _ in raters)))
    return rows


def learn_like(pool) -> None:
    m, marks, others = memory(), likes(), likenesses(memory(), False)
    names = list(liken.WORKS)[1:]
    clues = lambda quality, thing: [liken.clues(m, quality, thing)[k] for k in names]
    x, far = np.array([clues(m.find(q), m.ids[t]) for q, _, t, _ in marks]), np.array([clues(f.quality, f.thing) for f in others])
    y, told = np.array([r[3] for r in marks]), np.array([float(f.so) for f in others])
    middle, wide = (both := np.vstack([x, far])).mean(0), both.std(0)
    z, far = (x - middle) / wide, (far - middle) / wide
    counts = lambda n, k: np.r_[np.ones(n), np.full(k, FAR)]

    def without(owner: np.ndarray, rows: np.ndarray, learn) -> np.ndarray:
        out = np.zeros(len(rows))
        for one in sorted(set(owner)):
            *b, start = learn(owner != one)
            out[owner == one] = 1 / (1 + np.exp(-(rows[owner == one] @ np.array(b) + start)))
        return out

    beginning, fold = np.array([" ".join(r[:2]) for r in marks]), np.array([int(hashlib.sha256(f.pair.encode()).hexdigest(), 16) // 5 % 5 for f in others])
    chance = without(beginning, z, lambda keep: logistic(np.vstack([z[keep], far]), np.r_[y[keep], told], LITTLE, counts(keep.sum(), len(far))))
    theirs = without(fold, far, lambda keep: logistic(np.vstack([z, far[keep]]), np.r_[y, told[keep]], LITTLE, counts(len(z), keep.sum())))
    *b, start = logistic(np.vstack([z, far]), np.r_[y, told], LITTLE, counts(len(z), len(far)))
    b = np.array(b) / wide
    area = lambda p, y: under_curve(list(p[y > 0.5]), list(p[y <= 0.5]))
    print("like in the code:", liken.WORKS)
    print("   learned:", {"start": round(float(start - b @ middle), 2)} | {k: round(float(v), 2) for k, v in zip(names, b)}, f"from {len(y)} marks and {len(told)} likenesses of Fig-QA")
    print(f"   area on beginnings left out {area(chance, y):.3f}, on Fig-QA, pairs left out, {area(theirs, told):.3f}")
    print("   makes sense, of those it finds so sure:", {c: (round(float(y[chance >= c].mean()), 2), int((chance >= c).sum())) for c in (0.5, 0.6, 0.7, 0.8, 0.9)})


LEARN = {"people": learn_people, "shared": learn_shared, "new": learn_new, "sure": learn_sure, "uses": learn_uses, "like": learn_like}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="*", choices=[*LEARN, []], help="all when none is named")
    args = parser.parse_args()
    for name in args.what or LEARN:
        with ProcessPoolExecutor(4) as pool:  # a new one each time: the first two try other numbers than those in the code
            LEARN[name](pool)
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
