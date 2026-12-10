from brain.circuit import RoleResult, run_role
from brain.model import Brain


def language(brain: Brain, reached: frozenset[str]) -> RoleResult:
    return run_role(brain, "language", reached)
