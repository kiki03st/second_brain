from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, enhanced, reached

ROLE = "reorienting"


def reorienting(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Stimulus-driven half of attention: an important input outside the focus interrupts and
    attention shifts to it. An input attention already enhanced is inside the focus."""
    if not state.urgent:
        return NotStarted(ROLE, "입력에 중요 표시가 없습니다")
    if enhanced(outcome):
        return NotStarted(ROLE, "설정에 맞아 이미 강화된 입력입니다")
    return run_role(brain, ROLE, reached(outcome))
