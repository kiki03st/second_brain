import math

import pytest

from brain.calc.nx_fsrs import (
    FSRSScheduler,
    MemoryBankScheduler,
    RoundRobinScheduler,
    UniformScheduler,
    calibration_error,
    lowest,
    mean_recall,
    memorybank_retention,
    memorybank_update,
    simulate,
    true_update,
)

MODEL = {
    "initial_stability": {"easy": 3.0, "mid": 1.5, "hard": 0.7},
    "pass_multiplier": {"easy": 2.5, "mid": 2.0, "hard": 1.5},
    "fail_multiplier": 0.5,
    "stability_floor": 0.3,
}


def small_data(n_items=6, n_runs=8, budget=2):
    items = [
        {"id": i, "difficulty": ["easy", "mid", "hard"][i % 3], "intro_run": i // 2, "seed": 100 + i}
        for i in range(n_items)
    ]
    return {"n_runs": n_runs, "budget": budget, "true_model": MODEL, "items": items, "uniform_seed": 7}


def test_lowest_breaks_ties_by_key():
    assert lowest({3: 0.5, 1: 0.5, 2: 0.1}, 2) == [2, 1]


def test_memorybank_rule():
    assert memorybank_retention(0, 1.0) == 1.0
    assert memorybank_retention(2, 1.0) == pytest.approx(math.exp(-2))
    assert memorybank_update(1.0, True) == 2.0
    assert memorybank_update(3.0, False) == 3.0


def test_memorybank_scheduler_picks_lowest_retention():
    s = MemoryBankScheduler()
    s.introduce(0, 0)
    s.introduce(1, 0)
    s.record(1, 1, True)  # item 1: S = 2, reviewed at run 1
    assert s.pick(3, [0, 1], 1) == [0]


def test_true_update_pass_fail_and_floor():
    assert true_update(1.0, "easy", True, MODEL) == 2.5
    assert true_update(1.0, "hard", False, MODEL) == 0.5
    assert true_update(0.4, "mid", False, MODEL) == 0.3


def test_round_robin_reviews_least_recent():
    s = RoundRobinScheduler()
    for i, run in [(0, 0), (1, 1), (2, 2)]:
        s.introduce(i, run)
    s.record(0, 3, True)
    assert s.pick(4, [0, 1, 2], 2) == [1, 2]


def test_uniform_is_seeded():
    a = UniformScheduler(5).pick(0, list(range(20)), 5)
    b = UniformScheduler(5).pick(0, list(range(20)), 5)
    assert a == b and len(set(a)) == 5


def test_fsrs_retrievability_falls_with_time_and_picks_oldest():
    s = FSRSScheduler()
    s.introduce(0, 0)
    s.introduce(1, 5)
    assert s.predict(0, 0) == pytest.approx(1.0)
    assert s.predict(0, 10) < s.predict(0, 3) < 1.0
    assert s.pick(10, [0, 1], 1) == [0]


def test_fsrs_fail_lowers_stability():
    s = FSRSScheduler()
    s.introduce(0, 0)
    s.introduce(1, 0)
    s.record(0, 5, True)
    s.record(1, 5, False)
    assert s.cards[1].stability < s.cards[0].stability


def test_simulation_is_deterministic_and_scores_every_scheduler():
    data = small_data()
    a = simulate(data, FSRSScheduler())
    b = simulate(data, FSRSScheduler())
    assert a == b
    assert a["recall"][0] is None
    assert all(0 <= r <= 1 for r in a["recall"][1:])
    # each run after the first reviews at most `budget` earlier items
    for run in range(data["n_runs"]):
        assert sum(1 for rv in a["reviews"] if rv[0] == run) <= data["budget"]
    for sched in (MemoryBankScheduler(), RoundRobinScheduler(), UniformScheduler(1)):
        assert len(simulate(data, sched)["recall"]) == data["n_runs"]


def test_item_streams_are_shared_across_schedulers():
    """The k-th review of an item uses the same draw whichever scheduler asked for it."""
    data = small_data(n_items=1, n_runs=4, budget=1)
    a = simulate(data, RoundRobinScheduler())["reviews"]
    b = simulate(data, MemoryBankScheduler())["reviews"]
    assert [rv[3] for rv in a] == [rv[3] for rv in b]


def test_mean_recall_window():
    assert mean_recall([None, 0.2, 0.4, 0.6], 1, 2) == pytest.approx(0.3)


def test_calibration_error_bins():
    pairs = [(0.95, True), (0.95, True), (0.15, False), (0.15, True)]
    err, bins = calibration_error(pairs)
    # bin 0.9: |0.95 - 1.0| = 0.05 (2 reviews); bin 0.1: |0.15 - 0.5| = 0.35 (2 reviews)
    assert err == pytest.approx((2 * 0.05 + 2 * 0.35) / 4)
    assert [b[1] for b in bins] == [2, 2]
    assert calibration_error([(1.0, True)])[0] == pytest.approx(0.0)
