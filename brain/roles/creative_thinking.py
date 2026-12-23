from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "creative_thinking"


def creative_thinking(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts from the open question the role holds, not from an input."""
    if state.question is None:
        return NotStarted(ROLE, "새 생각을 찾을 물음이 없습니다")
    return run_role(brain, ROLE, reached(outcome), held=True)
