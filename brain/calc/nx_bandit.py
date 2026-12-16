"""Non-stationary Thompson sampling for Bernoulli bandits, with baselines (nx-bandit).

Pure functions: no file IO, no global state, no clock. All randomness comes from
random.Random instances built from explicit seeds.

Methods
  discounted_ts      Beta posteriors whose success/failure counts are all multiplied
                     by gamma each step (gamma = 0.99), prior Beta(1, 1).
  sliding_window_ts  Beta(1 + s, 1 + f) over the last `window` steps only (300).
Baselines
  stationary_ts      Beta(1, 1) prior, counts never forgotten.
  epsilon_greedy     epsilon = 0.1, sample-average values (start 0), ties at random.
  ewa_greedy         greedy on an exponential recency-weighted average, alpha = 0.1
                     (Q <- Q + alpha (r - Q), start 0), ties at random.

A policy is a pair of functions (init(K) -> state, choose(state, rng) -> arm,
update(state, arm, reward) -> None), bundled in a Policy. run() plays one policy on a
table of arm means and a reward seed, and returns the dynamic regret.
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass
from typing import Callable

GAMMA = 0.99
WINDOW = 300
EPSILON = 0.1
ALPHA = 0.1


@dataclass(frozen=True)
class Policy:
    name: str
    init: Callable[[int], dict]
    choose: Callable[[dict, random.Random], int]
    update: Callable[[dict, int, int], None]


def _argmax_random(values: list[float], rng: random.Random) -> int:
    best = max(values)
    ties = [i for i, v in enumerate(values) if v == best]
    return ties[0] if len(ties) == 1 else rng.choice(ties)


def _beta_choose(state: dict, rng: random.Random) -> int:
    samples = [rng.betavariate(1.0 + s, 1.0 + f) for s, f in zip(state["s"], state["f"])]
    return _argmax_random(samples, rng)


# stationary TS ---------------------------------------------------------------

def _counts_init(k: int) -> dict:
    return {"s": [0.0] * k, "f": [0.0] * k}


def _stationary_update(state: dict, arm: int, reward: int) -> None:
    if reward:
        state["s"][arm] += 1.0
    else:
        state["f"][arm] += 1.0


def stationary_ts() -> Policy:
    return Policy("stationary TS", _counts_init, _beta_choose, _stationary_update)


# discounted TS ---------------------------------------------------------------

def discounted_ts(gamma: float = GAMMA) -> Policy:
    def update(state: dict, arm: int, reward: int) -> None:
        s, f = state["s"], state["f"]
        for i in range(len(s)):
            s[i] *= gamma
            f[i] *= gamma
        if reward:
            s[arm] += 1.0
        else:
            f[arm] += 1.0

    return Policy(f"discounted TS (gamma={gamma})", _counts_init, _beta_choose, update)


# sliding-window TS -----------------------------------------------------------

def sliding_window_ts(window: int = WINDOW) -> Policy:
    def init(k: int) -> dict:
        state = _counts_init(k)
        state["hist"] = deque()
        return state

    def update(state: dict, arm: int, reward: int) -> None:
        hist = state["hist"]
        hist.append((arm, reward))
        _stationary_update(state, arm, reward)
        if len(hist) > window:
            old_arm, old_reward = hist.popleft()
            if old_reward:
                state["s"][old_arm] -= 1.0
            else:
                state["f"][old_arm] -= 1.0

    return Policy(f"sliding-window TS (w={window})", init, _beta_choose, update)


# epsilon-greedy --------------------------------------------------------------

def epsilon_greedy(epsilon: float = EPSILON) -> Policy:
    def init(k: int) -> dict:
        return {"q": [0.0] * k, "n": [0] * k}

    def choose(state: dict, rng: random.Random) -> int:
        if rng.random() < epsilon:
            return rng.randrange(len(state["q"]))
        return _argmax_random(state["q"], rng)

    def update(state: dict, arm: int, reward: int) -> None:
        state["n"][arm] += 1
        state["q"][arm] += (reward - state["q"][arm]) / state["n"][arm]

    return Policy(f"epsilon-greedy ({epsilon})", init, choose, update)


# greedy on exponential recency-weighted average --------------------------------

def ewa_greedy(alpha: float = ALPHA) -> Policy:
    def init(k: int) -> dict:
        return {"q": [0.0] * k}

    def choose(state: dict, rng: random.Random) -> int:
        return _argmax_random(state["q"], rng)

    def update(state: dict, arm: int, reward: int) -> None:
        state["q"][arm] += alpha * (reward - state["q"][arm])

    return Policy(f"EWA greedy (alpha={alpha})", init, choose, update)


# environment -----------------------------------------------------------------

def means_stationary(means: list[float], t_steps: int) -> list[list[float]]:
    return [list(means) for _ in range(t_steps)]


def means_abrupt(segment_means: list[list[float]], segment: int, t_steps: int) -> list[list[float]]:
    return [list(segment_means[min(t // segment, len(segment_means) - 1)]) for t in range(t_steps)]


def means_drift(phases: list[float], center: float, amplitude: float, period: float,
                t_steps: int) -> list[list[float]]:
    return [
        [center + amplitude * math.sin(2 * math.pi * t / period + p) for p in phases]
        for t in range(t_steps)
    ]


def run(policy: Policy, means: list[list[float]], reward_seed: int, policy_seed: int) -> float:
    """Play `policy` on the mean table; return dynamic regret sum_t (max mean - chosen mean).

    Rewards use common random numbers: each step draws K uniforms from reward_seed
    (whatever the policy does), and arm k pays 1 if its uniform < its mean.
    """
    k = len(means[0])
    reward_rng = random.Random(reward_seed)
    policy_rng = random.Random(policy_seed)
    state = policy.init(k)
    regret = 0.0
    for row in means:
        u = [reward_rng.random() for _ in range(k)]
        arm = policy.choose(state, policy_rng)
        reward = 1 if u[arm] < row[arm] else 0
        policy.update(state, arm, reward)
        regret += max(row) - row[arm]
    return regret
