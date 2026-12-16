"""Deterministic generator for bench/data/replay_maze.json (ex-replay, docs/bench/ex_criteria.md).

Run from the repo root: python bench/data/gen_replay_maze.py
Writes bench/data/replay_maze.json. Standard library only; all randomness from SEED.

Sutton's Dyna maze (Sutton & Barto, Reinforcement Learning, Figure 8.2): a 6 x 9 grid of
(row, column) cells, row 0 at the top. Start (2, 0), goal (0, 8). Walls: column 2 rows 1-3,
column 5 row 4, column 7 rows 0-2 (seven cells). Four deterministic moves (up, down, left,
right); a move into a wall or off the grid keeps the state. Reward 1 on entering the goal,
which ends the episode; every other step gives 0.

Phase A: 50 episodes with the goal at (0, 8). Phase B: the goal moves to (5, 8) for 30 more
episodes; agents keep their values and model.

Agent constants (from the criteria): tabular Q-learning, alpha 1.0, gamma 0.9, softmax policy
with inverse temperature 5, learned deterministic model, exactly 5 replay updates after each
real step, prioritized-sweeping threshold 1e-4.

The 10 run seeds are drawn from SEED.
"""

import json
import os
import random

SEED = 20261216
N_SEEDS = 10

ROWS, COLS = 6, 9
START = [2, 0]
GOAL_A = [0, 8]
GOAL_B = [5, 8]
WALLS = [[1, 2], [2, 2], [3, 2], [4, 5], [0, 7], [1, 7], [2, 7]]
ACTIONS = {"up": [-1, 0], "down": [1, 0], "left": [0, -1], "right": [0, 1]}


def build():
    rng = random.Random(SEED)
    seeds = [rng.randrange(1, 2**31 - 1) for _ in range(N_SEEDS)]
    return {
        "generator": "bench/data/gen_replay_maze.py",
        "seed": SEED,
        "maze": {
            "rows": ROWS,
            "cols": COLS,
            "start": START,
            "walls": WALLS,
            "actions": ACTIONS,
            "action_order": ["up", "down", "left", "right"],
            "reward_goal": 1.0,
            "reward_step": 0.0,
        },
        "phases": [
            {"name": "A", "goal": GOAL_A, "episodes": 50},
            {"name": "B", "goal": GOAL_B, "episodes": 30},
        ],
        "agent": {
            "alpha": 1.0,
            "gamma": 0.9,
            "inverse_temperature": 5.0,
            "replay_per_step": 5,
            "ps_threshold": 1e-4,
        },
        "run_seeds": seeds,
    }


def main():
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_maze.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(build(), f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
