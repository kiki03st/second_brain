import random

from brain.calc.nx_bandit import (
    discounted_ts, epsilon_greedy, ewa_greedy, means_abrupt, means_drift,
    means_stationary, run, sliding_window_ts, stationary_ts,
)


def test_discounted_counts_decay_and_add():
    pol = discounted_ts(0.5)
    state = pol.init(2)
    pol.update(state, 0, 1)
    pol.update(state, 1, 0)
    assert state["s"] == [0.5, 0.0]
    assert state["f"] == [0.0, 1.0]


def test_sliding_window_forgets_old_steps():
    pol = sliding_window_ts(2)
    state = pol.init(2)
    for arm, r in ((0, 1), (0, 1), (1, 0)):
        pol.update(state, arm, r)
    assert state["s"] == [1.0, 0.0]
    assert state["f"] == [0.0, 1.0]
    assert len(state["hist"]) == 2


def test_stationary_counts_accumulate():
    pol = stationary_ts()
    state = pol.init(1)
    for r in (1, 1, 0):
        pol.update(state, 0, r)
    assert state["s"] == [2.0] and state["f"] == [1.0]


def test_epsilon_greedy_sample_average_and_greedy_choice():
    pol = epsilon_greedy(0.0)
    state = pol.init(3)
    pol.update(state, 2, 1)
    pol.update(state, 2, 0)
    assert state["q"][2] == 0.5
    assert pol.choose(state, random.Random(0)) == 2


def test_ewa_greedy_constant_step():
    pol = ewa_greedy(0.1)
    state = pol.init(2)
    pol.update(state, 1, 1)
    assert abs(state["q"][1] - 0.1) < 1e-12
    assert pol.choose(state, random.Random(0)) == 1


def test_mean_tables():
    assert means_stationary([0.1, 0.2], 3) == [[0.1, 0.2]] * 3
    table = means_abrupt([[0.1], [0.9]], 2, 4)
    assert [row[0] for row in table] == [0.1, 0.1, 0.9, 0.9]
    drift = means_drift([0.0], 0.5, 0.4, 4, 2)
    assert abs(drift[0][0] - 0.5) < 1e-12 and abs(drift[1][0] - 0.9) < 1e-12


def test_run_is_deterministic_and_zero_regret_when_arms_equal():
    table = means_stationary([0.3, 0.7], 200)
    pol = stationary_ts()
    assert run(pol, table, 1, 2) == run(pol, table, 1, 2)
    assert run(pol, means_stationary([0.5, 0.5], 50), 1, 2) == 0.0


def test_thompson_finds_best_arm_when_stationary():
    table = means_stationary([0.1, 0.9], 500)
    assert run(stationary_ts(), table, 3, 4) < 20


def test_forgetting_helps_after_a_switch():
    table = means_abrupt([[0.9, 0.1], [0.1, 0.9]], 1000, 2000)
    assert run(sliding_window_ts(100), table, 5, 6) < run(stationary_ts(), table, 5, 6)
