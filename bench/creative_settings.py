"""Learn the numbers of creative thinking again from the choosing part and show them next to those in the code.

    python bench/creative_settings.py            all seven
    python bench/creative_settings.py people     how people search and how far they are apart, from their lists of ten words
    python bench/creative_settings.py shared     how much of it goes with a person from task to task, from the ties between three tasks
    python bench/creative_settings.py new        how original people find an idea, from their marks
    python bench/creative_settings.py sure       from fit to the chance that a word is the answer
    python bench/creative_settings.py ways       how often people take each way to a use, from what they wrote one after another
    python bench/creative_settings.py uses       does an object do as a thing, from the blind raters' marks
    python bench/creative_settings.py like       does it make sense that a thing has a quality, from the same

Needs numpy, which the brain itself does not.
"""

import argparse
import collections
import json
import math
import random
import statistics
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
from build_creative import ANY, RATED, RATED_LIKES, Shared, marked, original, rated, teaching, yes
from creative_answers import KEPT, KEPT_QUALITIES, thing
from creative_crowd import MINUTE, twice
from creative_fair import written, wrote
from run_creative import OUT, correlation, life, memory, questions, three, under_curve

from brain.calc.creative import apart, judge, liken, link, people, think, uses
from brain.calc.creative.memory import Memory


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
    mind, rng, own = people.person(random.Random(f"ten {n}")), np.random.default_rng([7, n]), np.random.default_rng([8, n])
    words, easy, meaning, _ = nouns()
    easy, said, last, now, turn, paid = easy + people.OWN * own.standard_normal(len(easy)), [], None, 0, 0, 0.0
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


# ---- the ways to a use

READ = ("choosing", "confirming", "fresh", "unread", "left")  # the lists that had been read before the tenth round


def one_way(job: tuple[str, str]) -> collections.Counter:
    """What 300 simulated people say first, three things each, who know only one way."""
    object, way = job
    m, out = memory(), collections.Counter()
    for n in range(300):
        rng = random.Random(f"{object} {way} alone {n}")
        out.update(m.ids[x.thing] for x in uses.imagine(m, m.find(object), people.person(rng), 10 * MINUTE, rng, 3, cut=[w for w in uses.FINDERS if w != way]))
    return out


def taken(lists: Sequence[np.ndarray], steps: int = 60) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Which way each thing of a list came by cannot be seen, only how likely each way brings it: a row of `lists` for every
    thing, a column for every way. A hidden Markov model tells how often each way is taken, how often for the first thing, how
    often the same one twice in a row, and how often that would be if every idea came by any way (Baum and Welch's expectation
    and maximisation)."""
    ways = lists[0].shape[1]
    long = max(map(len, lists))
    brings = np.ones((long, len(lists), ways))  # what comes after the end of a list tells nothing
    for n, l in enumerate(lists):
        brings[: len(l), n] = l
    here = np.arange(long)[:, None] < [len(l) for l in lists]
    start, goes = np.full(ways, 1 / ways), np.full((ways, ways), 0.6 / (ways - 1)) + np.eye(ways) * (0.4 - 0.6 / (ways - 1))
    for _ in range(steps):
        ahead, size, back = np.empty_like(brings), np.empty(brings.shape[:2]), np.ones_like(brings)
        for k in range(long):
            ahead[k] = (ahead[k - 1] @ goes if k else start) * brings[k]
            size[k] = ahead[k].sum(1)
            ahead[k] /= size[k][:, None]
        for k in range(long - 2, -1, -1):
            back[k] = (brings[k + 1] * back[k + 1]) @ goes.T / size[k + 1][:, None]
        pairs = sum((ahead[k][here[k + 1]] / size[k + 1][here[k + 1]][:, None]).T @ (brings[k + 1] * back[k + 1])[here[k + 1]] for k in range(long - 1)) * goes
        start, goes = (ahead[0] * back[0]).mean(0), pairs / pairs.sum(1, keepdims=True)
    every = (ahead * back)[here]
    pairs /= pairs.sum()
    return every.mean(0), start, float(np.trace(pairs)), float(pairs.sum(0) @ pairs.sum(1))


def learn_ways(pool) -> None:
    """The four ways, and as a fifth anything there is. The ways are drawn as often as makes the uses of simulated people come
    by each of them as often as people's do."""
    m, lists = memory(), collections.defaultdict(list)
    for part in READ:
        for (object, _), line in written(part).items():
            if len(at := [(k, t) for k, t, _ in line if t is not None]) >= 3:
                lists[object].append(at)
    chosen = {o: random.Random(o).sample(l, min(len(l), 120)) for o, l in sorted(lists.items())}
    jobs = [(o, w) for o in chosen for w in uses.FINDERS]
    alone = dict(zip(jobs, pool.map(one_way, jobs)))
    chance = lambda o, t: [(alone[o, w][t] + 0.02) / (sum(alone[o, w].values()) + 0.02 * len(m.things)) for w in uses.FINDERS] + [1 / len(m.things)]
    look = lambda told: taken([np.array([chance(o, t) for t in l[:8]]) for o, ls in told.items() for l in ls if len(l) > 1])
    shares = lambda p: "  ".join(f"{w} {x:.3f}" for w, x in zip((*uses.FINDERS, "anything"), p))
    say = lambda name, got: print(f"{name:18}{shares(got[0])}\n{'   first idea':18}{shares(got[1])}\n   the same way again {got[2]:.3f}, by chance {got[3]:.3f}", flush=True)
    theirs = look({o: [[t for _, t in l] for l in ls] for o, ls in chosen.items()})
    say("people", theirs)
    for often in (None, uses.OFTEN):
        lines = pool.map(ways_drawn, [(often, o, tuple(tuple(k for k, _ in l) for l in ls[:6])) for o, ls in chosen.items()])
        ours = look({o: [l[: len(at)] for l, at in zip(got, [[k for k, _ in l] for l in chosen[o][:6]] * 20)] for o, got in zip(chosen, lines)})
        say("the ways in turn" if often is None else "drawn, as in code", ours)
    fit = {w: uses.OFTEN[w] * p / q for w, p, q in zip(uses.FINDERS, theirs[0], ours[0])}
    print("   learned:", {w: round(float(x / sum(fit.values())), 3) for w, x in fit.items()})


def ways_drawn(job: tuple[dict[str, float] | None, str, tuple[tuple[int, ...], ...]]) -> list[list[int]]:
    """The things in `creative_fair.wrote` when the ways are drawn that often, or take turns."""
    uses.OFTEN, *rest = job
    return [[t for _, t, _ in l] for l in wrote(tuple(rest))]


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


# ---- uses and likenesses

LAST = (  # the blind lists that confirm the numbers of the ninth, the eleventh and the fifteenth round; nothing is learned from them
    "rating_unasked", "rating_left", "rating_likes_books", "rating_unasked_again", "rating_actors", "rating_unmet", "rating_both",
)
FOLDS = 10
NOTICE = "# Marks of blind raters, two language models, from runs/creative: the share of them who say that {}{}.\n"
SURE = 0.75  # share of the raters from which on an idea counts as one that works
Marks = dict[tuple[str, str], list[float]]  # what was asked and the name of a thing, and the raters' marks for it: the share who say yes, how original they find it


def judged() -> Marks:
    """Would the object do as the thing, and how original is that: the means of the blind raters, for every idea of an engine and
    of the lists it was held against, in all rounds. In the first ones originality was marked on another scale and is left out.
    Nothing about the objects that are kept to check it."""
    m, got = memory(), collections.defaultdict(lambda: ([], []))
    rows = [(o, t, [works]) for o, t, works, _ in json.loads((OUT / "marks.json").read_text(encoding="utf-8"))]
    for path in sorted(OUT.glob("rating_*.json")):
        if "likes" not in path.name and path.stem not in LAST:
            for o, text, _, *raters in json.loads(path.read_text(encoding="utf-8"))["marks"]:
                rows.append((o, text if text in m.ids else thing(text, m.ids), [statistics.fmean(marks) for marks in zip(*raters)]))
    for o, t, marks in rows:
        if m.ids.get(t) in m.things and m.find(o) and m.texts[m.find(o)] not in KEPT:
            for all_of_them, mark in zip(got[m.texts[m.find(o)], t], marks):
                all_of_them.append(mark)
    return {k: [statistics.fmean(v) for v in both if v] for k, both in got.items()}


def liked() -> Marks:
    """Does it make sense that what has the quality ("slow train") is like the thing, for all that an engine or people came up with.
    Nothing about the qualities that are kept to check it."""
    m, got = memory(), collections.defaultdict(list)
    rows = [(f"{quality} {topic}".strip(), t, fits) for quality, topic, t, fits in json.loads((OUT / "marks_likes.json").read_text(encoding="utf-8"))]
    for path in sorted(OUT.glob("rating_likes_*.json")):
        if "choosing" not in path.name and path.stem not in LAST:  # the choosing ones are in the first file
            for beginning, t, _, *raters in json.loads(path.read_text(encoding="utf-8"))["marks"]:
                rows.append((beginning.removeprefix("The ").rpartition(" ")[0], t, statistics.fmean(fits for fits, _ in raters)))
    for question, t, fits in rows:
        if m.ids.get(t) in m.things and m.find(quality := question.partition(" ")[0]) and quality not in KEPT_QUALITIES:
            got[question, t].append(fits)
    return {k: [statistics.fmean(v)] for k, v in got.items()}


@dataclass(frozen=True)
class Taught:
    path: Path  # the table the build learns from
    says: str  # what a rater says yes to
    beside: str  # what the table tells besides
    marks: Callable[[], Marks]
    works: Callable[[Memory, int, int], float]


TAUGHT = {
    "works": Taught(RATED, "the object would do as the thing", " and, after a slash, how original they find it, 1 to 5", judged, uses.works),
    "sense": Taught(RATED_LIKES, "it makes sense to liken the one to the other", "", liked, liken.works),
}


class Quick(Shared):
    """The same gone through by numpy, which the build does without."""

    def __init__(self, kinds, rows, asked, things, sides) -> None:
        super().__init__(kinds, rows, asked, things, sides)
        self.kind, self.row, self.close = np.array(kinds), np.array(rows), np.array(self.near)
        self.begins, self.which = [run.start for run in self.runs], np.repeat(np.arange(len(self.runs)), [run.stop - run.start for run in self.runs])
        self.side = np.array([sides[t] for t in things])

    def times(self, pool, counts: Sequence[float]) -> list[float]:
        counts = np.array(counts)
        mixed = self.close @ np.add.reduceat(self.side * counts[:, None], self.begins)
        return (ANY * np.bincount(self.kind, counts)[self.kind] + self.row @ (self.row.T @ counts) + np.einsum("ij,ij->i", self.side, mixed[self.which])).tolist()


def by_the_rest(job: tuple[str, int]) -> list[tuple[tuple[int, int, str], float]]:
    """The chances of the ideas for a tenth of the questions, by what the marks for the others teach."""
    (name, part), m = job, memory()
    taught, (marks, *more) = TAUGHT[name], teaching(m)[name]
    asked = sorted({question for *_, question in marks})
    fold = {q: n % FOLDS for n, q in enumerate(random.Random(0).sample(asked, len(asked)))}
    m.about[name] = yes(m, [{k: y for k, y in marks.items() if fold[k[2]] != part}, *more], name, Quick)
    judge.mark.cache_clear()
    uses.works.cache_clear()
    return [((about, t, q), taught.works(m, about, t)) for about, t, q in marks if fold[q] == part]


def learn_marks(name: str, pool) -> None:
    m, taught, ideas = memory(), TAUGHT[name], collections.defaultdict(list)
    for (question, t), marks in taught.marks().items():
        ideas[question].append(f"{t} {'/'.join(f'{mark:.3g}' for mark in marks)}")
    table = NOTICE.format(taught.says, taught.beside) + "".join(f"{q}\t{', '.join(sorted(ideas[q]))}\n" for q in sorted(ideas))
    same = taught.path.exists() and taught.path.read_text(encoding="utf-8") == table
    print(f"{taught.path.name} is", "up to date" if same else "written anew: build the memory again")
    taught.path.write_text(table, encoding="utf-8")
    marks = rated(m, taught.path)
    chance = {k: p for part in pool.map(by_the_rest, [(name, n) for n in range(FOLDS)]) for k, p in part}
    area = lambda keys: under_curve([chance[k] for k in keys if marks[k] >= SURE], [chance[k] for k in keys if marks[k] < SURE])
    of = collections.defaultdict(list)
    for k in marks:
        of[k[2]].append(k)
    within = [area(keys) for keys in of.values() if 1 < sum(marks[k] >= SURE for k in keys) < len(keys) - 1]
    if name in m.about:
        print(f"{name} in the memory:", {k: round(x, 2) for k, x in m.about[name]["signs"].items()}, "start", round(m.about[name]["start"], 2))
    print(f"   {len(marks)} ideas for {len(of)} questions, on questions left out: area {area(list(marks)):.3f}, within a question {statistics.fmean(within):.3f}")
    print("   yes, of those it finds so sure:", {c: (round(statistics.fmean(sure), 2), len(sure)) for c in (0.5, 0.6, 0.7, 0.8, 0.9) if (sure := [marks[k] for k, p in chance.items() if p >= c])})


def learn_uses(pool) -> None:
    learn_marks("works", pool)


def learn_like(pool) -> None:
    learn_marks("sense", pool)


LEARN = {"people": learn_people, "shared": learn_shared, "new": learn_new, "sure": learn_sure, "ways": learn_ways, "uses": learn_uses, "like": learn_like}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="*", choices=[*LEARN, []], help="all when none is named")
    args = parser.parse_args()
    for name in args.what or LEARN:
        with ProcessPoolExecutor(4) as pool:  # a new one each time: three of them try other numbers than those in the code
            LEARN[name](pool)
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
