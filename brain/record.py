from dataclasses import dataclass

from brain.circuit import RoleResult, walked
from brain.roles.attention import EnhancementFailed, Enhanced, NotEnhanced
from brain.roles.sensory_relay import Blocked, Delivered, Failed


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


@dataclass(frozen=True)
class Outcome:
    """The record so far. A role reads it and adds its own result; it never edits another's."""

    relay: Delivered | Blocked | Failed
    attention: Enhanced | NotEnhanced | EnhancementFailed | None
    roles: tuple[tuple[str, RoleResult], ...] = ()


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
