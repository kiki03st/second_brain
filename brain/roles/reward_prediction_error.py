from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "reward_prediction_error"


def reward_prediction_error(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts from a surprise the human marks, not from an input."""
    if not state.surprise:
        return NotStarted(ROLE, "예측과 다른 결과가 없습니다 (--surprise 표시 없음)")
    return run_role(brain, ROLE, reached(outcome), held=True)
