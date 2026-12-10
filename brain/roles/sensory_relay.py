from dataclasses import dataclass

from brain.model import Brain, Connection, Port
from brain.pathway import directed


@dataclass(frozen=True)
class Signal:
    kind: str
    content: str


@dataclass(frozen=True)
class Hop:
    source: str | None
    target: str
    row: Port | Connection


@dataclass(frozen=True)
class Delivered:
    path: tuple[Hop, ...]
    region: str
    content: str


@dataclass(frozen=True)
class Blocked:
    path: tuple[Hop, ...]
    region: str


@dataclass(frozen=True)
class Failed:
    reason: str
    path: tuple[Hop, ...]


def default_gates(brain: Brain) -> dict[str, str]:
    return {r.region: r.gate for r in brain.relays}


def relay(brain: Brain, gates: dict[str, str], signal: Signal) -> Delivered | Blocked | Failed:
    row = next((r for r in brain.relays if r.input == signal.kind), None)
    if row is None:
        defined = ", ".join(r.input for r in brain.relays) or "없음"
        return Failed(f"입력 종류 {signal.kind}는 정의되지 않았습니다. 정의된 종류: {defined}", ())

    port = brain.ports.get(row.input)
    if port is None:
        return Failed(f"입력 포트 {row.input}가 구조에 없어서 {row.region}에 들어갈 수 없습니다", ())
    if port.direction != "in":
        return Failed(f"포트 {row.input}는 들어오는 포트가 아닙니다 (방향 {port.direction})", ())
    if row.region not in port.regions:
        return Failed(
            f"포트 {row.input}는 {row.region}에 닿지 않습니다 (닿는 영역: {', '.join(port.regions)})", ()
        )
    path = (Hop(None, row.region, port),)

    connection = directed(brain, row.region, row.target)
    if connection is None:
        return Failed(f"{row.region}에서 {row.target}로 가는 방향 연결이 구조에 없습니다", path)
    if gates[row.region] == "closed":
        return Blocked(path, row.region)
    return Delivered(path + (Hop(row.region, row.target, connection),), row.target, signal.content)
