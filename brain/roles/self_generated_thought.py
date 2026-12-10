from brain.circuit import NotStarted, RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "self_generated_thought"


def self_generated_thought(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts from the off-task state, not from an input."""
    if not state.idle:
        return NotStarted(ROLE, "바깥 과제에 매여 있습니다 (--idle 표시 없음)")
    return run_role(brain, ROLE, reached(outcome), held=True)
