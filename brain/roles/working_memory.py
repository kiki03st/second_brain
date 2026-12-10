from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "working_memory"


def working_memory(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts from the goal the role holds, not from an input."""
    if state.goal is None:
        return NotStarted(ROLE, "유지할 목표가 없습니다")
    return run_role(brain, ROLE, reached(outcome), held=True)
