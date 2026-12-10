from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "interoception"


def interoception(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts from a body-state signal the human marks, not from an input."""
    if not state.body:
        return NotStarted(ROLE, "몸의 상태 신호가 없습니다 (--body 표시 없음)")
    return run_role(brain, ROLE, reached(outcome), held=True)
