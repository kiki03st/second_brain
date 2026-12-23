from dataclasses import dataclass

from brain.circuit import RoleFailed, RoleResult, walked
from brain.roles.attention import EnhancementFailed, Enhanced, NotEnhanced
from brain.roles.sensory_relay import Blocked, Delivered, Failed


@dataclass(frozen=True)
class Trace:
    """A cue that arrived in a run whose record had a failure. `context` is the goal held then.
    `quiet` counts the runs in a row the cue came back without a failure; `extinguished` marks the
    pairing as held down, not erased."""

    kind: str
    region: str
    context: str | None = None
    quiet: int = 0
    extinguished: bool = False


@dataclass(frozen=True)
class State:
    """Run-time state a human gives for now. It lives outside the structure."""

    gates: dict[str, str]
    focus: str | None
    roles: frozenset[str] = frozenset()
    urgent: bool = False
    goal: str | None = None
    idle: bool = False
    body: bool = False
    conflict: bool = False
    surprise: bool = False
    sleep: bool = False
    memory: tuple[Trace, ...] | None = None
    """What the threat learning role learned in earlier runs, or None when no memory is given."""
    question: str | None = None


@dataclass(frozen=True)
class Outcome:
    """The record so far. A role reads it and adds its own result; it never edits another's."""

    relay: Delivered | Blocked | Failed
    attention: Enhanced | NotEnhanced | EnhancementFailed | None
    roles: tuple[tuple[str, RoleResult], ...] = ()
    kind: str | None = None
    """The input's kind, as given."""


def reached(outcome: Outcome) -> frozenset[str]:
    """Regions the results so far point at: where the input arrived, where attention enhanced it,
    and every region a circuit role passed through, including the part a role walked before a missing connection."""
    regions = {r.region for r in (outcome.relay, outcome.attention) if isinstance(r, Delivered | Enhanced)}
    for _, result in outcome.roles:
        regions |= walked(result)
    return frozenset(regions)


def enhanced(outcome: Outcome) -> bool:
    """Whether attention marked the input enhanced."""
    return isinstance(outcome.attention, Enhanced)


def arrival(outcome: Outcome) -> tuple[str, str] | None:
    """The input's kind and the region it arrived at, if it arrived."""
    if not isinstance(outcome.relay, Delivered) or outcome.kind is None:
        return None
    return outcome.kind, outcome.relay.region


def failures(outcome: Outcome, but: str) -> tuple[str, ...]:
    """The failures in the record, the role `but`'s own result left out: a blocked or failed relay,
    a failed attention route, and every role that met a missing connection."""
    found = []
    if isinstance(outcome.relay, Blocked | Failed):
        found.append("중계 " + ("차단" if isinstance(outcome.relay, Blocked) else "실패"))
    if isinstance(outcome.attention, EnhancementFailed):
        found.append("주의 강화 실패")
    found += [f"역할 {role} 실패" for role, result in outcome.roles if role != but and isinstance(result, RoleFailed)]
    return tuple(found)
