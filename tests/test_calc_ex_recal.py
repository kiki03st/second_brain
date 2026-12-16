import math

from brain.calc.ex_recal import (
    RecalibratedDueFirstScheduler,
    apply_map,
    brier,
    histogram_fit,
    histogram_predict,
    isotonic_fit,
    isotonic_predict,
    logit,
    platt_fit,
    platt_predict,
    sigmoid,
)
from brain.calc.nx_fsrs import simulate
from brain.calc.nx_fsrs2 import FSRSDueFirstScheduler, window_reviews

MODEL = {
    "initial_stability": {"easy": 10.0, "mid": 5.0, "hard": 2.5},
    "pass_multiplier": {"easy": 2.5, "mid": 2.0, "hard": 1.5},
    "fail_multiplier": 0.5,
    "stability_floor": 1.0,
}


def small_data(n_items=8, n_runs=30, budget=2):
    items = [
        {"id": i, "difficulty": ["easy", "mid", "hard"][i % 3], "intro_run": i // 2, "seed": 100 + i}
        for i in range(n_items)
    ]
    return {"n_runs": n_runs, "budget": budget, "true_model": MODEL, "items": items, "uniform_seed": 7}


def test_isotonic_pools_violators():
    xs, ys = isotonic_fit([(0.1, 1), (0.2, 0), (0.3, 1), (0.4, 1)])
    assert xs == [0.1, 0.2, 0.3, 0.4]
    assert ys == [0.5, 0.5, 1.0, 1.0]


def test_isotonic_is_monotone_and_groups_equal_inputs():
    pairs = [(0.5, 0), (0.5, 1), (0.6, 0), (0.7, 1), (0.8, 0), (0.9, 1), (0.9, 1)]
    xs, ys = isotonic_fit(pairs)
    assert xs == [0.5, 0.6, 0.7, 0.8, 0.9]
    assert all(a <= b for a, b in zip(ys, ys[1:]))
    # weighted mean is preserved
    assert math.isclose(sum(y for _, y in pairs), sum(isotonic_predict((xs, ys), x) for x, _ in pairs))


def test_isotonic_predict_interpolates_and_clips():
    model = ([0.2, 0.6], [0.0, 1.0])
    assert isotonic_predict(model, 0.0) == 0.0
    assert isotonic_predict(model, 1.0) == 1.0
    assert math.isclose(isotonic_predict(model, 0.4), 0.5)


def test_histogram_bins_and_empty_bin_keeps_raw():
    model = histogram_fit([(0.05, 1), (0.08, 0), (0.95, 1), (1.0, 1)])
    assert model[0] == 0.5 and model[9] == 1.0 and model[5] is None
    assert histogram_predict(model, 0.01) == 0.5
    assert histogram_predict(model, 0.55) == 0.55


def test_platt_recovers_known_parameters():
    pairs = []
    for i in range(1, 100):
        r = i / 100
        p = sigmoid(0.5 * logit(r) - 1.0)
        n_pass = round(p * 200)
        pairs.extend([(r, 1)] * n_pass + [(r, 0)] * (200 - n_pass))
    a, b = platt_fit(pairs)
    assert abs(a - 0.5) < 0.02 and abs(b + 1.0) < 0.02
    assert 0 < platt_predict((a, b), 0.9) < 1


def test_platt_identity_on_calibrated_data_is_near_identity():
    pairs = [(0.25, 1)] * 25 + [(0.25, 0)] * 75 + [(0.75, 1)] * 75 + [(0.75, 0)] * 25
    a, b = platt_fit(pairs)
    assert abs(a - 1) < 1e-4 and abs(b) < 1e-4


def test_brier_and_apply_map():
    assert brier([(1.0, 1), (0.0, 0)]) == 0.0
    assert math.isclose(brier([(0.5, 1), (0.5, 0)]), 0.25)
    assert apply_map(lambda m, x: x * m, 2, [(0.1, 1)]) == [(0.2, 1)]


def test_recalibrated_scheduler_matches_raw_before_switch():
    data = small_data()
    raw = simulate(data, FSRSDueFirstScheduler())
    loop = simulate(data, RecalibratedDueFirstScheduler(15, lambda m, x: x * m, 0.5))
    assert window_reviews(loop["reviews"], 0, 14) == window_reviews(raw["reviews"], 0, 14)
    assert loop["recall"][:16] == raw["recall"][:16]


def test_recalibrated_scheduler_uses_map_after_switch():
    data = small_data()
    # a map that sends everything above the threshold: nothing is ever due after the switch
    loop = simulate(data, RecalibratedDueFirstScheduler(15, lambda m, x: m, 0.95))
    assert window_reviews(loop["reviews"], 15, 29) == []
    again = simulate(data, RecalibratedDueFirstScheduler(15, lambda m, x: m, 0.95))
    assert again == loop
