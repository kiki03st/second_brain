from brain.circuit import RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached


def declarative_memory(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    return run_role(brain, "declarative_memory", reached(outcome))
