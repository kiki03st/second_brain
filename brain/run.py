from collections.abc import Callable
from dataclasses import dataclass, replace

from brain.circuit import Ran, RoleResult
from brain.model import Brain
from brain.pathway import Arrival
from brain.roles.language import language
from brain.roles.attention import EnhancementFailed, Enhanced, NotEnhanced, attend
from brain.roles.sensory_processing import sensory_processing
from brain.roles.sensory_relay import Blocked, Delivered, Failed, Signal, relay

ROLES: dict[str, Callable[[Brain, frozenset[str]], RoleResult]] = {
    "sensory_processing": sensory_processing,
    "language": language,
}
"""Circuit roles in the order they run, after the relay and attention."""


@dataclass(frozen=True)
class State:
    gates: dict[str, str]
    focus: str | None
    roles: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Outcome:
    relay: Delivered | Blocked | Failed
    attention: Enhanced | NotEnhanced | EnhancementFailed | None
    roles: tuple[tuple[str, RoleResult], ...] = ()


def process(brain: Brain, state: State, signal: Signal) -> Outcome:
    relayed = relay(brain, state.gates, signal)
    attention = None
    if state.focus is not None:
        arrival = Arrival(relayed.region, relayed.content) if isinstance(relayed, Delivered) else None
        attention = attend(brain, state.focus, arrival)
    outcome = Outcome(relayed, attention)
    for role, run in ROLES.items():
        if role in state.roles:
            outcome = replace(outcome, roles=outcome.roles + ((role, run(brain, reached(outcome))),))
    return outcome


def reached(outcome: Outcome) -> frozenset[str]:
    """Regions the results so far point at: where the input arrived, where attention enhanced it,
    and every region on the trail of a circuit role that ran."""
    regions = {r.region for r in (outcome.relay, outcome.attention) if isinstance(r, Delivered | Enhanced)}
    for _, result in outcome.roles:
        if isinstance(result, Ran):
            regions.update(region for step in result.trail for region in step.segment.path)
    return frozenset(regions)
