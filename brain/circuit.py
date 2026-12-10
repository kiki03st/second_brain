from dataclasses import dataclass

from brain.model import Brain, Circuit, Segment
from brain.pathway import Hop, passable


@dataclass(frozen=True)
class StepDone:
    segment: Segment
    hops: tuple[Hop, ...]


@dataclass(frozen=True)
class Ran:
    role: str
    region: str
    trail: tuple[StepDone, ...]


@dataclass(frozen=True)
class NotStarted:
    role: str
    reason: str


@dataclass(frozen=True)
class RoleFailed:
    role: str
    region: str
    reason: str
    trail: tuple[StepDone, ...]
    stopped: StepDone
    """The segment that failed, with the hops it made before the missing connection."""


RoleResult = Ran | NotStarted | RoleFailed


def run_role(brain: Brain, role: str, reached: frozenset[str]) -> RoleResult:
    circuit = brain.circuits.get(role)
    if circuit is None:
        return NotStarted(role, f"역할 데이터 roles/{role}.toml 파일이 없습니다")
    return run_circuit(brain, circuit, reached)


def run_circuit(brain: Brain, circuit: Circuit, reached: frozenset[str]) -> RoleResult:
    entry = circuit.segments[0].path[0]
    if entry not in reached:
        return NotStarted(circuit.id, f"{entry}에 도착한 앞 역할의 결과가 없습니다")
    trail: tuple[StepDone, ...] = ()
    for segment in circuit.segments:
        hops: tuple[Hop, ...] = ()
        for a, b in zip(segment.path, segment.path[1:]):
            connection = passable(brain, a, b)
            if connection is None:
                reason = f"{a}에서 {b}로 지나갈 수 있는 연결이 구조에 없습니다"
                return RoleFailed(circuit.id, a, reason, trail, StepDone(segment, hops))
            hops += (Hop(a, b, connection),)
        trail += (StepDone(segment, hops),)
    return Ran(circuit.id, trail[-1].segment.path[-1], trail)
