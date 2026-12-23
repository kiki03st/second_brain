from collections.abc import Callable
from dataclasses import replace

from brain.circuit import RoleResult
from brain.model import Brain
from brain.pathway import Arrival
from brain.record import Outcome, State, reached
from brain.roles.action_selection import action_selection
from brain.roles.arousal import arousal
from brain.roles.attention import attend
from brain.roles.conflict_monitoring import conflict_monitoring
from brain.roles.creative_thinking import creative_thinking
from brain.roles.declarative_memory import declarative_memory
from brain.roles.evidence_accumulation import evidence_accumulation
from brain.roles.habit import habit
from brain.roles.interoception import interoception
from brain.roles.language import language
from brain.roles.motor_control import motor_control
from brain.roles.reorienting import reorienting
from brain.roles.reward_prediction_error import reward_prediction_error
from brain.roles.salience import salience
from brain.roles.self_generated_thought import self_generated_thought
from brain.roles.sensory_processing import sensory_processing
from brain.roles.threat_learning import threat_learning
from brain.roles.valuation import valuation
from brain.roles.working_memory import working_memory
from brain.roles.sensory_relay import Delivered, Signal, relay

ROLES: dict[str, Callable[[Brain, State, Outcome], RoleResult]] = {
    "sensory_processing": sensory_processing,
    "language": language,
    "reorienting": reorienting,
    "salience": salience,
    "declarative_memory": declarative_memory,
    "valuation": valuation,
    "habit": habit,
    "evidence_accumulation": evidence_accumulation,
    "action_selection": action_selection,
    "motor_control": motor_control,
    "working_memory": working_memory,
    "self_generated_thought": self_generated_thought,
    "creative_thinking": creative_thinking,
    "interoception": interoception,
    "conflict_monitoring": conflict_monitoring,
    "reward_prediction_error": reward_prediction_error,
    "arousal": arousal,
    "threat_learning": threat_learning,
}
"""Circuit roles in the order they run, after the relay and attention."""


def process(brain: Brain, state: State, signal: Signal) -> Outcome:
    relayed = relay(brain, state.gates, signal)
    attention = None
    if state.focus is not None:
        arrival = Arrival(relayed.region, relayed.content) if isinstance(relayed, Delivered) else None
        attention = attend(brain, state.focus, arrival)
    outcome = Outcome(relayed, attention, kind=signal.kind)
    for role, run in ROLES.items():
        if role in state.roles:
            outcome = replace(outcome, roles=outcome.roles + ((role, run(brain, state, outcome)),))
    return outcome


__all__ = ["ROLES", "Outcome", "State", "process", "reached"]
