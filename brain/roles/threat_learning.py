from dataclasses import replace

from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, Trace, arrival, failures, reached

ROLE = "threat_learning"
PAIRING_STEP = 1
"""The survey step where the cue meets the harm. The cue counts only if the role walked it."""
QUIET_RUNS = 3
"""Runs in a row without a failure after which a learned cue is extinguished (design number)."""


def threat_learning(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts when a memory is given. Which later steps run depends on what the memory holds for
    this input: learned, learned under the same goal, or extinguished."""
    if state.memory is None:
        return NotStarted(ROLE, "위협 기억 파일이 없습니다 (--memory 표시 없음)")
    return run_role(brain, ROLE, reached(outcome), holds=holds(state, outcome))


def holds(state: State, outcome: Outcome) -> frozenset[str]:
    trace = find(state.memory or (), arrival(outcome))
    if trace is None:
        return frozenset()
    if trace.extinguished:
        return frozenset({"extinguished"})
    if state.goal is not None and state.goal == trace.context:
        return frozenset({"learned", "same_context"})
    return frozenset({"learned"})


def find(memory: tuple[Trace, ...], cue: tuple[str, str] | None) -> Trace | None:
    return next((t for t in memory if (t.kind, t.region) == cue), None)


def paired(outcome: Outcome) -> bool:
    """Whether this role walked its pairing step to the end in this record."""
    result = dict(outcome.roles).get(ROLE)
    if result is None or isinstance(result, NotStarted):
        return False
    return any(s.segment.step == PAIRING_STEP and s.failed is None for s in result.trail)


def learn(memory: tuple[Trace, ...], outcome: Outcome, goal: str | None) -> tuple[tuple[Trace, ...], str | None]:
    """The memory after this record, and a line saying what changed (None when nothing did).
    A cue counts only if the role walked its pairing step. With a failure in the record the cue is
    paired (again); without one a learned cue counts a quiet run, and after QUIET_RUNS it is marked
    extinguished. A pairing is never removed."""
    cue = arrival(outcome)
    if cue is None or not paired(outcome):
        return memory, None
    trace = find(memory, cue)
    seen = failures(outcome, ROLE)
    if seen:
        new = Trace(*cue, goal)
        if trace is None:
            return memory + (new,), f"새로 짝지어짐  실패={', '.join(seen)}"
        return tuple(new if t is trace else t for t in memory), f"다시 짝지어짐  실패={', '.join(seen)}"
    if trace is None or trace.extinguished:
        return memory, None
    quiet = trace.quiet + 1
    updated = replace(trace, quiet=quiet, extinguished=quiet >= QUIET_RUNS)
    line = "소거됨" if updated.extinguished else f"실패 없이 지나감  {quiet}/{QUIET_RUNS}"
    return tuple(updated if t is trace else t for t in memory), line
