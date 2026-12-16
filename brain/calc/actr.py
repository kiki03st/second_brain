"""ACT-R activation for working-memory items, and the word-overlap baseline.

A = B + spread.  B = ln(sum over past uses of t_k ** -d), t_k = now - use run.
spread = sum over distinct goal words j of (W / n_goal_words) * S_ji, S_ji = 1 if word j is in
the item, else 0.  An item is active if A >= tau, else latent.  Items are never dropped: a latent
item keeps its history and can be lifted again by a cue.

Pure functions: no IO, no clock, no global state.  Time is the run number.
"""

import math
from typing import Iterable, Mapping, NamedTuple, Sequence

D = 0.5
W = 1.0
TAU = 0.0

ACTIVE = "active"
LATENT = "latent"


class Activation(NamedTuple):
    base: float
    spread: float
    total: float


def base_level(use_runs: Iterable[int], now: int, d: float = D) -> float:
    """ln(sum t_k^-d). No past use gives -inf. A use at or after `now` is an error."""
    total = 0.0
    for run in use_runs:
        t = now - run
        if t <= 0:
            raise ValueError(f"use at run {run} is not before now={now}")
        total += t ** -d
    return math.log(total) if total > 0 else -math.inf


def spread(item_words: Iterable[str], goal_words: Iterable[str], w: float = W) -> float:
    """W split equally over the distinct goal words; S_ji = 1 if the word is in the item."""
    goal = list(dict.fromkeys(goal_words))
    if not goal:
        return 0.0
    item = set(item_words)
    share = w / len(goal)
    return sum(share for word in goal if word in item)


def activation(use_runs: Iterable[int], now: int, item_words: Iterable[str],
               goal_words: Iterable[str], d: float = D, w: float = W) -> Activation:
    b = base_level(use_runs, now, d)
    s = spread(item_words, goal_words, w)
    return Activation(b, s, b + s)


def state(act: Activation, tau: float = TAU) -> str:
    return ACTIVE if act.total >= tau else LATENT


def history(runs: Sequence[Iterable[str]]) -> dict[str, list[int]]:
    """Run numbers (1-based) at which each item was an input."""
    uses: dict[str, list[int]] = {}
    for number, inputs in enumerate(runs, start=1):
        for item in inputs:
            uses.setdefault(item, []).append(number)
    return uses


def probe(items: Mapping[str, Iterable[str]], runs: Sequence[Iterable[str]],
          goal_words: Iterable[str], d: float = D, w: float = W,
          tau: float = TAU) -> dict[str, tuple[Activation, str]]:
    """State of every item at run len(runs)+1 under the goal. Every item is returned."""
    now = len(runs) + 1
    uses = history(runs)
    goal = list(goal_words)
    result = {}
    for item, words in items.items():
        act = activation(uses.get(item, []), now, words, goal, d, w)
        result[item] = (act, state(act, tau))
    return result


def baseline_state(item_words: Iterable[str], goal_words: Iterable[str]) -> str:
    """Active iff the item shares a word with the goal."""
    return ACTIVE if set(item_words) & set(goal_words) else LATENT


def baseline_probe(items: Mapping[str, Iterable[str]],
                   goal_words: Iterable[str]) -> dict[str, str]:
    goal = list(goal_words)
    return {item: baseline_state(words, goal) for item, words in items.items()}
