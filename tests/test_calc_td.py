import pytest

from brain.calc.td import rw_episode, td0_episode, train


def test_td_first_episode_only_moves_the_last_cue():
    step = td0_episode({}, ["A", "B", "C"], 1.0)
    assert step.values == {"A": 0.0, "B": 0.0, "C": 0.5}
    assert step.deltas == (0.0, 0.0, 1.0)


def test_td_second_episode_passes_value_one_step_back():
    first = td0_episode({}, ["A", "B", "C"], 1.0)
    second = td0_episode(first.values, ["A", "B", "C"], 1.0)
    assert second.values["A"] == 0.0
    assert second.values["B"] == pytest.approx(0.5 * 0.9 * 0.5)
    assert second.values["C"] == pytest.approx(0.75)
    assert second.deltas[-1] == pytest.approx(0.5)


def test_td_does_not_mutate_its_input():
    start = {"A": 0.2}
    td0_episode(start, ["A", "B"], 1.0)
    assert start == {"A": 0.2}


def test_rw_updates_only_the_cue_at_the_reward():
    step = rw_episode({"A": 0.3}, ["A", "B", "C"], 1.0)
    assert step.values == {"A": 0.3, "B": 0.0, "C": 0.5}
    assert step.deltas == (1.0,)


def test_td_converges_to_discounted_values():
    steps = train("td", ["A", "B", "C"], [1.0] * 200)
    v = steps[-1].values
    assert v["C"] == pytest.approx(1.0)
    assert v["B"] == pytest.approx(0.9)
    assert v["A"] == pytest.approx(0.81)


def test_single_cue_td_equals_rw():
    td = train("td", ["S"], [1.0, 0.0, 1.0])
    rw = train("rw", ["S"], [1.0, 0.0, 1.0])
    assert [s.values for s in td] == [s.values for s in rw]


def test_zero_reward_stays_zero():
    assert train("td", ["X", "Y"], [0.0] * 5)[-1].values == {"X": 0.0, "Y": 0.0}


def test_bad_inputs():
    with pytest.raises(ValueError):
        td0_episode({}, [], 1.0)
    with pytest.raises(ValueError):
        train("sarsa", ["A"], [1.0])
