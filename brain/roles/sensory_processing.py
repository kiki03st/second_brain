from brain.circuit import RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached


def sensory_processing(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    return run_role(brain, "sensory_processing", reached(outcome))
