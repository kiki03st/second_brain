from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "salience"


def salience(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """An event the human marked important is flagged and the brain switches networks."""
    if not state.urgent:
        return NotStarted(ROLE, "입력에 중요 표시가 없습니다")
    return run_role(brain, ROLE, reached(outcome))
