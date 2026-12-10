from dataclasses import dataclass

from brain.model import Brain, Connection, Port


@dataclass(frozen=True)
class Hop:
    source: str | None
    target: str
    row: Port | Connection


@dataclass(frozen=True)
class Arrival:
    region: str
    content: str


def directed(brain: Brain, a: str, b: str) -> Connection | None:
    return next((c for c in brain.connections if c.directed and c.a == a and c.b == b), None)


def passable(brain: Brain, a: str, b: str) -> Connection | None:
    return next(
        (c for c in brain.connections if (c.a, c.b) == (a, b) or (not c.directed and (c.a, c.b) == (b, a))),
        None,
    )
