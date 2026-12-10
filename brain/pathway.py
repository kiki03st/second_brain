from brain.model import Brain, Connection


def directed(brain: Brain, a: str, b: str) -> Connection | None:
    return next((c for c in brain.connections if c.directed and c.a == a and c.b == b), None)
