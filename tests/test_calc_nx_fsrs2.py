import json
from pathlib import Path

from brain.calc.nx_fsrs import FSRSScheduler, MemoryBankScheduler, simulate
from brain.calc.nx_fsrs2 import (
    DUE_THRESHOLD,
    FSRSDueFirstScheduler,
    MemoryBankDueFirstScheduler,
    due_first,
    window_reviews,
)

ROOT = Path(__file__).resolve().parent.parent

MODEL = {
    "initial_stability": {"easy": 10.0, "mid": 5.0, "hard": 2.5},
    "pass_multiplier": {"easy": 2.5, "mid": 2.0, "hard": 1.5},
    "fail_multiplier": 0.5,
    "stability_floor": 1.0,
}


def small_data(n_items=6, n_runs=12, budget=2):
    items = [
        {"id": i, "difficulty": ["easy", "mid", "hard"][i % 3], "intro_run": i // 2, "seed": 100 + i}
        for i in range(n_items)
    ]
    return {"n_runs": n_runs, "budget": budget, "true_model": MODEL, "items": items, "uniform_seed": 7}


def test_due_first_takes_highest_due_and_leaves_budget_unused():
    predicted = {0: 0.95, 1: 0.2, 2: 0.85, 3: 0.9, 4: 0.5}
    assert due_first(predicted, 2) == [3, 2]
    assert due_first(predicted, 10) == [3, 2, 4, 1]
    assert due_first({0: 0.99, 1: 0.95}, 5) == []


def test_due_first_ties_go_to_lowest_key():
    assert due_first({5: 0.5, 2: 0.5, 9: 0.5}, 2) == [2, 5]


def test_fsrs_due_first_reviews_only_due_items():
    s = FSRSDueFirstScheduler()
    s.introduce(0, 0)
    s.introduce(1, 0)
    assert s.pick(0, [0, 1], 2) == []  # both just introduced: R = 1
    late = s.pick(60, [0, 1], 2)
    assert late == [0, 1] and all(s.predict(i, 60) <= DUE_THRESHOLD for i in late)


def test_memorybank_due_first_prefers_higher_retention():
    s = MemoryBankDueFirstScheduler()
    s.introduce(0, 0)
    s.introduce(1, 0)
    s.record(1, 1, True)  # item 1: S = 2 at run 1, so it retains more at run 3
    assert s.pick(3, [0, 1], 1) == [1]


def test_due_first_simulation_is_deterministic_and_within_budget():
    data = small_data()
    for make in (FSRSDueFirstScheduler, MemoryBankDueFirstScheduler):
        a = simulate(data, make())
        assert a == simulate(data, make())
        for run in range(data["n_runs"]):
            assert sum(1 for rv in a["reviews"] if rv[0] == run) <= data["budget"]
        assert all(rv[2] <= DUE_THRESHOLD for rv in a["reviews"])


def test_due_first_does_not_change_lowest_r_policy():
    data = small_data()
    assert simulate(data, FSRSScheduler()) == simulate(data, FSRSScheduler())
    assert simulate(data, MemoryBankScheduler())["reviews"] != []


def test_window_reviews():
    reviews = [(99, 0, 0.5, True), (100, 1, 0.4, False), (199, 2, 0.3, True), (200, 3, 0.2, True)]
    assert window_reviews(reviews, 100, 199) == reviews[1:3]


def test_dataset_matches_criteria():
    data = json.loads((ROOT / "bench" / "data" / "review_sim2.json").read_text(encoding="utf-8"))
    items = data["items"]
    assert len(items) == 100 and data["n_runs"] == 200 and data["budget"] == 5
    counts = {lv: sum(1 for it in items if it["difficulty"] == lv) for lv in ("easy", "mid", "hard")}
    assert counts == {"easy": 34, "mid": 33, "hard": 33}
    assert sorted({it["intro_run"] for it in items}) == list(range(20))
    assert data["true_model"]["stability_floor"] == 1.0
    assert data["true_model"]["initial_stability"] == {"easy": 10.0, "mid": 5.0, "hard": 2.5}
