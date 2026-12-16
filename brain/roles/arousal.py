from brain.circuit import RoleResult, run_role
from brain.model import Brain
from brain.record import Outcome, State, reached

ROLE = "arousal"


def arousal(brain: Brain, state: State, outcome: Outcome) -> RoleResult:
    """Starts from the wake or sleep state the human marks, not from an input."""
    holds = frozenset({"asleep" if state.sleep else "awake"})
    return run_role(brain, ROLE, reached(outcome), held=True, holds=holds)
