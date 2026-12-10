from dataclasses import dataclass

from brain.model import Brain
from brain.pathway import Arrival
from brain.roles.attention import EnhancementFailed, Enhanced, NotEnhanced, attend
from brain.roles.sensory_relay import Blocked, Delivered, Failed, Signal, relay


@dataclass(frozen=True)
class State:
    gates: dict[str, str]
    focus: str | None


@dataclass(frozen=True)
class Outcome:
    relay: Delivered | Blocked | Failed
    attention: Enhanced | NotEnhanced | EnhancementFailed | None


def process(brain: Brain, state: State, signal: Signal) -> Outcome:
    relayed = relay(brain, state.gates, signal)
    if state.focus is None:
        return Outcome(relayed, None)
    arrival = Arrival(relayed.region, relayed.content) if isinstance(relayed, Delivered) else None
    return Outcome(relayed, attend(brain, state.focus, arrival))
