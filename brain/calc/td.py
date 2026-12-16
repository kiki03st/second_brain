"""TD(0) over a chain of cues within one episode, and the Rescorla-Wagner baseline.

Pure functions: values go in as a mapping and come back as a new dict; nothing is mutated.

TD(0): for each step s -> s' in the chain, V(s) += alpha * (r + gamma * V(s') - V(s)), where r is 0
between cues and the episode's reward on the last step, and the terminal state's value is 0.

Rescorla-Wagner: only the cue present when the reward arrives (the last cue) is updated,
V += alpha * (r - V).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

ALPHA = 0.5
GAMMA = 0.9


@dataclass(frozen=True)
class Step:
    """One episode's result: the values after it and the prediction error at each step, in order.
    The last delta is the error at the reward step."""

    values: dict[str, float]
    deltas: tuple[float, ...]


def td0_episode(values: Mapping[str, float], cues: Sequence[str], reward: float,
                alpha: float = ALPHA, gamma: float = GAMMA) -> Step:
    """One pass of the chain with online TD(0) updates, front to back."""
    if not cues:
        raise ValueError("a chain needs at least one cue")
    v = {c: values.get(c, 0.0) for c in cues} | dict(values)
    deltas = []
    for i, s in enumerate(cues):
        last = i == len(cues) - 1
        r = reward if last else 0.0
        v_next = 0.0 if last else v[cues[i + 1]]
        delta = r + gamma * v_next - v[s]
        v[s] += alpha * delta
        deltas.append(delta)
    return Step(v, tuple(deltas))


def rw_episode(values: Mapping[str, float], cues: Sequence[str], reward: float,
               alpha: float = ALPHA) -> Step:
    """Rescorla-Wagner on the cue present at the reward (the last cue); earlier cues keep their value."""
    if not cues:
        raise ValueError("a chain needs at least one cue")
    v = {c: values.get(c, 0.0) for c in cues} | dict(values)
    s = cues[-1]
    delta = reward - v[s]
    v[s] += alpha * delta
    return Step(v, (delta,))


def train(rule: str, cues: Sequence[str], rewards: Sequence[float], alpha: float = ALPHA,
          gamma: float = GAMMA, start: Mapping[str, float] | None = None) -> list[Step]:
    """Runs the chain once per reward in `rewards`; returns the Step after each repetition.
    `rule` is "td" or "rw"."""
    v: Mapping[str, float] = dict(start or {})
    out = []
    for r in rewards:
        if rule == "td":
            step = td0_episode(v, cues, r, alpha, gamma)
        elif rule == "rw":
            step = rw_episode(v, cues, r, alpha)
        else:
            raise ValueError(f"unknown rule {rule!r}: td or rw")
        out.append(step)
        v = step.values
    return out
