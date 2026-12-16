"""Small-case behaviour of brain/calc/ex_replay.py (experiment, docs/bench/ex_criteria.md)."""

import random

import numpy as np
import pytest

from brain.calc import ex_replay as m

ACTIONS = {"up": [-1, 0], "down": [1, 0], "left": [0, -1], "right": [0, 1]}


def corridor(n=4):
    """A 1 x n corridor, start at the left end."""
    return m.make_maze(1, n, [], [0, 0], ACTIONS)


def test_make_maze_walls_and_edges_keep_state():
    maze = m.make_maze(2, 3, [[0, 1]], [0, 0], ACTIONS)
    up, down, left, right = range(4)
    assert maze["next"][0, right] == 0        # wall at (0, 1)
    assert maze["next"][0, up] == 0           # grid edge
    assert maze["next"][0, down] == 3
    assert maze["next"][3, right] == 4
    assert maze["walls"] == [1]
    assert maze["start"] == 0


def test_env_step_goal_is_terminal_with_reward():
    maze = corridor()
    assert m.env_step(maze, 3, 2, 3) == (3, 1.0, True)
    assert m.env_step(maze, 3, 1, 3) == (2, 0.0, False)


def test_softmax_rows_sum_to_one_and_prefer_larger():
    p = m.softmax(np.array([[0.0, 1.0], [2.0, 2.0]]), 5.0)
    assert np.allclose(p.sum(axis=1), 1.0)
    assert p[0, 1] > p[0, 0]
    assert np.allclose(p[1], [0.5, 0.5])


def test_gain_zero_without_change_positive_for_better_action():
    q = np.array([0.0, 0.0, 0.0, 0.0])
    assert m.gain(q, 1, 0.0, 5.0) == 0.0
    assert m.gain(q, 1, 0.9, 5.0) > 0.0
    # lowering a non-best action shifts probability to the better ones: still a gain
    q2 = np.array([0.5, 0.2, 0.2, 0.2])
    assert m.gain(q2, 3, 0.0, 5.0) > 0.0


def _model_corridor(maze, goal):
    model = m.new_model(maze["n_states"], maze["n_actions"])
    for s in range(maze["n_states"]):
        for a in range(maze["n_actions"]):
            s2, r, t = m.env_step(maze, goal, s, a)
            model["known"][s, a] = True
            model["next"][s, a] = s2
            model["reward"][s, a] = r
            model["term"][s, a] = t
    return model


def test_need_row_is_successor_representation():
    maze = corridor(3)
    model = _model_corridor(maze, 2)
    Q = np.zeros((3, 4))
    need = m.need_row(Q, model, 0, 0.9, 5.0)
    T = m.transition_matrix(Q, model, 5.0)
    M = np.linalg.inv(np.eye(3) - 0.9 * T)
    assert np.allclose(need, M[0])
    assert need[0] >= 1.0
    # terminal transitions carry no mass: from state 1 "right" (prob 1/4) ends the episode
    assert np.isclose(T[1].sum(), 0.75)


def test_md_evb_picks_the_goal_transition_first():
    maze = corridor(4)
    model = _model_corridor(maze, 3)
    Q = np.zeros((4, 4))
    evb = m.md_evb(Q, model, 0, 0.9, 5.0)
    i = m.argmax_random_tie(evb, random.Random(0))
    assert divmod(i, 4) == (2, 3)             # the step into the goal
    assert evb[2, 3] > 0
    # unknown entries are never chosen
    model["known"][2, 3] = False
    assert np.isneginf(m.md_evb(Q, model, 0, 0.9, 5.0)[2, 3])


def test_md_need_weights_by_distance_from_current_state():
    maze = corridor(5)
    model = _model_corridor(maze, 4)
    Q = np.zeros((5, 4))
    Q[3, 3] = 1.0
    Q[2, 3] = 0.9
    # with the agent at 1 and a policy leaning right, state 1 is needed more than state 0
    need = m.need_row(Q, model, 1, 0.9, 5.0)
    assert need[1] > need[0]


def test_argmax_random_tie_is_seeded():
    v = np.array([1.0, 3.0, 3.0, 0.0])
    picks = {m.argmax_random_tie(v, random.Random(s)) for s in range(20)}
    assert picks == {1, 2}
    assert m.argmax_random_tie(np.array([0.0, 2.0]), random.Random(0)) == 1


def test_predecessors():
    maze = corridor(3)
    model = _model_corridor(maze, 2)
    pre = set(m.predecessors(model, 1))
    # into state 1: from 0 right, from 1 up/down (stay), from 2 left
    assert pre == {(0, 3), (1, 0), (1, 1), (2, 2)}


@pytest.mark.parametrize("method", ["md", "ps", "uniform", "none"])
def test_run_deterministic_and_learns_corridor(method):
    maze = corridor(5)
    a = m.run(maze, [(4, 15)], method, seed=7)
    b = m.run(maze, [(4, 15)], method, seed=7)
    assert a["steps"] == b["steps"]
    assert len(a["steps"]) == 15
    assert a["truncated"] == 0
    assert a["Q"][3, 3] == 1.0                # stepping into the goal is worth the reward
    if method == "none":
        assert a["backups"] == 0
    elif method in ("md", "uniform"):
        assert a["backups"] == a["slots"] == 5 * sum(a["steps"])
    else:
        assert 0 < a["backups"] <= a["slots"]


def test_ps_converges_values_to_the_model():
    maze = corridor(5)
    r = m.run(maze, [(4, 10)], "ps", seed=3)
    Q, model = r["Q"], r["model"]
    for s, a in zip(*model["known"].nonzero()):
        assert abs(m.backup_target(Q, model, s, a, 0.9) - Q[s, a]) <= 1e-4


def test_goal_move_phase_runs_and_unknown_method_rejected():
    maze = corridor(5)
    r = m.run(maze, [(4, 3), (0, 3)], "md", seed=1)
    assert len(r["steps"]) == 6
    with pytest.raises(ValueError):
        m.run(maze, [(4, 1)], "bogus", seed=1)


def test_clock_is_injected():
    ticks = iter(range(10**6))
    r = m.run(corridor(4), [(3, 2)], "uniform", seed=0, clock=lambda: float(next(ticks)))
    assert r["replay_time"] > 0
    assert m.run(corridor(4), [(3, 2)], "uniform", seed=0)["replay_time"] == 0.0
