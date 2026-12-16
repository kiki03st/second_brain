"""Drift-diffusion style evidence accumulation for two options.

Pure functions: no file IO, no global state, no clock. Randomness takes an
explicit seed.
"""

import math
import random
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Decision:
    choice: Optional[str]  # "A", "B", or None when the evidence is exactly balanced
    steps: int  # evidence steps consumed before deciding
    reached: bool  # True if |difference| reached theta; False if forced at the end
    total_a: float  # accumulated evidence for A
    total_b: float  # accumulated evidence for B

    @property
    def difference(self) -> float:
        return self.total_a - self.total_b


def char_bigrams(text: str) -> frozenset:
    s = "".join(text.split())
    if len(s) < 2:
        return frozenset([s]) if s else frozenset()
    return frozenset(s[i : i + 2] for i in range(len(s) - 1))


def similarity(a: str, b: str) -> float:
    """Jaccard of character 2-grams, whitespace removed."""
    x, y = char_bigrams(a), char_bigrams(b)
    if not x and not y:
        return 0.0
    return len(x & y) / len(x | y)


def _sign_choice(diff: float) -> Optional[str]:
    if diff > 0:
        return "A"
    if diff < 0:
        return "B"
    return None


def accumulate(pairs: Iterable[Tuple[float, float]], theta: float) -> Decision:
    """Add (evidence_A, evidence_B) pairs until |A - B| >= theta.

    If the pairs run out first, choose by the sign of the difference.
    """
    if theta <= 0:
        raise ValueError("theta must be positive")
    total_a = total_b = 0.0
    steps = 0
    for e_a, e_b in pairs:
        total_a += e_a
        total_b += e_b
        steps += 1
        diff = total_a - total_b
        if abs(diff) >= theta:
            return Decision(_sign_choice(diff), steps, True, total_a, total_b)
    return Decision(_sign_choice(total_a - total_b), steps, False, total_a, total_b)


def _noise_pairs(drift: float, sigma: float, seed: int, max_steps: int, base: float):
    rng = random.Random(seed)
    half_sd = sigma / math.sqrt(2.0)
    for _ in range(max_steps):
        e_a = base + drift / 2.0 + rng.gauss(0.0, half_sd)
        e_b = base - drift / 2.0 + rng.gauss(0.0, half_sd)
        yield e_a, e_b


def simulate_trial(
    drift: float,
    sigma: float,
    theta: float,
    seed: int,
    max_steps: int = 100000,
    base: float = 0.0,
) -> Decision:
    """One simulated trial; option A is correct when drift > 0.

    Each step A gets base + drift/2 and B gets base - drift/2, each with
    independent Gaussian noise of sd sigma/sqrt(2), so the difference moves
    by drift + N(0, sigma^2) per step.
    """
    return accumulate(_noise_pairs(drift, sigma, seed, max_steps, base), theta)


def text_evidence(runs: Sequence[str], option_a: str, option_b: str):
    return [(similarity(r, option_a), similarity(r, option_b)) for r in runs]


def decide_text(runs: Sequence[str], option_a: str, option_b: str, theta: float) -> Decision:
    return accumulate(text_evidence(runs, option_a, option_b), theta)


def single_run_argmax(run: str, option_a: str, option_b: str) -> Optional[str]:
    """Baseline: choose from one run's evidence alone; None on a tie."""
    return _sign_choice(similarity(run, option_a) - similarity(run, option_b))
