from brain.circuit import RoleResult, run_role
from brain.model import Brain


def sensory_processing(brain: Brain, reached: frozenset[str]) -> RoleResult:
    return run_role(brain, "sensory_processing", reached)
