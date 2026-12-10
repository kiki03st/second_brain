from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "conflict_monitoring"


def conflict_monitoring(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts from a conflict the human marks, not from an input."""
    if not state.conflict:
        return NotStarted(ROLE, "맞서는 반응이 없습니다 (--conflict 표시 없음)")
    return run_role(brain, ROLE, reached(outcome), held=True)
