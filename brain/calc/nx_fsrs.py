"""Review schedulers for the nx-fsrs experiment: FSRS, MemoryBank and two baselines.

Experiment only: nothing in brain/run.py, the CLI or the roles uses this module.

Every scheduler sees only its own review log (review times in runs and pass/fail),
never the hidden true model. 1 run = 1 day. No clock, no file IO, no global state:
FSRS cards get explicit ids and datetimes from a fixed epoch, fuzzing is off, and the
uniform baseline draws from an explicit seed.

`simulate` runs one scheduler against the hidden true model described in
bench/data/review_sim.json (passed in as a dict).
"""

import math
import random
from datetime import datetime, timedelta, timezone

EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)


def run_time(run):
    """The datetime of a run (1 run = 1 day after a fixed epoch)."""
    return EPOCH + timedelta(days=run)


def lowest(scores, k):
    """The k keys with the lowest score; ties go to the lowest key."""
    return [key for _, key in sorted((score, key) for key, score in scores.items())[:k]]


# --- MemoryBank -----------------------------------------------------------------------


def memorybank_retention(t, strength):
    """MemoryBank's predicted retention exp(-t / S)."""
    return math.exp(-t / strength)


def memorybank_update(strength, passed):
    """S += 1 on a pass; on a fail S stays (the paper gives no fail rule; design)."""
    return strength + 1 if passed else strength


class MemoryBankScheduler:
    name = "memorybank"

    def __init__(self):
        self.strength = {}
        self.last = {}

    def introduce(self, item, run):
        self.strength[item] = 1.0
        self.last[item] = run

    def predict(self, item, run):
        return memorybank_retention(run - self.last[item], self.strength[item])

    def pick(self, run, candidates, k):
        return lowest({i: self.predict(i, run) for i in candidates}, k)

    def record(self, item, run, passed):
        self.strength[item] = memorybank_update(self.strength[item], passed)
        self.last[item] = run


# --- FSRS -----------------------------------------------------------------------------


class FSRSScheduler:
    """The `fsrs` package with default parameters and desired retention 0.9.

    Each run, review the k items with the lowest predicted retrievability. Rating:
    Good on a pass, Again on a fail; the introduction is a Good review. Fuzzing is
    disabled only so that no global random state is touched (it changes due dates,
    which this scheduler does not use).
    """

    name = "fsrs"

    def __init__(self, desired_retention=0.9):
        from fsrs import Scheduler

        self.scheduler = Scheduler(desired_retention=desired_retention, enable_fuzzing=False)
        self.cards = {}

    def introduce(self, item, run):
        from fsrs import Card

        card = Card(card_id=item + 1, due=run_time(run))
        self.cards[item] = card
        self.record(item, run, True)

    def predict(self, item, run):
        return self.scheduler.get_card_retrievability(self.cards[item], run_time(run))

    def pick(self, run, candidates, k):
        return lowest({i: self.predict(i, run) for i in candidates}, k)

    def record(self, item, run, passed):
        from fsrs import Rating

        rating = Rating.Good if passed else Rating.Again
        self.cards[item], _ = self.scheduler.review_card(self.cards[item], rating, run_time(run))


# --- Baselines ------------------------------------------------------------------------


class RoundRobinScheduler:
    """Least recently reviewed first; ties go to the lowest item id."""

    name = "round-robin"

    def __init__(self):
        self.last = {}

    def introduce(self, item, run):
        self.last[item] = run

    def pick(self, run, candidates, k):
        return lowest({i: self.last[i] for i in candidates}, k)

    def record(self, item, run, passed):
        self.last[item] = run


class UniformScheduler:
    """k items drawn uniformly without replacement from a seeded stream."""

    name = "uniform"

    def __init__(self, seed):
        self.rng = random.Random(seed)

    def introduce(self, item, run):
        pass

    def pick(self, run, candidates, k):
        return sorted(self.rng.sample(sorted(candidates), min(k, len(candidates))))

    def record(self, item, run, passed):
        pass


# --- Hidden true model and simulation -------------------------------------------------


def true_recall(t, stability):
    return math.exp(-t / stability)


def true_update(stability, difficulty, passed, model):
    if passed:
        return stability * model["pass_multiplier"][difficulty]
    return max(model["stability_floor"], stability * model["fail_multiplier"])


def simulate(data, scheduler):
    """Run one scheduler against the hidden true model.

    Returns {"recall": [mean true recall per run, or None before any item exists],
    "reviews": [(run, item, predicted or None, passed)]}. Per run: true recall is
    measured at the start of the run, then the run's new items are introduced, then
    the scheduler reviews `budget` items introduced in earlier runs.
    """
    model = data["true_model"]
    items = data["items"]
    streams = {it["id"]: random.Random(it["seed"]) for it in items}
    stability = {}
    last = {}
    recall_by_run = []
    reviews = []
    for run in range(data["n_runs"]):
        known = sorted(stability)
        if known:
            recall_by_run.append(sum(true_recall(run - last[i], stability[i]) for i in known) / len(known))
        else:
            recall_by_run.append(None)
        for it in items:
            if it["intro_run"] == run:
                stability[it["id"]] = model["initial_stability"][it["difficulty"]]
                last[it["id"]] = run
                scheduler.introduce(it["id"], run)
        for i in scheduler.pick(run, known, data["budget"]):
            predicted = scheduler.predict(i, run) if hasattr(scheduler, "predict") else None
            passed = streams[i].random() < true_recall(run - last[i], stability[i])
            stability[i] = true_update(stability[i], items[i]["difficulty"], passed, model)
            last[i] = run
            scheduler.record(i, run, passed)
            reviews.append((run, i, predicted, passed))
    return {"recall": recall_by_run, "reviews": reviews}


def mean_recall(recall_by_run, first, last):
    window = recall_by_run[first : last + 1]
    return sum(window) / len(window)


def calibration_error(pairs, width=0.1):
    """Review-count-weighted mean |mean predicted - observed pass rate| over bins of
    predicted value (bins [0, 0.1), ..., [0.9, 1.0]). pairs: (predicted, passed).

    Returns (error, bins) with bins a list of (lower edge, count, mean predicted, pass rate).
    Within a bin the predicted side is the bin's mean prediction (design).
    """
    n_bins = round(1 / width)
    groups = {}
    for predicted, passed in pairs:
        b = min(int(predicted / width), n_bins - 1)
        groups.setdefault(b, []).append((predicted, passed))
    bins = []
    total = 0
    weighted = 0.0
    for b in sorted(groups):
        group = groups[b]
        mean_pred = sum(p for p, _ in group) / len(group)
        rate = sum(1 for _, ok in group if ok) / len(group)
        bins.append((round(b * width, 10), len(group), mean_pred, rate))
        total += len(group)
        weighted += len(group) * abs(mean_pred - rate)
    return (weighted / total if total else None), bins
